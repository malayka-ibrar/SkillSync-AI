import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, update, func
from sqlalchemy.orm import Session
from app.core.config import settings
from app.crawlers.base import RawJob
from app.crawlers import sources as crawler_sources
from app.models import Job, JobSkill, JobSource, DiscoveryLog, Skill
from app.services.profiles import get_or_create_skill
from app.services.skills import (extract_skills, canonicalize, infer_category, extract_experience_level, detect_remote)
from app.utils.text import html_to_text, has_injection, neutralize_injection, sha, norm

log = logging.getLogger("skillsync.discovery")


def ensure_sources(db: Session):
    for cls in crawler_sources.ALL_CRAWLER_CLASSES:
        src = db.scalar(select(JobSource).where(JobSource.name == cls.name))
        if not src:
            db.add(JobSource(name=cls.name, display_name=cls.display_name, base_url=cls.base_url,
                             attribution=cls.attribution, min_interval_minutes=cls.min_interval_minutes))
        else:
            src.min_interval_minutes = cls.min_interval_minutes
            src.attribution = cls.attribution
    db.commit()


def normalise(raw: RawJob) -> dict:
    desc = neutralize_injection(html_to_text(raw.description_html))
    suspicious = has_injection(html_to_text(raw.description_html))
    title = html_to_text(raw.title)[:300]
    tag_skills = [canonicalize(t) for t in raw.tags]
    from app.services.skills import _alias_map
    tag_skills = [t for t in tag_skills if t in {v for v in _alias_map().values()}]
    skills = list(dict.fromkeys(extract_skills(f"{title} {desc}") + tag_skills))
    level = extract_experience_level(f"{title} {desc[:1500]}")
    return {
        "title": title, "company": html_to_text(raw.company)[:200], "description": desc,
        "skills": skills, "category": infer_category(title, desc, skills, raw.category_hint),
        "experience_level": level, "remote_status": detect_remote(desc, raw.location, raw.remote_flag),
        "location": html_to_text(raw.location)[:200], "suspicious": suspicious,
        "dedupe_hash": sha(norm(raw.company), norm(title)),
        "content_hash": sha(title, desc, str(raw.budget_min), str(raw.budget_max)),
    }


def _set_skills(db: Session, job: Job, skills: list[str]):
    existing = {js.skill.name for js in job.skills}
    for s in skills:
        if s not in existing:
            sk = get_or_create_skill(db, s)
            job.skills.append(JobSkill(skill_id=sk.id, skill=sk))
    for js in list(job.skills):
        if js.skill.name not in skills:
            job.skills.remove(js)


def store_jobs(db: Session, src: JobSource, raws: list[RawJob], now: datetime) -> dict:
    stats = {"new": 0, "updated": 0, "duplicates": 0}
    seen_hash_this_run: dict[str, int] = {}
    for raw in raws:
        if not raw.title or not raw.url or not raw.external_id:
            continue
        n = normalise(raw)
        job = db.scalar(select(Job).where(Job.source_id == src.id, Job.external_id == raw.external_id))
        if job:
            job.last_seen_at, job.is_active = now, True
            if job.content_hash != n["content_hash"]:
                _apply(job, raw, n)
                _set_skills(db, job, n["skills"])
                stats["updated"] += 1
            elif job.category != n["category"]:
                job.category = n["category"]  # classification rules changed since this job was stored
            continue
        dup = db.scalar(select(Job).where(Job.dedupe_hash == n["dedupe_hash"]).limit(1))
        if dup or n["dedupe_hash"] in seen_hash_this_run:
            if dup:
                dup.last_seen_at = now
            stats["duplicates"] += 1
            continue
        job = Job(source_id=src.id, external_id=raw.external_id, url=raw.url[:1000], discovered_at=now, last_seen_at=now)
        _apply(job, raw, n)
        db.add(job)
        db.flush()
        _set_skills(db, job, n["skills"])
        seen_hash_this_run[n["dedupe_hash"]] = job.id
        stats["new"] += 1
    return stats


