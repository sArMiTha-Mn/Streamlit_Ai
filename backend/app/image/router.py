"""Image generation. Separate from text chat: needs an OpenAI or Gemini key with image access
(often a paid plan). Images are saved per user and served only to their owner."""
import base64
import uuid
from pathlib import Path
import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..ai import manager
from ..ai.providers import ProviderError, _request
from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import GeneratedImage, User

router = APIRouter(prefix="/image", tags=["image"])


def image_out(i: GeneratedImage) -> dict:
    return {"id": i.id, "prompt": i.prompt, "provider": i.provider, "model": i.model,
            "created_at": i.created_at.isoformat()}


@router.get("/models")
def image_models():
    return {p: info.get("image", []) for p, info in manager.catalogue().items() if info.get("image")}


class GenBody(BaseModel):
    prompt: str = Field(min_length=3, max_length=2000)
    provider: str = Field("openai", pattern="^(openai|gemini)$")
    model: str | None = None


async def _openai_image(key: str, model: str, prompt: str) -> bytes:
    body = {"model": model, "prompt": prompt, "n": 1}
    data = await _request("openai", "POST", "https://api.openai.com/v1/images/generations", json=body,
                          headers={"Authorization": f"Bearer {key}"})
    item = (data.get("data") or [{}])[0]
    if item.get("b64_json"):
        return base64.b64decode(item["b64_json"])
    if item.get("url"):
        async with httpx.AsyncClient(timeout=60) as c:
            r = await c.get(item["url"])
        if r.status_code == 200:
            return r.content
    raise ProviderError("OpenAI returned no image.", 502)


async def _gemini_image(key: str, model: str, prompt: str) -> bytes:
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    data = await _request("gemini", "POST", url, json=body, headers={"x-goog-api-key": key})
    for cand in data.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                return base64.b64decode(inline["data"])
    raise ProviderError("Gemini returned no image (the prompt may have been blocked, "
                        "or this key has no image access).", 502)


@router.post("/generate")
async def generate(body: GenBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    info = manager.catalogue()[body.provider]
    models = info.get("image", [])
    model = body.model or (models[0] if models else "")
    if not model:
        raise HTTPException(400, "No image model configured for this provider.")
    key = manager.resolve_key(db, user, body.provider)
    png = await (_openai_image if body.provider == "openai" else _gemini_image)(key, model, body.prompt)
    folder = Path(settings.storage_dir) / "images" / user.id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}.png"
    path.write_bytes(png)
    img = GeneratedImage(user_id=user.id, prompt=body.prompt, provider=body.provider, model=model, path=str(path))
    db.add(img)
    db.commit()
    return image_out(img)


@router.get("")
def list_images(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(GeneratedImage).where(GeneratedImage.user_id == user.id)
                      .order_by(GeneratedImage.created_at.desc()).limit(60))
    return [image_out(i) for i in rows]


def _own(db: Session, user: User, image_id: str) -> GeneratedImage:
    img = db.get(GeneratedImage, image_id)
    if not img or img.user_id != user.id:
        raise HTTPException(404, "Image not found.")
    return img


@router.get("/{image_id}/file")
def image_file(image_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    img = _own(db, user, image_id)
    if not Path(img.path).exists():
        raise HTTPException(404, "Image file is missing.")
    return FileResponse(img.path, media_type=img.mime)


@router.delete("/{image_id}")
def delete_image(image_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    img = _own(db, user, image_id)
    Path(img.path).unlink(missing_ok=True)
    db.delete(img)
    db.commit()
    return {"ok": True}
