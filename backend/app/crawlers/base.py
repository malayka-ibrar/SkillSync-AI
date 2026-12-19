import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
import httpx
from app.core.config import settings
from app.utils.text import html_to_text

log = logging.getLogger("skillsync.crawler")


@dataclass
class RawJob:
    external_id: str
    title: str
    company: str
    description_html: str
    url: str
    published_at: datetime | None = None
    location: str = ""
    tags: list[str] = field(default_factory=list)
    category_hint: str = ""
    remote_flag: bool | None = None
    budget_min: float | None = None
    budget_max: float | None = None
    currency: str = "USD"
    budget_period: str = "yearly"
    job_type: str = ""


class SourceError(Exception):
    pass


class BaseCrawler:
    """Adapter contract: `fetch()` returns RawJob objects from ONE permitted public endpoint.
    No login, CAPTCHA, paywall or anti-bot circumvention. A descriptive User-Agent is always sent."""
    name = "base"
    display_name = "Base"
    base_url = ""
    attribution = ""
    min_interval_minutes = 30

    def __init__(self, client: httpx.Client | None = None):
        self._client = client

    def _get(self, url: str, **kw):
        headers = {"User-Agent": settings.CRAWLER_USER_AGENT, "Accept": "application/json"}
        own = self._client is None
        client = self._client or httpx.Client(timeout=settings.HTTP_TIMEOUT_SECONDS, follow_redirects=True)
        try:
            r = client.get(url, headers=headers, **kw)
            if r.status_code == 429:
                raise SourceError("rate limited by source (HTTP 429)")
            r.raise_for_status()
            return r.json()
        except SourceError:
            raise
        except (httpx.HTTPError, ValueError) as e:
            raise SourceError(f"{type(e).__name__}: {str(e)[:150]}") from e
        finally:
            if own:
                client.close()

    def fetch(self) -> list[RawJob]:
        raise NotImplementedError


def parse_dt(v) -> datetime | None:
    if v in (None, "", 0):
        return None
    try:
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v, tz=timezone.utc)
        dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, OSError):
        return None


def parse_salary_text(s: str) -> tuple[float | None, float | None, str]:
    """'$50k - $80k', '€40-60k', '$30/hr' -> (min, max, period)"""
    if not s:
        return None, None, "yearly"
    t = s.lower().replace(",", "")
    nums = []
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(k)?", t):
        v = float(m.group(1)) * (1000 if m.group(2) else 1)
        nums.append(v)
    if not nums:
        return None, None, "yearly"
    period = "hourly" if re.search(r"/\s*h|per hour|hourly|an hour", t) else "monthly" if re.search(r"/\s*m|per month|monthly", t) else "yearly"
    if period == "yearly" and max(nums) < 1000:  # "40-60k" parsed ok; bare small numbers are ambiguous
        return None, None, "yearly"
    return min(nums), max(nums), period