def _apply(job: Job, raw: RawJob, n: dict):
    job.title, job.company, job.description = n["title"], n["company"], n["description"]
    job.category, job.experience_level, job.remote_status = n["category"], n["experience_level"], n["remote_status"]
    job.location, job.suspicious_content = n["location"], n["suspicious"]
    job.dedupe_hash, job.content_hash = n["dedupe_hash"], n["content_hash"]
    job.budget_min, job.budget_max, job.currency, job.budget_period = raw.budget_min, raw.budget_max, raw.currency, raw.budget_period
    job.published_at = raw.published_at
    job.is_active = True


def expire_jobs(db: Session, src: JobSource, now: datetime) -> int:
    cutoff_seen = now - timedelta(days=settings.JOB_EXPIRY_DAYS)
    cutoff_pub = now - timedelta(days=settings.JOB_MAX_AGE_DAYS)
    res = db.execute(update(Job).where(
        Job.source_id == src.id, Job.is_active.is_(True),
        (Job.last_seen_at < cutoff_seen) | (Job.published_at < cutoff_pub)).values(is_active=False))
    return res.rowcount or 0


def run_discovery(db: Session, trigger: str = "manual", force: bool = False, crawlers=None) -> dict:
    """Fetch every enabled source. One failing source never stops the others.
    A source is skipped (not fetched) if its own minimum interval has not elapsed, unless force=True (internal/tests)."""
    ensure_sources(db)
    crawlers = crawlers if crawlers is not None else crawler_sources.get_crawlers()
    report = {"sources": [], "new": 0, "updated": 0, "duplicates": 0, "expired": 0, "failed": 0, "skipped": 0}
    for c in crawlers:
        src = db.scalar(select(JobSource).where(JobSource.name == c.name))
        now = datetime.now(timezone.utc)
        log_row = DiscoveryLog(source_id=src.id, trigger=trigger, started_at=now)
        db.add(log_row)
        entry = {"source": c.name, "status": "success", "fetched": 0, "new": 0, "updated": 0, "duplicates": 0, "error": ""}
        if not src.enabled:
            entry["status"] = log_row.status = "skipped"; entry["error"] = log_row.error = "source disabled"
        elif (not force and src.last_fetched_at and
              now - src.last_fetched_at < timedelta(minutes=src.min_interval_minutes)):
            nxt = src.last_fetched_at + timedelta(minutes=src.min_interval_minutes)
            entry["status"] = log_row.status = "skipped"
            entry["error"] = log_row.error = f"rate limit: next allowed fetch at {nxt.isoformat(timespec='minutes')}"
        else:
            try:
                raws = c.fetch()
                entry["fetched"] = log_row.fetched = len(raws)
                st = store_jobs(db, src, raws, now)
                exp = expire_jobs(db, src, now) if raws else 0
                entry.update(st)
                log_row.new_jobs, log_row.updated_jobs, log_row.duplicates, log_row.expired = st["new"], st["updated"], st["duplicates"], exp
                src.last_fetched_at, src.last_status, src.last_error = now, "success", ""
                log_row.status = "success"
                report["expired"] += exp
            except Exception as e:  # SourceError, parsing errors, DB errors for this source only
                db.rollback()
                log.warning("Source %s failed: %s", c.name, e)
                src = db.scalar(select(JobSource).where(JobSource.name == c.name))
                src.last_status, src.last_error = "failed", str(e)[:300]
                src.last_fetched_at = datetime.now(timezone.utc)  # back off even on failure
                log_row = DiscoveryLog(source_id=src.id, trigger=trigger, started_at=now, status="failed", error=str(e)[:500])
                db.add(log_row)
                entry["status"], entry["error"] = "failed", str(e)[:200]
        log_row.finished_at = datetime.now(timezone.utc)
        db.commit()
        report["sources"].append(entry)
        for k in ("new", "updated", "duplicates"):
            report[k] += entry[k]
        report["failed"] += entry["status"] == "failed"
        report["skipped"] += entry["status"] == "skipped"
    report["total_active_jobs"] = db.scalar(select(func.count()).select_from(Job).where(Job.is_active.is_(True)))
    return report
