"""Authentication endpoints: register, login, me."""
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user
from ..security import create_access_token, hash_password, verify_password
from ..services.throttle import login_throttle

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED)
def register(data: schemas.UserCreate, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(models.User).where(models.User.email == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = models.User(
        full_name=data.full_name.strip(),
        email=email,
        hashed_password=hash_password(data.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _authenticate(db: Session, email: str, password: str) -> models.User:
    key = email.lower()
    login_throttle.check(key)  # locked? even the right password is refused until the window passes
    user = db.scalar(select(models.User).where(models.User.email == key))
    # Same error for unknown email and wrong password: don't leak which one failed
    if not user or not verify_password(password, user.hashed_password):
        login_throttle.record_failure(key)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    login_throttle.reset(key)
    return user


@router.post("/login", response_model=schemas.Token)
def login(data: schemas.LoginRequest, db: Session = Depends(get_db)):
    user = _authenticate(db, data.email, data.password)
    return schemas.Token(access_token=create_access_token(user.id, user.role))


@router.post("/login-form", response_model=schemas.Token, include_in_schema=False)
def login_form(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Used by the Swagger 'Authorize' button (form-encoded; username = email)."""
    user = _authenticate(db, form.username, form.password)
    return schemas.Token(access_token=create_access_token(user.id, user.role))


@router.get("/me", response_model=schemas.UserOut)
def me(current_user: models.User = Depends(get_current_user)):
    return current_user
