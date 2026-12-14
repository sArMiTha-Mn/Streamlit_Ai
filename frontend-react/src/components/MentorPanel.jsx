import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api } from "../api";
import { toast } from "../toast";
import { Close } from "./icons";

const md = (t) => <div className="md"><ReactMarkdown remarkPlugins={[remarkGfm]}>{t}</ReactMarkdown></div>;

export default function MentorPanel({ subject, selection, language, onClose }) {
  const [progress, setProgress] = useState([]);
  const [lesson, setLesson] = useState("");
  const [topic, setTopic] = useState("");
  const [task, setTask] = useState(null);
  const [answer, setAnswer] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState("");
  const ai = { provider: selection.provider, model: selection.model, language };
  const mine = progress.find((p) => p.subject === subject);

  const load = () => api.mentorProgress().then(setProgress).catch(() => {});
  useEffect(() => { load(); }, []);

  async function run(name, fn) {
    setBusy(name);
    try { await fn(); } catch (e) { toast(e.message); }
    setBusy("");
  }
  const getLesson = () => run("lesson", async () => setLesson((await api.mentorLesson({ ...ai, subject, topic })).lesson));
  const getTask = (fresh) => run("task", async () => { setTask(await api.mentorTask({ ...ai, subject, new: fresh })); setResult(null); setAnswer(""); });
  const hint = () => run("hint", async () => setTask(await api.mentorHint(task.id)));
  const submit = () => run("submit", async () => {
    const r = await api.mentorSubmit(task.id, { ...ai, answer });
    setTask(r.task); setResult(r); load();
  });

  return (
    <div className="drawer" role="dialog" aria-label="Mentor practice">
      <div className="drawer-head"><h3>{subject}</h3><button className="icon-btn" onClick={onClose} aria-label="Close"><Close /></button></div>
      <div className="drawer-body">
        <div className="stats">
          <div><b>{mine?.level || "beginner"}</b><span>level</span></div>
          <div><b>{mine?.xp || 0}</b><span>XP</span></div>
          <div><b>{mine?.tasks_done || 0}</b><span>tasks done</span></div>
        </div>
        <h4>Lesson</h4>
        <div className="row">
          <input value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="Topic (optional)" />
          <button className="btn small" disabled={!!busy} onClick={getLesson}>{busy === "lesson" ? "Writing..." : "Teach me"}</button>
        </div>
        {lesson && md(lesson)}
        <h4>Practice</h4>
        <div className="row">
          <button className="btn small" disabled={!!busy} onClick={() => getTask(false)}>{busy === "task" ? "Preparing..." : "Today's task"}</button>
          <button className="btn small ghost" disabled={!!busy} onClick={() => getTask(true)}>New task</button>
        </div>
        {task && (
          <div className="task">
            <h5>{task.title}</h5>
            {md(task.description)}
            {task.revealed_hints.map((h, i) => <p key={i} className="hintbox">Hint {i + 1}: {h}</p>)}
            {task.status !== "done" && (<>
              <textarea rows={6} value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Write your answer or code here" />
              <div className="row">
                <button className="btn small" disabled={!!busy || !answer.trim()} onClick={submit}>{busy === "submit" ? "Checking..." : "Check my answer"}</button>
                <button className="btn small ghost" disabled={!!busy || task.hints_used >= task.hints_available} onClick={hint}>
                  Hint ({task.hints_available - task.hints_used} left)</button>
              </div></>)}
            {result && (<div className={`result ${result.correct ? "good" : "try"}`}>
              <b>{result.correct ? "Correct" : "Not yet"} · {result.score}/100</b>{md(result.feedback)}</div>)}
          </div>
        )}
      </div>
    </div>
  );
}
