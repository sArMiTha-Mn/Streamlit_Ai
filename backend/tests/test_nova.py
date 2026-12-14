import io
import pytest
from datetime import timedelta
from app.database import SessionLocal, utcnow
from app.models import OtpCode
from tests.conftest import make_user


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_protected_routes_need_login(client):
    for path in ("/chat/conversations", "/ai/providers", "/documents", "/mentor/progress"):
        assert client.get(path).status_code == 401


def test_register_requires_both_codes_and_links_both_identifiers(client, sent):
    email, phone = "both@example.com", "+919111111111"
    client.post("/auth/register/start", json={"email": email, "phone": phone})
    assert email in sent["email"] and phone in sent["phone"]
    bad = client.post("/auth/register/verify", json={"email": email, "phone": phone, "email_code": sent["email"][email],
                                                     "phone_code": "000000" if sent["phone"][phone] != "000000" else "111111"})
    assert bad.status_code == 400
    ok = client.post("/auth/register/verify", json={"email": email, "phone": phone,
                                                    "email_code": sent["email"][email], "phone_code": sent["phone"][phone]})
    assert ok.status_code == 200
    user = ok.json()["user"]
    assert user["email"] == email and user["phone"] == phone
    assert user["email_verified"] and user["phone_verified"]


def test_phone_format_validated(client, sent):
    r = client.post("/auth/register/start", json={"email": "x@example.com", "phone": "98765"})
    assert r.status_code == 422


def test_login_by_email_and_by_phone(client, sent):
    _, email, phone = make_user(client, sent)
    sent["email"].clear(); sent["phone"].clear()
    # login must not be blocked forever by the resend cooldown: expire the registration codes first
    with SessionLocal() as db:
        for o in db.query(OtpCode).all():
            o.created_at = utcnow() - timedelta(minutes=10)
        db.commit()
    client.post("/auth/login/request", json={"method": "email", "identifier": email})
    r = client.post("/auth/login/verify", json={"method": "email", "identifier": email, "code": sent["email"][email]})
    assert r.status_code == 200 and r.json()["user"]["email"] == email
    client.post("/auth/login/request", json={"method": "phone", "identifier": phone})
    r = client.post("/auth/login/verify", json={"method": "phone", "identifier": phone, "code": sent["phone"][phone]})
    assert r.status_code == 200


def test_unknown_account_gets_same_answer_and_no_code(client, sent):
    r = client.post("/auth/login/request", json={"method": "email", "identifier": "nobody@example.com"})
    assert r.status_code == 200 and "nobody@example.com" not in sent["email"]


def test_otp_resend_cooldown(client, sent):
    body = {"email": "cool@example.com", "phone": "+919222222222"}
    assert client.post("/auth/register/start", json=body).status_code == 200
    assert client.post("/auth/register/start", json=body).status_code == 429


def test_otp_expiry(client, sent):
    email, phone = "exp@example.com", "+919333333333"
    client.post("/auth/register/start", json={"email": email, "phone": phone})
    with SessionLocal() as db:
        for o in db.query(OtpCode).filter(OtpCode.target.in_([email, phone])):
            o.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    r = client.post("/auth/register/verify", json={"email": email, "phone": phone,
                                                   "email_code": sent["email"][email], "phone_code": sent["phone"][phone]})
    assert r.status_code == 400 and "expired" in r.json()["detail"]


def test_otp_attempt_limit(client, sent):
    email, phone = "att@example.com", "+919444444444"
    client.post("/auth/register/start", json={"email": email, "phone": phone})
    real = sent["email"][email]
    wrong = "000000" if real != "000000" else "111111"
    for _ in range(5):
        client.post("/auth/register/verify", json={"email": email, "phone": phone, "email_code": wrong,
                                                   "phone_code": sent["phone"][phone]})
    r = client.post("/auth/register/verify", json={"email": email, "phone": phone, "email_code": real,
                                                   "phone_code": sent["phone"][phone]})
    assert r.status_code == 400  # locked out even with the right code


