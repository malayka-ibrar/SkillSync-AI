# SkillSync AI

AI-powered freelance matching: FastAPI + LangGraph (2 agents) + PostgreSQL + React. Runs locally on Windows, **no Docker, no paid API, no API key required**.

## 1. Install these first (one time)
| Tool | Download | Check in CMD |
|---|---|---|
| Python **3.11** | https://www.python.org/downloads/ (tick *Add python.exe to PATH*) | `py -3.11 --version` |
| Node.js **LTS** | https://nodejs.org | `node --version` and `npm --version` |
| PostgreSQL | https://www.postgresql.org/download/windows/ (remember the `postgres` password and port, default 5432) | `sc query type= service state= all | findstr /i postgres` shows RUNNING |
| Git, VS Code | optional | |

Close and reopen CMD after installing.

## 2. Set up (run in CMD from this folder)
```cmd
cd /d C:\Users\hp\Downloads\SkillSync-AI
setup.bat
setup-db.bat
```
* `setup.bat` creates `backend\venv`, installs Python and npm packages.
* `setup-db.bat` asks for your **PostgreSQL `postgres` password** (and uses port 5432; if yours differs, run `cd backend`, `venv\Scripts\activate`, then `python scripts\setup_db.py --port 5433`). It creates the `skillsync` database and a `skillsync_user` account with a random password, writes `backend\.env`, and creates all tables with Alembic.
* Open `backend\.env` and put your real email in `CRAWLER_USER_AGENT` (job boards ask for a contact).

## 3. Run (two CMD windows)
```cmd
start-backend.bat
```
```cmd
start-frontend.bat
```
Open http://localhost:5173. API docs: http://localhost:8000/docs. Health: http://localhost:8000/api/health.

First use: register, fill the profile, then press **Refresh jobs** (Job discovery or Dashboard) to fetch listings from the public feeds. The scheduler also refreshes every 30 minutes while the backend runs; each source's own minimum interval is respected (Remotive: 6 hours), so a second press within that window reports "skipped (rate limit)" instead of hammering the site.

## 4. Run the tests
```cmd
run-tests.bat
```
Tests use a separate `skillsync_test` database (created by `setup-db.bat`) and never touch your data.

## Optional AI features
* **Semantic matching**: `cd backend`, `venv\Scripts\activate`, `pip install -r requirements-ml.txt` (about 1-2 GB with PyTorch; the model downloads on first use and needs internet once). Without it a built-in keyword-hashing fallback is used. `/api/health` shows which is active.
* **Ollama** (local LLM for proposal wording): install Ollama, `ollama pull llama3.2`, set `AI_PROVIDER=ollama` in `backend\.env`.
* **Gemini**: set `AI_PROVIDER=gemini`, `GEMINI_API_KEY` and a current `GEMINI_MODEL` from https://ai.google.dev/gemini-api/docs/models (I left the model blank on purpose because I could not verify current ids). Keys stay in `backend\.env`, never in the frontend.
LLM proposals are checked against your profile; anything mentioning skills or links you don't have is discarded in favour of the labelled template.

## What was and was not verified (be aware before your demo)
**Verified by me in a Linux sandbox** (Python 3.12, real PostgreSQL 16): 36 automated tests pass, covering registration/login/logout, two independent users with different recommendations, profile updates changing recommendations, scoring maths, dedup across repeated runs and sources, per-source failure isolation, rate-limit skipping, scheduler registration, manual refresh, proposal generate/edit/approve, LLM-output validation, saved jobs, applications, feedback learning, human-in-the-loop LangGraph workflow, cross-user access denial (IDOR), empty results, invalid inputs, missing-model fallback and data persistence. Alembic migration applied cleanly. The React app builds (`npm run build`). The server was started for real and `/api/health`, register, refresh and workflow endpoints responded. The pinned Python packages resolve as Windows/Python 3.11 wheels.

**Not verified:**
* I never ran this on Windows or with Python 3.11 itself, and could not run your CMD commands.
* The three live job feeds were unreachable from my sandbox. The crawler tests use fixtures shaped like each API's JSON, so field names are from the published formats, not from a live response. If a feed changed its format, that source shows `failed` with the reason in Job discovery logs and the others keep working. Check each site's terms yourself (see docs\crawlers.md).
* Sentence Transformers (the real model), Ollama and Gemini were not exercised, only their fallbacks.
* The React UI was compiled but I did not click through it in a browser, and there are no automated frontend tests. Expect to find some cosmetic issues.
* Your original spec's items "Playwright", "Scrapy" and "RSS" are not used: the three sources offer JSON APIs, so plain `httpx` is simpler and more polite.

## Troubleshooting
| Problem | Fix |
|---|---|
| `py -3.11` not found | Install Python 3.11 and tick PATH, reopen CMD |
| `setup_db.py` can't connect | Start the PostgreSQL service (`services.msc`), check port and password |
| Backend says "Database not ready" | Run `setup-db.bat` (creates tables) |
| Frontend shows "Cannot reach the server" | Start `start-backend.bat`; check `frontend\.env` points to `http://localhost:8000/api` |
| "Port 8000/5173 already in use" | Close the other window, or `netstat -ano | findstr :8000` then `taskkill /PID <id> /F` |
| Refresh jobs shows `failed` | No internet, a firewall, or the source is down/changed. The reason is shown; other sources still work |
| Refresh shows `skipped (rate limit)` | Working as designed; the next allowed time is shown |
| No recommendations | Add 3+ skills, press Refresh jobs, then Recalculate. Check the match threshold `MIN_SUITABLE_SCORE` |
| `pip install` fails on a package | Update pip, check you're on 64-bit Python 3.11 |

Documentation: `docs\architecture.md`, `database.md`, `agents.md`, `crawlers.md`, `api.md`.
