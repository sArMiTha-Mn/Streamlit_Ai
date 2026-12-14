"""Voice services. Kept SEPARATE from the chat AI providers:
   Speech-to-text: Groq Whisper or OpenAI Whisper (needs that provider's API key)
   Text-to-speech: edge-tts (free, many languages incl. Tamil) or OpenAI TTS (needs OpenAI key)"""
import io
import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ..ai import manager
from ..ai.language import LANGUAGES, detect_language
from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import User

router = APIRouter(prefix="/voice", tags=["voice"])

EDGE_VOICES = {
    "en": "en-US-AriaNeural", "ta": "ta-IN-PallaviNeural", "tanglish": "ta-IN-PallaviNeural",
    "hi": "hi-IN-SwaraNeural", "de": "de-DE-KatjaNeural", "fr": "fr-FR-DeniseNeural",
    "es": "es-ES-ElviraNeural", "pt": "pt-BR-FranciscaNeural", "it": "it-IT-ElsaNeural",
    "ru": "ru-RU-SvetlanaNeural", "ar": "ar-SA-ZariyahNeural", "zh": "zh-CN-XiaoxiaoNeural",
    "ja": "ja-JP-NanamiNeural", "ko": "ko-KR-SunHiNeural", "te": "te-IN-ShrutiNeural",
    "ml": "ml-IN-SobhanaNeural", "kn": "kn-IN-SapnaNeural", "bn": "bn-IN-TanishaaNeural",
}
BROWSER_LOCALES = {"en": "en-US", "ta": "ta-IN", "tanglish": "ta-IN", "hi": "hi-IN", "de": "de-DE", "fr": "fr-FR",
                   "es": "es-ES", "pt": "pt-BR", "it": "it-IT", "ru": "ru-RU", "ar": "ar-SA", "zh": "zh-CN",
                   "ja": "ja-JP", "ko": "ko-KR", "te": "te-IN", "ml": "ml-IN", "kn": "kn-IN", "bn": "bn-IN"}
AUDIO_TYPES = {"audio/webm", "audio/ogg", "audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp4", "audio/m4a",
               "audio/x-m4a", "video/webm"}


@router.get("/languages")
def languages():
    return [{"code": c, "name": n, "locale": BROWSER_LOCALES.get(c, "en-US")} for c, n in LANGUAGES.items()]


class DetectBody(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


@router.post("/detect")
def detect(body: DetectBody, user: User = Depends(get_current_user)):
    code = detect_language(body.text)
    return {"code": code, "name": LANGUAGES.get(code, code)}


@router.post("/transcribe")
async def transcribe(file: UploadFile = File(...), language: str = Form("auto"),
                     user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Speech-to-text. `language` is a hint (e.g. 'ta'); 'auto' lets Whisper detect it."""
    data = await file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(413, "Audio is larger than 10 MB.")
    if (file.content_type or "").split(";")[0] not in AUDIO_TYPES:
        raise HTTPException(400, "Unsupported audio type.")
    provider = settings.stt_provider if settings.stt_provider in ("groq", "openai") else "groq"
    key = manager.resolve_key(db, user, provider)  # friendly error if missing
    if provider == "groq":
        url, model = "https://api.groq.com/openai/v1/audio/transcriptions", settings.stt_model_groq
    else:
        url, model = "https://api.openai.com/v1/audio/transcriptions", settings.stt_model_openai
    form = {"model": model}
    lang = "ta" if language == "tanglish" else language
    if lang and lang != "auto":
        form["language"] = lang
    ext = "webm" if "webm" in (file.content_type or "") else "ogg" if "ogg" in (file.content_type or "") else "wav"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(url, headers={"Authorization": f"Bearer {key}"}, data=form,
                                  files={"file": (f"audio.{ext}", io.BytesIO(data), file.content_type or "audio/webm")})
    except httpx.HTTPError:
        raise HTTPException(503, "Could not reach the speech-to-text service.")
    if r.status_code in (401, 403):
        raise HTTPException(400, f"The {provider} key was rejected. Check it in Settings > API keys.")
    if r.status_code >= 400:
        raise HTTPException(502, f"Speech-to-text failed ({r.status_code}).")
    text = r.json().get("text", "").strip()
    return {"text": text, "language": detect_language(text) if text else "en", "provider": provider}


class SpeakBody(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    language: str = "auto"
    engine: str = Field("edge", pattern="^(edge|openai)$")


@router.post("/speak")
async def speak(body: SpeakBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Text-to-speech. Returns MP3 audio."""
    code = detect_language(body.text) if body.language in ("auto", "") else body.language
    if body.engine == "openai":
        key = manager.resolve_key(db, user, "openai")
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                r = await client.post("https://api.openai.com/v1/audio/speech",
                                      headers={"Authorization": f"Bearer {key}"},
                                      json={"model": settings.tts_openai_model, "voice": "alloy",
                                            "input": body.text, "response_format": "mp3"})
        except httpx.HTTPError:
            raise HTTPException(503, "Could not reach OpenAI text-to-speech.")
        if r.status_code >= 400:
            raise HTTPException(502, f"OpenAI text-to-speech failed ({r.status_code}).")
        return Response(r.content, media_type="audio/mpeg")
    try:
        import edge_tts
        voice = EDGE_VOICES.get(code, EDGE_VOICES["en"])
        chunks = bytearray()
        async for chunk in edge_tts.Communicate(body.text, voice).stream():
            if chunk["type"] == "audio":
                chunks.extend(chunk["data"])
    except Exception:
        raise HTTPException(503, "The free speech service (edge-tts) is not reachable. "
                                 "Check your internet connection or switch the voice engine to OpenAI in Settings.")
    if not chunks:
        raise HTTPException(502, "No audio was produced for this text.")
    return Response(bytes(chunks), media_type="audio/mpeg")
