import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from app.core.config import settings
from app.database.session import SessionLocal
from app.api.routers import auth, profile, jobs, matching, proposals, tracking, dashboard, workflow
from app.scheduler.jobs import start_scheduler, stop_scheduler, scheduler_status
from app.services import embeddings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("skillsync")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        from app.services.discovery import ensure_sources
        db = SessionLocal()
        try:
            ensure_sources(db)
        finally:
            db.close()
    except Exception as e:
        log.error("Database not ready (%s). Did you run 'alembic upgrade head'?", type(e).__name__)
    if settings.ENABLE_SCHEDULER:
        start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="SkillSync AI", version="1.0.0", description="AI-powered freelance matching (LangGraph, 2 agents)", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins_list, allow_credentials=True,
                   allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    return resp


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)  # details stay in server logs only
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


for r in (auth.router, profile.router, jobs.router, matching.router, proposals.router, tracking.saved,
          tracking.apps, tracking.fb, dashboard.router, workflow.router):
    app.include_router(r, prefix="/api")


@app.get("/api/health", tags=["meta"])
def health():
    db_ok = True
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    from app.graph import workflow as wf
    from app.services import ai_provider
    return {"status": "ok" if db_ok else "degraded", "database": db_ok, "scheduler": scheduler_status(),
            "embedding_backend": embeddings.backend_name(), "text_generation": ai_provider.active_provider(),
            "checkpointer": wf.checkpointer_kind}
