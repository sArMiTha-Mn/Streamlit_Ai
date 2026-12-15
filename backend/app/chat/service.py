"""Conversation memory: build the model's input from database records."""

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..ai import manager, prompts
from ..config import settings
from ..database import utcnow
from ..documents import service as doc_service
from ..models import (
    Conversation,
    Document,
    MentorProgress,
    Memory,
    Message,
    User,
)


def trim_history(rows: list[Message], budget: int) -> list[dict]:
    """Keep the newest messages that fit in the budget."""

    kept = []
    used = 0

    for message in reversed(rows):
        if kept and used + len(message.content) > budget:
            break

        kept.append({
            "role": message.role,
            "content": message.content
        })
        used += len(message.content)

    return list(reversed(kept))


async def extract_memories(
    db: Session,
    user: User,
    provider: str,
    model: str | None,
    rows: list[Message],
):
    """Identify useful long-term facts from recent conversation messages."""

    recent = rows[-6:]

    if not recent:
        return

    conversation = [
        {
            "role": message.role,
            "content": message.content[:2000]
        }
        for message in recent
    ]

    system = """
You identify useful long-term facts about a user.

Remember only stable, useful information such as:
- Education and career goals
- Learning goals and skills
- Ongoing projects
- Communication preferences

Do not remember passwords, API keys, financial details,
health information, or other sensitive personal information.

Return ONLY valid JSON in this format:
{"memories": ["fact 1", "fact 2"]}

Return an empty list if there is nothing useful to remember.
Maximum 3 facts. Each fact must be under 200 characters.
"""

    try:
        result = await manager.ask(
            db,
            user,
            provider,
            model,
            system,
            conversation,
            temperature=0.1,
            max_tokens=300,
        )

        data = json.loads(result["text"])

        if not isinstance(data, dict):
            return

        facts = data.get("memories", [])

        if not isinstance(facts, list):
            return

        existing = {
            memory.text.casefold()
            for memory in db.scalars(
                select(Memory).where(Memory.user_id == user.id)
            )
        }

        for fact in facts[:3]:
            if isinstance(fact, str):
                fact = fact.strip()

                if (
                    2 <= len(fact) <= 200
                    and fact.casefold() not in existing
                ):
                    db.add(
                        Memory(
                            user_id=user.id,
                            text=fact,
                        )
                    )
                    existing.add(fact.casefold())

        db.commit()

    except Exception:
        db.rollback()


def mentor_level(db: Session, user: User, subject: str) -> str:
    """Get the user's current learning level for a subject."""

    progress = db.scalar(
        select(MentorProgress).where(
            MentorProgress.user_id == user.id,
            MentorProgress.subject == subject,
        )
    )

    return progress.level if progress else "beginner"


async def generate_reply(
    db: Session,
    user: User,
    conv: Conversation,
    provider: str,
    model: str | None,
    language: str,
) -> Message:
    """Generate and save an assistant response."""

    rows = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at)
        )
    )

    history = trim_history(
        rows,
        settings.context_char_budget,
    )

    memories = [
        memory.text
        for memory in db.scalars(
            select(Memory)
            .where(Memory.user_id == user.id)
            .order_by(Memory.created_at)
        )
    ]

    # Build document context.
    doc_context = ""

    ids = [
        item
        for item in (conv.document_ids or "").split(",")
        if item
    ]

    if ids:
        docs = list(
            db.scalars(
                select(Document).where(
                    Document.user_id == user.id,
                    Document.id.in_(ids),
                )
            )
        )

        last_question = next(
            (
                message.content
                for message in reversed(rows)
                if message.role == "user"
            ),
            "",
        )

        doc_context = doc_service.build_context(
            docs,
            last_question,
        )

    # Get mentor learning level.
    level = (
        mentor_level(db, user, conv.subject)
        if conv.mode == "mentor"
        else "beginner"
    )

    # Build system prompt.
    system = prompts.system_prompt(
        conv.mode,
        language,
        memories,
        conv.subject,
        level,
        doc_context,
    )

    # Generate AI response.
    result = await manager.ask(
        db,
        user,
        provider,
        model,
        system,
        history,
    )

    reply = Message(
        conversation_id=conv.id,
        user_id=user.id,
        role="assistant",
        content=result["text"],
        provider=result["provider"],
        model=result["model"],
        latency_ms=result["latency_ms"],
    )

    # Save assistant response.
    db.add(reply)
    conv.updated_at = utcnow()
    db.commit()
    db.refresh(reply)

    # Automatically extract useful long-term memories.
    all_messages = list(
        db.scalars(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at)
        )
    )

    await extract_memories(
        db,
        user,
        provider,
        model,
        all_messages,
    )

    return reply