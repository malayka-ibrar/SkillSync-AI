"""Agent 1 of 2 - Job Finder Agent.

Does all the work up to a ranked shortlist, in four steps:
  1. profile analysis   - extracts skills from your own text, completeness score, embedding cache
  2. job discovery      - runs permitted crawlers (per-source intervals respected) or reports stored jobs
  3. matching           - Python scoring (services/matching.py) + cached semantic similarity
  4. ranking            - match score + freshness + learned feedback, with de-duplication
If no job is suitable it widens the search itself (relaxed threshold, optional re-crawl) up to MAX_RETRIES times.
"""
from datetime import datetime, timezone
from sqlalchemy import select, func
from app.core.config import settings
from app.database.session import SessionLocal
from app.models import User, UserSkill, Job, JobMatch
from app.services import embeddings
from app.services.discovery import run_discovery
from app.services.matching import JobCtx, score_job, normalise_weights
from app.services.profiles import (ensure_profile, get_or_create_skill, profile_text, profile_signature,
                                   completeness, user_skill_names, profile_ctx)
from app.services.skills import extract_skills, display_name, category_of_skill
from app.utils.text import sha

MAX_RETRIES = 2
MIN_SCORE_STEPS = [0.25, 0.15, 0.05]  # threshold used on each retry when nothing suitable was found


# ---- from the former profile_agent.py ----
def analyse_profile(db, user_id: int) -> dict:
    user = db.get(User, user_id)
    if not user:
        raise ValueError("user not found")
    p, pr = ensure_profile(db, user)
    # 1. extract skills from the user's own free text (never from anyone else's text)
    free = " ".join([p.headline, p.bio] + [f"{e.get('title','')} {e.get('description','')}" for e in (p.work_experience or [])]
                    + [c.get("name", "") for c in (p.certifications or [])])
    dismissed = set((p.analysis or {}).get("dismissed_skills", []))
    added = []
    for s in extract_skills(free):
        if s in dismissed or s in user_skill_names(user):
            continue
        sk = get_or_create_skill(db, s)
        user.skills.append(UserSkill(user_id=user.id, skill_id=sk.id, skill=sk, source="extracted"))
        added.append(s)
    db.flush()
    changed = bool(added)
    # 2. embedding cache
    text = profile_text(user)
    h = sha(text)
    if p.embedding_hash != h:
        p.embedding = embeddings.embed_texts([text])[0]
        p.embedding_hash = h
        changed = True
    # 3. completeness + normalised summary
    score, missing = completeness(user)
    inferred = sorted({category_of_skill(s) for s in user_skill_names(user)} - {None})
    sig = profile_signature(user)
    prev_sig = (p.analysis or {}).get("signature")
    p.analysis = {**(p.analysis or {}), "completeness": score, "missing": missing, "signature": sig,
                  "inferred_categories": inferred, "extracted_skills_added": added,
                  "embedding_backend": embeddings.backend_name()}
    if changed and prev_sig == sig:
        pass
    db.commit()
    return {"completeness": score, "missing": missing, "skills": sorted(display_name(s) for s in user_skill_names(user)),
            "skills_added_from_text": [display_name(a) for a in added], "inferred_categories": inferred,
            "experience_level": p.experience_level, "profile_version": p.version,
            "embedding_backend": p.analysis["embedding_backend"], "changed_since_last_analysis": prev_sig != sig}


# ---- from the former matching_agent.py ----
def job_text(job: Job) -> str:
    return f"{job.title}. {job.category}. {' '.join(display_name(js.skill.name) for js in job.skills)}. {job.description[:1500]}"


def ensure_job_embeddings(db, jobs: list[Job]):
    stale = [j for j in jobs if j.embedding_hash != j.content_hash or not j.embedding]
    for i in range(0, len(stale), 64):
        batch = stale[i:i + 64]
        vecs = embeddings.embed_texts([job_text(j) for j in batch])
        for j, v in zip(batch, vecs):
            j.embedding, j.embedding_hash = v, j.content_hash
    if stale:
        db.flush()


def job_ctx(job: Job) -> JobCtx:
    return JobCtx(skills={js.skill.name for js in job.skills}, category=job.category, level=job.experience_level,
                  remote_status=job.remote_status, location=job.location, budget_min=job.budget_min,
                  budget_max=job.budget_max, currency=job.currency, budget_period=job.budget_period,
                  embedding=job.embedding)


def run_matching(db, user_id: int, weights: dict | None = None) -> int:
    user = db.get(User, user_id)
    pctx = profile_ctx(user)
    w = normalise_weights(weights)
    jobs = db.scalars(select(Job).where(Job.is_active.is_(True)).order_by(Job.published_at.desc().nullslast()).limit(3000)).unique().all()
    ensure_job_embeddings(db, jobs)
    existing = {m.job_id: m for m in db.scalars(select(JobMatch).where(JobMatch.user_id == user_id)).unique()}
    active_ids = {j.id for j in jobs}
    for jid, m in existing.items():
        if jid not in active_ids:
            db.delete(m)  # job expired -> drop its match
    for j in jobs:
        sem = embeddings.cosine(pctx.embedding, j.embedding)
        res = score_job(pctx, job_ctx(j), w, sem)
        m = existing.get(j.id) or JobMatch(user_id=user_id, job_id=j.id)
        for k, v in res.items():
            setattr(m, k, v)
        m.profile_version, m.is_stale = user.profile.version, False
        m.rank, m.rank_score, m.rank_explanation = None, None, ""
        if m.id is None:
            db.add(m)
    db.commit()
    return len(jobs)


