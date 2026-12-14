# Starts the FastAPI backend on http://localhost:8000   (leave this window open)
Set-Location "$PSScriptRoot\..\backend"
& "..\.venv\Scripts\python.exe" -m uvicorn app.main:app --reload --port 8000
