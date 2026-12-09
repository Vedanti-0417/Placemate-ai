"""Reminder settings for the logged-in student."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user
from ..services import reminder_service

router = APIRouter(prefix="/api/reminders", tags=["reminders"])


def _get(db: Session, user: models.User) -> models.Reminder | None:
    return db.scalar(select(models.Reminder).where(models.Reminder.user_id == user.id))


@router.get("", response_model=schemas.ReminderOut)
def get_reminder(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    r = _get(db, user)
    if r is None:  # nothing saved yet: report the defaults (off)
        return schemas.ReminderOut()
    return r


@router.put("", response_model=schemas.ReminderOut)
def save_reminder(
    data: schemas.ReminderSettings,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """Create-or-update (one row per user), so calling it twice never makes duplicates."""
    r = _get(db, user)
    if r is None:
        r = models.Reminder(user_id=user.id)
        db.add(r)
    r.frequency = data.frequency
    r.is_active = data.is_active
    db.commit()
    db.refresh(r)
    return r


# Declared as a separate path, so no clash with the routes above
@router.get("/preview", response_model=schemas.ReminderPreview)
def preview(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Shows exactly what the next reminder email would say (works without n8n)."""
    r = _get(db, user)
    subject, body = reminder_service.build_message(db, user, r.frequency if r else "daily", reminder_service.utcnow())
    return schemas.ReminderPreview(subject=subject, body=body)