# ---- from the former ranking_agent.py ----
W_MATCH, W_FRESH, W_FEEDBACK = 0.80, 0.15, 0.05


def freshness(published_at, discovered_at) -> float:
    ref = published_at or discovered_at
    if not ref:
        return 0.3
    age_days = max(0.0, (datetime.now(timezone.utc) - ref).total_seconds() / 86400)
    return max(0.0, 1.0 - age_days / 30.0)  # linear decay over 30 days


def feedback_boost(pref, job_skills: set[str], category: str) -> float:
    sw, cw = (pref.learned_skill_weights or {}), (pref.learned_category_weights or {})
    vals = [sw[s] for s in job_skills if s in sw]
    b = (sum(vals) / len(vals) if vals else 0.0) + cw.get(category, 0.0)
    return max(-1.0, min(1.0, b))


def run_ranking(db, user_id: int, min_score: float = 0.0) -> dict:
    user = db.get(User, user_id)
    matches = db.scalars(select(JobMatch).where(JobMatch.user_id == user_id, JobMatch.is_stale.is_(False),
                                                JobMatch.score >= min_score)).unique().all()
    scored = []
    for m in matches:
        j = m.job
        fr = freshness(j.published_at, j.discovered_at)
        fb = feedback_boost(user.preferences, {js.skill.name for js in j.skills}, j.category)
        rs = W_MATCH * m.score + W_FRESH * fr + W_FEEDBACK * (0.5 + 0.5 * fb)
        m.rank_score = round(rs, 4)
        why = f"match {m.score:.0%}, freshness {fr:.0%}"
        if abs(fb) > 0.01:
            why += f", your past feedback {'raised' if fb > 0 else 'lowered'} this"
        m.rank_explanation = why
        m.rank = None
        scored.append(m)
    scored.sort(key=lambda m: (-m.rank_score, m.job_id))
    seen, ranked, dupes = set(), [], 0
    for m in scored:
        if m.job.dedupe_hash in seen:
            dupes += 1
            continue
        seen.add(m.job.dedupe_hash)
        ranked.append(m)
    for i, m in enumerate(ranked, 1):
        m.rank = i
    db.commit()
    return {"ranked": len(ranked), "duplicates_removed": dupes, "top_job_ids": [m.job_id for m in ranked[:10]]}


# ---- the agent ----
def discover_jobs(db, live: bool, trigger: str) -> dict:
    if live:
        return run_discovery(db, trigger=trigger)
    total = db.scalar(select(func.count()).select_from(Job).where(Job.is_active.is_(True)))
    return {"skipped_live_fetch": True, "total_active_jobs": total, "sources": []}


def count_suitable(db, user_id: int, min_score: float) -> int:
    return len(db.scalars(select(JobMatch.id).where(JobMatch.user_id == user_id, JobMatch.score >= min_score)).all())


def job_finder_agent_node(state):
    """Profile -> discovery -> matching -> (widen search if nothing suitable) -> ranking. One step failing is recorded
    in `errors` and the agent carries on where it can, exactly like the former separate agents did."""
    uid = state["user_id"]
    trace, errors = list(state.get("trace", [])), list(state.get("errors", []))
    out: dict = {}

    def step(name, fn):
        db = SessionLocal()
        try:
            res = fn(db)
            trace.append(f"job_finder.{name}")
            return res
        except Exception as e:
            db.rollback()
            errors.append(f"{name}: {type(e).__name__}: {e}")
            trace.append(f"job_finder.{name}:error")
            return None
        finally:
            db.close()

    summary = step("profile_analysis", lambda db: analyse_profile(db, uid))
    if summary is not None:
        out["profile_summary"] = summary

    retries = state.get("retries", 0)
    min_score = state.get("min_score", settings.MIN_SUITABLE_SCORE)
    nothing_suitable = bool(state.get("no_results"))
    while True:
        live = bool(state.get("refresh")) or (settings.REFINE_FETCHES_SOURCES and retries > 0 and nothing_suitable)
        report = step("job_discovery", lambda db: discover_jobs(db, live, state.get("mode", "workflow")))
        out["discovery_report"] = report if report is not None else {"error": errors[-1]}

        counts = step("intelligent_matching",
                      lambda db: (lambda n: (n, count_suitable(db, uid, min_score)))(run_matching(db, uid, state.get("weights"))))
        match_count, suitable = counts if counts is not None else (0, 0)
        nothing_suitable = suitable == 0
        out.update(match_count=match_count, suitable_count=suitable, min_score=min_score, no_results=nothing_suitable)

        if errors and not match_count:
            break  # nothing could be matched: give up
        if suitable > 0:
            ranked = step("job_ranking", lambda db: run_ranking(db, uid, min_score))
            if ranked is not None:
                out.update(top_job_ids=ranked["top_job_ids"], ranking_report=ranked)
            break
        if retries >= MAX_RETRIES:
            break
        retries += 1
        min_score = MIN_SCORE_STEPS[min(retries, len(MIN_SCORE_STEPS) - 1)]
        trace.append(f"job_finder.refine_search(retry {retries}, relaxed threshold)")

    if out["no_results"]:
        trace.append("job_finder.no_results")
    return {**out, "retries": retries, "trace": trace, "errors": errors}
