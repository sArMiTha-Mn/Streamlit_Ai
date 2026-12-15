"""Nova AI Workspace (Streamlit). Runs on port 8501 and talks to the FastAPI backend on port 8000."""
import pandas as pd
import streamlit as st
from api import ApiError, get, post, call

st.set_page_config(page_title="Nova AI Workspace", page_icon="✦", layout="wide")

# Same look as the React app: ink sidebar, violet accent.
st.markdown("""
<style>
[data-testid="stSidebar"] { background: #0E1124; }
[data-testid="stSidebar"] * { color: #D6DAF0 !important; }
.stButton > button[kind="primary"] { background: #5B4DF5; border: 0; }
h1, h2, h3 { letter-spacing: -.01em; }
</style>""", unsafe_allow_html=True)


def guard(fn, *a, **k):
    """Run an API call and show a friendly error instead of a crash."""
    try:
        return fn(*a, **k)
    except ApiError as e:
        st.error(str(e))
        return None


# ------------------------------------------------------------------ sign in
def login_screen():
    st.title("✦ Nova AI Workspace")
    st.caption("Sign in with the same account you use in the React app. New here? Create your account in the React app first (it verifies your email and phone).")

method = st.radio("Sign in with", ["email", "phone"], horizontal=True)

ident = st.text_input("Email address" if method == "email" else "Phone number (+919876543210)")

if st.button("Send login OTP"):
    r = guard(post, "/auth/login/request", {
        "method": method,
        "identifier": ident
    })

    if r:
        # Keep your existing code here
        st.session_state["otp_sent"] = (method, ident)
        if r.get("demo_code"):
            st.success(f"Your Demo OTP is: {r['demo_code']}")
        else:
            st.warning(r["message"])
        code = st.text_input("6-digit code", max_chars=6)
        if st.button("Verify and sign in", type="primary", disabled=len(code) != 6):
            r = guard(post, "/auth/login/verify", {"method": method, "identifier": ident, "code": code})
            if r:
                st.session_state["token"], st.session_state["user"] = r["token"], r["user"]
                st.session_state.pop("otp_sent", None)
                st.rerun()


if "token" not in st.session_state:
    login_screen()
    st.stop()

user = st.session_state["user"]
providers = guard(get, "/ai/providers") or []
if "token" not in st.session_state:
    st.rerun()

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("### ✦ Nova AI")
    st.caption(user.get("name") or user["email"])
    page = st.radio("Workspace", ["Dashboard", "Document workspace", "Model lab", "Code tools", "Chat history"])
    labels = {p["id"]: p["label"] for p in providers}
    provider = st.selectbox("AI provider", [p["id"] for p in providers], format_func=lambda i: labels[i] + ("" if next(p for p in providers if p["id"] == i)["configured"] else " (key needed)"))
    current = next((p for p in providers if p["id"] == provider), None)
    model = st.selectbox("Model", current["models"] if current else [])
    langs = {"auto": "Auto-detect"} | {l["code"]: l["name"] for l in (guard(get, "/voice/languages") or [])}
    reply_lang = st.selectbox("Reply language", list(langs), format_func=lambda c: langs[c])
    if current and not current["configured"]:
        st.warning("No key for this provider yet. Add it in the React app: Settings, API keys.")
    if st.button("Log out"):
        guard(post, "/auth/logout")
        st.session_state.clear()
        st.rerun()

ai = {"provider": provider, "model": model}

# ------------------------------------------------------------------ pages
if page == "Dashboard":
    st.title("AI analytics")
    s = guard(get, "/analytics/summary")
    if s:
        t = s["totals"]
        cols = st.columns(4)
        for col, (k, label) in zip(cols, [("conversations", "Conversations"), ("messages", "Messages"), ("documents", "Documents"), ("images", "Images")]):
            col.metric(label, t[k])
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Messages, last 14 days")
            if s["messages_per_day"]:
                st.bar_chart(pd.Series(s["messages_per_day"], name="messages"))
            else:
                st.info("No messages yet. Chat in the React app and come back.")
        with c2:
            st.subheader("Answers by model")
            if s["answers_by_model"]:
                st.bar_chart(pd.Series(s["answers_by_model"], name="answers"))
            else:
                st.info("No answers yet.")
        if s["avg_latency_ms"]:
            st.subheader("Average response time (ms)")
            st.dataframe(pd.Series(s["avg_latency_ms"], name="ms"))

