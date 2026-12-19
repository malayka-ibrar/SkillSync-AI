import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session
from langgraph.types import Command
from app.graph.workflow import persistent_graph, ephemeral_graph
from app.models import WorkflowSession

_KEEP = ("mode", "top_job_ids", "selected_job_id", "tone", "proposal_id", "proposal_preview", "application",
         "feedback_summary", "no_results", "retries", "match_count", "suitable_count", "errors", "trace",
         "profile_summary", "discovery_report", "ranking_report", "regenerations")


def _slim(state: dict) -> dict:
    return {k: state[k] for k in _KEEP if k in state}


def run_oneshot(user_id: int, mode: str = "recommend", **extra) -> dict:
    return _slim(ephemeral_graph().invoke({"user_id": user_id, "mode": mode, "trace": [], "errors": [], **extra}))


def _apply(db: Session, ws: WorkflowSession, result: dict):
    intr = result.get("__interrupt__")
    ws.snapshot = _slim(result)
    if intr:
        payload = intr[0].value
        ws.status = "awaiting_selection" if payload["type"] == "select_job" else "awaiting_review"
        ws.current_step = payload["type"]
        ws.snapshot["waiting_for"] = payload
    else:
        ws.status = "failed" if (result.get("errors") and not result.get("proposal_id") and not result.get("top_job_ids")) else "completed"
        ws.current_step = "end"
        if ws.status == "failed":
            ws.error = "; ".join(result["errors"])[:500]
    db.commit()


def start_session(db: Session, user_id: int, refresh: bool = False, weights: dict | None = None) -> WorkflowSession:
    ws = WorkflowSession(id=uuid.uuid4().hex, user_id=user_id, mode="full", status="running")
    db.add(ws)
    db.commit()
    try:
        result = persistent_graph().invoke({"user_id": user_id, "mode": "full", "refresh": refresh, "weights": weights,
                                            "trace": [], "errors": [], "retries": 0, "regenerations": 0},
                                           {"configurable": {"thread_id": ws.id}})
        _apply(db, ws, result)
    except Exception as e:
        db.rollback()
        ws.status, ws.error = "failed", f"{type(e).__name__}: {e}"[:500]
        db.commit()
    return ws


def get_session(db: Session, user_id: int, session_id: str) -> WorkflowSession | None:
    return db.scalar(select(WorkflowSession).where(WorkflowSession.id == session_id, WorkflowSession.user_id == user_id))


def resume_session(db: Session, ws: WorkflowSession, value: dict, expected: str) -> WorkflowSession:
    if ws.status != expected:
        raise ValueError(f"session is '{ws.status}', expected '{expected}'")
    try:
        result = persistent_graph().invoke(Command(resume=value), {"configurable": {"thread_id": ws.id}})
        _apply(db, ws, result)
    except Exception as e:
        db.rollback()
        ws.status, ws.error = "failed", f"{type(e).__name__}: {e}"[:500]
        db.commit()
    return ws
