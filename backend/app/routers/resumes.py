"""Resume analyzer endpoints."""
import json
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..services import pdf_text, resume_analyzer

router = APIRouter(prefix="/api/resumes", tags=["resumes"])


def _to_out(r: models.Resume) -> schemas.ResumeOut:
    return schemas.ResumeOut(
        id=r.id,
        filename=r.filename,
        target_role=r.target_role,
        created_at=r.created_at,
        analysis=schemas.ResumeAnalysis(**json.loads(r.ai_feedback)),
    )


def _get_own(db: Session, resume_id: int, user: models.User) -> models.Resume:
    r = db.scalar(
        select(models.Resume).where(models.Resume.id == resume_id, models.Resume.user_id == user.id)
    )
    if r is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume analysis not found")
    return r


@router.post("/analyze", response_model=schemas.ResumeOut, status_code=status.HTTP_201_CREATED)
def analyze_resume(
    file: UploadFile = File(...),
    target_role: Optional[str] = Form(default=None, max_length=100),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    filename = (file.filename or "resume.pdf")[:255]
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=422, detail="Only PDF files are supported")

    # Daily limit per user (protects API quota)
    since = datetime.now(timezone.utc) - timedelta(days=1)
    used = db.scalar(
        select(func.count()).select_from(models.Resume).where(
            models.Resume.user_id == user.id, models.Resume.created_at >= since
        )
    )
    if used >= settings.max_analyses_per_day:
        raise HTTPException(status_code=429, detail="Daily analysis limit reached. Try again tomorrow.")

    # Read at most limit+1 bytes so a huge upload cannot exhaust memory
    max_bytes = int(settings.max_upload_mb * 1024 * 1024)
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File too large (max {settings.max_upload_mb:g} MB)")

    try:
        text = pdf_text.extract_text(data)
    except pdf_text.PdfError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    role = (target_role or "").strip() or None
    analysis = resume_analyzer.analyze(text, role)

    record = models.Resume(
        user_id=user.id,
        filename=filename,
        target_role=role,
        ai_score=analysis.score,
        ai_feedback=analysis.model_dump_json(),
        analysis_source=analysis.source,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _to_out(record)


@router.get("", response_model=list[schemas.ResumeListItem])
def list_resumes(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    stmt = (
        select(models.Resume)
        .where(models.Resume.user_id == user.id)
        .order_by(models.Resume.created_at.desc(), models.Resume.id.desc())
    )
    return [
        schemas.ResumeListItem(
            id=r.id, filename=r.filename, target_role=r.target_role, ai_score=r.ai_score,
            analysis_source=r.analysis_source, created_at=r.created_at,
        )
        for r in db.scalars(stmt).all()
    ]


@router.get("/{resume_id}", response_model=schemas.ResumeOut)
def get_resume(resume_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return _to_out(_get_own(db, resume_id, user))


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    db.delete(_get_own(db, resume_id, user))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
