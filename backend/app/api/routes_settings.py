import uuid
from fastapi import APIRouter, HTTPException, status

from app.auth.security import create_access_token, hash_password, verify_password
from app.config import settings
from app.db.repository import repository
from app.models.schemas import (
    AgentSettings,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserPublic,
    utc_now_iso,
)

router = APIRouter(prefix="/api", tags=["Auth & Settings"])


@router.post("/auth/register", response_model=TokenResponse)
async def register(req: UserCreate):
    existing = await repository.get_user_by_email(req.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )
    user_id = f"user_{uuid.uuid4().hex[:10]}"
    created_at = utc_now_iso()
    user_doc = {
        "id": user_id,
        "name": req.name,
        "email": req.email.lower().strip(),
        "password_hash": hash_password(req.password),
        "role": req.role,
        "created_at": created_at,
    }
    await repository.create_user(user_doc)
    token = create_access_token(user_id=user_id, email=user_doc["email"], role=req.role)
    return TokenResponse(
        access_token=token,
        user=UserPublic(
            id=user_id,
            name=req.name,
            email=user_doc["email"],
            role=req.role,
            created_at=created_at,
        ),
    )


@router.post("/auth/login", response_model=TokenResponse)
async def login(req: UserLogin):
    user_doc = await repository.get_user_by_email(req.email)
    if not user_doc or not verify_password(req.password, user_doc["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_access_token(
        user_id=user_doc["id"], email=user_doc["email"], role=user_doc["role"]
    )
    return TokenResponse(
        access_token=token,
        user=UserPublic(
            id=user_doc["id"],
            name=user_doc["name"],
            email=user_doc["email"],
            role=user_doc["role"],
            created_at=user_doc["created_at"],
        ),
    )


@router.get("/settings")
async def get_settings():
    agent_cfg = await repository.get_agent_settings()
    return {
        "settings": agent_cfg.model_dump(),
        "integrations": {
            "database_mode": repository.backend_mode,
            "gemini_connected": settings.use_gemini,
            "google_calendar_connected": settings.use_google_calendar,
            "smtp_connected": settings.use_smtp,
        },
    }


@router.put("/settings")
async def update_settings(req: AgentSettings):
    saved = await repository.save_agent_settings(req)
    return {"settings": saved.model_dump()}
