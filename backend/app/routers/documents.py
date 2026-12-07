"""Study-notes upload: the knowledge base the interview coach searches."""
import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..services import chunker, embeddings, pdf_text

log = logging.getLogger("placemate.documents")

router = APIRouter(prefix="/api/documents", tags=["documents"])

ALLOWED_EXTENSIONS = (".pdf", ".txt", ".md")
MIN_TEXT_CHARS = 50
MAX_TEXT_CHARS = 400_000
MAX_PDF_PAGES = 150


def _read_text(filename: str, data: bytes) -> str:
    if filename.lower().endswith(".pdf"):
        try:
            return pdf_text.extract_text(data, min_chars=MIN_TEXT_CHARS, max_pages=MAX_PDF_PAGES)
        except pdf_text.PdfError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=422, detail="Text files must be UTF-8 encoded")


@router.post("", response_model=schemas.DocumentUploadOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None, max_length=255),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    filename = (file.filename or "notes.txt")[:255]
    if not filename.lower().endswith(ALLOWED_EXTENSIONS):
        raise HTTPException(status_code=422, detail="Supported formats: PDF, TXT, MD")

    count = db.scalar(select(func.count()).select_from(models.Document).where(models.Document.user_id == user.id))
    if count >= settings.max_documents_per_user:
        raise HTTPException(
            status_code=409, detail=f"Document limit reached ({settings.max_documents_per_user}). Delete one first."
        )

    # Read at most limit+1 bytes so a huge upload cannot exhaust memory
    max_bytes = int(settings.max_upload_mb * 1024 * 1024)
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File too large (max {settings.max_upload_mb:g} MB)")

    text = _read_text(filename, data).replace("\x00", " ")[:MAX_TEXT_CHARS]
    if len(text.strip()) < MIN_TEXT_CHARS:
        raise HTTPException(status_code=422, detail="This file has too little text to use as notes")

    pieces = chunker.chunk_text(text, settings.chunk_size, settings.chunk_overlap)
    if len(pieces) > settings.max_chunks_per_document:
        raise HTTPException(status_code=413, detail="Document is too large; split it into smaller files")

    # Try to index by meaning (embeddings). If that fails, keyword search still works.
    vectors = None
    if embeddings.is_configured():
        try:
            vectors = embeddings.embed_texts(pieces)
        except embeddings.EmbeddingError as exc:
            log.warning("Embedding failed (%s); document will use keyword search", exc)

    doc = models.Document(
        user_id=user.id,
        title=((title or "").strip() or filename.rsplit(".", 1)[0])[:255],
        filename=filename,
        chunk_count=len(pieces),
    )
    doc.chunks = [
        models.DocumentChunk(
            user_id=user.id,
            chunk_index=i,
            text=piece,
            embedding=json.dumps(vectors[i]) if vectors else None,
        )
        for i, piece in enumerate(pieces)
    ]
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return schemas.DocumentUploadOut(
        id=doc.id,
        title=doc.title,
        filename=doc.filename,
        chunk_count=doc.chunk_count,
        created_at=doc.created_at,
        indexing="vector" if vectors else "keyword",
    )


@router.get("", response_model=list[schemas.DocumentOut])
def list_documents(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    stmt = select(models.Document).where(models.Document.user_id == user.id).order_by(models.Document.id.desc())
    return db.scalars(stmt).all()


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(document_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    doc = db.scalar(
        select(models.Document).where(models.Document.id == document_id, models.Document.user_id == user.id)
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    db.delete(doc)  # its chunks are deleted too (cascade)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
