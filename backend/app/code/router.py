"""Stateless code assistant (used by the Streamlit workspace; React uses chat mode='code')."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from ..ai import manager, prompts
from ..database import get_db
from ..deps import get_current_user
from ..models import User

router = APIRouter(prefix="/code", tags=["code"])

LANGUAGES = ["Python", "Java", "C", "C++", "JavaScript", "TypeScript", "HTML", "CSS", "SQL", "PHP", "Dart",
             "Go", "Rust", "Kotlin", "Swift", "C#", "Ruby", "Bash"]


@router.get("/options")
def options():
    return {"languages": LANGUAGES, "actions": list(prompts.CODE_ACTIONS)}


class AssistBody(BaseModel):
    action: str
    language: str = "Python"
    target_language: str = ""
    content: str = Field(min_length=1, max_length=20000)
    provider: str
    model: str | None = None
    language_reply: str = "auto"


@router.post("/assist")
async def assist(body: AssistBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prompt = prompts.build_code_prompt(body.action, body.language, body.target_language, body.content)
    system = prompts.system_prompt("code", body.language_reply, [])
    result = await manager.ask(db, user, body.provider, body.model, system, [{"role": "user", "content": prompt}],
                               temperature=0.3, max_tokens=3000)
    return {"answer": result["text"], "provider": result["provider"], "model": result["model"]}
