import hashlib
import json
import math
import re
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np

from app.config import settings
from app.models.schemas import KnowledgeSearchHit

try:
    import chromadb  # type: ignore
except ImportError:  # pragma: no cover
    chromadb = None

try:
    from google import genai  # type: ignore
except ImportError:  # pragma: no cover
    genai = None


EMBED_DIM = 384


def _local_hash_embed(text: str) -> List[float]:
    """Deterministic lightweight semantic-token + char-trigram embedding (offline fallback)."""
    vec = np.zeros(EMBED_DIM, dtype=np.float32)
    normalized = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    tokens = [t for t in normalized.split() if len(t) > 1]
    for tok in tokens:
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
        vec[h % EMBED_DIM] += 1.5
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                tri = tok[i : i + 3]
                th = int(hashlib.md5(tri.encode("utf-8")).hexdigest(), 16)
                vec[th % EMBED_DIM] += 0.5
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec = vec / norm
    return vec.tolist()


class VectorStore:
    """Hybrid vector store using ChromaDB when available or persistent NumPy cosine search."""

    def __init__(self, data_dir: Optional[str] = None):
        self.base_dir = Path(data_dir or settings.data_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.base_dir / "vectors.json"
        self._gemini_client = None
        self._chroma_collection = None

        if settings.use_gemini and genai is not None:
            try:
                self._gemini_client = genai.Client(api_key=settings.gemini_api_key)
            except Exception:
                self._gemini_client = None

        if chromadb is not None:
            try:
                client = chromadb.PersistentClient(path=str(self.base_dir / "chroma"))
                self._chroma_collection = client.get_or_create_collection(
                    name="voxa_knowledge",
                    metadata={"hnsw:space": "cosine"},
                )
            except Exception:
                self._chroma_collection = None

        if not self.index_path.exists():
            self._save_local_records([])

    def _embed_texts(self, texts: List[str]) -> List[List[float]]:
        if self._gemini_client is not None:
            try:
                res = self._gemini_client.models.embed_content(
                    model=settings.gemini_embedding_model,
                    contents=texts,
                )
                if getattr(res, "embeddings", None):
                    return [list(e.values) for e in res.embeddings]
            except Exception:
                pass
        return [_local_hash_embed(t) for t in texts]

    def _load_local_records(self) -> List[Dict]:
        if not self.index_path.exists():
            return []
        with self.index_path.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _save_local_records(self, records: List[Dict]) -> None:
        tmp = self.index_path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False)
        tmp.replace(self.index_path)

    def ingest_chunks(self, doc_id: str, filename: str, chunks: List[Dict[str, object]]) -> int:
        if not chunks:
            return 0
        texts = [str(c["content"]) for c in chunks]
        embeddings = self._embed_texts(texts)

        if self._chroma_collection is not None:
            ids = [f"{doc_id}_{idx}" for idx in range(len(chunks))]
            metadatas = [
                {"doc_id": doc_id, "filename": filename, "page": int(c["page"])}
                for c in chunks
            ]
            self._chroma_collection.upsert(
                ids=ids,
                documents=texts,
                embeddings=embeddings,
                metadatas=metadatas,
            )
            return len(chunks)

        records = [r for r in self._load_local_records() if r.get("doc_id") != doc_id]
        for idx, (chunk, emb) in enumerate(zip(chunks, embeddings)):
            records.append(
                {
                    "chunk_id": f"{doc_id}_{idx}",
                    "doc_id": doc_id,
                    "filename": filename,
                    "page": int(chunk["page"]),
                    "content": str(chunk["content"]),
                    "embedding": emb,
                }
            )
        self._save_local_records(records)
        return len(chunks)

    def delete_document(self, doc_id: str) -> None:
        if self._chroma_collection is not None:
            try:
                self._chroma_collection.delete(where={"doc_id": doc_id})
            except Exception:
                pass
        records = [r for r in self._load_local_records() if r.get("doc_id") != doc_id]
        self._save_local_records(records)

    def query(self, query_text: str, top_k: int = 4) -> List[KnowledgeSearchHit]:
        if not query_text.strip():
            return []

        if self._chroma_collection is not None:
            try:
                q_emb = self._embed_texts([query_text])[0]
                res = self._chroma_collection.query(
                    query_embeddings=[q_emb],
                    n_results=top_k,
                )
                hits: List[KnowledgeSearchHit] = []
                ids = (res.get("ids") or [[]])[0]
                docs = (res.get("documents") or [[]])[0]
                metas = (res.get("metadatas") or [[]])[0]
                dists = (res.get("distances") or [[]])[0]
                for cid, content, meta, dist in zip(ids, docs, metas, dists):
                    score = round(max(0.0, 1.0 - float(dist)), 4)
                    hits.append(
                        KnowledgeSearchHit(
                            chunk_id=cid,
                            doc_id=str(meta.get("doc_id", "")),
                            filename=str(meta.get("filename", "")),
                            page=int(meta.get("page", 1)),
                            score=score,
                            content=content,
                        )
                    )
                if hits:
                    return hits
            except Exception:
                pass

        records = self._load_local_records()
        if not records:
            return []

        q_vec = np.array(self._embed_texts([query_text])[0], dtype=np.float32)
        q_norm = float(np.linalg.norm(q_vec)) or 1.0
        q_tokens = set(re.findall(r"[a-z0-9]+", query_text.lower()))

        scored: List[KnowledgeSearchHit] = []
        for rec in records:
            r_vec = np.array(rec["embedding"], dtype=np.float32)
            # Align dimensions if embedding model changed between runs
            if r_vec.shape != q_vec.shape:
                r_vec = np.array(_local_hash_embed(rec["content"]), dtype=np.float32)
                q_vec_aligned = np.array(_local_hash_embed(query_text), dtype=np.float32)
                cos = float(np.dot(q_vec_aligned, r_vec))
            else:
                denom = q_norm * (float(np.linalg.norm(r_vec)) or 1.0)
                cos = float(np.dot(q_vec, r_vec) / denom)

            doc_tokens = set(re.findall(r"[a-z0-9]+", rec["content"].lower()))
            lexical = len(q_tokens & doc_tokens) / math.sqrt(max(len(q_tokens), 1))
            combined = round(0.75 * cos + 0.25 * min(lexical, 1.0), 4)
            scored.append(
                KnowledgeSearchHit(
                    chunk_id=rec["chunk_id"],
                    doc_id=rec["doc_id"],
                    filename=rec["filename"],
                    page=int(rec.get("page", 1)),
                    score=combined,
                    content=rec["content"],
                )
            )
        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[:top_k]


vector_store = VectorStore()
