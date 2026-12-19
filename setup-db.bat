@echo off
REM ===== Creates the PostgreSQL database + user, writes backend\.env, and creates all tables =====
cd /d "%~dp0backend"
call venv\Scripts\activate
python scripts\setup_db.py || exit /b 1
alembic upgrade head || exit /b 1
echo.
echo Database ready. Start the app with start-backend.bat and start-frontend.bat (two separate windows).
