"""Nova AI backend entry point. React (port 5173) and Streamlit (port 8501) both talk to this app."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from . import analytics
from .ai.providers import ProviderError
from .ai.router import router as ai_router
from .auth.router import router as auth_router
from .chat.router import router as chat_router
from .code.router import router as code_router
from .config import settings
from .database import init_db
from .documents.router import router as documents_router
from .image.router import router as image_router
from .mentor.router import router as mentor_router
from .ratelimit import rate_limit_middleware
from .voice.router import router as voice_router

log = logging.getLogger("nova")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    Path(settings.storage_dir).mkdir(parents=True, exist_ok=True)
    if settings.secret_key in ("", "change-me"):
        log.warning("SECRET_KEY is still the default. Generate one: python scripts/generate_secrets.py")
    yield


app = FastAPI(title="Nova AI", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
                   allow_methods=["*"], allow_headers=["*"])
app.middleware("http")(rate_limit_middleware)

for r in (auth_router, ai_router, chat_router, code_router, mentor_router, voice_router, image_router,
          documents_router, analytics.router):
    app.include_router(r)


@app.exception_handler(ProviderError)
async def provider_error_handler(request: Request, exc: ProviderError):
    return JSONResponse({"detail": exc.message}, status_code=exc.status)


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error")  # details go to the server log only, never to the client
    return JSONResponse({"detail": "Something went wrong on the server. Please try again."}, status_code=500)


@app.get("/health")
def health():
    return {"status": "ok"}
