"""OTP issuing + verification with expiry, attempt limits and resend rate limits."""
from datetime import timedelta
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from ..config import settings
from ..database import utcnow
from ..models import OtpCode
from ..security import generate_otp, hash_otp, otp_matches
from . import senders


def check_send_limits(db: Session, purpose: str, channel: str, target: str):
    now = utcnow()
    last = db.scalar(select(OtpCode).where(OtpCode.purpose == purpose, OtpCode.target == target)
                     .order_by(OtpCode.created_at.desc()))
    if last and (now - last.created_at).total_seconds() < settings.otp_resend_cooldown_seconds:
        wait = settings.otp_resend_cooldown_seconds - int((now - last.created_at).total_seconds())
        raise HTTPException(429, f"Please wait {wait}s before requesting another code.")
    count = db.scalar(select(func.count()).select_from(OtpCode).where(
        OtpCode.purpose == purpose, OtpCode.target == target,
        OtpCode.created_at > now - timedelta(hours=1)))
    if count >= settings.otp_max_per_hour:
        raise HTTPException(429, "Too many codes requested. Try again in an hour.")


async def issue_otp(db: Session, purpose: str, channel: str, target: str):
    """Issue an OTP. In local demo mode, return it to the demo UI instead of sending SMS/email."""
    check_send_limits(db, purpose, channel, target)
    for old in db.scalars(select(OtpCode).where(OtpCode.purpose == purpose, OtpCode.target == target,
                                                 OtpCode.consumed == False)):  # noqa: E712
        old.consumed = True
    code = generate_otp()
    row = OtpCode(purpose=purpose, channel=channel, target=target,
                  code_hash=hash_otp(code, target, purpose),
                  expires_at=utcnow() + timedelta(seconds=settings.otp_ttl_seconds))
    db.add(row)
    if settings.demo_otp_mode:
        db.commit()
        return code
    try:
        if channel == "email":
            await senders.send_email_otp(target, code)
        else:
            await senders.send_sms_otp(target, code)
    except senders.OtpDeliveryError as e:
        db.rollback()
        raise HTTPException(503, str(e))
    db.commit()
    return None


def _active_code(db: Session, purpose: str, target: str) -> OtpCode | None:
    return db.scalar(select(OtpCode).where(OtpCode.purpose == purpose, OtpCode.target == target,
                                           OtpCode.consumed == False)  # noqa: E712
                     .order_by(OtpCode.created_at.desc()))


def check_otp(db: Session, purpose: str, target: str, code: str) -> OtpCode:
    """Validate a code (does not consume it). Raises HTTP 400 on any problem."""
    row = _active_code(db, purpose, target)
    if not row or row.expires_at < utcnow():
        raise HTTPException(400, "That code has expired. Request a new one.")
    if row.attempts >= settings.otp_max_attempts:
        row.consumed = True
        db.commit()
        raise HTTPException(400, "Too many wrong attempts. Request a new code.")
    if not otp_matches(code.strip(), target, purpose, row.code_hash):
        row.attempts += 1
        db.commit()
        raise HTTPException(400, "That code is not correct.")
    return row
