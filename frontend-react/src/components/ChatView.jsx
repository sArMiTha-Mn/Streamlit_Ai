import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { toast } from "../toast";
import { playBlob, stopSpeaking } from "../voice";
import Composer from "./Composer";
import Message from "./Message";
import ModelSelector from "./ModelSelector";
import MentorPanel from "./MentorPanel";
import { Menu, Mic, Mute, Speaker, Trash } from "./icons";

const SUGGESTIONS = {
  chat: ["Explain artificial intelligence in simple words", "What is a vector database?", "Enakku Java basics explain pannunga", "Help me plan a small project"],
  code: ["Write a Python program that reads a CSV and prints averages", "Explain what a pointer is in C", "Create a REST API project structure in Go", "Convert a Java for-loop to Python"],
  mentor: ["Teach me variables and data types", "Give me a beginner exercise", "Explain recursion step by step", "Quiz me on what we covered"],
};
const TITLES = { chat: "What can I help with?", code: "What are we building?", mentor: "What do you want to learn?" };

function speakable(md) {  // remove code blocks and markdown symbols before reading aloud
  return md.replace(/```[\s\S]*?```/g, " (code shown on screen) ").replace(/[#*_`>|~-]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 3000);
}

export default function ChatView({ mode, convId, setConvId, subject, setSubject, selection, setSelection, providers, prefs,
                                   setPrefs, languages, refreshConvs, onOpenSettings, onMenu }) {
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);
  const [docs, setDocs] = useState([]);
  const [speakingId, setSpeakingId] = useState(null);
  const [code, setCode] = useState({ action: "generate", language: "Python", target: "Java" });
  const [codeOpts, setCodeOpts] = useState({ languages: ["Python"], actions: ["generate"] });
  const [subjects, setSubjects] = useState([]);
  const [practice, setPractice] = useState(false);
  const bottom = useRef(null);
  const skipLoad = useRef(false);

  useEffect(() => { if (mode === "code") api.codeOptions().then(setCodeOpts).catch(() => {}); }, [mode]);
  useEffect(() => { if (mode === "mentor") api.mentorSubjects().then((r) => { setSubjects(r.subjects); if (!subject) setSubject(r.subjects[0]); }).catch(() => {}); }, [mode]);

  // load the conversation (and its attached documents) whenever the selection changes
  useEffect(() => {
    stopSpeaking();
    if (!convId) { setMessages([]); setDocs([]); return; }
    if (skipLoad.current) { skipLoad.current = false; return; }
    (async () => {
      try {
        const [r, all] = await Promise.all([api.messages(convId), api.documents()]);
        setMessages(r.messages);
        setDocs(all.filter((d) => r.conversation.document_ids.includes(d.id)));
        if (r.conversation.mode === "mentor") setSubject(r.conversation.subject);
      } catch (e) { toast(e.message); }
    })();
  }, [convId]);

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, busy]);

  const language = prefs.language;

  async function speak(m) {
    if (speakingId === m.id) { stopSpeaking(); return; }
    try {
      setSpeakingId(m.id);
      const blob = await api.speak({ text: speakable(m.content), language, engine: prefs.ttsEngine });
      await playBlob(blob, () => setSpeakingId(null));
    } catch (e) { setSpeakingId(null); toast(e.message); }
  }

  async function ensureConversation() {
    if (convId) return convId;
    const c = await api.createConversation({ mode, subject: mode === "mentor" ? subject : "" });
    skipLoad.current = true;
    setConvId(c.id);
    return c.id;
  }

  async function send(text, opts = {}) {
    setBusy(true);
    const temp = { id: "tmp" + Date.now(), role: "user", content: text };
    setMessages((m) => [...m, temp]);
    try {
      const id = await ensureConversation();
      const body = { content: text, provider: selection.provider, model: selection.model, language,
                     document_ids: docs.map((d) => d.id) };
      if (mode === "code") Object.assign(body, { code_action: code.action, code_language: code.language,
                                                 target_language: code.target });
      const r = await api.send(id, body);
      setMessages((m) => [...m.filter((x) => x.id !== temp.id), r.user_message, r.assistant_message]);
      refreshConvs();
      if (prefs.voiceChat && !prefs.muted && (opts.fromVoice || prefs.voiceChat)) speak(r.assistant_message);
    } catch (e) {
      toast(e.message);
      setMessages((m) => m.map((x) => (x.id === temp.id ? { ...x, failed: true } : x)));
    }
    setBusy(false);
  }

  async function regenerate() {
    if (!convId) return;
    setBusy(true);
    try {
      const r = await api.regenerate(convId, { provider: selection.provider, model: selection.model, language });
      setMessages((m) => [...(m[m.length - 1]?.role === "assistant" ? m.slice(0, -1) : m), r.assistant_message]);
    } catch (e) { toast(e.message); }
    setBusy(false);
  }

  async function clearChat() {
    if (!convId || !window.confirm("Remove all messages in this chat?")) return;
    try { await api.clear(convId); setMessages([]); } catch (e) { toast(e.message); }
  }

  async function removeDoc(d) {
    try { await api.deleteDocument(d.id); setDocs((x) => x.filter((y) => y.id !== d.id)); } catch (e) { toast(e.message); }
  }

  const last = messages[messages.length - 1];
  const failed = last?.failed;
  const docPrompts = [["Summarise", "Summarise the attached document(s): overview first, then key points."],
                      ["Key information", "Extract the important information: facts, names, dates, numbers and action items."],
                      ["Explain difficult parts", "Explain the difficult concepts in the attached document(s) in simple words."]];

  return (
    <section className="chat">
      <header className="topbar">
        <button className="icon-btn only-mobile" onClick={onMenu} aria-label="Open menu"><Menu /></button>
        <ModelSelector providers={providers} value={selection} onChange={setSelection} onOpenSettings={onOpenSettings} />
        <div className="grow" />
        <select className="lang" aria-label="Language" value={prefs.language} onChange={(e) => setPrefs({ ...prefs, language: e.target.value })}>
          <option value="auto">Language: auto-detect</option>
          {languages.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
        </select>
        <button className={`icon-btn ${prefs.voiceChat ? "active" : ""}`} aria-pressed={prefs.voiceChat}
                onClick={() => setPrefs({ ...prefs, voiceChat: !prefs.voiceChat })}
                title="Voice conversation: speak your question, hear the answer"><Mic size={17} /></button>
        <button className="icon-btn" onClick={() => { const m = !prefs.muted; setPrefs({ ...prefs, muted: m }); if (m) stopSpeaking(); }}
                aria-label={prefs.muted ? "Unmute voice" : "Mute voice"} title={prefs.muted ? "Unmute voice" : "Mute voice"}>
          {prefs.muted ? <Mute size={17} /> : <Speaker size={17} />}
        </button>
        <button className="icon-btn" onClick={clearChat} disabled={!messages.length} aria-label="Clear chat"><Trash size={17} /></button>
      </header>

      {mode === "code" && (
        <div className="toolbar">
          <select value={code.action} onChange={(e) => setCode({ ...code, action: e.target.value })} aria-label="Code action">
            {codeOpts.actions.map((a) => <option key={a} value={a}>{a[0].toUpperCase() + a.slice(1)}</option>)}
          </select>
          <select value={code.language} onChange={(e) => setCode({ ...code, language: e.target.value })} aria-label="Programming language">
            {codeOpts.languages.map((l) => <option key={l}>{l}</option>)}
          </select>
          {code.action === "convert" && (<>
            <span className="muted">to</span>
            <select value={code.target} onChange={(e) => setCode({ ...code, target: e.target.value })} aria-label="Target language">
              {codeOpts.languages.map((l) => <option key={l}>{l}</option>)}
            </select></>)}
        </div>
      )}
      {mode === "mentor" && (
        <div className="toolbar">
          <select value={subject} disabled={!!convId} onChange={(e) => setSubject(e.target.value)} aria-label="Subject">
            {subjects.map((s) => <option key={s}>{s}</option>)}
          </select>
          <button className="btn small" onClick={() => setPractice(true)}>Practice and progress</button>
        </div>
      )}

      <div className="scroll">
        {messages.length === 0 ? (
          <div className="empty">
            <h2>{TITLES[mode]}</h2>
            <div className="suggest">
              {SUGGESTIONS[mode].map((s) => <button key={s} onClick={() => send(s)}>{s}</button>)}
            </div>
          </div>
        ) : (
          <div className="thread">
            {messages.map((m, i) => (
              <Message key={m.id} m={m} isLast={i === messages.length - 1 && m.role === "assistant"}
                       onRegenerate={regenerate} onSpeak={speak} speakingId={speakingId} />
            ))}
            {busy && <div className="msg assistant"><div className="avatar">N</div><div className="typing" aria-label="Nova is thinking"><i /><i /><i /></div></div>}
            {failed && !busy && <div className="retry">That message did not get an answer. <button className="btn small" onClick={regenerate}>Try again</button></div>}
            <div ref={bottom} />
          </div>
        )}
      </div>

      {docs.length > 0 && !busy && (
        <div className="quick">
          {docPrompts.map(([label, p]) => <button key={label} className="chip" onClick={() => send(p)}>{label}</button>)}
        </div>
      )}
      <Composer onSend={send} busy={busy} docs={docs} onDocsChange={(a) => setDocs((d) => [...d, ...a])} onDocRemove={removeDoc}
                voiceLang={language} voiceChat={prefs.voiceChat}
                placeholder={mode === "code" ? "Paste code or describe what you need..." : mode === "mentor" ? "Answer, or ask your mentor anything..." : "Message Nova"} />
      {practice && <MentorPanel subject={subject} selection={selection} language={language} onClose={() => setPractice(false)} />}
    </section>
  );
}
