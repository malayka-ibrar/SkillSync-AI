@echo off
cd /d "%~dp0backend"
call venv\Scripts\activate
python -m pytest app\tests -v
