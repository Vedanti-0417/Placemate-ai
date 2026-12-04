"""Mock test tracker: CRUD + summary. Every query is scoped to the logged-in user."""
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/mock-tests", tags=["mock-tests"])


def _get_own_test(db: Session, test_id: int, user: models.User) -> models.MockTest:
    """Returns 404 (not 403) for other people's tests so IDs can't be probed."""
    test = db.scalar(
        select(models.MockTest).where(
            models.MockTest.id == test_id, models.MockTest.user_id == user.id
        )
    )
    if test is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mock test not found")
    return test


@router.post("", response_model=schemas.MockTestOut, status_code=status.HTTP_201_CREATED)
def create_test(
    data: schemas.MockTestCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    test = models.MockTest(user_id=user.id, **data.model_dump())
    db.add(test)
    db.commit()
    db.refresh(test)
    return test


@router.get("", response_model=list[schemas.MockTestOut])
def list_tests(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    stmt = (
        select(models.MockTest)
        .where(models.MockTest.user_id == user.id)
        .order_by(models.MockTest.taken_on, models.MockTest.id)
    )
    return db.scalars(stmt).all()


# NOTE: /summary must be declared BEFORE /{test_id}, otherwise "summary" is parsed as an id
@router.get("/summary", response_model=schemas.MockTestSummary)
def summary(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    tests = db.scalars(
        select(models.MockTest)
        .where(models.MockTest.user_id == user.id)
        .order_by(models.MockTest.taken_on, models.MockTest.id)
    ).all()

    if not tests:
        return schemas.MockTestSummary(
            total_tests=0, average_percentage=0, best_percentage=0,
            latest_percentage=None, trend="not_enough_data",
        )

    pcts = [t.score / t.max_score * 100 for t in tests]
    trend = "not_enough_data"
    if len(pcts) >= 4:
        half = len(pcts) // 2
        older = sum(pcts[:half]) / half
        recent = sum(pcts[half:]) / (len(pcts) - half)
        diff = recent - older
        trend = "improving" if diff > 2 else "declining" if diff < -2 else "steady"

    return schemas.MockTestSummary(
        total_tests=len(tests),
        average_percentage=round(sum(pcts) / len(pcts), 1),
        best_percentage=round(max(pcts), 1),
        latest_percentage=round(pcts[-1], 1),
        trend=trend,
    )


@router.get("/{test_id}", response_model=schemas.MockTestOut)
def get_test(test_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return _get_own_test(db, test_id, user)


@router.put("/{test_id}", response_model=schemas.MockTestOut)
def update_test(
    test_id: int,
    data: schemas.MockTestUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    test = _get_own_test(db, test_id, user)
    for field, value in data.model_dump().items():
        setattr(test, field, value)
    db.commit()
    db.refresh(test)
    return test


@router.delete("/{test_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_test(test_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    test = _get_own_test(db, test_id, user)
    db.delete(test)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
