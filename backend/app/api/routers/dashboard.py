from fastapi import APIRouter, Depends
from sqlalchemy import select, func, desc
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user
from app.api.serializers import job_out, match_out
from app.agents import application_agent as fa
from app.models import User, Job, JobMatch, SavedJob, Proposal, Application, Feedback, JobSource, DiscoveryLog

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats")
def stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    total_jobs = db.scalar(select(func.count()).select_from(Job).where(Job.is_active.is_(True)))
    base = (JobMatch.user_id == user.id, JobMatch.is_stale.is_(False), JobMatch.rank.is_not(None))
    relevant = db.scalar(select(func.count()).select_from(JobMatch).where(*base, JobMatch.score >= 0.5))
    avg = db.scalar(select(func.avg(JobMatch.score)).where(*base))
    st = fa.application_stats(db, user.id)
    by = st["by_status"]
    top = db.scalars(select(JobMatch).where(*base).order_by(JobMatch.rank).limit(5)).unique().all()
    by_source = db.execute(select(JobSource.display_name, func.count(Job.id)).join(Job, Job.source_id == JobSource.id)
                           .where(Job.is_active.is_(True)).group_by(JobSource.display_name)).all()
    last = db.scalar(select(func.max(JobSource.last_fetched_at)))
    return {
        "total_jobs": total_jobs, "relevant_jobs": relevant, "avg_match_percent": round((avg or 0) * 100),
        "saved_jobs": db.scalar(select(func.count()).select_from(SavedJob).where(SavedJob.user_id == user.id)),
        "active_applications": sum(by[s] for s in ("proposal_draft", "applied", "pending", "shortlisted")),
        "shortlisted": by["shortlisted"], "applications_by_status": by, "jobs_by_source": [{"source": s, "count": c} for s, c in by_source],
        "profile_completeness": (user.profile.analysis or {}).get("completeness", 0),
        "last_discovery_at": last,
        "top_recommendations": [{"job": job_out(m.job), "match": match_out(m)} for m in top],
    }


@router.get("/recent-activity")
def activity(limit: int = 15, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ev = []
    for s in db.scalars(select(SavedJob).where(SavedJob.user_id == user.id).order_by(desc(SavedJob.created_at)).limit(limit)).unique():
        ev.append({"type": "saved", "at": s.created_at, "text": f"Saved “{s.job.title}”", "job_id": s.job_id})
    for p in db.scalars(select(Proposal).where(Proposal.user_id == user.id).order_by(desc(Proposal.updated_at)).limit(limit)).unique():
        ev.append({"type": "proposal", "at": p.updated_at, "job_id": p.job_id,
                   "text": f"{'Approved' if p.status == 'approved' else 'Drafted'} a proposal for “{p.job.title}”"})
    for a in db.scalars(select(Application).where(Application.user_id == user.id).order_by(desc(Application.updated_at)).limit(limit)).unique():
        ev.append({"type": "application", "at": a.updated_at, "job_id": a.job_id,
                   "text": f"Application for “{a.job.title}” is {a.status.replace('_', ' ')}"})
    for f in db.scalars(select(Feedback).where(Feedback.user_id == user.id).order_by(desc(Feedback.created_at)).limit(limit)):
        ev.append({"type": "feedback", "at": f.created_at, "job_id": f.job_id, "text": f"Rated {f.kind.replace('_', ' ')} {f.rating}/5"})
    ev.sort(key=lambda e: e["at"], reverse=True)
    return ev[:limit]
