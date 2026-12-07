"""Interview coach chat: answers questions from the student's own notes (RAG)."""
import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..services import coach

router = APIRouter(prefix="/api/chat", tags=["chat"])

HISTORY_LIMIT = 60


@router.post("", response_model=schemas.ChatResponse)
def send_message(
    data: schemas.ChatRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    # Daily limit per user protects your AI quota
    since = datetime.now(timezone.utc) - timedelta(days=1)
    asked_today = db.scalar(
        select(func.count()).select_from(models.ChatMessage).where(
            models.ChatMessage.user_id == user.id,
            models.ChatMessage.role == "user",
            models.ChatMessage.created_at >= since,
        )
    )
    if asked_today >= settings.max_chat_messages_per_day:
        raise HTTPException(status_code=429, detail="Daily message limit reached. Try again tomorrow.")

    # The coach reads the earlier history first; the new turn is saved afterwards
    result = coach.answer(db, user, data.message)

    db.add(models.ChatMessage(user_id=user.id, role="user", content=data.message))
    db.add(
        models.ChatMessage(
            user_id=user.id,
            role="assistant",
            content=result.answer,
            sources=json.dumps([s.model_dump() for s in result.sources]) if result.sources else None,
            mode=result.mode,
        )
    )
    db.commit()
    return result


@router.get("/history", response_model=list[schemas.ChatMessageOut])
def history(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    rows = db.scalars(
        select(models.ChatMessage)
        .where(models.ChatMessage.user_id == user.id)
        .order_by(models.ChatMessage.id.desc())
        .limit(HISTORY_LIMIT)
    ).all()
    return [
        schemas.ChatMessageOut(
            id=m.id,
            role=m.role,
            content=m.content,
            sources=json.loads(m.sources) if m.sources else [],
            mode=m.mode,
            created_at=m.created_at,
        )
        for m in reversed(rows)  # oldest first for display
    ]


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
def clear_history(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    for m in db.scalars(select(models.ChatMessage).where(models.ChatMessage.user_id == user.id)).all():
        db.delete(m)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
