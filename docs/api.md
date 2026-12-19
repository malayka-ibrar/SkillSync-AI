# API
Interactive docs: http://localhost:8000/docs (Swagger) and /redoc. Auth: `Authorization: Bearer <token>`.

| Area | Endpoints |
|---|---|
| Auth | POST /api/auth/register, /login, /logout; GET /api/auth/me |
| Profile | GET/PUT /api/profile; POST /api/profile/skills; DELETE /api/profile/skills/{skill_id} |
| Jobs | GET /api/jobs (q, category, skill[], min_budget, max_budget, experience, remote, source, published_within_days, sort, page); GET /api/jobs/{id}, /sources, /meta; POST /api/jobs/discover, /refresh |
| Matching | POST /api/matching/run; GET /api/matching/results, /results/{job_id} |
| Proposals | POST /api/proposals/generate; GET /api/proposals, /{id}; PUT /{id}; POST /{id}/approve |
| Saved jobs | POST/DELETE /api/saved-jobs/{job_id}; GET /api/saved-jobs |
| Applications | POST/GET /api/applications; GET /{id}, /stats; PUT /{id}/status |
| Feedback | POST/GET /api/feedback |
| Dashboard | GET /api/dashboard/stats, /recent-activity |
| Workflow | POST /api/workflow/start; GET /api/workflow, /{id}; POST /{id}/select, /{id}/review |
| Meta | GET /api/health |

Errors: 401 unauthenticated, 404 not found or not yours, 409 conflict, 422 validation, 429 rate limit.
