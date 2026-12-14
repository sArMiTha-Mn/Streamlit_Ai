# Nova AI

One assistant for chat, code, a personal mentor, documents, images and voice, in many languages.
React is the main app, Streamlit is the AI workspace, and both talk to **one** FastAPI backend and **one** database.

```
React (5173)  ─┐
               ├──►  FastAPI backend (8000)  ──►  OpenAI · Gemini · Claude · Groq · Ollama
Streamlit (8501) ┘         │
                           └──►  SQLite database (PostgreSQL ready)
```

All AI logic lives in `backend/app/ai/` (`providers.py` + `manager.py`). React and Streamlit contain no AI logic.

---

## 1. Install (Windows 11, PowerShell)

You need **Python 3.11+** and **Node.js 20+** (check with `python --version` and `node --version`).

Open PowerShell in the `NovaAI` folder:

```powershell
Set-ExecutionPolicy -Scope Process Bypass      # allows the scripts in this window only
.\scripts\setup.ps1
```

This creates `.venv`, installs the Python and npm packages, and creates your `.env` file.

## 2. Fill in `.env`

Open `.env` in Notepad. Create secrets first:

```powershell
.\.venv\Scripts\python.exe scripts\generate_secrets.py
```

Paste the two lines it prints over `SECRET_KEY=` and `ENCRYPTION_KEY=`.

| What you want | What you must set | Where to get it |
|---|---|---|
| **Sign up / sign in** (required) | `SMTP_*` for email codes | Gmail: enable 2-step verification, then create an *App password* |
| **Sign up / sign in** (required) | `TWILIO_*` for SMS codes | twilio.com (trial accounts can only text numbers you verified in Twilio) |
| OpenAI chat / images / voice | `OPENAI_API_KEY` | platform.openai.com |
| Gemini chat / images | `GEMINI_API_KEY` | aistudio.google.com |
| Claude chat | `ANTHROPIC_API_KEY` | console.anthropic.com |
| Groq chat + **microphone** | `GROQ_API_KEY` | console.groq.com (free tier) |
| Local models | nothing | install Ollama, then `ollama pull llama3.2` |

AI keys are optional in `.env`: each user can also paste their own keys in **Settings → API keys** inside the app.
Keys are checked, encrypted and stored in the backend. They never reach the browser.

> Local demo mode is enabled by default: OTPs are generated and displayed in the React app, so SMTP/Twilio are not needed for a classroom demo. This is NOT production authentication. Set DEMO_OTP_MODE=false in .env and configure SMTP/Twilio before any public deployment.

## 3. Run (three PowerShell windows)

```powershell
.\scripts\run-backend.ps1      # window 1 → http://localhost:8000  (API docs: /docs)
.\scripts\run-react.ps1        # window 2 → http://localhost:5173  (main app)
.\scripts\run-streamlit.ps1    # window 3 → http://localhost:8501  (workspace)
```

Open http://localhost:5173, choose **Create account**, enter your email and phone (`+919876543210` format),
enter **both** codes, and you are in. Afterwards you can sign in with either email or phone.
Streamlit uses the same account: sign in there with an email or phone code.

**How they connect**
- React → FastAPI: `frontend-react/src/api.js` calls `VITE_API_URL` (default `http://localhost:8000`) with a login token.
- Streamlit → FastAPI: `frontend-streamlit/api.py` calls `NOVA_API_URL` (default `http://localhost:8000`).
- The backend allows both origins through `CORS_ORIGINS`.

## 4. Test each feature

Automated: `.\scripts\run-tests.ps1` (37 backend tests, no real keys needed).

By hand (add a key for one provider first, for example Groq or OpenAI):

| Feature | Try this |
|---|---|
| Chat + memory | Say "My name is Priya", then "What is my name?". Use Copy, Regenerate, Clear, New chat, rename and delete in the sidebar. |
| Search | Type a word from an old chat in "Search chats". |
| Switch models | Change provider/model in the top bar between messages. The ↻ button loads the provider's live model list. |
| Languages | Type `Enakku Java basics explain pannunga` with language on Auto. Then set Language to German and ask anything. |
| Code | Open **Code**, pick *convert*, Python → Java, paste code. Also try *debug*, *explain*, *generate*. |
| Mentor | Open **Mentor**, pick a subject, **Practice and progress** → *Today's task*, use hints, submit an answer. Three strong answers raise your level. |
| Documents | Click the paperclip, upload a PDF/DOCX/TXT/MD/CSV, then use *Summarise* / *Key information*. |
| Images | Open **Images** (needs an OpenAI or Gemini key with image access, usually paid). |
| Voice | Tap the microphone, speak, tap the square. Turn on the top-bar voice button to speak questions and hear answers. Listen reads any answer aloud. |
| Streamlit | Dashboard, Document workspace, Model lab (compare models side by side), Code tools, Chat history. |

