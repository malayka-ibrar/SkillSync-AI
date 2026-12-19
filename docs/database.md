# Database (PostgreSQL)
Created by Alembic (`alembic upgrade head`). Initial migration: `backend/migrations/versions/0001_initial_schema.py`.

| Table | Purpose / key constraints |
|---|---|
| users | email unique, bcrypt hash |
| revoked_tokens | logged-out JWT ids |
| user_profiles | 1:1 user; headline, bio, level, experience/education/certification lists, links, `version`, cached `embedding` |
| user_preferences | 1:1 user; categories, budget range/currency/period, work mode, locations, learned feedback weights |
| skills | canonical skill key unique |
| user_skills | unique(user, skill); source manual/extracted |
| job_sources | one row per crawler; interval, last status/error |
| jobs | unique(source, external_id); `dedupe_hash` index; `published_at` (from source) vs `discovered_at` (ours), `last_seen_at`, `is_active`, cached embedding |
| job_skills | unique(job, skill) |
| job_matches | unique(user, job); five criterion scores, matched/missing skills, explanation, rank, `is_stale` |
| saved_jobs | unique(user, job) |
| proposals | draft/approved, tone, `generation_method` (template/ollama/gemini), version |
| applications | unique(user, job); status + status_history |
| feedback | kind, rating 1-5 |
| workflow_sessions | LangGraph thread per human-in-the-loop run |
| discovery_logs | per-source crawl results |

All user-owned rows cascade on user deletion. LangGraph creates its own checkpoint tables automatically.
