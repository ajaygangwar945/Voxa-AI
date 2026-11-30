import asyncio
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import settings
from app.models.schemas import (
    AgentSettings,
    AppointmentRecord,
    CallRecord,
    EmailNotification,
    KnowledgeDocument,
    LeadRecord,
    UserCreate,
    utc_now_iso,
)

try:
    from motor.motor_asyncio import AsyncIOMotorClient
except ImportError:  # pragma: no cover
    AsyncIOMotorClient = None  # type: ignore


DEFAULT_COLLECTIONS = (
    "users",
    "leads",
    "conversations",
    "calls",
    "appointments",
    "knowledge_documents",
    "notifications",
    "settings",
)


class DataRepository:
    """Unified async persistence supporting MongoDB and local JSON fallback."""

    def __init__(self, data_dir: Optional[str] = None, mongodb_uri: Optional[str] = None):
        self.data_dir = Path(data_dir or settings.data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.json_path = self.data_dir / "local_db.json"
        self._lock = asyncio.Lock()
        self._mongo_uri = (mongodb_uri if mongodb_uri is not None else settings.mongodb_uri).strip()
        self._client = None
        self._db = None
        self.backend_mode = "local_json"

    async def initialize(self) -> None:
        if self._mongo_uri and AsyncIOMotorClient is not None:
            try:
                client = AsyncIOMotorClient(self._mongo_uri, serverSelectionTimeoutMS=2500)
                await client.admin.command("ping")
                self._client = client
                self._db = client[settings.mongodb_db]
                self.backend_mode = "mongodb"
                await self._ensure_indexes()
                return
            except Exception:
                self._client = None
                self._db = None

        self.backend_mode = "local_json"
        async with self._lock:
            if not self.json_path.exists():
                initial = {name: [] for name in DEFAULT_COLLECTIONS}
                self._write_json_sync(initial)

    async def _ensure_indexes(self) -> None:
        if self._db is None:
            return
        await self._db["users"].create_index("email", unique=True)
        await self._db["leads"].create_index("id", unique=True)
        await self._db["leads"].create_index("email")
        await self._db["calls"].create_index("call_id", unique=True)
        await self._db["calls"].create_index("lead_id")
        await self._db["conversations"].create_index("call_id", unique=True)
        await self._db["appointments"].create_index("id", unique=True)
        await self._db["appointments"].create_index("slot_id")
        await self._db["knowledge_documents"].create_index("doc_id", unique=True)

    def _read_json_sync(self) -> Dict[str, List[Dict[str, Any]]]:
        if not self.json_path.exists():
            return {name: [] for name in DEFAULT_COLLECTIONS}
        with self.json_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        for name in DEFAULT_COLLECTIONS:
            data.setdefault(name, [])
        return data

    def _write_json_sync(self, data: Dict[str, List[Dict[str, Any]]]) -> None:
        tmp = self.json_path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        tmp.replace(self.json_path)

    async def _find_all(self, collection: str) -> List[Dict[str, Any]]:
        if self._db is not None:
            cursor = self._db[collection].find({}, {"_id": 0})
            return await cursor.to_list(length=5000)
        async with self._lock:
            return list(self._read_json_sync()[collection])

    async def _find_one(self, collection: str, key: str, value: Any) -> Optional[Dict[str, Any]]:
        if self._db is not None:
            return await self._db[collection].find_one({key: value}, {"_id": 0})
        async with self._lock:
            for item in self._read_json_sync()[collection]:
                if item.get(key) == value:
                    return dict(item)
        return None

    async def _upsert_one(
        self, collection: str, key: str, value: Any, payload: Dict[str, Any]
    ) -> Dict[str, Any]:
        clean = dict(payload)
        clean.pop("_id", None)
        if self._db is not None:
            await self._db[collection].update_one({key: value}, {"$set": clean}, upsert=True)
            return clean
        async with self._lock:
            data = self._read_json_sync()
            items = data[collection]
            for idx, existing in enumerate(items):
                if existing.get(key) == value:
                    items[idx] = clean
                    self._write_json_sync(data)
                    return clean
            items.append(clean)
            self._write_json_sync(data)
            return clean

    async def _delete_one(self, collection: str, key: str, value: Any) -> bool:
        if self._db is not None:
            res = await self._db[collection].delete_one({key: value})
            return res.deleted_count > 0
        async with self._lock:
            data = self._read_json_sync()
            before = len(data[collection])
            data[collection] = [item for item in data[collection] if item.get(key) != value]
            if len(data[collection]) != before:
                self._write_json_sync(data)
                return True
            return False

    # --- Users ---
    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        return await self._find_one("users", "email", email.lower().strip())

    async def create_user(self, user_doc: Dict[str, Any]) -> Dict[str, Any]:
        user_doc["email"] = user_doc["email"].lower().strip()
        return await self._upsert_one("users", "email", user_doc["email"], user_doc)

    # --- Leads ---
    async def list_leads(self, tier: Optional[str] = None, status: Optional[str] = None) -> List[LeadRecord]:
        rows = await self._find_all("leads")
        leads = [LeadRecord(**r) for r in rows]
        if tier:
            leads = [l for l in leads if l.tier.lower() == tier.lower()]
        if status:
            leads = [l for l in leads if l.status.lower() == status.lower()]
        leads.sort(key=lambda x: x.updated_at, reverse=True)
        return leads

    async def get_lead(self, lead_id: str) -> Optional[LeadRecord]:
        row = await self._find_one("leads", "id", lead_id)
        return LeadRecord(**row) if row else None

    async def get_lead_by_email(self, email: str) -> Optional[LeadRecord]:
        if not email:
            return None
        target = email.lower().strip()
        for row in await self._find_all("leads"):
            if (row.get("email") or "").lower().strip() == target:
                return LeadRecord(**row)
        return None

    async def upsert_lead(self, lead: LeadRecord) -> LeadRecord:
        lead.updated_at = utc_now_iso()
        await self._upsert_one("leads", "id", lead.id, lead.model_dump())
        return lead

    # --- Calls & Conversations ---
    async def list_calls(self, lead_id: Optional[str] = None) -> List[CallRecord]:
        rows = await self._find_all("calls")
        calls = [CallRecord(**r) for r in rows]
        if lead_id:
            calls = [c for c in calls if c.lead_id == lead_id]
        calls.sort(key=lambda x: x.started_at, reverse=True)
        return calls

    async def get_call(self, call_id: str) -> Optional[CallRecord]:
        row = await self._find_one("calls", "call_id", call_id)
        return CallRecord(**row) if row else None

    async def upsert_call(self, call: CallRecord) -> CallRecord:
        await self._upsert_one("calls", "call_id", call.call_id, call.model_dump())
        await self._upsert_one(
            "conversations",
            "call_id",
            call.call_id,
            {
                "call_id": call.call_id,
                "lead_id": call.lead_id,
                "language": call.language,
                "messages": [m.model_dump() for m in call.transcript],
                "timestamp": call.ended_at or call.started_at,
            },
        )
        return call

    # --- Appointments ---
    async def list_appointments(self, status: Optional[str] = None) -> List[AppointmentRecord]:
        rows = await self._find_all("appointments")
        appts = [AppointmentRecord(**r) for r in rows]
        if status:
            appts = [a for a in appts if a.status == status]
        appts.sort(key=lambda x: x.iso_start)
        return appts

    async def get_appointment(self, appt_id: str) -> Optional[AppointmentRecord]:
        row = await self._find_one("appointments", "id", appt_id)
        return AppointmentRecord(**row) if row else None

    async def upsert_appointment(self, appt: AppointmentRecord) -> AppointmentRecord:
        await self._upsert_one("appointments", "id", appt.id, appt.model_dump())
        return appt

    # --- Knowledge Documents ---
    async def list_knowledge_docs(self) -> List[KnowledgeDocument]:
        rows = await self._find_all("knowledge_documents")
        docs = [KnowledgeDocument(**r) for r in rows]
        docs.sort(key=lambda x: x.uploaded_at, reverse=True)
        return docs

    async def upsert_knowledge_doc(self, doc: KnowledgeDocument) -> KnowledgeDocument:
        await self._upsert_one("knowledge_documents", "doc_id", doc.doc_id, doc.model_dump())
        return doc

    async def delete_knowledge_doc(self, doc_id: str) -> bool:
        return await self._delete_one("knowledge_documents", "doc_id", doc_id)

    # --- Notifications ---
    async def list_notifications(self) -> List[EmailNotification]:
        rows = await self._find_all("notifications")
        items = [EmailNotification(**r) for r in rows]
        items.sort(key=lambda x: x.created_at, reverse=True)
        return items

    async def add_notification(self, notification: EmailNotification) -> EmailNotification:
        await self._upsert_one("notifications", "id", notification.id, notification.model_dump())
        return notification

    # --- Agent Settings ---
    async def get_agent_settings(self) -> AgentSettings:
        row = await self._find_one("settings", "key", "agent_settings")
        if not row:
            default_settings = AgentSettings()
            await self.save_agent_settings(default_settings)
            return default_settings
        payload = {k: v for k, v in row.items() if k != "key"}
        return AgentSettings(**payload)

    async def save_agent_settings(self, agent_settings: AgentSettings) -> AgentSettings:
        agent_settings.updated_at = utc_now_iso()
        doc = agent_settings.model_dump()
        doc["key"] = "agent_settings"
        await self._upsert_one("settings", "key", "agent_settings", doc)
        return agent_settings


repository = DataRepository()
