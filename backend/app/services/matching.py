"""Deterministic, explainable scoring. All numbers are computed in Python (never by an LLM)."""
from dataclasses import dataclass, field
from app.core.config import settings
from app.services.skills import level_to_int, category_of_skill, display_name, kind_of

DEFAULT_WEIGHTS_KEYS = ("skills", "experience", "category", "budget", "preferences")
_YEAR_FACTOR = {"hourly": 2080, "monthly": 12, "yearly": 1}

# Skill scoring constants (see _skills for how they combine)
_SOFT_SKILL_WEIGHT = 0.5    # soft skills (communication, leadership...) count half: they are rarely the deciding requirement
_UNSEEN_REQUIREMENT = 1.0   # one extra, unlisted requirement: a job that lists a single skill is weak evidence, not a 100% fit
_DEPTH_TARGET = 4           # matching this many of your skills (or all of them, if you list fewer) counts as full depth
_NO_SKILLS_CAP = 0.30       # a job with no recognisable skills can only be judged by text similarity, so it stays low
# Skill-fit gate: experience/category/budget/preferences only count fully once skill fit reaches _GATE_FULL_AT.
# With no skill fit at all they count _GATE_FLOOR of their weight, so a job you can't do never ranks high on extras alone.
_GATE_FLOOR, _GATE_FULL_AT = 0.4, 0.6


@dataclass
class ProfileCtx:
    skills: set[str]
    level: str = "entry"
    years: float = 0
    categories: list[str] = field(default_factory=list)
    min_budget: float | None = None
    max_budget: float | None = None
    currency: str = "USD"
    budget_period: str = "yearly"
    work_mode: str = "any"
    locations: list[str] = field(default_factory=list)
    embedding: list[float] | None = None


@dataclass
class JobCtx:
    skills: set[str]
    category: str = "Other"
    level: str | None = None
    remote_status: str = "unknown"
    location: str = ""
    budget_min: float | None = None
    budget_max: float | None = None
    currency: str = "USD"
    budget_period: str = "yearly"
    embedding: list[float] | None = None


def normalise_weights(w: dict | None) -> dict:
    base = dict(settings.match_weights)
    if w:
        for k in DEFAULT_WEIGHTS_KEYS:
            if k in w and w[k] is not None:
                if w[k] < 0:
                    raise ValueError("weights must be non-negative")
                base[k] = float(w[k])
    total = sum(base[k] for k in DEFAULT_WEIGHTS_KEYS)
    if total <= 0:
        raise ValueError("weights must sum to more than zero")
    return {k: base[k] / total for k in DEFAULT_WEIGHTS_KEYS}


def _skill_weight(s: str) -> float:
    return 1.0 if kind_of(s) == "technical" else _SOFT_SKILL_WEIGHT


def _skills(p: ProfileCtx, j: JobCtx, semantic: float, missing: list[str]):
    """skill score = 0.55 * coverage + 0.25 * depth + 0.20 * semantic
    coverage: share of the job's listed skills you have (soft skills count half), plus one unseen requirement,
              so "1 of 1" is 50%, not 100%.
    depth:    how many of YOUR skills the job uses (full at _DEPTH_TARGET, or all of yours if you list fewer)."""
    matched = sorted(p.skills & j.skills)
    miss = sorted(j.skills - p.skills)
    if j.skills:
        coverage = sum(_skill_weight(s) for s in matched) / (sum(_skill_weight(s) for s in j.skills) + _UNSEEN_REQUIREMENT)
        depth = min(1.0, len(matched) / min(_DEPTH_TARGET, len(p.skills))) if p.skills else 0.0
        score = 0.55 * coverage + 0.25 * depth + 0.20 * semantic
        note = f"{len(matched)} of {len(j.skills)} listed skills matched"
    else:
        missing.append("job skills not listed")
        score = min(_NO_SKILLS_CAP, 0.1 + 0.5 * semantic)  # only semantic evidence available, capped
        note = "job lists no recognisable skills; judged by text similarity only"
    if not p.skills:
        missing.append("profile has no skills")
        score = min(score, 0.15)
    return score, matched, miss, note


def _experience(p: ProfileCtx, j: JobCtx, missing: list[str]):
    jl, ul = level_to_int(j.level), level_to_int(p.level) or 0
    if jl is None:
        missing.append("job experience level not stated")
        return 0.6, "job does not state an experience level"
    d = ul - jl
    table = {0: 1.0, 1: 0.85, 2: 0.7, -1: 0.5, -2: 0.15}
    return table.get(d, 0.5), f"job wants {j.level}, you are {p.level}"


# Neighbouring categories: e.g. a "Backend Engineer" (Web Development) is close to a Software Development preference.
_TECH_FAMILY = {"Software Development", "Web Development", "Mobile Development", "DevOps & Cloud",
                "Data & Analytics", "Data Science & AI"}


