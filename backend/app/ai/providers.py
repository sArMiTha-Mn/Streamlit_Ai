"""One small adapter per AI provider. Everything speaks plain HTTPS through httpx, so
there are no provider SDK version problems and all five providers look the same to the rest of the app.

Public functions:
    complete(...)     -> str            (chat completion)
    list_models(...)  -> list[str]      (live model list from the provider)
"""
import httpx
from ..config import settings

TIMEOUT = httpx.Timeout(120.0, connect=15.0)


class ProviderError(Exception):
    """Carries a friendly message + an HTTP status for the API response."""

    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.message = message
        self.status = status


LABELS = {"openai": "OpenAI", "gemini": "Google Gemini", "claude": "Anthropic Claude",
          "groq": "Groq", "ollama": "Ollama"}


def _error_text(r: httpx.Response) -> str:
    try:
        data = r.json()
        err = data.get("error", data)
        if isinstance(err, dict):
            return str(err.get("message") or err)[:300]
        return str(err)[:300]
    except Exception:
        return r.text[:300]


async def _request(provider: str, method: str, url: str, **kw) -> dict:
    label = LABELS.get(provider, provider)
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            r = await client.request(method, url, **kw)
    except httpx.ConnectError:
        hint = " Is Ollama running? Start it with `ollama serve`." if provider == "ollama" else ""
        raise ProviderError(f"Cannot reach {label}.{hint}", 503)
    except httpx.TimeoutException:
        raise ProviderError(f"{label} took too long to answer. Try again.", 504)
    except httpx.HTTPError:
        raise ProviderError(f"Network problem while contacting {label}.", 503)
    if r.status_code in (401, 403):
        raise ProviderError(f"{label} rejected the API key. Check it in Settings > API keys.", 400)
    if r.status_code == 429:
        raise ProviderError(f"{label} rate limit or quota reached: {_error_text(r)}", 429)
    if r.status_code == 404 and provider == "ollama":
        raise ProviderError("Ollama model not found. Download it first with `ollama pull <model>`.", 400)
    if r.status_code >= 400:
        raise ProviderError(f"{label} error ({r.status_code}): {_error_text(r)}", 502)
    try:
        return r.json()
    except ValueError:
        raise ProviderError(f"{label} returned an unreadable response.", 502)


def _merge_same_role(messages: list[dict], assistant_role: str) -> list[dict]:
    """Anthropic/Gemini need strictly alternating roles; merge neighbours with the same role."""
    out: list[dict] = []
    for m in messages:
        role = assistant_role if m["role"] == "assistant" else "user"
        if out and out[-1]["role"] == role:
            out[-1]["text"] += "\n\n" + m["content"]
        else:
            out.append({"role": role, "text": m["content"]})
    return out


# ---------------------------------------------------------------- chat
async def complete(provider: str, api_key: str, model: str, system: str, messages: list[dict],
                   temperature: float = 0.7, max_tokens: int = 2048) -> str:
    if provider in ("openai", "groq"):
        base = "https://api.openai.com/v1" if provider == "openai" else "https://api.groq.com/openai/v1"
        body = {"model": model, "messages": [{"role": "system", "content": system}] + messages}
        if provider == "openai":
            body["max_completion_tokens"] = max_tokens   # newer OpenAI models reject max_tokens
        else:
            body["max_tokens"] = max_tokens
            body["temperature"] = temperature
        data = await _request(provider, "POST", f"{base}/chat/completions", json=body,
                              headers={"Authorization": f"Bearer {api_key}"})
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError):
            raise ProviderError(f"{LABELS[provider]} returned no answer.", 502)

    if provider == "claude":
        msgs = [{"role": m["role"], "content": m["text"]} for m in _merge_same_role(messages, "assistant")]
        if msgs and msgs[0]["role"] == "assistant":
            msgs.insert(0, {"role": "user", "content": "(conversation start)"})
        body = {"model": model, "system": system, "messages": msgs, "max_tokens": max_tokens,
                "temperature": min(temperature, 1.0)}
        data = await _request(provider, "POST", "https://api.anthropic.com/v1/messages", json=body,
                              headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"})
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        if not text:
            raise ProviderError("Claude returned no text.", 502)
        return text

    if provider == "gemini":
        contents = [{"role": m["role"], "parts": [{"text": m["text"]}]}
                    for m in _merge_same_role(messages, "model")]
        body = {"contents": contents, "systemInstruction": {"parts": [{"text": system}]},
                "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        data = await _request(provider, "POST", url, json=body, headers={"x-goog-api-key": api_key})
        try:
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError):
            reason = data.get("promptFeedback", {}).get("blockReason", "no answer")
            raise ProviderError(f"Gemini returned no answer ({reason}).", 502)

    if provider == "ollama":
        body = {"model": model, "stream": False, "options": {"temperature": temperature},
                "messages": [{"role": "system", "content": system}] + messages}
        data = await _request(provider, "POST", f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=body)
        return data.get("message", {}).get("content", "")

    raise ProviderError(f"Unknown provider '{provider}'.", 400)


# ---------------------------------------------------------------- live model lists
_SKIP = ("audio", "realtime", "tts", "whisper", "embed", "image", "transcribe", "moderation",
         "dall", "guard", "search", "davinci", "babbage")


async def list_models(provider: str, api_key: str) -> list[str]:
    if provider == "openai":
        data = await _request(provider, "GET", "https://api.openai.com/v1/models",
                              headers={"Authorization": f"Bearer {api_key}"})
        ids = [m["id"] for m in data.get("data", [])]
        ids = [i for i in ids if (i.startswith("gpt") or i[:1] == "o" and i[1:2].isdigit())
               and not any(s in i for s in _SKIP)]
    elif provider == "groq":
        data = await _request(provider, "GET", "https://api.groq.com/openai/v1/models",
                              headers={"Authorization": f"Bearer {api_key}"})
        ids = [m["id"] for m in data.get("data", []) if not any(s in m["id"] for s in _SKIP)]
    elif provider == "claude":
        data = await _request(provider, "GET", "https://api.anthropic.com/v1/models?limit=100",
                              headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"})
        ids = [m["id"] for m in data.get("data", [])]
    elif provider == "gemini":
        data = await _request(provider, "GET", "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100",
                              headers={"x-goog-api-key": api_key})
        ids = [m["name"].removeprefix("models/") for m in data.get("models", [])
               if "generateContent" in m.get("supportedGenerationMethods", [])
               and not any(s in m["name"] for s in _SKIP)]
    elif provider == "ollama":
        data = await _request(provider, "GET", f"{settings.ollama_base_url.rstrip('/')}/api/tags")
        ids = [m["name"] for m in data.get("models", [])]
    else:
        raise ProviderError(f"Unknown provider '{provider}'.", 400)
    return sorted(set(ids))
