"""Shared FastAPI dependencies."""
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from .database import get_db, utcnow
from .models import AuthSession, User
from .security import decode_access_token

bearer = HTTPBearer(auto_error=False)


def get_current_session(creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                        db: Session = Depends(get_db)) -> tuple[User, AuthSession]:
    if not creds:
        raise HTTPException(401, "Please sign in.")
    payload = decode_access_token(creds.credentials)
    if not payload:
        raise HTTPException(401, "Your session has expired. Please sign in again.")
    sess = db.get(AuthSession, payload.get("jti"))
    if not sess or sess.revoked or sess.expires_at < utcnow():
        raise HTTPException(401, "Your session has expired. Please sign in again.")
    user = db.get(User, sess.user_id)
    if not user or not user.is_active:
        raise HTTPException(401, "Account not available.")
    return user, sess


def get_current_user(ctx: tuple[User, AuthSession] = Depends(get_current_session)) -> User:
    return ctx[0]
