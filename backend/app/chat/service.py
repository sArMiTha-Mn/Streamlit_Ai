"""Conversation memory: build the model's input from what is stored in the database."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..ai import manager, prompts
from ..config import settings
from ..database import utcnow
from ..documents import service as doc_service
from ..models import Conversation, Document, MentorProgress, Memory, Message, User


def trim_history(rows: list[Message], budget: int) -> list[dict]:
    """Keep the newest messages that fit in the budget (always keeps the latest one)."""
    kept, used = [], 0
    for m in reversed(rows):
        if kept and used + len(m.content) > budget:
            break
        kept.append({"role": m.role, "content": m.content})
        used += len(m.content)
    return list(reversed(kept))


def mentor_level(db: Session, user: User, subject: str) -> str:
    p = db.scalar(select(MentorProgress).where(MentorProgress.user_id == user.id, MentorProgress.subject == subject))
    return p.level if p else "beginner"


async def generate_reply(db: Session, user: User, conv: Conversation, provider: str, model: str | None,
                         language: str) -> Message:
    rows = list(db.scalars(select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at)))
    history = trim_history(rows, settings.context_char_budget)
    memories = [m.text for m in db.scalars(select(Memory).where(Memory.user_id == user.id).order_by(Memory.created_at))]

    doc_context = ""
    ids = [i for i in conv.document_ids.split(",") if i]
    if ids:
        docs = list(db.scalars(select(Document).where(Document.user_id == user.id, Document.id.in_(ids))))
        last_q = next((m.content for m in reversed(rows) if m.role == "user"), "")
        doc_context = doc_service.build_context(docs, last_q)

    level = mentor_level(db, user, conv.subject) if conv.mode == "mentor" else "beginner"
    system = prompts.system_prompt(conv.mode, language, memories, conv.subject, level, doc_context)
    result = await manager.ask(db, user, provider, model, system, history)

    reply = Message(conversation_id=conv.id, user_id=user.id, role="assistant", content=result["text"],
                    provider=result["provider"], model=result["model"], latency_ms=result["latency_ms"])
    db.add(reply)
    conv.updated_at = utcnow()
    db.commit()
    return reply
