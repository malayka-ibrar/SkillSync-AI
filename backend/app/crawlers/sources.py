from app.crawlers.base import BaseCrawler, RawJob, SourceError, parse_dt, parse_salary_text


class RemoteOKCrawler(BaseCrawler):
    name = "remoteok"
    display_name = "Remote OK"
    base_url = "https://remoteok.com/api"
    attribution = "Jobs via Remote OK (https://remoteok.com). Link back to the original listing is required."
    min_interval_minutes = 30

    def fetch(self):
        data = self._get(self.base_url)
        if not isinstance(data, list):
            raise SourceError("unexpected payload shape")
        out = []
        for item in data:
            if not isinstance(item, dict) or "position" not in item:  # first element is a legal notice
                continue
            smin, smax = item.get("salary_min") or None, item.get("salary_max") or None
            out.append(RawJob(
                external_id=str(item.get("id") or item.get("slug")), title=item["position"],
                company=item.get("company", ""), description_html=item.get("description", ""),
                url=item.get("url") or f"https://remoteok.com/remote-jobs/{item.get('slug','')}",
                published_at=parse_dt(item.get("date") or item.get("epoch")),
                location=item.get("location", "") or "Worldwide", tags=[str(t) for t in item.get("tags", [])],
                remote_flag=True, budget_min=float(smin) if smin else None, budget_max=float(smax) if smax else None))
        return out


class RemotiveCrawler(BaseCrawler):
    name = "remotive"
    display_name = "Remotive"
    base_url = "https://remotive.com/api/remote-jobs"
    attribution = "Jobs via Remotive (https://remotive.com). Link back required; do not repost to third-party job sites."
    min_interval_minutes = 360  # Remotive asks for at most ~4 requests per day

    def fetch(self):
        data = self._get(self.base_url)
        if not isinstance(data, dict) or "jobs" not in data:
            raise SourceError("unexpected payload shape")
        out = []
        for item in data["jobs"]:
            smin, smax, per = parse_salary_text(item.get("salary", ""))
            out.append(RawJob(
                external_id=str(item["id"]), title=item.get("title", ""), company=item.get("company_name", ""),
                description_html=item.get("description", ""), url=item.get("url", ""),
                published_at=parse_dt(item.get("publication_date")),
                location=item.get("candidate_required_location", ""), tags=[str(t) for t in item.get("tags", [])],
                category_hint=item.get("category", ""), remote_flag=True, budget_min=smin, budget_max=smax,
                budget_period=per, job_type=item.get("job_type", "")))
        return out


class ArbeitnowCrawler(BaseCrawler):
    name = "arbeitnow"
    display_name = "Arbeitnow"
    base_url = "https://www.arbeitnow.com/api/job-board-api"
    attribution = "Jobs via Arbeitnow (https://www.arbeitnow.com)."
    min_interval_minutes = 30

    def fetch(self):
        data = self._get(self.base_url)
        if not isinstance(data, dict) or "data" not in data:
            raise SourceError("unexpected payload shape")
        out = []
        for item in data["data"]:
            out.append(RawJob(
                external_id=str(item.get("slug")), title=item.get("title", ""), company=item.get("company_name", ""),
                description_html=item.get("description", ""), url=item.get("url", ""),
                published_at=parse_dt(item.get("created_at")), location=item.get("location", ""),
                tags=[str(t) for t in item.get("tags", [])], remote_flag=bool(item.get("remote")),
                job_type=", ".join(item.get("job_types", []) or []), currency="EUR"))
        return out


ALL_CRAWLER_CLASSES = [RemoteOKCrawler, RemotiveCrawler, ArbeitnowCrawler]


def get_crawlers():
    """Indirection so tests can inject crawlers backed by a mock transport."""
    return [c() for c in ALL_CRAWLER_CLASSES]