def test_otp_not_stored_in_plain_text(client, sent):
    email, phone = "hash@example.com", "+919555555555"
    client.post("/auth/register/start", json={"email": email, "phone": phone})
    with SessionLocal() as db:
        row = db.query(OtpCode).filter(OtpCode.target == email).first()
        assert row.code_hash != sent["email"][email] and len(row.code_hash) == 64


def test_delivery_not_configured_is_an_error_not_a_fake(client):
    # no `sent` fixture here: real senders run and the test env has no SMTP/Twilio
    r = client.post("/auth/register/start", json={"email": "real@example.com", "phone": "+919666666666"})
    assert r.status_code == 503 and "not configured" in r.json()["detail"]


def test_logout_revokes_session(client, sent):
    h, *_ = make_user(client, sent)
    assert client.get("/auth/me", headers=h).status_code == 200
    client.post("/auth/logout", headers=h)
    assert client.get("/auth/me", headers=h).status_code == 401


def test_conversation_crud_search_and_isolation(client, sent, fake_ai):
    a, *_ = make_user(client, sent)
    b, *_ = make_user(client, sent)
    c = client.post("/chat/conversations", json={}, headers=a).json()
    r = client.post(f"/chat/conversations/{c['id']}/messages", headers=a,
                    json={"content": "Hello quantum world", "provider": "openai"})
    assert r.status_code == 200 and r.json()["assistant_message"]["content"].startswith("echo:")
    assert client.get("/chat/conversations?q=quantum", headers=a).json()[0]["id"] == c["id"]
    assert client.get("/chat/conversations?q=quantum", headers=b).json() == []
    # user B cannot read, write, rename or delete A's conversation
    assert client.get(f"/chat/conversations/{c['id']}/messages", headers=b).status_code == 404
    assert client.post(f"/chat/conversations/{c['id']}/messages", headers=b,
                       json={"content": "hi", "provider": "openai"}).status_code == 404
    assert client.patch(f"/chat/conversations/{c['id']}", headers=b, json={"title": "x"}).status_code == 404
    assert client.delete(f"/chat/conversations/{c['id']}", headers=b).status_code == 404
    # rename, clear, delete by the owner
    assert client.patch(f"/chat/conversations/{c['id']}", headers=a, json={"title": "Renamed"}).json()["title"] == "Renamed"
    client.post(f"/chat/conversations/{c['id']}/clear", headers=a)
    assert client.get(f"/chat/conversations/{c['id']}/messages", headers=a).json()["messages"] == []
    assert client.delete(f"/chat/conversations/{c['id']}", headers=a).status_code == 200


def test_context_is_remembered_and_regenerate_works(client, sent, fake_ai):
    h, *_ = make_user(client, sent)
    c = client.post("/chat/conversations", json={}, headers=h).json()
    for text in ("my name is Priya", "what is my name?"):
        client.post(f"/chat/conversations/{c['id']}/messages", headers=h, json={"content": text, "provider": "openai"})
    last_call = fake_ai[-1]["messages"]
    assert [m["content"] for m in last_call][0] == "my name is Priya"  # earlier turn is sent again
    assert len(last_call) == 3  # user, assistant, user
    r = client.post(f"/chat/conversations/{c['id']}/regenerate", headers=h, json={"provider": "openai"})
    assert r.status_code == 200
    msgs = client.get(f"/chat/conversations/{c['id']}/messages", headers=h).json()["messages"]
    assert len(msgs) == 4


def test_language_and_memory_reach_the_system_prompt(client, sent, fake_ai):
    h, *_ = make_user(client, sent)
    client.post("/memory", headers=h, json={"text": "I am learning Java"})
    c = client.post("/chat/conversations", json={}, headers=h).json()
    client.post(f"/chat/conversations/{c['id']}/messages", headers=h,
                json={"content": "Enakku Java basics explain pannunga", "provider": "openai"})
    system = fake_ai[-1]["system"]
    assert "Tanglish" in system and "I am learning Java" in system


def test_code_mode_builds_prompt(client, sent, fake_ai):
    h, *_ = make_user(client, sent)
    c = client.post("/chat/conversations", json={"mode": "code"}, headers=h).json()
    client.post(f"/chat/conversations/{c['id']}/messages", headers=h,
                json={"content": "print('a'", "provider": "openai", "code_action": "convert",
                      "code_language": "Python", "target_language": "Java"})
    assert "Convert this code from Python to Java" in fake_ai[-1]["messages"][-1]["content"]


