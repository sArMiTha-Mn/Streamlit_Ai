import { useCallback, useEffect, useRef, useState } from "react";
import { api, hasToken, setToken, setUnauthorizedHandler } from "./api";
import Auth from "./components/Auth";
import ChatView from "./components/ChatView";
import ImageStudio from "./components/ImageStudio";
import Settings from "./components/Settings";
import Sidebar from "./components/Sidebar";
import { ToastHost, toast } from "./toast";

const load = (k, d) => { try { return { ...d, ...JSON.parse(localStorage.getItem(k)) }; } catch { return d; } };

export default function App() {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(!hasToken());
  const [providers, setProviders] = useState([]);
  const [languages, setLanguages] = useState([]);
  const [selection, setSelectionState] = useState(load("nova_sel", { provider: "openai", model: "" }));
  const [prefs, setPrefsState] = useState(load("nova_prefs", { language: "auto", voiceChat: false, muted: false, ttsEngine: "edge", theme: "system" }));
  const [mode, setMode] = useState("chat");
  const [convs, setConvs] = useState([]);
  const [convId, setConvId] = useState(null);
  const [subject, setSubject] = useState("");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const searchTimer = useRef();
  const query = useRef("");

  const setSelection = (s) => { setSelectionState(s); localStorage.setItem("nova_sel", JSON.stringify(s)); };
  const setPrefs = (p) => { setPrefsState(p); localStorage.setItem("nova_prefs", JSON.stringify(p)); };

  useEffect(() => {  // theme
    const root = document.documentElement;
    if (prefs.theme === "system") root.removeAttribute("data-theme"); else root.setAttribute("data-theme", prefs.theme);
  }, [prefs.theme]);

  const signOut = useCallback(() => { setUser(null); setConvs([]); setConvId(null); }, []);
  useEffect(() => { setUnauthorizedHandler(() => { signOut(); toast("Your session ended. Please sign in again."); }); }, [signOut]);

  useEffect(() => {  // restore session
    if (!hasToken()) return;
    api.me().then(setUser).catch(() => {}).finally(() => setReady(true));
  }, []);

  const refreshProviders = useCallback(() => api.providers().then((p) => {
    setProviders(p);
    setSelectionState((s) => {
      const cur = p.find((x) => x.id === s.provider) || p[0];
      return { provider: cur.id, model: s.model && s.provider === cur.id ? s.model : cur.default_model };
    });
  }).catch((e) => toast(e.message)), []);

  const refreshConvs = useCallback(() => api.conversations(query.current).then(setConvs).catch(() => {}), []);

  useEffect(() => {
    if (!user) return;
    refreshProviders(); refreshConvs();
    api.voiceLanguages().then(setLanguages).catch(() => {});
    if (user.language && prefs.language === "auto") setPrefs({ ...prefs, language: user.language });
  }, [user]);

  function search(q) {
    query.current = q;
    clearTimeout(searchTimer.current);
    searchTimer.current = setTimeout(refreshConvs, 250);
  }
  const newChat = () => { setConvId(null); if (mode === "image") setMode("chat"); };
  const selectConv = (c) => { setMode(c.mode); setConvId(c.id); };
  const changeMode = (m) => { setMode(m); setConvId(null); };

  async function logout() {
    try { await api.logout(); } catch { /* ignore */ }
    setToken(""); signOut();
  }

  if (!ready) return <div className="boot" />;
  return (
    <>
      <ToastHost />
      {!user ? <Auth onSignedIn={setUser} /> : (
        <div className="app">
          <Sidebar user={user} mode={mode} setMode={changeMode} convs={convs} convId={convId} onSelect={selectConv}
                   onNew={newChat} onSearch={search} refreshConvs={refreshConvs} onSettings={() => setSettingsOpen(true)}
                   onLogout={logout} open={menuOpen} onClose={() => setMenuOpen(false)} />
          <main>
            {mode === "image"
              ? <ImageStudio providers={providers} onOpenSettings={() => setSettingsOpen(true)} onMenu={() => setMenuOpen(true)} />
              : <ChatView key={mode} mode={mode} convId={convId} setConvId={setConvId} subject={subject} setSubject={setSubject}
                          selection={selection} setSelection={setSelection} providers={providers} prefs={prefs} setPrefs={setPrefs}
                          languages={languages} refreshConvs={refreshConvs} onOpenSettings={() => setSettingsOpen(true)}
                          onMenu={() => setMenuOpen(true)} />}
          </main>
          {settingsOpen && <Settings user={user} providers={providers} refreshProviders={refreshProviders} prefs={prefs}
                                     setPrefs={setPrefs} languages={languages} onClose={() => setSettingsOpen(false)} onUserChange={setUser} />}
        </div>
      )}
    </>
  );
}
