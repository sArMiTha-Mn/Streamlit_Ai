"""AI Provider Manager: model catalogue, key lookup, and one `ask()` used by EVERY feature
(chat, code, mentor, documents, Streamlit...). This is the shared AI service layer."""
import json
import time
from functools import lru_cache
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..config import settings
from ..models import ApiKey, User
from ..security import decrypt_secret
from . import providers
from .providers import ProviderError

PROVIDERS = ["openai", "gemini", "claude", "groq", "ollama"]
_SERVER_KEY_FIELD = {"openai": "openai_api_key", "gemini": "gemini_api_key",
                     "claude": "anthropic_api_key", "groq": "groq_api_key"}


@lru_cache
def catalogue() -> dict:
    path = Path(settings.models_file) if settings.models_file else Path(__file__).with_name("models.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if k in PROVIDERS}


def check_provider(provider: str):
    if provider not in PROVIDERS:
        raise ProviderError(f"Unknown provider '{provider}'.", 400)


def default_model(provider: str) -> str:
    chat = catalogue()[provider]["chat"]
    return chat[0] if chat else ""


def user_key_row(db: Session, user: User, provider: str):
    return db.scalar(select(ApiKey).where(ApiKey.user_id == user.id, ApiKey.provider == provider))


def server_key(provider: str) -> str:
    field = _SERVER_KEY_FIELD.get(provider)
    return getattr(settings, field, "") if (field and settings.allow_server_keys) else ""


def resolve_key(db: Session, user: User, provider: str) -> str:
    """The user's own key wins, then the server's .env key. Keys never leave the backend."""
    check_provider(provider)
    if provider == "ollama":
        return ""
    row = user_key_row(db, user, provider)
    if row:
        key = decrypt_secret(row.encrypted_key)
        if key:
            return key
    key = server_key(provider)
    if key:
        return key
    raise ProviderError(f"No API key for {providers.LABELS[provider]}. Add one in Settings > API keys.", 400)


def provider_overview(db: Session, user: User) -> list[dict]:
    out = []
    for pid, info in catalogue().items():
        has_user = bool(user_key_row(db, user, pid))
        has_server = bool(server_key(pid))
        out.append({"id": pid, "label": info["label"], "needs_key": pid != "ollama",
                    "configured": pid == "ollama" or has_user or has_server,
                    "has_user_key": has_user, "has_server_key": has_server,
                    "models": info["chat"], "image_models": info.get("image", []),
                    "default_model": default_model(pid)})
    return out


async def ask(db: Session, user: User, provider: str, model: str | None, system: str,
              messages: list[dict], temperature: float = 0.7, max_tokens: int = 2048) -> dict:
    """Run one completion. Returns {text, provider, model, latency_ms}."""
    check_provider(provider)
    model = model or default_model(provider)
    if not model:
        raise ProviderError("No model selected.", 400)
    key = resolve_key(db, user, provider)
    t0 = time.perf_counter()
    text = await providers.complete(provider, key, model, system, messages, temperature, max_tokens)
    return {"text": text, "provider": provider, "model": model,
            "latency_ms": int((time.perf_counter() - t0) * 1000)}
