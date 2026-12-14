import { useEffect, useState } from "react";
import { api, setToken } from "../api";
import { toast } from "../toast";
import { Star } from "./icons";

function useCountdown() {
  const [left, setLeft] = useState(0);
  useEffect(() => {
    if (left <= 0) return;
    const t = setTimeout(() => setLeft(left - 1), 1000);
    return () => clearTimeout(t);
  }, [left]);
  return [left, () => setLeft(60)];
}

export default function Auth({ onSignedIn }) {
  const [tab, setTab] = useState("login");
  return (
    <div className="auth">
      <div className="auth-art" aria-hidden="true">
        <Star size={46} />
        <h1>Nova AI</h1>
        <p>One assistant for questions, code, learning, documents, images and voice. In your language.</p>
      </div>
      <div className="auth-card">
        <div className="tabs">
          <button className={tab === "login" ? "on" : ""} onClick={() => setTab("login")}>Sign in</button>
          <button className={tab === "register" ? "on" : ""} onClick={() => setTab("register")}>Create account</button>
        </div>
        {tab === "login" ? <Login onSignedIn={onSignedIn} /> : <Register onSignedIn={onSignedIn} />}
      </div>
    </div>
  );
}

function Login({ onSignedIn }) {
  const [method, setMethod] = useState("email");
  const [identifier, setIdentifier] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [demoCode, setDemoCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [left, restart] = useCountdown();

  async function sendCode(e) {
    e?.preventDefault();
    setBusy(true);
    try {
      const result = await api.loginRequest({ method, identifier });
      setDemoCode(result.demo_code || "");
      setSent(true);
      restart();
      toast(result.demo_code ? "Demo OTP generated below." : "If this account exists, a code was sent.", "ok");
    } catch (err) { toast(err.message); }
    setBusy(false);
  }
  async function verify(e) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api.loginVerify({ method, identifier, code });
      setToken(r.token);
      onSignedIn(r.user);
    } catch (err) { toast(err.message); }
    setBusy(false);
  }
  return (
    <form onSubmit={sent ? verify : sendCode} className="stack">
      <div className="seg">
        <button type="button" className={method === "email" ? "on" : ""} onClick={() => { setMethod("email"); setSent(false); }}>Email</button>
        <button type="button" className={method === "phone" ? "on" : ""} onClick={() => { setMethod("phone"); setSent(false); }}>Phone</button>
      </div>
      <label>{method === "email" ? "Email address" : "Phone number"}
        <input value={identifier} onChange={(e) => setIdentifier(e.target.value)} disabled={sent}
               type={method === "email" ? "email" : "tel"} required
               placeholder={method === "email" ? "you@example.com" : "+919876543210"} />
      </label>
      {sent && demoCode && <p className="hint">Local demo OTP: <strong>{demoCode}</strong></p>}
      {sent && (
        <label>6-digit code
          <input value={code} onChange={(e) => setCode(e.target.value)} inputMode="numeric" maxLength={6}
                 autoFocus required autoComplete="one-time-code" />
        </label>
      )}
      <button className="btn primary" disabled={busy}>{sent ? "Verify and sign in" : "Send code"}</button>
      {sent && (
        <button type="button" className="btn ghost" disabled={left > 0 || busy} onClick={sendCode}>
          {left > 0 ? `Resend code in ${left}s` : "Resend code"}
        </button>
      )}
    </form>
  );
}

function Register({ onSignedIn }) {
  const [f, setF] = useState({ name: "", email: "", phone: "" });
  const [codes, setCodes] = useState({ email_code: "", phone_code: "" });
  const [demoCodes, setDemoCodes] = useState(null);
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [left, restart] = useCountdown();
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function start(e) {
    e?.preventDefault();
    setBusy(true);
    try {
      const result = await api.registerStart(f);
      setDemoCodes(result.demo_codes || null);
      setSent(true);
      restart();
      if (result.demo_codes) setCodes(result.demo_codes.email && result.demo_codes.phone ? { email_code: result.demo_codes.email, phone_code: result.demo_codes.phone } : { email_code: "", phone_code: "" });
      toast(result.demo_codes ? "Demo OTPs generated below." : "We sent a code to your email and another to your phone.", "ok");
    } catch (err) { toast(err.message); }
    setBusy(false);
  }
  async function verify(e) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api.registerVerify({ ...f, ...codes });
      setToken(r.token);
      onSignedIn(r.user);
    } catch (err) { toast(err.message); }
    setBusy(false);
  }
  return (
    <form onSubmit={sent ? verify : start} className="stack">
      <label>Your name
        <input value={f.name} onChange={set("name")} disabled={sent} placeholder="Priya" />
      </label>
      <label>Email address
        <input type="email" value={f.email} onChange={set("email")} disabled={sent} required placeholder="you@example.com" />
      </label>
      <label>Phone number (with country code)
        <input type="tel" value={f.phone} onChange={set("phone")} disabled={sent} required placeholder="+919876543210" />
      </label>
      {sent && demoCodes && <p className="hint">Local demo codes — Email: <strong>{demoCodes.email}</strong> · Phone: <strong>{demoCodes.phone}</strong></p>}
      {sent && (
        <>
          <label>Code from your email
            <input value={codes.email_code} onChange={(e) => setCodes({ ...codes, email_code: e.target.value })}
                   inputMode="numeric" maxLength={6} required autoFocus autoComplete="one-time-code" />
          </label>
          <label>Code from your phone
            <input value={codes.phone_code} onChange={(e) => setCodes({ ...codes, phone_code: e.target.value })}
                   inputMode="numeric" maxLength={6} required />
          </label>
        </>
      )}
      <button className="btn primary" disabled={busy}>{sent ? "Verify both and create account" : "Send verification codes"}</button>
      {sent && (
        <button type="button" className="btn ghost" disabled={left > 0 || busy} onClick={start}>
          {left > 0 ? `Resend codes in ${left}s` : "Resend codes"}
        </button>
      )}
      <p className="hint">Both your email and your phone must be verified. You can then sign in with either one.</p>
    </form>
  );
}
