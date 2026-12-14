"""Document upload, listing, summarising and Q&A."""
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..ai import manager
from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Document, User
from . import service

router = APIRouter(prefix="/documents", tags=["documents"])


def doc_out(d: Document) -> dict:
    return {"id": d.id, "filename": d.filename, "filetype": d.filetype, "char_count": d.char_count,
            "created_at": d.created_at.isoformat()}


def get_user_docs(db: Session, user: User, ids: list[str]) -> list[Document]:
    if not ids:
        return []
    docs = list(db.scalars(select(Document).where(Document.user_id == user.id, Document.id.in_(ids))))
    if len(docs) != len(set(ids)):
        raise HTTPException(404, "Document not found.")
    return docs


@router.post("/upload")
async def upload(files: list[UploadFile] = File(...), user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    if len(files) > 10:
        raise HTTPException(400, "Upload at most 10 files at once.")
    limit = settings.max_upload_mb * 1024 * 1024
    out = []
    for f in files:
        data = await f.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(413, f"{f.filename} is larger than {settings.max_upload_mb} MB.")
        name = (f.filename or "file").replace("\\", "/").split("/")[-1][:200]  # strip any path parts
        ext, text = service.extract_text(name, data)
        d = Document(user_id=user.id, filename=name, filetype=ext, char_count=len(text), text=text)
        db.add(d)
        db.commit()
        out.append(doc_out(d))
    return out


@router.get("")
def list_documents(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    docs = db.scalars(select(Document).where(Document.user_id == user.id).order_by(Document.created_at.desc()))
    return [doc_out(d) for d in docs]


@router.delete("/{doc_id}")
def delete_document(doc_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    d = get_user_docs(db, user, [doc_id])[0]
    db.delete(d)
    db.commit()
    return {"ok": True}


class AskBody(BaseModel):
    document_ids: list[str] = Field(min_length=1, max_length=10)
    task: str = "ask"          # ask | summarize | extract | explain
    question: str = ""
    provider: str
    model: str | None = None
    language: str = "auto"


TASKS = {
    "summarize": "Summarise the document(s) clearly: a 3-sentence overview, then the key points as bullets.",
    "extract": "Extract the important information: key facts, names, dates, numbers, decisions and action items, as a structured list.",
    "explain": "Explain the difficult concepts in the document(s) in simple words with an example for each.",
}


@router.post("/ask")
async def ask_documents(body: AskBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from ..ai.language import language_rule
    docs = get_user_docs(db, user, body.document_ids)
    instruction = TASKS.get(body.task) or body.question.strip()
    if not instruction:
        raise HTTPException(422, "Write a question first.")
    context = service.build_context(docs, body.question or instruction, budget=30000 if body.task != "ask" else 12000)
    system = ("You are Nova AI analysing the user's documents. Answer only from the excerpts below; if the answer "
              "is not there, say so. " + language_rule(body.language) + "\n\n" + context)
    result = await manager.ask(db, user, body.provider, body.model, system,
                               [{"role": "user", "content": instruction}], temperature=0.3, max_tokens=2048)
    return {"answer": result["text"], "provider": result["provider"], "model": result["model"]}
