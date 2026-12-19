from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user
from app.api.serializers import job_out, match_out
from app.models import User, Job, JobMatch
from app.schemas.schemas import MatchRun
from app.services.matching import normalise_weights
from app.services.recommendations import recompute_user, match_single

router = APIRouter(prefix="/matching", tags=["matching"])


@router.post("/run")
def run(body: MatchRun | None = None, user: User = Depends(get_current_user)):
    body = body or MatchRun()
    try:
        normalise_weights(body.weights)
    except ValueError as e:
        raise HTTPException(422, str(e))
    r = recompute_user(user.id, refresh=body.refresh, weights=body.weights)
    return {"jobs_scored": r.get("match_count", 0), "suitable_count": r.get("suitable_count", 0),
            "no_results": bool(r.get("no_results")), "retries": r.get("retries", 0), "workflow_trace": r.get("trace", []),
            "errors": r.get("errors", []), "weights_used": normalise_weights(body.weights),
            "profile": r.get("profile_summary", {}), "discovery": r.get("discovery_report", {})}


@router.get("/results")
def results(min_score: float = Query(0.0, ge=0, le=1), category: str | None = None,
            page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
            user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(JobMatch).join(Job, Job.id == JobMatch.job_id).where(
        JobMatch.user_id == user.id, JobMatch.is_stale.is_(False), JobMatch.rank.is_not(None), JobMatch.score >= min_score, Job.is_active.is_(True))
    if category:
        stmt = stmt.where(Job.category == category)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(JobMatch.rank).offset((page - 1) * page_size).limit(page_size)).unique().all()
    return {"items": [{"job": job_out(m.job), "match": match_out(m)} for m in rows], "total": total, "page": page, "page_size": page_size}


@router.get("/results/{job_id}")
def result(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    j = db.get(Job, job_id)
    if not j:
        raise HTTPException(404, "Job not found")
    return {"job": job_out(j, full=True), "match": match_out(match_single(db, user, j))}
