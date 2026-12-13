"""Interview coach chat: answers from the student's notes, the web when needed, always with sources."""
import json
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..services import coach

log = logging.getLogger("placemate.chat")

router = APIRouter(prefix="/api/chat", tags=["chat"])

HISTORY_LIMIT = 60


def _enforce_daily_limit(db: Session, user: models.User) -> None:
    """Daily limit per user protects your AI quota."""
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


def _save_turn(db: Session, user: models.User, question: str, result: schemas.ChatResponse) -> None:
    db.add(models.ChatMessage(user_id=user.id, role="user", content=question))
    db.add(
        models.ChatMessage(
            user_id=user.id,
            role="assistant",
            content=result.answer,
            sources=json.dumps([s.model_dump() for s in result.sources]) if result.sources else None,
            web_sources=json.dumps([w.model_dump() for w in result.web_sources]) if result.web_sources else None,
            search_suggestions=result.search_suggestions,
            mode=result.mode,
        )
    )
    db.commit()


@router.post("", response_model=schemas.ChatResponse)
def send_message(
    data: schemas.ChatRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Waits for the whole answer. The website uses /stream instead; this stays for simple clients."""
    _enforce_daily_limit(db, user)
    # The coach reads the earlier history first; the new turn is saved afterwards
    result = coach.answer(db, user, data.message, allow_web=data.web)
    _save_turn(db, user, data.message, result)
    return result


def _sse(event: str, payload: dict) -> str:
    """One server-sent event: the browser reads these as they arrive."""
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.post("/stream")
def stream_message(
    data: schemas.ChatRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Same as POST /api/chat, but the answer is sent piece by piece (server-sent events):
    `status` (what the coach is doing), `delta` (a piece of the answer), then one `final` with everything."""
    _enforce_daily_limit(db, user)  # a 429 here is a normal error response, before any streaming starts

    def events():
        try:
            for ev in coach.answer_stream(db, user, data.message, allow_web=data.web):
                if ev["event"] == "final":
                    result: schemas.ChatResponse = ev["response"]
                    _save_turn(db, user, data.message, result)  # saved BEFORE the last event is sent
                    yield _sse("final", result.model_dump())
                else:
                    yield _sse(ev["event"], {k: v for k, v in ev.items() if k != "event"})
        except Exception:
            log.exception("Streaming chat failed")
            yield _sse("error", {"detail": "Something went wrong on our side. Please try again."})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # tells nginx-style proxies not to hold the pieces back
        },
    )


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
            web_sources=json.loads(m.web_sources) if m.web_sources else [],
            search_suggestions=m.search_suggestions,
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