def _category(p: ProfileCtx, j: JobCtx, missing: list[str]):
    inferred = {category_of_skill(s) for s in p.skills} - {None}
    if p.categories:
        if j.category in p.categories:
            return 1.0, f"'{j.category}' is one of your preferred categories"
        if j.category in inferred:
            return 0.7, f"'{j.category}' matches your skills though not a preferred category"
        if j.category in _TECH_FAMILY and _TECH_FAMILY & set(p.categories):
            return 0.5, f"'{j.category}' is close to your preferred categories"
        return 0.1, f"'{j.category}' is outside your preferred categories"
    if inferred:
        missing.append("no preferred categories set")
        return (0.7 if j.category in inferred else 0.2), "judged from your skills (no preferred categories set)"
    missing.append("no preferred categories set")
    return 0.4, "no categories or skills to compare"


def _yearly(v: float | None, period: str) -> float | None:
    return None if v is None else v * _YEAR_FACTOR.get(period, 1)


def _budget(p: ProfileCtx, j: JobCtx, missing: list[str]):
    if j.budget_min is None and j.budget_max is None:
        missing.append("job budget not listed")
        return 0.5, "job does not list a budget"
    if p.min_budget is None and p.max_budget is None:
        missing.append("no budget preference set")
        return 0.5, "you have not set a budget range"
    if (j.currency or "USD").upper() != (p.currency or "USD").upper():
        missing.append("currency differs")
        return 0.5, f"budget currencies differ ({j.currency} vs {p.currency}); not converted"
    jmin = _yearly(j.budget_min if j.budget_min is not None else j.budget_max, j.budget_period)
    jmax = _yearly(j.budget_max if j.budget_max is not None else j.budget_min, j.budget_period)
    pmin = _yearly(p.min_budget, p.budget_period) or 0
    pmax = _yearly(p.max_budget, p.budget_period) or float("inf")
    if jmax < pmin:
        ratio = jmax / pmin if pmin else 0
        return max(0.0, min(0.4, ratio * 0.4)), "job pays below your minimum"
    if jmin > pmax:
        return 0.9, "job pays above your stated maximum (good)"
    return 1.0, "job budget overlaps your range"


def _preferences(p: ProfileCtx, j: JobCtx, missing: list[str]):
    parts, notes = [], []
    if p.work_mode == "any":
        parts.append(1.0); notes.append("no work-mode preference")
    elif j.remote_status == "unknown":
        missing.append("job work mode unknown")
        parts.append(0.5); notes.append("job work mode unknown")
    elif j.remote_status == p.work_mode:
        parts.append(1.0); notes.append(f"{j.remote_status} matches your preference")
    elif {j.remote_status, p.work_mode} == {"hybrid", "remote"} or {j.remote_status, p.work_mode} == {"hybrid", "onsite"}:
        parts.append(0.6); notes.append(f"job is {j.remote_status}, you prefer {p.work_mode}")
    else:
        parts.append(0.1); notes.append(f"job is {j.remote_status}, you prefer {p.work_mode}")
    if j.remote_status in ("onsite", "hybrid") and p.locations:
        loc = (j.location or "").lower()
        hit = any(l.lower() in loc for l in p.locations if l)
        parts.append(1.0 if hit else 0.2)
        notes.append("location matches" if hit else "location not in your preferred list")
    return sum(parts) / len(parts), "; ".join(notes)


def score_job(p: ProfileCtx, j: JobCtx, weights: dict | None = None, semantic: float = 0.0) -> dict:
    w = normalise_weights(weights)
    missing: list[str] = []
    s_sk, matched, miss, n_sk = _skills(p, j, semantic, missing)
    s_ex, n_ex = _experience(p, j, missing)
    s_ca, n_ca = _category(p, j, missing)
    s_bu, n_bu = _budget(p, j, missing)
    s_pr, n_pr = _preferences(p, j, missing)
    # Gate: the non-skill factors are scaled by skill fit (skipped if the user turned the skills weight off).
    gate = _GATE_FLOOR + (1 - _GATE_FLOOR) * min(1.0, s_sk / _GATE_FULL_AT) if w["skills"] > 0 else 1.0
    total = w["skills"] * s_sk + gate * (w["experience"] * s_ex + w["category"] * s_ca +
                                         w["budget"] * s_bu + w["preferences"] * s_pr)
    if missing:  # never a perfect score when important information is absent
        total = min(total, 0.95)
    total = round(max(0.0, min(1.0, total)), 4)
    top = ", ".join(display_name(s) for s in matched[:4]) or "none"
    explanation = (f"Skills: {n_sk} (matched: {top}). Experience: {n_ex}. Category: {n_ca}. "
                   f"Budget: {n_bu}. Preferences: {n_pr}.")
    if gate < 0.9:
        explanation += f" Low skill fit, so the other factors count {gate:.0%} of their weight."
    if missing:
        explanation += f" Score is capped because: {', '.join(sorted(set(missing)))}."
    return {
        "score": total, "skills_score": round(s_sk, 4), "experience_score": round(s_ex, 4),
        "category_score": round(s_ca, 4), "budget_score": round(s_bu, 4), "preference_score": round(s_pr, 4),
        "semantic_score": round(semantic, 4), "matched_skills": matched, "missing_skills": miss,
        "missing_info": sorted(set(missing)), "explanation": explanation,
        "details": {"skills": n_sk, "experience": n_ex, "category": n_ca, "budget": n_bu, "preferences": n_pr,
                    "weights": w, "skill_fit_gate": round(gate, 4)},
    }
