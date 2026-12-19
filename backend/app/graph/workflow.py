"""LangGraph orchestration of the two agents.

  Agent 1 - job_finder_agent:  profile analysis -> job discovery -> matching -> (widen search if needed) -> ranking
  Agent 2 - application_agent: writes the proposal; after approval, tracks the application and learns from feedback

START -> [route by mode]
  recommend/full: job_finder_agent -> (recommend or no results: END | full: await_selection [human interrupt])
        await_selection -> application_agent (writes proposal) -> review_gate [human interrupt]
        review_gate: approve -> application_agent (tracks + learns) -> END
                     regenerate -> application_agent (rewrites) | save -> review_gate | limit -> END
  proposal: application_agent (writes proposal) -> END
  approve:  application_agent (tracks + learns) -> END
"""
import logging
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from app.core.config import settings
from app.graph.state import WorkflowState
from app.agents.job_finder_agent import job_finder_agent_node
from app.agents.application_agent import application_agent_node, is_tracking_task
from app.database.session import SessionLocal
from app.models import Proposal
from sqlalchemy import select

log = logging.getLogger("skillsync.graph")
MAX_REGENERATIONS = 5


def route_start(state) -> str:
    return "application_agent" if state.get("mode") in ("proposal", "approve") else "job_finder_agent"


def after_job_finder(state) -> str:
    if state.get("no_results") or state.get("mode") == "recommend":
        return END
    return "await_selection"


def await_selection(state):
    """Human-in-the-loop #1: user picks a job (and tone). Execution pauses here until resumed."""
    choice = interrupt({"type": "select_job", "top_job_ids": state.get("top_job_ids", [])})
    return {"selected_job_id": int(choice["job_id"]), "tone": choice.get("tone", "professional"),
            "trace": state.get("trace", []) + ["user_selected_job"]}


def after_application(state) -> str:
    if is_tracking_task(state):
        return END  # application recorded and feedback analysed: done
    if state.get("errors") and not state.get("proposal_id"):
        return END
    return END if state.get("mode") == "proposal" else "review_gate"


def review_gate(state):
    """Human-in-the-loop #2: user reviews the proposal: approve / regenerate / save edits."""
    resp = interrupt({"type": "review_proposal", "proposal_id": state.get("proposal_id")})
    action = resp.get("action", "approve")
    out = {"review_action": action, "review_content": resp.get("content"),
           "trace": state.get("trace", []) + [f"user_review:{action}"]}
    if resp.get("tone"):
        out["tone"] = resp["tone"]
    if action == "save" and resp.get("content"):
        db = SessionLocal()
        try:
            p = db.scalar(select(Proposal).where(Proposal.id == state["proposal_id"], Proposal.user_id == state["user_id"]))
            if p:
                p.content = resp["content"]
                db.commit()
        finally:
            db.close()
        out["regenerations"] = state.get("regenerations", 0) + 1
    return out


def after_review(state) -> str:
    a = state.get("review_action")
    if state.get("regenerations", 0) >= MAX_REGENERATIONS and a != "approve":
        return END
    return {"approve": "application_agent", "regenerate": "application_agent", "save": "review_gate"}.get(a, END)


def build_graph(checkpointer=None):
    g = StateGraph(WorkflowState)
    # the two agents
    g.add_node("job_finder_agent", job_finder_agent_node)
    g.add_node("application_agent", application_agent_node)
    # the two points where the user decides (not agents: they only pause and wait)
    g.add_node("await_selection", await_selection)
    g.add_node("review_gate", review_gate)

    g.add_conditional_edges(START, route_start, ["job_finder_agent", "application_agent"])
    g.add_conditional_edges("job_finder_agent", after_job_finder, [END, "await_selection"])
    g.add_edge("await_selection", "application_agent")
    g.add_conditional_edges("application_agent", after_application, [END, "review_gate"])
    g.add_conditional_edges("review_gate", after_review, ["application_agent", "review_gate", END])
    return g.compile(checkpointer=checkpointer)


_checkpointer = None
_pg_conn = None
_persistent = None
_ephemeral = None
checkpointer_kind = "none"


def get_checkpointer():
    """PostgreSQL-backed checkpointer (persists across restarts); falls back to in-memory if unavailable."""
    global _checkpointer, _pg_conn, checkpointer_kind
    if _checkpointer is not None:
        return _checkpointer
    try:
        import psycopg
        from psycopg.rows import dict_row
        from langgraph.checkpoint.postgres import PostgresSaver
        _pg_conn = psycopg.connect(settings.psycopg_url, autocommit=True, row_factory=dict_row, prepare_threshold=None)
        _checkpointer = PostgresSaver(_pg_conn)
        _checkpointer.setup()
        checkpointer_kind = "postgres"
    except Exception as e:
        log.warning("Postgres checkpointer unavailable (%s); using in-memory checkpoints.", type(e).__name__)
        from langgraph.checkpoint.memory import InMemorySaver
        _checkpointer = InMemorySaver()
        checkpointer_kind = "memory"
    return _checkpointer


def persistent_graph():
    """Graph with checkpointing: used for human-in-the-loop sessions."""
    global _persistent
    if _persistent is None:
        _persistent = build_graph(get_checkpointer())
    return _persistent


def ephemeral_graph():
    """Same graph, no checkpoints: used for one-shot recommend/proposal/approve runs."""
    global _ephemeral
    if _ephemeral is None:
        _ephemeral = build_graph()
    return _ephemeral
