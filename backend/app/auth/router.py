"""Registration (email + phone, BOTH verified) and passwordless login (email OR phone)."""
import re
from datetime import timedelta
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from ..database import get_db, utcnow
from ..config import settings
from ..deps import get_current_session, get_current_user
from ..models import AuthSession, User
from ..security import create_access_token, token_lifetime
from . import service

router = APIRouter(prefix="/auth", tags=["auth"])
PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def clean_phone(v: str) -> str:
    v = re.sub(r"[\s\-()]", "", v)
    if not PHONE_RE.match(v):
        raise ValueError("Phone must be in international format, e.g. +919876543210")
    return v


class RegisterStart(BaseModel):
    email: EmailStr
    phone: str
    name: str = ""

    _p = field_validator("phone")(clean_phone)


class RegisterVerify(RegisterStart):
    email_code: str
    phone_code: str


class LoginRequest(BaseModel):
    method: Literal["email", "phone"]
    identifier: str


class LoginVerify(LoginRequest):
    code: str


def _normalize(method: str, identifier: str) -> str:
    if method == "email":
        return identifier.strip().lower()
    try:
        return clean_phone(identifier)
    except ValueError as e:
        raise HTTPException(422, str(e))


def _new_session(db: Session, user: User) -> dict:
    exp = utcnow() + token_lifetime()
    sess = AuthSession(user_id=user.id, expires_at=exp)
    db.add(sess)
    db.commit()
    return {"token": create_access_token(user.id, sess.id, exp), "user": user_out(user)}


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "phone": u.phone, "name": u.name, "language": u.language,
            "email_verified": u.email_verified, "phone_verified": u.phone_verified}


@router.post("/register/start")
async def register_start(body: RegisterStart, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(or_(User.email == email, User.phone == body.phone))):
        raise HTTPException(409, "An account with this email or phone already exists. Try signing in.")
    # check both limits first so we never send one code and then fail on the other
    service.check_send_limits(db, "register", "email", email)
    service.check_send_limits(db, "register", "phone", body.phone)
    email_code = await service.issue_otp(db, "register", "email", email)
    phone_code = await service.issue_otp(db, "register", "phone", body.phone)
    result = {"message": "Demo codes generated." if settings.demo_otp_mode else "We sent one code to your email and one to your phone."}
    if settings.demo_otp_mode:
        result["demo_codes"] = {"email": email_code, "phone": phone_code}
    return result


@router.post("/register/verify")
def register_verify(body: RegisterVerify, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(or_(User.email == email, User.phone == body.phone))):
        raise HTTPException(409, "An account with this email or phone already exists.")
    e_row = service.check_otp(db, "register", email, body.email_code)
    p_row = service.check_otp(db, "register", body.phone, body.phone_code)
    e_row.consumed = p_row.consumed = True  # both identifiers verified -> one account
    user = User(email=email, phone=body.phone, name=body.name.strip(),
                email_verified=True, phone_verified=True)
    db.add(user)
    db.commit()
    return _new_session(db, user)


@router.post("/login/request")
async def login_request(body: LoginRequest, db: Session = Depends(get_db)):
    target = _normalize(body.method, body.identifier)
    col = User.email if body.method == "email" else User.phone
    user = db.scalar(select(User).where(col == target))
    demo_code = None
    if user and user.is_active:
        demo_code = await service.issue_otp(db, "login", body.method, target)
    # Demo code is exposed only in local demo mode; normal mode keeps the generic response.
    result = {"message": "Demo code generated." if settings.demo_otp_mode and user else "If an account exists, a code is on its way."}
    if settings.demo_otp_mode and user and demo_code:
        result["demo_code"] = demo_code
    return result


@router.post("/login/verify")
def login_verify(body: LoginVerify, db: Session = Depends(get_db)):
    target = _normalize(body.method, body.identifier)
    col = User.email if body.method == "email" else User.phone
    user = db.scalar(select(User).where(col == target))
    if not user or not user.is_active:
        raise HTTPException(400, "That code is not correct.")
    row = service.check_otp(db, "login", target, body.code)
    row.consumed = True
    return _new_session(db, user)


@router.post("/logout")
def logout(ctx=Depends(get_current_session), db: Session = Depends(get_db)):
    ctx[1].revoked = True
    db.commit()
    return {"ok": True}


class ProfileUpdate(BaseModel):
    name: str | None = None
    language: str | None = None


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)


@router.patch("/me")
def update_me(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.name is not None:
        user.name = body.name.strip()[:120]
    if body.language is not None:
        user.language = body.language[:16]
    db.commit()
    return user_out(user)
