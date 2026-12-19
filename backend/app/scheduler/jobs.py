import logging
from apscheduler.schedulers.background import BackgroundScheduler
from app.core.config import settings
from app.database.session import SessionLocal
from app.services.discovery import run_discovery
from app.services.recommendations import recompute_all_users

log = logging.getLogger("skillsync.scheduler")
scheduler: BackgroundScheduler | None = None
JOB_ID = "periodic_discovery"


def scheduled_refresh() -> dict:
    """Crawl permitted sources (each respects its own minimum interval), then recompute every user's matches."""
    db = SessionLocal()
    try:
        report = run_discovery(db, trigger="scheduled")
    finally:
        db.close()
    if report["new"] or report["updated"] or report["expired"]:
        recompute_all_users()
    log.info("Scheduled discovery: %s new, %s updated, %s failed sources", report["new"], report["updated"], report["failed"])
    return report


def start_scheduler():
    global scheduler
    if scheduler and scheduler.running:
        return scheduler
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(scheduled_refresh, "interval", minutes=settings.DISCOVERY_INTERVAL_MINUTES, id=JOB_ID,
                      max_instances=1, coalesce=True, replace_existing=True)
    scheduler.start()
    return scheduler


def stop_scheduler():
    global scheduler
    if scheduler and scheduler.running:
        scheduler.shutdown(wait=False)
    scheduler = None


def scheduler_status() -> dict:
    j = scheduler.get_job(JOB_ID) if scheduler else None
    return {"running": bool(scheduler and scheduler.running), "interval_minutes": settings.DISCOVERY_INTERVAL_MINUTES,
            "next_run": j.next_run_time.isoformat() if j and j.next_run_time else None}
