"""Conversations, messages, regenerate, clear, search, memory facts."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from ..ai import prompts
from ..database import get_db, utcnow
from ..deps import get_current_user
from ..documents.router import get_user_docs
from ..models import Conversation, Memory, Message, User
from . import service

router = APIRouter(tags=["chat"])


def conv_out(c: Conversation) -> dict:
    return {"id": c.id, "title": c.title, "mode": c.mode, "subject": c.subject,
            "document_ids": [i for i in c.document_ids.split(",") if i],
            "updated_at": c.updated_at.isoformat(), "created_at": c.created_at.isoformat()}


def msg_out(m: Message) -> dict:
    return {"id": m.id, "role": m.role, "content": m.content, "provider": m.provider, "model": m.model,
            "latency_ms": m.latency_ms, "created_at": m.created_at.isoformat()}


def get_conv(db: Session, user: User, conv_id: str) -> Conversation:
    c = db.get(Conversation, conv_id)
    if not c or c.user_id != user.id:  # same answer for "missing" and "someone else's"
        raise HTTPException(404, "Conversation not found.")
    return c


@router.get("/chat/conversations")
def list_conversations(q: str = Query("", max_length=100), user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    stmt = select(Conversation).where(Conversation.user_id == user.id)
    if q.strip():
        like = f"%{q.strip()}%"
        in_msgs = select(Message.conversation_id).where(Message.user_id == user.id, Message.content.ilike(like))
        stmt = stmt.where(or_(Conversation.title.ilike(like), Conversation.id.in_(in_msgs)))
    return [conv_out(c) for c in db.scalars(stmt.order_by(Conversation.updated_at.desc()).limit(200))]


class NewConv(BaseModel):
    title: str = "New chat"
    mode: str = Field("chat", pattern="^(chat|code|mentor)$")
    subject: str = ""


@router.post("/chat/conversations")
def create_conversation(body: NewConv, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = Conversation(user_id=user.id, title=body.title[:200], mode=body.mode, subject=body.subject[:60])
    db.add(c)
    db.commit()
    return conv_out(c)


class Rename(BaseModel):
    title: str = Field(min_length=1, max_length=200)


@router.patch("/chat/conversations/{conv_id}")
def rename_conversation(conv_id: str, body: Rename, user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    c = get_conv(db, user, conv_id)
    c.title = body.title.strip()
    db.commit()
    return conv_out(c)


@router.delete("/chat/conversations/{conv_id}")
def delete_conversation(conv_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_conv(db, user, conv_id)
    for m in db.scalars(select(Message).where(Message.conversation_id == c.id)):
        db.delete(m)
    db.delete(c)
    db.commit()
    return {"ok": True}


@router.get("/chat/conversations/{conv_id}/messages")
def get_messages(conv_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_conv(db, user, conv_id)
    rows = db.scalars(select(Message).where(Message.conversation_id == c.id).order_by(Message.created_at))
    return {"conversation": conv_out(c), "messages": [msg_out(m) for m in rows]}


@router.post("/chat/conversations/{conv_id}/clear")
def clear_chat(conv_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = get_conv(db, user, conv_id)
    for m in db.scalars(select(Message).where(Message.conversation_id == c.id)):
        db.delete(m)
    db.commit()
    return {"ok": True}


class SendBody(BaseModel):
    content: str = Field(min_length=1, max_length=20000)
    provider: str
    model: str | None = None
    language: str = "auto"
    document_ids: list[str] = []
    # Code mode helpers
    code_action: str = ""
    code_language: str = ""
    target_language: str = ""


@router.post("/chat/conversations/{conv_id}/messages")
async def send_message(conv_id: str, body: SendBody, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    c = get_conv(db, user, conv_id)
    text = body.content.strip()
    if not text:
        raise HTTPException(422, "Message is empty.")
    if body.code_action:
        text = prompts.build_code_prompt(body.code_action, body.code_language, body.target_language, text)
    if body.document_ids:
        get_user_docs(db, user, body.document_ids)  # 404 if any doc is not the user's
        ids = [i for i in c.document_ids.split(",") if i]
        c.document_ids = ",".join(ids + [i for i in body.document_ids if i not in ids])
    user_msg = Message(conversation_id=c.id, user_id=user.id, role="user", content=text)
    db.add(user_msg)
    if c.title == "New chat":
        c.title = (body.content.strip().splitlines()[0] or "New chat")[:50]
    c.updated_at = utcnow()
    db.commit()
    reply = await service.generate_reply(db, user, c, body.provider, body.model, body.language)
    return {"user_message": msg_out(user_msg), "assistant_message": msg_out(reply), "conversation": conv_out(c)}


class RegenBody(BaseModel):
    provider: str
    model: str | None = None
    language: str = "auto"


@router.post("/chat/conversations/{conv_id}/regenerate")
async def regenerate(conv_id: str, body: RegenBody, user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    c = get_conv(db, user, conv_id)
    last = db.scalar(select(Message).where(Message.conversation_id == c.id).order_by(Message.created_at.desc()))
    if not last:
        raise HTTPException(400, "Nothing to regenerate yet.")
    if last.role == "assistant":
        db.delete(last)
        db.commit()
    reply = await service.generate_reply(db, user, c, body.provider, body.model, body.language)
    return {"assistant_message": msg_out(reply)}


# ------------------------------------------------------------- long-term memory facts
class MemoryBody(BaseModel):
    text: str = Field(min_length=2, max_length=500)


@router.get("/memory")
def list_memory(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Memory).where(Memory.user_id == user.id).order_by(Memory.created_at))
    return [{"id": m.id, "text": m.text} for m in rows]


@router.post("/memory")
def add_memory(body: MemoryBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = Memory(user_id=user.id, text=body.text.strip())
    db.add(m)
    db.commit()
    return {"id": m.id, "text": m.text}


@router.delete("/memory/{mem_id}")
def delete_memory(mem_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    m = db.get(Memory, mem_id)
    if not m or m.user_id != user.id:
        raise HTTPException(404, "Not found.")
    db.delete(m)
    db.commit()
    return {"ok": True}
