"""AI Mentor: lessons, practice tasks, hints, answer checking, progress and adaptive difficulty.
(Free-form mentor conversation uses the normal chat endpoints with mode='mentor'.)"""
import json
import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..ai import manager
from ..ai.language import language_rule
from ..database import get_db, utcnow
from ..deps import get_current_user
from ..models import MentorProgress, MentorTask, User

router = APIRouter(prefix="/mentor", tags=["mentor"])

SUBJECTS = ["Java", "Python", "Data Structures and Algorithms", "Web Development", "Artificial Intelligence",
            "Machine Learning", "English Speaking", "Interview Preparation"]
LEVELS = ["beginner", "intermediate", "advanced"]


def extract_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise HTTPException(502, "The AI did not return the expected format. Please try again.")
    try:
        return json.loads(m.group(0))
    except ValueError:
        raise HTTPException(502, "The AI did not return the expected format. Please try again.")


def check_subject(subject: str):
    if subject not in SUBJECTS:
        raise HTTPException(422, "Unknown subject.")


def get_progress(db: Session, user: User, subject: str) -> MentorProgress:
    p = db.scalar(select(MentorProgress).where(MentorProgress.user_id == user.id, MentorProgress.subject == subject))
    if not p:
        p = MentorProgress(user_id=user.id, subject=subject)
        db.add(p)
        db.commit()
    return p


def progress_out(p: MentorProgress) -> dict:
    scores = [int(s) for s in p.recent_scores.split(",") if s]
    return {"subject": p.subject, "level": p.level, "xp": p.xp, "tasks_done": p.tasks_done, "recent_scores": scores}


def task_out(t: MentorTask) -> dict:  # note: the rubric is never included
    hints = json.loads(t.hints or "[]")
    return {"id": t.id, "subject": t.subject, "level": t.level, "title": t.title, "description": t.description,
            "hints_available": len(hints), "hints_used": t.hints_used, "status": t.status, "score": t.score,
            "feedback": t.feedback, "revealed_hints": hints[:t.hints_used]}


@router.get("/subjects")
def subjects():
    return {"subjects": SUBJECTS, "levels": LEVELS}


@router.get("/progress")
def progress(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(MentorProgress).where(MentorProgress.user_id == user.id))
    return [progress_out(p) for p in rows]


class AIChoice(BaseModel):
    provider: str
    model: str | None = None
    language: str = "auto"


class LessonBody(AIChoice):
    subject: str
    topic: str = ""


