"""Tokens, OTP hashing and encryption helpers."""
import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
import jwt
from cryptography.fernet import Fernet, InvalidToken
from .config import settings


# ---------- OTP ----------
def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"  # cryptographically secure 6 digits


def hash_otp(code: str, target: str, purpose: str) -> str:
    msg = f"{purpose}|{target}|{code}".encode()
    return hmac.new(settings.secret_key.encode(), msg, hashlib.sha256).hexdigest()


def otp_matches(code: str, target: str, purpose: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_otp(code, target, purpose), stored_hash)


# ---------- login tokens ----------
def create_access_token(user_id: str, session_id: str, expires_at: datetime) -> str:
    payload = {"sub": user_id, "jti": session_id,
               "exp": expires_at.replace(tzinfo=timezone.utc)}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def token_lifetime() -> timedelta:
    return timedelta(minutes=settings.access_token_minutes)


# ---------- encrypting users' API keys at rest ----------
def _fernet() -> Fernet:
    key = settings.encryption_key
    if not key:  # derive a stable key from SECRET_KEY when none is configured
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.secret_key.encode()).digest()).decode()
    return Fernet(key.encode())


def encrypt_secret(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        return ""
