from app.services.skills import display_name
from app.models import Job, JobMatch, Proposal, Application, UserSkill


def job_out(j: Job, full: bool = False, match: JobMatch | None = None) -> dict:
    d = {
        "id": j.id, "title": j.title, "company": j.company, "category": j.category,
        "description": j.description if full else (j.description[:400] + ("…" if len(j.description) > 400 else "")),
        "skills": [display_name(js.skill.name) for js in j.skills], "experience_level": j.experience_level,
        "remote_status": j.remote_status, "location": j.location, "budget_min": j.budget_min,
        "budget_max": j.budget_max, "currency": j.currency, "budget_period": j.budget_period, "url": j.url,
        "source": {"name": j.source.name, "display_name": j.source.display_name, "attribution": j.source.attribution},
        "published_at": j.published_at, "discovered_at": j.discovered_at, "last_seen_at": j.last_seen_at,
        "updated_at": j.updated_at, "is_active": j.is_active, "suspicious_content": j.suspicious_content,
    }
    if match is not None:
        d["match"] = match_out(match)
    return d


def match_out(m: JobMatch) -> dict:
    return {
        "score": m.score, "percent": round(m.score * 100), "skills_score": m.skills_score,
        "experience_score": m.experience_score, "category_score": m.category_score, "budget_score": m.budget_score,
        "preference_score": m.preference_score, "semantic_score": m.semantic_score,
        "matched_skills": [display_name(s) for s in m.matched_skills], "missing_skills": [display_name(s) for s in m.missing_skills],
        "missing_info": m.missing_info, "explanation": m.explanation, "details": m.details,
        "rank": m.rank, "rank_score": m.rank_score, "rank_explanation": m.rank_explanation,
        "is_stale": m.is_stale, "computed_at": m.computed_at,
    }


def proposal_out(p: Proposal) -> dict:
    return {"id": p.id, "job_id": p.job_id, "job_title": p.job.title if p.job else "", "company": p.job.company if p.job else "",
            "tone": p.tone, "content": p.content, "status": p.status, "generation_method": p.generation_method,
            "is_template": p.generation_method == "template", "generation_note": p.generation_note,
            "version": p.version, "created_at": p.created_at, "updated_at": p.updated_at, "approved_at": p.approved_at}


def application_out(a: Application) -> dict:
    return {"id": a.id, "job_id": a.job_id, "job": job_out(a.job), "proposal_id": a.proposal_id, "status": a.status,
            "notes": a.notes, "status_history": a.status_history, "created_at": a.created_at, "updated_at": a.updated_at}


def skill_out(us: UserSkill) -> dict:
    return {"id": us.skill_id, "name": us.skill.display_name, "key": us.skill.name, "kind": us.skill.kind,
            "proficiency": us.proficiency, "source": us.source}