@router.post("/lesson")
async def lesson(body: LessonBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_subject(body.subject)
    p = get_progress(db, user, body.subject)
    system = (f"You are Nova Mentor teaching {body.subject} to a {p.level} learner. Teach step by step in simple words "
              "with a small example, then end with ONE question that checks understanding (do not answer it). "
              + language_rule(body.language))
    topic = body.topic.strip() or f"the next most useful topic for a {p.level} learner"
    r = await manager.ask(db, user, body.provider, body.model, system,
                          [{"role": "user", "content": f"Teach me: {topic}"}], temperature=0.5)
    return {"lesson": r["text"], "level": p.level}


class TaskBody(AIChoice):
    subject: str
    new: bool = False   # True = always generate a fresh task, False = today's daily task


@router.post("/tasks")
async def create_task(body: TaskBody, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    check_subject(body.subject)
    p = get_progress(db, user, body.subject)
    if not body.new:  # daily practice: reuse today's open task
        today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        t = db.scalar(select(MentorTask).where(MentorTask.user_id == user.id, MentorTask.subject == body.subject,
                                               MentorTask.status == "open", MentorTask.created_at >= today))
        if t:
            return task_out(t)
    system = ("You write practice tasks for learners. Return ONLY a JSON object with keys: "
              '"title" (short), "description" (the task, clear, no solution), "hints" (list of 3 hints, from gentle to strong, '
              'none reveals the full answer), "rubric" (private notes: what a correct answer must contain). '
              + language_rule(body.language))
    r = await manager.ask(db, user, body.provider, body.model, system,
                          [{"role": "user", "content":
                            f"Subject: {body.subject}. Level: {p.level}. Create one practice task. "
                            "For programming subjects make it a small coding exercise; for English Speaking give a speaking/writing "
                            "prompt; for Interview Preparation give one interview question."}],
                          temperature=0.8)
    data = extract_json(r["text"])
    t = MentorTask(user_id=user.id, subject=body.subject, level=p.level,
                   title=str(data.get("title", "Practice task"))[:200],
                   description=str(data.get("description", "")),
                   hints=json.dumps([str(h) for h in data.get("hints", [])][:5]),
                   rubric=str(data.get("rubric", "")))
    if not t.description:
        raise HTTPException(502, "The AI did not write a task. Please try again.")
    db.add(t)
    db.commit()
    return task_out(t)


def _own_task(db: Session, user: User, task_id: str) -> MentorTask:
    t = db.get(MentorTask, task_id)
    if not t or t.user_id != user.id:
        raise HTTPException(404, "Task not found.")
    return t


@router.get("/tasks")
def list_tasks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(MentorTask).where(MentorTask.user_id == user.id)
                      .order_by(MentorTask.created_at.desc()).limit(30))
    return [task_out(t) for t in rows]


@router.post("/tasks/{task_id}/hint")
def hint(task_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    t = _own_task(db, user, task_id)
    if t.hints_used >= len(json.loads(t.hints or "[]")):
        raise HTTPException(400, "No more hints. Try your best answer, you will get feedback.")
    t.hints_used += 1
    db.commit()
    return task_out(t)


class SubmitBody(AIChoice):
    answer: str = Field(min_length=1, max_length=20000)


def adjust_level(p: MentorProgress, score: int):
    scores = [int(s) for s in p.recent_scores.split(",") if s] + [score]
    scores = scores[-5:]
    p.recent_scores = ",".join(str(s) for s in scores)
    idx = LEVELS.index(p.level) if p.level in LEVELS else 0
    if len(scores) >= 3:
        avg = sum(scores[-3:]) / 3
        if avg >= 80 and idx < 2:
            p.level, p.recent_scores = LEVELS[idx + 1], ""
        elif avg <= 40 and idx > 0:
            p.level, p.recent_scores = LEVELS[idx - 1], ""


@router.post("/tasks/{task_id}/submit")
async def submit(task_id: str, body: SubmitBody, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    t = _own_task(db, user, task_id)
    system = ("You are a kind but honest teacher checking a learner's answer. Return ONLY JSON with keys: "
              '"correct" (true/false), "score" (0-100), "feedback" (what is good), "mistakes" (list of mistakes, each '
              'explained: why it is wrong and how to think about it), "next_step" (one hint to improve, not the full solution). '
              "Do not simply give the complete answer. " + language_rule(body.language))
    prompt = (f"Task: {t.title}\n{t.description}\n\nPrivate rubric: {t.rubric}\n\nLearner's answer:\n{body.answer}")
    r = await manager.ask(db, user, body.provider, body.model, system,
                          [{"role": "user", "content": prompt}], temperature=0.2)
    data = extract_json(r["text"])
    try:
        score = max(0, min(100, int(data.get("score", 0))))
    except (TypeError, ValueError):
        score = 0
    score = max(0, score - 5 * t.hints_used) if data.get("correct") else score  # small cost for hints
    mistakes = data.get("mistakes") or []
    feedback = str(data.get("feedback", ""))
    if mistakes:
        feedback += "\n\n**Mistakes explained**\n" + "\n".join(f"- {m}" for m in mistakes)
    if data.get("next_step"):
        feedback += f"\n\n**Next step:** {data['next_step']}"
    first_time = t.status != "done"
    t.score, t.feedback = score, feedback
    p = get_progress(db, user, t.subject)
    if first_time and (data.get("correct") or score >= 60):
        t.status = "done"
        p.tasks_done += 1
        p.xp += max(5, score // 2)
        adjust_level(p, score)
    elif first_time:
        adjust_level(p, score)
    db.commit()
    return {"task": task_out(t), "correct": bool(data.get("correct")), "score": score,
            "feedback": feedback, "progress": progress_out(p)}
