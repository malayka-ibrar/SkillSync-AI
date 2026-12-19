from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, desc
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user
from app.api.serializers import job_out, application_out, match_out
from app.agents import application_agent as fa
from app.agents.job_finder_agent import run_ranking
from app.models import User, Job, SavedJob, Application, Feedback, Proposal
from app.schemas.schemas import ApplicationCreate, StatusUpdate, FeedbackIn
from app.core.config import settings

saved = APIRouter(prefix="/saved-jobs", tags=["saved jobs"])
apps = APIRouter(prefix="/applications", tags=["applications"])
fb = APIRouter(prefix="/feedback", tags=["feedback"])


@saved.post("/{job_id}", status_code=201)
def save_job(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not db.get(Job, job_id):
        raise HTTPException(404, "Job not found")
    s = db.scalar(select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id))
    if not s:
        s = SavedJob(user_id=user.id, job_id=job_id)
        db.add(s)
        db.commit()
    return {"job_id": job_id, "saved": True}


@saved.get("")
def list_saved(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(SavedJob).where(SavedJob.user_id == user.id).order_by(desc(SavedJob.created_at))).unique().all()
    return [{"saved_at": s.created_at, "job": job_out(s.job)} for s in rows]


@saved.delete("/{job_id}")
def unsave(job_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = db.scalar(select(SavedJob).where(SavedJob.user_id == user.id, SavedJob.job_id == job_id))
    if not s:
        raise HTTPException(404, "Job is not in your saved list")
    db.delete(s)
    db.commit()
    return {"job_id": job_id, "saved": False}


def _own_app(db, user, aid) -> Application:
    a = db.scalar(select(Application).where(Application.id == aid, Application.user_id == user.id))
    if not a:
        raise HTTPException(404, "Application not found")
    return a


@apps.post("", status_code=201)
def create_application(body: ApplicationCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        a = fa.track_application(db, user.id, body.job_id, body.proposal_id, body.status, body.notes)
    except LookupError as e:
        raise HTTPException(404, str(e))
    return application_out(a)


@apps.get("/stats")
def app_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return fa.application_stats(db, user.id)


@apps.get("")
def list_apps(status: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Application).where(Application.user_id == user.id)
    if status:
        stmt = stmt.where(Application.status == status)
    return [application_out(a) for a in db.scalars(stmt.order_by(desc(Application.updated_at))).unique()]


@apps.get("/{application_id}")
def get_app(application_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return application_out(_own_app(db, user, application_id))


@apps.put("/{application_id}/status")
def set_status(application_id: int, body: StatusUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return application_out(fa.update_status(db, user.id, application_id, body.status, body.notes))
    except LookupError as e:
        raise HTTPException(404, str(e))


@fb.post("", status_code=201)
def add_feedback(body: FeedbackIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.job_id and not db.get(Job, body.job_id):
        raise HTTPException(404, "Job not found")
    if body.proposal_id and not db.scalar(select(Proposal.id).where(Proposal.id == body.proposal_id, Proposal.user_id == user.id)):
        raise HTTPException(404, "Proposal not found")
    row = Feedback(user_id=user.id, kind=body.kind, rating=body.rating, job_id=body.job_id, proposal_id=body.proposal_id, comment=body.comment)
    db.add(row)
    db.commit()
    summary = fa.analyse_feedback(db, user.id)
    if summary["learned"]:
        run_ranking(db, user.id, settings.MIN_SUITABLE_SCORE)
    return {"id": row.id, "learning": summary}


@fb.get("")
def list_feedback(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Feedback).where(Feedback.user_id == user.id).order_by(desc(Feedback.created_at))).all()
    return {"items": [{"id": r.id, "kind": r.kind, "rating": r.rating, "job_id": r.job_id, "proposal_id": r.proposal_id,
                       "comment": r.comment, "created_at": r.created_at} for r in rows],
            "summary": fa.analyse_feedback(db, user.id)}
