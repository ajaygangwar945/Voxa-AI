import uuid
from fastapi import APIRouter, File, HTTPException, UploadFile

from app.db.repository import repository
from app.models.schemas import KnowledgeDocument
from app.rag.pdf_processor import chunk_pages, extract_pdf_pages, validate_pdf_bytes
from app.rag.vector_store import vector_store

router = APIRouter(prefix="/api/knowledge", tags=["RAG Knowledge Base"])


@router.get("/documents")
async def list_documents():
    docs = await repository.list_knowledge_docs()
    return {"documents": [d.model_dump() for d in docs]}


@router.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    content = await file.read()
    filename = file.filename or "document.pdf"
    validate_pdf_bytes(filename, content)

    pages = extract_pdf_pages(content)
    chunks = chunk_pages(pages, chunk_size=500, overlap=80)
    doc_id = f"doc_{uuid.uuid4().hex[:10]}"
    chunk_count = vector_store.ingest_chunks(doc_id=doc_id, filename=filename, chunks=chunks)

    preview = str(chunks[0]["content"])[:180] if chunks else ""
    doc = KnowledgeDocument(
        doc_id=doc_id,
        filename=filename,
        size_bytes=len(content),
        chunk_count=chunk_count,
        uploaded_by="admin",
        preview=preview,
    )
    await repository.upsert_knowledge_doc(doc)
    return {"document": doc.model_dump()}


@router.get("/search")
async def search_knowledge(q: str, top_k: int = 4):
    hits = vector_store.query(q, top_k=top_k)
    return {"query": q, "hits": [h.model_dump() for h in hits]}


@router.delete("/{doc_id}")
async def delete_document(doc_id: str):
    deleted = await repository.delete_knowledge_doc(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
    vector_store.delete_document(doc_id)
    return {"deleted": True, "doc_id": doc_id}
