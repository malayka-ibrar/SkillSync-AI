@echo off
REM ===== SkillSync AI: one-time setup (run from the project root) =====
cd /d "%~dp0"
echo [1/4] Checking Python 3.11...
py -3.11 --version || (echo Python 3.11 not found. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH". & exit /b 1)
echo [2/4] Creating virtual environment and installing backend packages...
cd backend
if not exist venv py -3.11 -m venv venv
call venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt || (echo Backend install failed. & exit /b 1)
cd ..
echo [3/4] Checking Node.js...
node --version || (echo Node.js not found. Install the LTS version from https://nodejs.org & exit /b 1)
echo [4/4] Installing frontend packages...
cd frontend
if not exist .env copy .env.example .env >nul
call npm install || (echo Frontend install failed. & exit /b 1)
cd ..
echo.
echo Setup finished. Next: setup-db.bat
