# Runs the automated backend tests
Set-Location "$PSScriptRoot\..\backend"
& "..\.venv\Scripts\python.exe" -m pytest -q
