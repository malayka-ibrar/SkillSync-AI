# Architecture

```
React (Vite, Tailwind)  --Axios + JWT-->  FastAPI  -->  Services  -->  PostgreSQL
                                             |
                                             +--> LangGraph (2 agents) --> Services / PostgreSQL
                                             +--> APScheduler (periodic crawl) --> crawlers --> public job feeds
```

| Layer | Folder | Responsibility |
|---|---|---|
| API | `backend/app/api/routers` | HTTP, validation, authorization (every query filtered by the authenticated user) |
| Agents | `backend/app/agents` | The two agents: `job_finder_agent.py` (profile, discovery, matching, ranking) and `application_agent.py` (proposal, tracking, feedback) |
| Graph | `backend/app/graph` | Typed shared state, graph definition, checkpointing |
| Services | `backend/app/services` | Matching maths, skills taxonomy, embeddings, discovery storage, AI provider |
| Crawlers | `backend/app/crawlers` | One adapter per permitted source |
| Models | `backend/app/models` | SQLAlchemy tables (migrations in `backend/migrations`) |

## Request flow examples
* **Profile edit**: `PUT /api/profile` validates, saves, compares a hash of matching-relevant fields, bumps `profile.version`, marks that user's `job_matches` stale, runs the LangGraph "recommend" path, returns fresh counts. Saved jobs, proposals and applications are untouched.
* **Refresh jobs**: `POST /api/jobs/refresh` crawls each source whose minimum interval has elapsed, normalises, deduplicates, stores, then recomputes this user's matches (other users in a background task).
* **Human-in-the-loop**: `/api/workflow/start` runs the full graph and pauses at `await_selection`; `/select` resumes to the proposal and pauses at `review_gate`; `/review` approves, regenerates or saves edits. State is checkpointed in PostgreSQL (falls back to memory if unavailable; see `/api/health`).

## Security
bcrypt hashing, JWT with `jti` revocation on logout, per-user queries (404 on foreign ids), Pydantic validation, CORS allow-list, in-memory rate limits on auth/refresh/proposals, HTML stripped from crawled text, prompt-injection phrases removed and flagged, job text wrapped as untrusted data in LLM prompts, LLM output rejected if it mentions skills or links not on the profile, no stack traces returned to clients.
Known trade-off: the JWT is kept in `localStorage` (simple, but exposed to XSS); the app never renders crawled content as HTML.
