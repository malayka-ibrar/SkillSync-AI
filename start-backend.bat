@echo off
cd /d "%~dp0backend"
call venv\Scripts\activate
echo API docs will be at http://localhost:8000/docs
uvicorn app.main:app --host 127.0.0.1 --port 8000
