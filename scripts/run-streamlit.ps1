# Starts the Streamlit workspace on http://localhost:8501   (leave this window open)
Set-Location "$PSScriptRoot\..\frontend-streamlit"
& "..\.venv\Scripts\python.exe" -m streamlit run app.py --server.port 8501
