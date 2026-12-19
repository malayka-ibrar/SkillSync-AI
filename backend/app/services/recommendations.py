import logging
from sqlalchemy import select
from app.core.config import settings
from app.database.session import SessionLocal
from app.models import User, Job, JobMatch
from app.services import embeddings
from app.services.matching import score_job
from app.services.profiles import profile_ctx
from app.services.workflow_runner import run_oneshot
from app.agents.job_finder_agent import job_ctx, ensure_job_embeddings

log = logging.getLogger("skillsync.reco")


def recompute_user(user_id: int, refresh: bool = False, weights: dict | None = None) -> dict:
    return run_oneshot(user_id, "recommend", refresh=refresh, weights=weights, retries=0, min_score=settings.MIN_SUITABLE_SCORE)


def recompute_all_users(exclude_user_id: int | None = None):
    db = SessionLocal()
    try:
        ids = [i for i in db.scalars(select(User.id).where(User.is_active.is_(True))) if i != exclude_user_id]
    finally:
        db.close()
    for uid in ids:
        try:
            recompute_user(uid)
        except Exception as e:
            log.warning("recompute for user %s failed: %s", uid, e)


def match_single(db, user: User, job: Job) -> JobMatch:
    m = db.scalar(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id == job.id))
    if m and not m.is_stale and m.profile_version == user.profile.version:
        return m
    ensure_job_embeddings(db, [job])
    pctx = profile_ctx(user)
    res = score_job(pctx, job_ctx(job), None, embeddings.cosine(pctx.embedding, job.embedding))
    m = m or JobMatch(user_id=user.id, job_id=job.id)
    for k, v in res.items():
        setattr(m, k, v)
    m.profile_version, m.is_stale = user.profile.version, False
    db.add(m)
    db.commit()
    db.refresh(m)
    return m
