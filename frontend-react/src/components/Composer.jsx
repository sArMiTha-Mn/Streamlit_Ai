import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { toast } from "../toast";
import { Recorder, stopSpeaking } from "../voice";
import { Clip, Mic, Send, Stop, Close, File } from "./icons";

export default function Composer({ onSend, busy, docs, onDocsChange, voiceLang, voiceChat, placeholder, onDocRemove }) {
  const [text, setText] = useState("");
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [uploading, setUploading] = useState(false);
  const rec = useRef(null);
  const fileRef = useRef(null);
  const area = useRef(null);

  useEffect(() => {  // grow the textarea with its content
    if (!area.current) return;
    area.current.style.height = "auto";
    area.current.style.height = Math.min(area.current.scrollHeight, 200) + "px";
  }, [text]);

  function submit() {
    const t = text.trim();
    if (!t || busy) return;
    setText("");
    onSend(t);
  }
  async function pickFiles(e) {
    const files = e.target.files;
    if (!files.length) return;
    setUploading(true);
    try {
      const added = await api.uploadDocs(files);
      onDocsChange(added);
      toast(`${added.length} file(s) ready. Ask me about them.`, "ok");
    } catch (err) { toast(err.message); }
    setUploading(false);
    e.target.value = "";
  }
  async function toggleMic() {
    stopSpeaking();  // pressing the mic also interrupts any spoken answer
    if (!recording) {
      try {
        rec.current = new Recorder();
        await rec.current.start();
        setRecording(true);
      } catch { toast("Microphone is blocked. Allow it in your browser's address bar."); }
      return;
    }
    setRecording(false);
    setTranscribing(true);
    try {
      const blob = await rec.current.stop();
      const r = await api.transcribe(blob, voiceLang);
      if (!r.text) toast("I could not hear anything. Try again closer to the microphone.");
      else if (voiceChat) onSend(r.text, { fromVoice: true });
      else setText((t) => (t ? t + " " : "") + r.text);
    } catch (err) { toast(err.message); }
    setTranscribing(false);
  }
  return (
    <div className="composer">
      {docs.length > 0 && (
        <div className="doc-chips">
          {docs.map((d) => (
            <span key={d.id} className="chip"><File size={13} />{d.filename}
              <button aria-label={`Remove ${d.filename}`} onClick={() => onDocRemove(d)}><Close size={12} /></button></span>
          ))}
        </div>
      )}
      <div className="composer-row">
        <input ref={fileRef} type="file" hidden multiple accept=".pdf,.docx,.txt,.md,.csv" onChange={pickFiles} />
        <button className="icon-btn" onClick={() => fileRef.current.click()} disabled={uploading} aria-label="Attach documents (PDF, DOCX, TXT, MD, CSV)">
          <Clip />
        </button>
        <textarea ref={area} rows={1} value={text} placeholder={uploading ? "Uploading..." : placeholder}
                  onChange={(e) => setText(e.target.value)}
                  onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }} />
        <button className={`icon-btn mic ${recording ? "live" : ""}`} onClick={toggleMic} disabled={transcribing}
                aria-label={recording ? "Stop recording" : "Start voice input"}>
          {recording ? <Stop size={16} /> : <Mic />}
        </button>
        <button className="send" onClick={submit} disabled={busy || !text.trim()} aria-label="Send message"><Send size={18} /></button>
      </div>
      {(recording || transcribing) && <div className="voice-state">{recording ? "Listening... tap the square to finish" : "Turning your speech into text..."}</div>}
    </div>
  );
}
