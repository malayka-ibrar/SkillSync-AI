from typing import TypedDict, Literal, Any


class WorkflowState(TypedDict, total=False):
    # inputs
    user_id: int
    mode: Literal["recommend", "full", "proposal", "approve"]
    refresh: bool                 # job finder agent: run live discovery
    weights: dict | None
    # agent 1 - job finder (profile, discovery, matching, ranking)
    profile_summary: dict
    discovery_report: dict
    match_count: int
    suitable_count: int
    min_score: float
    retries: int
    top_job_ids: list[int]
    ranking_report: dict
    no_results: bool
    # agent 2 - application (proposal, then tracking/feedback after approval)
    selected_job_id: int
    tone: str
    proposal_id: int
    proposal_preview: dict
    review_action: str            # approve | regenerate | save
    review_content: str | None
    regenerations: int
    application: dict
    feedback_summary: dict
    # bookkeeping
    errors: list[str]
    trace: list[str]
