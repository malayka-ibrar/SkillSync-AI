from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.models import (User, UserProfile, UserPreference, Skill, UserSkill, JobMatch)
from app.services.skills import canonicalize, display_name, kind_of, level_to_int
from app.services.matching import ProfileCtx
from app.utils.text import sha


def get_or_create_skill(db: Session, name: str, kind: str | None = None) -> Skill:
    canon = canonicalize(name)
    sk = db.scalar(select(Skill).where(Skill.name == canon))
    if not sk:
        sk = Skill(name=canon, display_name=display_name(canon) if canon != name.strip().lower() or canon in _known() else name.strip(),
                   kind=kind or kind_of(canon))
        db.add(sk)
        db.flush()
    return sk


def _known():
    from app.services.skills import _T
    return _T


def ensure_profile(db: Session, user: User) -> tuple[UserProfile, UserPreference]:
    if not user.profile:
        user.profile = UserProfile(user_id=user.id)
    if not user.preferences:
        user.preferences = UserPreference(user_id=user.id)
    db.flush()
    return user.profile, user.preferences


def user_skill_names(user: User) -> set[str]:
    return {us.skill.name for us in user.skills}


def profile_ctx(user: User) -> ProfileCtx:
    p, pr = user.profile, user.preferences
    return ProfileCtx(
        skills=user_skill_names(user), level=p.experience_level, years=p.years_experience,
        categories=list(pr.preferred_categories or []), min_budget=pr.min_budget, max_budget=pr.max_budget,
        currency=pr.currency, budget_period=pr.budget_period, work_mode=pr.work_mode,
        locations=list(pr.preferred_locations or []), embedding=p.embedding)


def profile_text(user: User) -> str:
    p = user.profile
    exp = " ".join(f"{e.get('title','')} {e.get('company','')} {e.get('description','')}" for e in (p.work_experience or []))
    edu = " ".join(f"{e.get('degree','')} {e.get('field','')} {e.get('institution','')}" for e in (p.education or []))
    cert = " ".join(c.get("name", "") for c in (p.certifications or []))
    sk = " ".join(sorted(display_name(s) for s in user_skill_names(user)))
    return f"{p.headline}. {p.bio}. Skills: {sk}. {exp} {edu} {cert}".strip()


def profile_signature(user: User) -> str:
    """Hash of everything that affects matching. Used to detect real changes."""
    p, pr = user.profile, user.preferences
    return sha(p.headline, p.bio, p.experience_level, str(p.years_experience), str(p.work_experience),
               str(sorted(user_skill_names(user))), str(sorted(pr.preferred_categories or [])),
               str(pr.min_budget), str(pr.max_budget), pr.currency, pr.budget_period, pr.work_mode,
               str(sorted(pr.preferred_locations or [])))


def mark_profile_changed(db: Session, user: User):
    """Bump the profile version and invalidate this user's cached matches (applications/saved jobs untouched)."""
    user.profile.version += 1
    db.execute(update(JobMatch).where(JobMatch.user_id == user.id).values(is_stale=True))
    db.flush()


def completeness(user: User) -> tuple[int, list[str]]:
    p, pr = user.profile, user.preferences
    checks = [
        ("headline", bool(p.headline.strip())), ("biography", len(p.bio.strip()) >= 40),
        ("at least 3 skills", len(user.skills) >= 3), ("experience level", bool(p.experience_level)),
        ("work experience", bool(p.work_experience)), ("education", bool(p.education)),
        ("portfolio, GitHub or LinkedIn link", bool(p.portfolio_url or p.github_url or p.linkedin_url)),
        ("preferred categories", bool(pr.preferred_categories)),
        ("budget range", pr.min_budget is not None or pr.max_budget is not None),
        ("work mode preference", pr.work_mode != "any"),
    ]
    missing = [n for n, ok in checks if not ok]
    return int(100 * (len(checks) - len(missing)) / len(checks)), missing