## 5. What is implemented

| Area | Status |
|---|---|
| FastAPI backend, shared AI layer, SQLite database | Done |
| 5 providers: OpenAI, Gemini, Claude, Groq, Ollama; model switching; live model lists; friendly errors | Done |
| Models are configurable in `backend/app/ai/models.json` (no hard-coded names in code) | Done |
| Email **and** phone OTP registration, demo OTP display, login by email or phone, expiry, attempt limit, resend cooldown, hourly limit, revocable sessions | Local demo mode; real delivery requires SMTP + Twilio |
| Chat, multiple conversations, search, rename, delete, regenerate, clear, memory facts | Done |
| Multilingual replies, Tanglish understanding, language auto-detect | Done |
| Code mode (generate, explain, debug, fix, improve, convert, concepts, project structure) | Done |
| Mentor (lessons, daily task, hints, answer checking, progress, adaptive level) | Done |
| Documents (PDF, DOCX, TXT, MD, CSV): summarise, extract, explain, ask, multiple files | Done |
| Image generation (OpenAI, Gemini), saved per user | Done (needs image-enabled key) |
| Voice: microphone → text (Groq/OpenAI Whisper), text → speech (edge-tts or OpenAI), stop/mute, many languages | Done |
| React app: sidebar, themes, mobile layout, settings, mentor, image studio | Done |
| Streamlit workspace: analytics, documents, model lab, code tools | Done |
| Security: backend-only keys, encrypted storage, per-user isolation, upload checks, rate limiting, safe errors | Done |

## 6. Not done yet (pending) and honest limits

- **Not tested with real services.** The tests use fakes for OpenAI/Gemini/Claude/Groq, SMTP and Twilio. I verified requests and replies match each provider's documented format, but please run each with your own key once. The first real run is the real test.
- **React was built (`npm run build` passes) but not clicked through in a browser.** Expect small visual fixes.
- **Replies are not streamed** word by word; you see a typing indicator, then the full answer.
- **Phone codes in India:** Twilio trial accounts only text verified numbers, and Indian delivery may need sender registration (DLT). If SMS fails, swap the provider inside `backend/app/auth/senders.py` (`send_sms_otp`); nothing else changes.
- **Free speech voices** use `edge-tts`, an unofficial Microsoft service that can change or stop working. The OpenAI voice option is the stable alternative.
- **Real-time conversational voice** (continuous, interruptible two-way) is pending. Today voice is turn-based: speak, then listen.
- **Pending:** OCR for scanned PDFs, vector database / semantic search / advanced RAG (documents use keyword excerpts today), image editing, password-free "remember this device", admin tools, database migrations (Alembic) for PostgreSQL.
- Login tokens are stored in the browser's `localStorage`. That is simple but weaker against XSS than HttpOnly cookies. Consider cookies before a public launch.
- The rate limiter lives in memory (fine for one server; use Redis if you run several).
- Supabase Auth was not used: dual email+phone verification is custom, in `backend/app/auth/`.
- Model names in `models.json` are defaults. Providers retire models, so use the ↻ button or edit the file.

## 7. Moving to PostgreSQL later

```powershell
.\.venv\Scripts\pip.exe install "psycopg[binary]"
# in .env:
# DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/nova
```
Tables are created automatically on start. For production use Alembic migrations.

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| "Cannot reach the Nova backend" | Window 1 is not running, or `VITE_API_URL` is wrong. |
| "Email/SMS sending is not configured" | Fill `SMTP_*` / `TWILIO_*` in `.env`, restart the backend. |
| "No API key for X" | Settings → API keys, or add the key to `.env`. |
| "Cannot reach Ollama" | Run `ollama serve`, then `ollama pull llama3.2`. |
| Microphone does nothing | Allow the microphone in the browser; add a Groq (or OpenAI) key. |
| Scripts are blocked | Run `Set-ExecutionPolicy -Scope Process Bypass` in that window. |

## 9. Folder map

```
NovaAI/
├── backend/app/   main.py config.py database.py models.py security.py
│   ├── auth/      OTP sending, OTP rules, register/login endpoints
│   ├── ai/        providers.py (5 adapters) · manager.py (shared layer) · prompts · language · models.json
│   ├── chat/      conversations, memory, regenerate
│   ├── code/      stateless code assistant
│   ├── mentor/    lessons, tasks, hints, progress
│   ├── voice/     speech-to-text, text-to-speech, language detect
│   ├── image/     image generation
│   └── documents/ upload, extraction, Q&A
├── backend/tests/ 37 automated tests
├── frontend-react/      Vite + React app
├── frontend-streamlit/  app.py + api.py
└── scripts/       setup / run / test scripts for PowerShell
```
# Streamlit_Ai
