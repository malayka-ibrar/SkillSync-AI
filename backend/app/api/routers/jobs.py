from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy import select, func, or_, desc
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user, rate_limit
from app.api.serializers import job_out
from app.models import User, Job, JobSkill, Skill, JobSource, JobMatch, DiscoveryLog
from app.services.discovery import run_discovery, ensure_sources
from app.services.recommendations import match_single, recompute_user, recompute_all_users
from app.services.skills import canonicalize, CATEGORIES

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/sources")
def sources(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ensure_sources(db)
    out = []
    for s in db.scalars(select(JobSource).order_by(JobSource.name)):
        count = db.scalar(select(func.count()).select_from(Job).where(Job.source_id == s.id, Job.is_active.is_(True)))
        last = db.scalar(select(DiscoveryLog).where(DiscoveryLog.source_id == s.id).order_by(desc(DiscoveryLog.id)).limit(1))
        out.append({"name": s.name, "display_name": s.display_name, "base_url": s.base_url, "attribution": s.attribution,
                    "enabled": s.enabled, "min_interval_minutes": s.min_interval_minutes, "last_fetched_at": s.last_fetched_at,
                    "last_status": s.last_status, "last_error": s.last_error, "active_jobs": count,
                    "last_run": None if not last else {"status": last.status, "fetched": last.fetched, "new": last.new_jobs,
                                                       "updated": last.updated_jobs, "duplicates": last.duplicates,
                                                       "expired": last.expired, "started_at": last.started_at}})
    return out


@router.get("/meta")
def meta(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cats = [r[0] for r in db.execute(select(Job.category).where(Job.is_active.is_(True)).distinct().order_by(Job.category))]
    return {"categories": sorted(set(cats) | set(CATEGORIES)), "sources": [s.name for s in db.scalars(select(JobSource))]}


@router.get("")
def list_jobs(q: str | None = Query(None, max_length=100), category: str | None = None,
              skill: list[str] = Query(default=[]), min_budget: float | None = Query(None, ge=0),
              max_budget: float | None = Query(None, ge=0), experience: str | None = Query(None, pattern="^(entry|intermediate|expert)$"),
              remote: str | None = Query(None, pattern="^(remote|onsite|hybrid|unknown)$"), source: str | None = None,
              published_within_days: int | None = Query(None, ge=1, le=365),
              sort: str = Query("newest", pattern="^(newest|discovered|match)$"),
              page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
              user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Job).where(Job.is_active.is_(True))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Job.title.ilike(like), Job.company.ilike(like), Job.description.ilike(like)))
    if category:
        stmt = stmt.where(Job.category == category)
    for s in skill:
        stmt = stmt.where(Job.id.in_(select(JobSkill.job_id).join(Skill).where(Skill.name == canonicalize(s))))
    if min_budget is not None:
        stmt = stmt.where(Job.budget_max >= min_budget)
    if max_budget is not None:
        stmt = stmt.where(Job.budget_min <= max_budget)
    if experience:
        stmt = stmt.where(Job.experience_level == experience)
    if remote:
        stmt = stmt.where(Job.remote_status == remote)
    if source:
        stmt = stmt.where(Job.source_id.in_(select(JobSource.id).where(JobSource.name == source)))
    if published_within_days:
        stmt = stmt.where(Job.published_at >= datetime.now(timezone.utc) - timedelta(days=published_within_days))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    if sort == "match":
        stmt = stmt.outerjoin(JobMatch, (JobMatch.job_id == Job.id) & (JobMatch.user_id == user.id)).order_by(desc(JobMatch.score).nullslast())
    elif sort == "discovered":
        stmt = stmt.order_by(desc(Job.discovered_at))
    else:
        stmt = stmt.order_by(desc(Job.published_at).nullslast(), desc(Job.discovered_at))
    jobs = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).unique().all()
    matches = {m.job_id: m for m in db.scalars(select(JobMatch).where(JobMatch.user_id == user.id, JobMatch.job_id.in_([j.id for j in jobs]))).unique()}
    items = []
    for j in jobs:
        d = job_out(j)
        m = matches.get(j.id)
        d["match_percent"] = round(m.score * 100) if m and not m.is_stale else None
        items.append(d)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/{job_id}")
def get_job(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    j = db.get(Job, job_id)
    if not j:
        raise HTTPException(404, "Job not found")
    m = match_single(db, user, j)
    return job_out(j, full=True, match=m)


@router.post("/discover", dependencies=[Depends(rate_limit("discover", 6))])
def discover(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Crawl permitted sources (each source's own minimum interval is enforced)."""
    return run_discovery(db, trigger="manual")


@router.post("/refresh", dependencies=[Depends(rate_limit("refresh", 6))])
def refresh(background: BackgroundTasks, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Crawl, then recalculate this user's matches immediately and everyone else's in the background."""
    report = run_discovery(db, trigger="manual")
    result = recompute_user(user.id)
    background.add_task(recompute_all_users, user.id)
    return {"discovery": report, "suitable_count": result.get("suitable_count", 0), "jobs_scored": result.get("match_count", 0),
            "no_results": bool(result.get("no_results"))}
