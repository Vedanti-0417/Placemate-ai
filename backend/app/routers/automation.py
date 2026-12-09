"""Endpoints called by n8n (not by the website). Protected by the X-API-Key header."""
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import require_automation_key
from ..services import reminder_service

router = APIRouter(prefix="/api/internal", tags=["automation"], dependencies=[Depends(require_automation_key)])


@router.get("/reminders/due", response_model=list[schemas.DueReminder])
def due_reminders(db: Session = Depends(get_db)):
    """A bare JSON array: n8n turns each element into its own item, one email per student."""
    now = reminder_service.utcnow()
    out = []
    for reminder, user in reminder_service.due_reminders(db, now):
        subject, body = reminder_service.build_message(db, user, reminder.frequency, now)
        out.append(
            schemas.DueReminder(
                reminder_id=reminder.id,
                email=user.email,
                name=user.full_name,
                frequency=reminder.frequency,
                subject=subject,
                body=body,
            )
        )
    return out


@router.post("/reminders/{reminder_id}/sent", status_code=status.HTTP_204_NO_CONTENT)
def mark_sent(reminder_id: int, db: Session = Depends(get_db)):
    """n8n calls this AFTER the email went out. If sending fails, this is skipped and the
    reminder is simply picked up again at the next run (at-least-once delivery)."""
    reminder = db.get(models.Reminder, reminder_id)
    if reminder is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    reminder.last_sent_at = reminder_service.utcnow()
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
