import { useState } from "react";
import { api } from "../api";
import { toast } from "../toast";
import { Cap, Chat, Code, Edit, Gear, Image, Logout, Plus, Search, Star, Trash } from "./icons";

const MODES = [["chat", "Chat", Chat], ["code", "Code", Code], ["mentor", "Mentor", Cap], ["image", "Images", Image]];

export default function Sidebar({ user, mode, setMode, convs, convId, onSelect, onNew, onSearch, refreshConvs,
                                  onSettings, onLogout, open, onClose }) {
  const [renaming, setRenaming] = useState(null);
  const [title, setTitle] = useState("");

  async function rename(c) {
    if (title.trim() && title.trim() !== c.title) {
      try { await api.renameConversation(c.id, title.trim()); refreshConvs(); } catch (e) { toast(e.message); }
    }
    setRenaming(null);
  }
  async function remove(c) {
    if (!window.confirm(`Delete "${c.title}"?`)) return;
    try { await api.deleteConversation(c.id); if (c.id === convId) onNew(); refreshConvs(); } catch (e) { toast(e.message); }
  }
  return (
    <>
      {open && <div className="scrim" onClick={onClose} />}
      <aside className={`sidebar ${open ? "open" : ""}`}>
        <div className="brand"><Star size={20} /> Nova AI</div>
        <button className="new-chat" onClick={() => { onNew(); onClose(); }}><Plus size={16} /> New chat</button>
        <nav className="modes" aria-label="Modes">
          {MODES.map(([id, label, Icon]) => (
            <button key={id} className={mode === id ? "on" : ""} onClick={() => { setMode(id); onClose(); }}><Icon size={16} />{label}</button>
          ))}
        </nav>
        <div className="search"><Search size={14} /><input placeholder="Search chats" aria-label="Search conversations" onChange={(e) => onSearch(e.target.value)} /></div>
        <div className="history">
          {convs.length === 0 && <p className="empty-note">No chats yet. Start one and it will appear here.</p>}
          {convs.map((c) => (
            <div key={c.id} className={`conv ${c.id === convId ? "on" : ""}`}>
              {renaming === c.id ? (
                <input autoFocus value={title} onChange={(e) => setTitle(e.target.value)} onBlur={() => rename(c)}
                       onKeyDown={(e) => e.key === "Enter" && rename(c)} aria-label="Conversation title" />
              ) : (
                <button className="conv-title" onClick={() => { onSelect(c); onClose(); }} title={c.title}>
                  <span className={`dot ${c.mode}`} />{c.title}
                </button>
              )}
              <span className="conv-actions">
                <button onClick={() => { setRenaming(c.id); setTitle(c.title); }} aria-label="Rename"><Edit size={13} /></button>
                <button onClick={() => remove(c)} aria-label="Delete"><Trash size={13} /></button>
              </span>
            </div>
          ))}
        </div>
        <div className="side-foot">
          <div className="me"><span className="avatar-sm">{(user.name || user.email)[0].toUpperCase()}</span>
            <span className="me-name">{user.name || user.email}</span></div>
          <button onClick={onSettings} aria-label="Settings"><Gear size={17} /></button>
          <button onClick={onLogout} aria-label="Log out"><Logout size={17} /></button>
        </div>
      </aside>
    </>
  );
}
