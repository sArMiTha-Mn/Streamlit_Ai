"""Checks that each provider adapter builds the right request and reads the right reply field."""
import asyncio
import pytest
from app.ai import providers


def run(coro):
    return asyncio.run(coro)


@pytest.fixture()
def capture(monkeypatch):
    seen = {}

    def install(reply):
        async def fake(provider, method, url, **kw):
            seen.update(provider=provider, method=method, url=url, **kw)
            return reply
        monkeypatch.setattr(providers, "_request", fake)
        return seen
    return install


MSGS = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}, {"role": "user", "content": "more"}]


def test_openai(capture):
    seen = capture({"choices": [{"message": {"content": "ok"}}]})
    assert run(providers.complete("openai", "KEY", "gpt-x", "SYS", MSGS)) == "ok"
    assert seen["url"] == "https://api.openai.com/v1/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer KEY"
    assert seen["json"]["messages"][0] == {"role": "system", "content": "SYS"}
    assert "max_completion_tokens" in seen["json"]


def test_groq(capture):
    seen = capture({"choices": [{"message": {"content": "ok"}}]})
    assert run(providers.complete("groq", "K", "llama", "S", MSGS)) == "ok"
    assert seen["url"] == "https://api.groq.com/openai/v1/chat/completions"


def test_claude_system_separate_and_roles_alternate(capture):
    seen = capture({"content": [{"type": "text", "text": "ok"}]})
    msgs = [{"role": "user", "content": "a"}, {"role": "user", "content": "b"}]
    assert run(providers.complete("claude", "K", "claude-sonnet-5-5", "SYS", msgs)) == "ok"
    assert seen["headers"]["x-api-key"] == "K" and "anthropic-version" in seen["headers"]
    assert seen["json"]["system"] == "SYS"
    assert seen["json"]["messages"] == [{"role": "user", "content": "a\n\nb"}]


def test_gemini(capture):
    seen = capture({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})
    assert run(providers.complete("gemini", "K", "gemini-2.5-flash", "SYS", MSGS)) == "ok"
    assert seen["url"].endswith("/models/gemini-2.5-flash:generateContent")
    assert seen["headers"]["x-goog-api-key"] == "K"          # key goes in a header, not the URL
    assert [c["role"] for c in seen["json"]["contents"]] == ["user", "model", "user"]
    assert seen["json"]["systemInstruction"]["parts"][0]["text"] == "SYS"


def test_ollama(capture):
    seen = capture({"message": {"content": "ok"}})
    assert run(providers.complete("ollama", "", "llama3.2", "S", MSGS)) == "ok"
    assert seen["url"].endswith("/api/chat") and seen["json"]["stream"] is False


def test_gemini_blocked_gives_error(capture):
    capture({"promptFeedback": {"blockReason": "SAFETY"}})
    with pytest.raises(providers.ProviderError) as e:
        run(providers.complete("gemini", "K", "m", "S", MSGS))
    assert "SAFETY" in e.value.message


def test_live_model_lists(capture):
    capture({"data": [{"id": "gpt-4o"}, {"id": "whisper-1"}, {"id": "text-embedding-3"}, {"id": "o3"}]})
    assert run(providers.list_models("openai", "K")) == ["gpt-4o", "o3"]
    capture({"models": [{"name": "models/gemini-2.5-pro", "supportedGenerationMethods": ["generateContent"]},
                        {"name": "models/embedding-001", "supportedGenerationMethods": ["embedContent"]}]})
    assert run(providers.list_models("gemini", "K")) == ["gemini-2.5-pro"]


def test_http_error_mapping(monkeypatch):
    import httpx

    class FakeClient:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): pass
        async def request(self, method, url, **kw):
            return httpx.Response(self.status, json={"error": {"message": "nope"}})
    for status, expect in [(401, "rejected the API key"), (429, "rate limit"), (500, "error (500)")]:
        FakeClient.status = status
        monkeypatch.setattr(providers.httpx, "AsyncClient", FakeClient)
        with pytest.raises(providers.ProviderError) as e:
            run(providers._request("openai", "POST", "https://x"))
        assert expect in e.value.message
