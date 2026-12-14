"""Prints fresh random secrets to paste into your .env file.
Run:  python scripts/generate_secrets.py"""
import base64
import secrets

print("SECRET_KEY=" + secrets.token_urlsafe(48))
print("ENCRYPTION_KEY=" + base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())