elif page == "Document workspace":
    st.title("Document workspace")
    up = st.file_uploader("Upload PDF, DOCX, TXT, MD or CSV", type=["pdf", "docx", "txt", "md", "csv"], accept_multiple_files=True)
    if up and st.button("Upload", type="primary"):
        files = [("files", (f.name, f.getvalue(), f.type or "application/octet-stream")) for f in up]
        if guard(call, "POST", "/documents/upload", files=files):
            st.success(f"Uploaded {len(files)} file(s).")
    docs = guard(get, "/documents") or []
    if not docs:
        st.info("Upload a document to analyse it.")
    else:
        names = {d["id"]: f'{d["filename"]} ({d["char_count"]:,} chars)' for d in docs}
        chosen = st.multiselect("Documents to use", list(names), default=[docs[0]["id"]], format_func=names.get)
        task = st.radio("What do you want?", ["summarize", "extract", "explain", "ask"], horizontal=True,
                        format_func={"summarize": "Summarise", "extract": "Key information", "explain": "Explain difficult parts", "ask": "Ask a question"}.get)
        q = st.text_input("Your question") if task == "ask" else ""
        if st.button("Run", type="primary", disabled=not chosen or (task == "ask" and not q.strip())):
            with st.spinner("Reading..."):
                r = guard(post, "/documents/ask", {"document_ids": chosen, "task": task, "question": q, "language": reply_lang, **ai})
            if r:
                st.markdown(r["answer"])
                st.caption(f'{r["provider"]} · {r["model"]}')
        with st.expander("Delete documents"):
            for d in docs:
                if st.button(f'Delete {d["filename"]}', key=d["id"]):
                    guard(call, "DELETE", f'/documents/{d["id"]}')
                    st.rerun()

elif page == "Model lab":
    st.title("Model lab")
    st.caption("Send the same prompt to several models and compare the answers and speed.")
    options = [(p["id"], m) for p in providers if p["configured"] for m in p["models"]]
    picked = st.multiselect("Models to compare", options, default=options[:2], format_func=lambda o: f"{labels[o[0]]} · {o[1]}")
    system = st.text_input("System instruction", "You are a helpful assistant.")
    temp = st.slider("Creativity (temperature)", 0.0, 1.2, 0.7, 0.1)
    prompt = st.text_area("Prompt", height=120)
    if st.button("Run comparison", type="primary", disabled=not (picked and prompt.strip())):
        cols = st.columns(len(picked))
        for col, (pid, m) in zip(cols, picked):
            with col:
                st.subheader(f"{labels[pid]}")
                st.caption(m)
                with st.spinner("Thinking..."):
                    r = guard(post, "/ai/test", {"provider": pid, "model": m, "prompt": prompt, "system": system, "temperature": temp})
                if r:
                    st.markdown(r["answer"])
                    st.caption(f'{r["latency_ms"]} ms')
    if not options:
        st.info("No provider has a key yet. Add one in the React app (Settings, API keys) or start Ollama.")

elif page == "Code tools":
    st.title("Code tools")
    opts = guard(get, "/code/options") or {"languages": ["Python"], "actions": ["generate"]}
    c1, c2, c3 = st.columns(3)
    action = c1.selectbox("Action", opts["actions"])
    lang = c2.selectbox("Language", opts["languages"])
    target = c3.selectbox("Convert to", opts["languages"], index=min(1, len(opts["languages"]) - 1)) if action == "convert" else ""
    content = st.text_area("Your request, code, or error message", height=220)
    if st.button("Go", type="primary", disabled=not content.strip()):
        with st.spinner("Working..."):
            r = guard(post, "/code/assist", {"action": action, "language": lang, "target_language": target, "content": content, "language_reply": reply_lang, **ai})
        if r:
            st.markdown(r["answer"])

elif page == "Chat history":
    st.title("Chat history")
    convs = guard(get, "/chat/conversations") or []
    if not convs:
        st.info("No conversations yet.")
    else:
        pick = st.selectbox("Conversation", convs, format_func=lambda c: f'{c["title"]}  ({c["mode"]})')
        data = guard(get, f'/chat/conversations/{pick["id"]}/messages')
        for m in (data or {}).get("messages", []):
            with st.chat_message(m["role"]):
                st.markdown(m["content"])
