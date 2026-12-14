"""Provider / model / API-key endpoints."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ..database import get_db
from ..deps import get_current_user
from ..models import ApiKey, User
from ..security import encrypt_secret
from . import manager, providers

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/providers")
def get_providers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Only booleans are returned. The key itself never leaves the backend.
    return manager.provider_overview(db, user)


class KeyBody(BaseModel):
    api_key: str = Field(min_length=8, max_length=300)


@router.put("/keys/{provider}")
async def save_key(provider: str, body: KeyBody, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    manager.check_provider(provider)
    if provider == "ollama":
        raise HTTPException(400, "Ollama runs locally and does not need a key.")
    key = body.api_key.strip()
    await providers.list_models(provider, key)  # raises a friendly error if the key is invalid
    row = manager.user_key_row(db, user, provider)
    if row:
        row.encrypted_key = encrypt_secret(key)
    else:
        db.add(ApiKey(user_id=user.id, provider=provider, encrypted_key=encrypt_secret(key)))
    db.commit()
    return {"ok": True, "message": f"{providers.LABELS[provider]} key saved and verified."}


@router.delete("/keys/{provider}")
def delete_key(provider: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    manager.check_provider(provider)
    row = manager.user_key_row(db, user, provider)
    if row:
        db.delete(row)
        db.commit()
    return {"ok": True}


@router.get("/providers/{provider}/models")
async def live_models(provider: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Live list of models from the provider (falls back to the configured list on failure)."""
    manager.check_provider(provider)
    configured = manager.catalogue()[provider]["chat"]
    try:
        live = await providers.list_models(provider, manager.resolve_key(db, user, provider))
        return {"models": live or configured, "source": "live" if live else "configured"}
    except providers.ProviderError as e:
        return {"models": configured, "source": "configured", "warning": e.message}


class TestBody(BaseModel):
    provider: str
    model: str | None = None
    prompt: str = Field(min_length=1, max_length=8000)
    system: str = "You are a helpful assistant."
    temperature: float = Field(0.7, ge=0, le=1.5)


@router.post("/test")
async def test_model(body: TestBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Stateless one-shot call used by the Streamlit Model Lab to compare models."""
    r = await manager.ask(db, user, body.provider, body.model, body.system,
                          [{"role": "user", "content": body.prompt}], temperature=body.temperature)
    return {"answer": r["text"], "provider": r["provider"], "model": r["model"], "latency_ms": r["latency_ms"]}
