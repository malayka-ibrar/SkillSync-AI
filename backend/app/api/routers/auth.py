from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user, get_token_payload, rate_limit
from app.core.security import hash_password, verify_password, create_access_token
from app.models import User, UserProfile, UserPreference, RevokedToken
from app.schemas.schemas import RegisterIn, LoginIn
from app.core.config import settings

router = APIRouter(prefix="/auth", tags=["auth"])
_DUMMY = hash_password("not-a-real-password-1")


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "created_at": u.created_at}


@router.post("/register", status_code=201, dependencies=[Depends(rate_limit("register", 10))])
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    u = User(email=email, full_name=body.full_name.strip(), password_hash=hash_password(body.password))
    u.profile, u.preferences = UserProfile(), UserPreference()
    db.add(u)
    db.commit()
    token, _, _ = create_access_token(u.id)
    return {"access_token": token, "token_type": "bearer", "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, "user": user_out(u)}


@router.post("/login", dependencies=[Depends(rate_limit("login", 10))])
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    ok = verify_password(body.password, u.password_hash if u else _DUMMY)  # constant-ish time
    if not u or not ok or not u.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    token, _, _ = create_access_token(u.id)
    return {"access_token": token, "token_type": "bearer", "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, "user": user_out(u)}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)


@router.post("/logout")
def logout(payload: dict = Depends(get_token_payload), db: Session = Depends(get_db)):
    exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    if not db.get(RevokedToken, payload["jti"]):
        db.add(RevokedToken(jti=payload["jti"], expires_at=exp))
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < datetime.now(timezone.utc)))
    db.commit()
    return {"detail": "Logged out"}
