from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user
from app.api.serializers import skill_out
from app.agents.job_finder_agent import analyse_profile
from app.models import User, UserSkill
from app.schemas.schemas import ProfileUpdate, SkillIn
from app.services.profiles import ensure_profile, get_or_create_skill, mark_profile_changed, profile_signature
from app.services.recommendations import recompute_user
from app.services.skills import CATEGORIES, canonicalize

router = APIRouter(prefix="/profile", tags=["profile"])


def profile_out(u: User) -> dict:
    p, pr = u.profile, u.preferences
    return {
        "full_name": u.full_name, "email": u.email, "headline": p.headline, "bio": p.bio,
        "experience_level": p.experience_level, "years_experience": p.years_experience,
        "work_experience": p.work_experience, "education": p.education, "certifications": p.certifications,
        "portfolio_url": p.portfolio_url, "github_url": p.github_url, "linkedin_url": p.linkedin_url,
        "weekly_availability": p.weekly_availability, "version": p.version,
        "skills": [skill_out(s) for s in sorted(u.skills, key=lambda s: s.skill.display_name.lower())],
        "preferences": {"preferred_categories": pr.preferred_categories, "min_budget": pr.min_budget,
                        "max_budget": pr.max_budget, "currency": pr.currency, "budget_period": pr.budget_period,
                        "work_mode": pr.work_mode, "preferred_locations": pr.preferred_locations},
        "analysis": {k: v for k, v in (p.analysis or {}).items() if k != "signature"},
        "available_categories": CATEGORIES,
    }


def _refresh(db: Session, user: User, changed: bool) -> dict:
    if not changed:
        return {"recommendations_updated": False}
    mark_profile_changed(db, user)
    db.commit()
    result = recompute_user(user.id)
    db.expire_all()
    return {"recommendations_updated": True, "suitable_count": result.get("suitable_count", 0),
            "jobs_scored": result.get("match_count", 0)}


@router.get("")
def get_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ensure_profile(db, user)
    db.commit()
    if not user.profile.analysis:
        analyse_profile(db, user.id)
        db.refresh(user)
    return profile_out(user)


@router.put("")
def update_profile(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p, pr = ensure_profile(db, user)
    before = profile_signature(user)
    data = body.model_dump(exclude_unset=True)
    if "full_name" in data and data["full_name"]:
        user.full_name = data["full_name"].strip()
    for f in ("headline", "bio", "experience_level", "years_experience", "portfolio_url", "github_url", "linkedin_url", "weekly_availability"):
        if f in data and data[f] is not None:
            setattr(p, f, data[f])
    for f in ("work_experience", "education", "certifications"):
        if f in data and data[f] is not None:
            setattr(p, f, [x for x in data[f]])
    for f in ("preferred_categories", "preferred_locations"):
        if f in data and data[f] is not None:
            setattr(pr, f, [s.strip() for s in data[f] if s.strip()])
    for f in ("currency", "budget_period", "work_mode"):
        if f in data and data[f]:
            setattr(pr, f, data[f])
    if data.get("clear_budget"):
        pr.min_budget = pr.max_budget = None
    else:
        for f in ("min_budget", "max_budget"):
            if f in data:
                setattr(pr, f, data[f])
    if pr.min_budget is not None and pr.max_budget is not None and pr.min_budget > pr.max_budget:
        raise HTTPException(422, "min_budget cannot exceed max_budget")
    db.flush()
    changed = profile_signature(user) != before
    db.commit()
    info = _refresh(db, user, changed)
    analyse_profile(db, user.id)
    db.refresh(user)
    return {**profile_out(user), **info}


@router.post("/skills", status_code=201)
def add_skill(body: SkillIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    ensure_profile(db, user)
    sk = get_or_create_skill(db, body.name, body.kind)
    us = db.scalar(select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == sk.id))
    if us:
        us.proficiency, us.source = body.proficiency, "manual"
        changed = False
    else:
        db.add(UserSkill(user_id=user.id, skill_id=sk.id, proficiency=body.proficiency, source="manual"))
        changed = True
    a = dict(user.profile.analysis or {})
    a["dismissed_skills"] = [s for s in a.get("dismissed_skills", []) if s != sk.name]
    user.profile.analysis = a
    db.commit()
    db.refresh(user)
    info = _refresh(db, user, changed)
    analyse_profile(db, user.id)
    db.refresh(user)
    return {"skills": [skill_out(s) for s in user.skills], **info}


@router.delete("/skills/{skill_id}")
def remove_skill(skill_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    us = db.scalar(select(UserSkill).where(UserSkill.user_id == user.id, UserSkill.skill_id == skill_id))
    if not us:
        raise HTTPException(404, "Skill not found on your profile")
    a = dict(user.profile.analysis or {})
    a["dismissed_skills"] = sorted(set(a.get("dismissed_skills", [])) | {us.skill.name})  # don't re-extract from bio
    user.profile.analysis = a
    db.delete(us)
    db.commit()
    db.refresh(user)
    info = _refresh(db, user, True)
    analyse_profile(db, user.id)
    db.refresh(user)
    return {"skills": [skill_out(s) for s in user.skills], **info}
