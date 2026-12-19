import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import decode_token
from app.database.session import get_db
from app.models import User, RevokedToken

bearer = HTTPBearer(auto_error=False)


def get_token_payload(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> dict:
    exc = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    if not cred:
        raise exc
    payload = decode_token(cred.credentials)
    if not payload or not payload.get("sub"):
        raise exc
    if db.get(RevokedToken, payload.get("jti")):
        raise exc
    return payload


def get_current_user(payload: dict = Depends(get_token_payload), db: Session = Depends(get_db)) -> User:
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    return user


_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(name: str, limit: int, window_s: int = 60):
    """Simple in-memory sliding-window limiter (per client IP + route name). Fine for a single-process deployment."""
    def dep(request: Request):
        if not settings.RATE_LIMIT_ENABLED:
            return
        key = f"{name}:{request.client.host if request.client else 'x'}"
        now, q = time.time(), _hits[key]
        while q and now - q[0] > window_s:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(429, "Too many requests. Please wait a moment and try again.")
        q.append(now)
    return dep


def reset_rate_limits():
    _hits.clear()
