import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["STORAGE_DIR"] = f"{_tmp}/storage"
os.environ["SECRET_KEY"] = "test-secret-key-for-tests-only"
os.environ["OPENAI_API_KEY"] = ""
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"

import pytest
from fastapi.testclient import TestClient

from app.auth import senders
from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def sent(monkeypatch):
    """Capture OTP codes instead of really sending them (tests only)."""
    box = {"email": {}, "phone": {}}

    async def fake_email(to, code):
        box["email"][to] = code

    async def fake_sms(to, code):
        box["phone"][to] = code

    monkeypatch.setattr(senders, "send_email_otp", fake_email)
    monkeypatch.setattr(senders, "send_sms_otp", fake_sms)
    return box


@pytest.fixture()
def fake_ai(monkeypatch):
    from app.ai import providers
    calls = []

    async def fake_complete(provider, api_key, model, system, messages, temperature=0.7, max_tokens=2048):
        calls.append({"provider": provider, "model": model, "system": system, "messages": messages})
        return f"echo: {messages[-1]['content'][:40]}"

    monkeypatch.setattr(providers, "complete", fake_complete)
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    from app.config import settings
    monkeypatch.setattr(settings, "openai_api_key", "sk-test-server-key")
    return calls


_counter = {"n": 0}


def make_user(client, sent):
    """Register a brand-new user through the real OTP flow and return auth headers."""
    _counter["n"] += 1
    n = _counter["n"]
    email, phone = f"user{n}@example.com", f"+91900000{n:04d}"
    r = client.post("/auth/register/start", json={"email": email, "phone": phone, "name": f"U{n}"})
    assert r.status_code == 200, r.text
    r = client.post("/auth/register/verify", json={"email": email, "phone": phone, "name": f"U{n}",
                                                   "email_code": sent["email"][email],
                                                   "phone_code": sent["phone"][phone]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}, email, phone
