# Job sources
| Source | Endpoint | Minimum interval used | Terms noted |
|---|---|---|---|
| Remote OK | `https://remoteok.com/api` | 30 min | Link back to the job URL and name Remote OK; don't strip attribution |
| Remotive | `https://remotive.com/api/remote-jobs` | 360 min | ~4 fetches/day advised, blocked above 2 req/min, data delayed 24 h, link back required, no reposting to third-party job sites |
| Arbeitnow | `https://www.arbeitnow.com/api/job-board-api` | 30 min | Public API; attribution shown |

**Verify before relying on them.** Remotive's and Remote OK's rules were checked through web search and third-party summaries. The live endpoints could not be called from the build environment, and each site's full terms page was not read. Open each site's API/terms page yourself, and put a real contact email in `CRAWLER_USER_AGENT`.

Not used on purpose: Upwork, Fiverr and other platforms that forbid scraping. There is no login, CAPTCHA, paywall or anti-bot bypass anywhere in the code.

Adding a source: subclass `BaseCrawler` in `app/crawlers/sources.py`, implement `fetch()` returning `RawJob`s, add it to `ALL_CRAWLER_CLASSES`. Failures are isolated per source and logged in `discovery_logs`.
Expiry: jobs not seen for `JOB_EXPIRY_DAYS` (7) or published over `JOB_MAX_AGE_DAYS` (60) days ago are marked inactive.
Dedup: same source + external id updates in place; same normalised company + title across sources is stored once.