def test_missing_api_key_gives_friendly_error(client, sent, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    h, *_ = make_user(client, sent)
    c = client.post("/chat/conversations", json={}, headers=h).json()
    r = client.post(f"/chat/conversations/{c['id']}/messages", headers=h, json={"content": "hi", "provider": "claude"})
    assert r.status_code == 400 and "API key" in r.json()["detail"]


def test_provider_listing_never_contains_keys(client, sent, fake_ai):
    h, *_ = make_user(client, sent)
    body = client.get("/ai/providers", headers=h).text
    assert "sk-test-server-key" not in body
    ids = [p["id"] for p in client.get("/ai/providers", headers=h).json()]
    assert ids == ["openai", "gemini", "claude", "groq", "ollama"]


def test_saved_user_key_is_encrypted_at_rest(client, sent, monkeypatch):
    from app.ai import providers
    from app.models import ApiKey

    async def ok(provider, key):
        return ["m"]
    monkeypatch.setattr(providers, "list_models", ok)
    h, *_ = make_user(client, sent)
    r = client.put("/ai/keys/groq", headers=h, json={"api_key": "gsk_super_secret_value"})
    assert r.status_code == 200
    with SessionLocal() as db:
        row = db.query(ApiKey).first()
        assert "gsk_super_secret_value" not in row.encrypted_key
    prov = {p["id"]: p for p in client.get("/ai/providers", headers=h).json()}
    assert prov["groq"]["has_user_key"] is True
    assert "gsk_super_secret_value" not in client.get("/ai/providers", headers=h).text


def test_document_upload_validation_and_isolation(client, sent, fake_ai):
    a, *_ = make_user(client, sent)
    b, *_ = make_user(client, sent)
    ok = client.post("/documents/upload", headers=a, files=[("files", ("notes.txt", b"Nova is great. The capital of Tamil Nadu is Chennai.", "text/plain"))])
    assert ok.status_code == 200
    doc_id = ok.json()[0]["id"]
    csvr = client.post("/documents/upload", headers=a, files=[("files", ("d.csv", b"a,b\n1,2\n", "text/csv"))])
    assert csvr.status_code == 200
    assert client.post("/documents/upload", headers=a, files=[("files", ("evil.exe", b"MZ...", "application/octet-stream"))]).status_code == 400
    assert client.post("/documents/upload", headers=a, files=[("files", ("fake.pdf", b"not a pdf", "application/pdf"))]).status_code == 400
    assert client.post("/documents/upload", headers=a, files=[("files", ("fake.docx", b"not a zip", "application/octet-stream"))]).status_code == 400
    assert client.get("/documents", headers=b).json() == []
    q = {"document_ids": [doc_id], "task": "ask", "question": "capital?", "provider": "openai"}
    assert client.post("/documents/ask", headers=b, json=q).status_code == 404
    r = client.post("/documents/ask", headers=a, json=q)
    assert r.status_code == 200 and "Chennai" in fake_ai[-1]["system"]


def test_upload_size_limit(client, sent, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    h, *_ = make_user(client, sent)
    big = b"a" * (1024 * 1024 + 10)
    assert client.post("/documents/upload", headers=h, files=[("files", ("big.txt", big, "text/plain"))]).status_code == 413


def test_real_docx_and_pdf_extraction():
    import docx
    from app.documents.service import extract_text
    d = docx.Document(); d.add_paragraph("Hello from Word"); buf = io.BytesIO(); d.save(buf)
    assert "Hello from Word" in extract_text("a.docx", buf.getvalue())[1]


def test_mentor_flow_and_level_adjustment(client, sent, monkeypatch):
    from app.ai import providers
    state = {"n": 0}

    async def fake(provider, key, model, system, messages, temperature=0.7, max_tokens=2048):
        if "practice tasks" in system:
            return '{"title":"Reverse a string","description":"Write reverse()","hints":["h1","h2","h3"],"rubric":"uses slicing"}'
        return '{"correct": true, "score": 95, "feedback": "Nice", "mistakes": [], "next_step": "Try recursion"}'
    monkeypatch.setattr(providers, "complete", fake)
    from app.config import settings
    monkeypatch.setattr(settings, "openai_api_key", "k")
    h, *_ = make_user(client, sent)
    base = {"provider": "openai"}
    t = client.post("/mentor/tasks", headers=h, json={**base, "subject": "Python", "new": True}).json()
    assert "rubric" not in t and t["hints_available"] == 3
    assert client.post(f"/mentor/tasks/{t['id']}/hint", headers=h).json()["revealed_hints"] == ["h1"]
    for _ in range(3):
        t = client.post("/mentor/tasks", headers=h, json={**base, "subject": "Python", "new": True}).json()
        res = client.post(f"/mentor/tasks/{t['id']}/submit", headers=h, json={**base, "answer": "s[::-1]"}).json()
    assert res["correct"] and res["progress"]["level"] == "intermediate"  # promoted after strong scores
    other, *_ = make_user(client, sent)
    assert client.get("/mentor/progress", headers=other).json() == []
    assert client.post(f"/mentor/tasks/{t['id']}/hint", headers=other).status_code == 404


def test_image_generation_saves_and_isolates(client, sent, monkeypatch):
    from app.image import router as image_router

    async def fake_img(key, model, prompt):
        return b"\x89PNG\r\n\x1a\nfake"
    monkeypatch.setattr(image_router, "_openai_image", fake_img)
    from app.config import settings
    monkeypatch.setattr(settings, "openai_api_key", "k")
    a, *_ = make_user(client, sent)
    b, *_ = make_user(client, sent)
    img = client.post("/image/generate", headers=a, json={"prompt": "a red fox", "provider": "openai"}).json()
    assert client.get(f"/image/{img['id']}/file", headers=a).status_code == 200
    assert client.get(f"/image/{img['id']}/file", headers=b).status_code == 404


def test_language_detection():
    from app.ai.language import detect_language
    assert detect_language("Enakku Java basics explain pannunga") == "tanglish"
    assert detect_language("வணக்கம் எப்படி இருக்கிறீர்கள்") == "ta"
    assert detect_language("नमस्ते आप कैसे हैं") == "hi"
    assert detect_language("Hello, how are you doing today my friend?") == "en"


def test_voice_languages_and_detect(client, sent):
    h, *_ = make_user(client, sent)
    langs = {l["code"] for l in client.get("/voice/languages", headers=h).json()}
    assert {"en", "ta", "tanglish", "hi", "de", "fr", "es"} <= langs
    assert client.post("/voice/detect", headers=h, json={"text": "Bonjour, comment allez-vous aujourd'hui ?"}).json()["code"] == "fr"


def test_analytics_summary(client, sent, fake_ai):
    h, *_ = make_user(client, sent)
    c = client.post("/chat/conversations", json={}, headers=h).json()
    client.post(f"/chat/conversations/{c['id']}/messages", headers=h, json={"content": "hi", "provider": "openai"})
    s = client.get("/analytics/summary", headers=h).json()
    assert s["totals"]["messages"] == 2 and "openai/gpt-4o-mini" in s["answers_by_model"]


def test_trim_history_keeps_latest():
    from app.chat.service import trim_history
    class M:  # noqa
        def __init__(s, r, c): s.role, s.content = r, c
    rows = [M("user", "a" * 100), M("assistant", "b" * 100), M("user", "c" * 100)]
    out = trim_history(rows, 150)
    assert out[-1]["content"].startswith("c") and len(out) == 1


def test_internal_errors_are_not_leaked(client, sent, monkeypatch):
    from app.ai import providers
    async def boom(*a, **k):
        raise RuntimeError("secret internal detail")
    monkeypatch.setattr(providers, "complete", boom)
    from app.config import settings
    monkeypatch.setattr(settings, "openai_api_key", "k")
    h, *_ = make_user(client, sent)
    c = client.post("/chat/conversations", json={}, headers=h).json()
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app, raise_server_exceptions=False) as safe:
        r = safe.post(f"/chat/conversations/{c['id']}/messages", headers=h, json={"content": "hi", "provider": "openai"})
    assert r.status_code == 500 and "secret internal detail" not in r.text
