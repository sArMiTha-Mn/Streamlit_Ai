# Nova AI

### An Intelligent AI Assistant Platform

Nova AI is an AI-powered personal assistant designed to bring intelligent conversations, coding assistance, document interaction, voice capabilities, and learning support into a unified platform.

Built using Python, FastAPI, React, and Streamlit, Nova AI integrates the Groq API to provide AI-powered responses through a modern and user-friendly interface.

## Overview

Nova AI aims to provide a centralized platform for accessing multiple AI-powered capabilities.

The application combines a modular backend architecture with two frontend interfaces: a React-based web application and a Streamlit application.

## Key Features

### AI Chat Assistant
- Interactive AI-powered conversations.
- Groq API integration.
- Configurable AI model selection.
- English response preference.

### Coding Assistant
- Programming assistance.
- Code explanations.
- Problem-solving support.

### Document Assistant
- Document upload and processing.
- Question answering based on document content.
- AI-powered document interaction.

### Voice Assistant
- Speech-to-text functionality.
- Text-to-speech responses.
- Voice interaction support.

### Learning and Mentoring
- Learning assistance.
- Concept explanations.
- AI-powered mentoring support.

### Image Studio
- Image-related creative capabilities, subject to the configured image service.

### User Management
- User authentication.
- Protected application features.

### Analytics
- Chat activity tracking.
- Usage analytics.

## Technology Stack

| Category | Technology |
|---|---|
| Frontend | React.js |
| UI Framework | Streamlit |
| Backend | Python, FastAPI |
| Database | SQLite |
| AI Integration | Groq API |
| API Communication | REST API |
| Frontend Development | Vite |
| Voice Services | Edge TTS and supported speech services |

## System Architecture

```text
                 User
                   |
          +--------+--------+
          |                 |
       React UI         Streamlit UI
          |                 |
          +--------+--------+
                   |
             FastAPI Backend
                   |
          +--------+--------+
          |        |        |
         AI     Database  Services
          |                 |
       Groq API        Authentication
                        Documents
                        Voice
                        Analytics
```

## Project Structure

```text
NovaAI/
│
├── backend/
│   ├── app/
│   │   ├── ai/
│   │   ├── auth/
│   │   ├── chat/
│   │   ├── code/
│   │   ├── documents/
│   │   ├── image/
│   │   ├── mentor/
│   │   ├── voice/
│   │   ├── main.py
│   │   ├── database.py
│   │   └── models.py
│   │
│   ├── tests/
│   └── requirements.txt
│
├── frontend-react/
│   ├── public/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
│
├── frontend-streamlit/
│   ├── app.py
│   ├── api.py
│   └── requirements.txt
│
├── scripts/
├── .gitignore
└── README.md
```

## Installation and Setup

### Prerequisites

- Python 3.10 or later
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/sArMiTha-Mn/Streamlit_Ai.git
cd Streamlit_Ai
```

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the backend:

```bash
python -m uvicorn app.main:app --reload --port 8000
```

Backend URL:

`http://localhost:8000`

API Documentation:

`http://localhost:8000/docs`

### 3. React Frontend Setup

Open another terminal:

```bash
cd frontend-react
npm install
npm run dev
```

Application URL:

`http://localhost:5173`

### 4. Streamlit Setup

Open another terminal from the project root:

```bash
pip install -r frontend-streamlit/requirements.txt
```

Run the application:

```bash
python -m streamlit run frontend-streamlit/app.py --server.port 8501
```

Application URL:

`http://localhost:8501`

## AI API Configuration

Nova AI uses the Groq API for AI-powered responses.

### Configuration Steps

1. Create an API key through the Groq developer platform.
2. Open the Nova AI application.
3. Navigate to Settings → API Keys.
4. Enter your Groq API key.
5. Select an available model.
6. Start interacting with Nova AI.

Groq provides free-tier API access subject to its usage limits and policies. Availability and limits may change.

## Security

- Keep API keys private.
- Never upload `.env` files or secret credentials to GitHub.
- Store sensitive configuration securely.
- Follow recommended authentication and access-control practices.

## Future Enhancements

- Persistent AI conversation memory.
- Extended context window.
- Automatic conversation summarization.
- Improved multilingual support.
- Enhanced voice interaction.
- Advanced document understanding.
- Improved response performance.

## Project Goal

The goal of Nova AI is to develop an accessible, customizable, and intelligent personal assistant that brings multiple AI-powered capabilities together in one platform.

---

**Nova AI — One platform for intelligent assistance.**
