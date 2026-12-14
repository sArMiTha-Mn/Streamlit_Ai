import { useEffect, useState } from "react";
import { api } from "../api";
import { toast } from "../toast";
import { Close } from "./icons";

export default function Settings({ user, providers, refreshProviders, prefs, setPrefs, languages, onClose, onUserChange }) {
  const [tab, setTab] = useState("keys");
  const [keys, setKeys] = useState({});
  const [busy, setBusy] = useState("");
  const [memory, setMemory] = useState([]);
  const [fact, setFact] = useState("");
  const [name, setName] = useState(user.name || "");

  useEffect(() => { api.memory().then(setMemory).catch(() => {}); }, []);

  async function saveKey(p) {
    setBusy(p);
    try {
      const r = await api.saveKey(p, keys[p] || "");
      toast(r.message, "ok");
      setKeys({ ...keys, [p]: "" });
      refreshProviders();
    } catch (e) { toast(e.message); }
    setBusy("");
  }
  async function removeKey(p) {
    try { await api.deleteKey(p); refreshProviders(); } catch (e) { toast(e.message); }
  }
  async function addFact(e) {
    e.preventDefault();
    try { const m = await api.addMemory(fact); setMemory([...memory, m]); setFact(""); } catch (err) { toast(err.message); }
  }
  async function saveName() {
    try { onUserChange(await api.updateMe({ name })); toast("Saved", "ok"); } catch (e) { toast(e.message); }
  }

  return (
    <div className="modal-wrap" onClick={onClose}>
      <div className="modal" role="dialog" aria-label="Settings" onClick={(e) => e.stopPropagation()}>
        <div className="drawer-head"><h3>Settings</h3><button className="icon-btn" onClick={onClose} aria-label="Close"><Close /></button></div>
        <div className="tabs small">
          {[["keys", "API keys"], ["voice", "Voice"], ["memory", "Memory"], ["look", "Appearance"], ["account", "Account"]].map(([id, l]) => (
            <button key={id} className={tab === id ? "on" : ""} onClick={() => setTab(id)}>{l}</button>
          ))}
        </div>
        <div className="modal-body">
          {tab === "keys" && (<>
            <p className="hint">Keys are sent to the Nova backend, checked, encrypted and stored there. They are never kept in your browser and never sent back.</p>
            {providers.filter((p) => p.needs_key).map((p) => (
              <div key={p.id} className="keyrow">
                <div><b>{p.label}</b>
                  <span className={`status ${p.configured ? "ok" : ""}`}>
                    {p.has_user_key ? "Your key is saved" : p.has_server_key ? "Using the server key" : "No key yet"}</span></div>
                <div className="row">
                  <input type="password" autoComplete="off" placeholder="Paste API key" value={keys[p.id] || ""}
                         onChange={(e) => setKeys({ ...keys, [p.id]: e.target.value })} />
                  <button className="btn small" disabled={!keys[p.id] || busy === p.id} onClick={() => saveKey(p.id)}>
                    {busy === p.id ? "Checking..." : "Save"}</button>
                  {p.has_user_key && <button className="btn small ghost" onClick={() => removeKey(p.id)}>Remove</button>}
                </div>
              </div>
            ))}
            <p className="hint">Ollama needs no key. Install it, run <code>ollama pull llama3.2</code>, then pick Ollama in the model selector.</p>
          </>)}
          {tab === "voice" && (<>
            <label>Language (replies, microphone and speech)
              <select value={prefs.language} onChange={(e) => { setPrefs({ ...prefs, language: e.target.value }); api.updateMe({ language: e.target.value }).catch(() => {}); }}>
                <option value="auto">Auto-detect</option>
                {languages.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
              </select></label>
            <label>Speech voice engine
              <select value={prefs.ttsEngine} onChange={(e) => setPrefs({ ...prefs, ttsEngine: e.target.value })}>
                <option value="edge">Free voices (edge-tts, many languages)</option>
                <option value="openai">OpenAI voice (needs an OpenAI key)</option>
              </select></label>
            <p className="hint">Microphone transcription uses Groq or OpenAI Whisper with the key you saved. The setting is STT_PROVIDER in the backend .env.</p>
          </>)}
          {tab === "memory" && (<>
            <p className="hint">Facts Nova should remember in every chat.</p>
            <form className="row" onSubmit={addFact}><input value={fact} onChange={(e) => setFact(e.target.value)} placeholder="For example: I am learning Java" />
              <button className="btn small" disabled={fact.trim().length < 2}>Remember</button></form>
            <ul className="facts">{memory.map((m) => (<li key={m.id}>{m.text}
              <button onClick={async () => { await api.deleteMemory(m.id); setMemory(memory.filter((x) => x.id !== m.id)); }}>Forget</button></li>))}</ul>
          </>)}
          {tab === "look" && (
            <label>Theme
              <select value={prefs.theme} onChange={(e) => setPrefs({ ...prefs, theme: e.target.value })}>
                <option value="system">Match my device</option><option value="light">Light</option><option value="dark">Dark</option>
              </select></label>
          )}
          {tab === "account" && (<>
            <label>Name<input value={name} onChange={(e) => setName(e.target.value)} /></label>
            <button className="btn small" onClick={saveName}>Save name</button>
            <p className="hint">Email: {user.email} (verified)<br />Phone: {user.phone} (verified)</p>
          </>)}
        </div>
      </div>
    </div>
  );
}
