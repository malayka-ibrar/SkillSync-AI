from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, desc
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user, rate_limit
from app.api.serializers import proposal_out, application_out
from app.models import User, Job, Proposal, Application
from app.schemas.schemas import ProposalGenerate, ProposalUpdate, ProposalApprove
from app.services.workflow_runner import run_oneshot

router = APIRouter(prefix="/proposals", tags=["proposals"])


def _own(db, user, pid) -> Proposal:
    p = db.scalar(select(Proposal).where(Proposal.id == pid, Proposal.user_id == user.id))
    if not p:
        raise HTTPException(404, "Proposal not found")
    return p


@router.post("/generate", status_code=201, dependencies=[Depends(rate_limit("proposal", 20))])
def generate(body: ProposalGenerate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not db.get(Job, body.job_id):
        raise HTTPException(404, "Job not found")
    if body.proposal_id:
        _own(db, user, body.proposal_id)
    r = run_oneshot(user.id, "proposal", selected_job_id=body.job_id, tone=body.tone, proposal_id=body.proposal_id,
                    review_action="regenerate" if body.proposal_id else "", regenerations=0)
    if not r.get("proposal_id"):
        raise HTTPException(500, "Proposal generation failed")
    db.expire_all()
    return proposal_out(_own(db, user, r["proposal_id"]))


@router.get("")
def list_proposals(job_id: int | None = None, status: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Proposal).where(Proposal.user_id == user.id)
    if job_id:
        stmt = stmt.where(Proposal.job_id == job_id)
    if status:
        stmt = stmt.where(Proposal.status == status)
    return [proposal_out(p) for p in db.scalars(stmt.order_by(desc(Proposal.updated_at))).unique()]


@router.get("/{proposal_id}")
def get_proposal(proposal_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return proposal_out(_own(db, user, proposal_id))


@router.put("/{proposal_id}")
def update_proposal(proposal_id: int, body: ProposalUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = _own(db, user, proposal_id)
    if body.content is not None and body.content != p.content:
        p.content = body.content
        p.status, p.approved_at = "draft", None  # edits require re-approval
    if body.tone:
        p.tone = body.tone
    db.commit()
    db.refresh(p)
    return proposal_out(p)


@router.post("/{proposal_id}/approve")
def approve(proposal_id: int, body: ProposalApprove | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _own(db, user, proposal_id)
    r = run_oneshot(user.id, "approve", proposal_id=proposal_id, review_content=(body.content if body else None))
    if not r.get("application"):
        raise HTTPException(500, "Could not record the application")
    db.expire_all()
    app = db.scalar(select(Application).where(Application.id == r["application"]["id"], Application.user_id == user.id))
    return {"proposal": proposal_out(_own(db, user, proposal_id)), "application": application_out(app), "note": r["application"]["note"]}
