"""Who is due a reminder, and what should the email say? (Pure Python rules, no AI: predictable and testable.)"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models
from ..config import settings
from . import stats

# 1 hour of grace so a 08:00 schedule that runs a few seconds early is still "due"
INTERVALS = {
    "daily": timedelta(hours=23),
    "weekly": timedelta(days=6, hours=23),
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes; treat them as UTC."""
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def is_due(reminder: models.Reminder, now: datetime) -> bool:
    if not reminder.is_active:
        return False
    last = _aware(reminder.last_sent_at)
    return last is None or now - last >= INTERVALS.get(reminder.frequency, INTERVALS["daily"])


def due_reminders(db: Session, now: datetime) -> list[tuple[models.Reminder, models.User]]:
    rows = db.execute(
        select(models.Reminder, models.User)
        .join(models.User, models.User.id == models.Reminder.user_id)
        .where(models.Reminder.is_active.is_(True))
        .order_by(models.Reminder.id)
    ).all()
    return [(r, u) for r, u in rows if is_due(r, now)]


def suggest(total_tests: int, days_since_last: int | None, trend: str, has_resume: bool, has_notes: bool) -> str:
    """First matching rule wins: the most useful nudge for today."""
    if total_tests == 0:
        return "Log your first mock test so PlaceMate can start tracking your progress."
    if days_since_last is not None and days_since_last >= 3:
        return f"It has been {days_since_last} days since your last mock test. Take one today."
    if trend == "declining":
        return "Your recent scores dipped. Revise the weak topics with the Coach, then retake a test."
    if not has_resume:
        return "Upload your resume to the Resume analyzer and fix its top 3 suggestions."
    if not has_notes:
        return "Upload your study notes to the Coach and ask it 3 questions about them."
    return "Keep the streak going: take a mock test or revise one topic with the Coach."


def build_message(db: Session, user: models.User, frequency: str, now: datetime) -> tuple[str, str]:
    tests = db.scalars(
        select(models.MockTest)
        .where(models.MockTest.user_id == user.id)
        .order_by(models.MockTest.taken_on, models.MockTest.id)
    ).all()
    summary = stats.summarize(tests)
    days_since = (now.date() - tests[-1].taken_on).days if tests else None

    resume = db.scalar(
        select(models.Resume)
        .where(models.Resume.user_id == user.id)
        .order_by(models.Resume.created_at.desc(), models.Resume.id.desc())
        .limit(1)
    )
    notes = db.scalar(select(func.count()).select_from(models.Document).where(models.Document.user_id == user.id))

    first_name = (user.full_name.split() or ["there"])[0]
    when = "daily" if frequency == "daily" else "weekly"
    subject = f"PlaceMate AI: your {when} prep check-in"

    if tests:
        test_line = (
            f"- Mock tests logged: {summary.total_tests} (average {summary.average_percentage}%, "
            f"latest {summary.latest_percentage}%, trend: {summary.trend.replace('_', ' ')})\n"
            f"- Last test: {days_since} day(s) ago"
        )
    else:
        test_line = "- Mock tests logged: none yet"
    resume_line = f"- Latest resume score: {resume.ai_score}/100" if resume else "- Resume: not analyzed yet"

    body = (
        f"Hi {first_name},\n\n"
        f"Here is your {when} placement-prep check-in.\n\n"
        f"Your progress\n{test_line}\n{resume_line}\n- Notes uploaded: {notes} document(s)\n\n"
        f"Focus for today: {suggest(summary.total_tests, days_since, summary.trend, resume is not None, notes > 0)}\n\n"
        f"Open PlaceMate AI: {settings.frontend_url}\n"
        f"You can change or stop these reminders from your dashboard.\n"
    )
    return subject, body
