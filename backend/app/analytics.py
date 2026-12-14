"""Usage numbers for the Streamlit analytics dashboard (only the caller's own data)."""
from collections import Counter
from datetime import timedelta
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .database import get_db, utcnow
from .deps import get_current_user
from .models import Conversation, Document, GeneratedImage, Message, User

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary")
def summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    count = lambda model: db.scalar(select(func.count()).select_from(model).where(model.user_id == user.id))  # noqa: E731
    since = utcnow() - timedelta(days=14)
    msgs = list(db.scalars(select(Message).where(Message.user_id == user.id, Message.created_at >= since)))
    per_day = Counter(m.created_at.date().isoformat() for m in msgs)
    answers = [m for m in msgs if m.role == "assistant" and m.provider]
    by_model = Counter(f"{m.provider}/{m.model}" for m in answers)
    latency: dict[str, list[int]] = {}
    for m in answers:
        latency.setdefault(f"{m.provider}/{m.model}", []).append(m.latency_ms)
    return {
        "totals": {"conversations": count(Conversation), "messages": count(Message),
                   "documents": count(Document), "images": count(GeneratedImage)},
        "messages_per_day": dict(sorted(per_day.items())),
        "answers_by_model": dict(by_model),
        "avg_latency_ms": {k: int(sum(v) / len(v)) for k, v in latency.items()},
    }
