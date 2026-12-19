from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, desc
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user
from app.models import User, WorkflowSession, Job, Proposal
from app.schemas.schemas import WorkflowSelect, WorkflowReview
from app.services import workflow_runner as wr

router = APIRouter(prefix="/workflow", tags=["workflow (human-in-the-loop)"])


def _out(ws: WorkflowSession) -> dict:
    return {"id": ws.id, "status": ws.status, "current_step": ws.current_step, "snapshot": ws.snapshot, "error": ws.error,
            "created_at": ws.created_at, "updated_at": ws.updated_at}


@router.post("/start", status_code=201)
def start(refresh: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Runs profile -> discovery -> matching -> ranking, then pauses (awaiting_selection)."""
    return _out(wr.start_session(db, user.id, refresh=refresh))


@router.get("")
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [_out(w) for w in db.scalars(select(WorkflowSession).where(WorkflowSession.user_id == user.id).order_by(desc(WorkflowSession.created_at)).limit(20))]


@router.get("/{session_id}")
def get(session_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ws = wr.get_session(db, user.id, session_id)
    if not ws:
        raise HTTPException(404, "Workflow session not found")
    return _out(ws)


@router.post("/{session_id}/select")
def select_job(session_id: str, body: WorkflowSelect, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ws = wr.get_session(db, user.id, session_id)
    if not ws:
        raise HTTPException(404, "Workflow session not found")
    if not db.get(Job, body.job_id):
        raise HTTPException(404, "Job not found")
    try:
        return _out(wr.resume_session(db, ws, {"job_id": body.job_id, "tone": body.tone}, "awaiting_selection"))
    except ValueError as e:
        raise HTTPException(409, str(e))


@router.post("/{session_id}/review")
def review(session_id: str, body: WorkflowReview, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ws = wr.get_session(db, user.id, session_id)
    if not ws:
        raise HTTPException(404, "Workflow session not found")
    try:
        return _out(wr.resume_session(db, ws, body.model_dump(), "awaiting_review"))
    except ValueError as e:
        raise HTTPException(409, str(e))
