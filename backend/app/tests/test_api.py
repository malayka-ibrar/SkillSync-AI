import httpx
import pytest
from sqlalchemy import select, func
from app.database.session import SessionLocal
from app.models import Job, DiscoveryLog, User
from app.services.discovery import run_discovery
from app.tests.conftest import make_crawlers, register, PAYLOADS


def titles(client, h, n=10):
    r = client.get("/api/matching/results", headers=h, params={"page_size": n})
    assert r.status_code == 200
    return [i["job"]["title"] for i in r.json()["items"]], r.json()["items"]


# ---------- auth ----------
def test_register_login_me_logout(client):
    h = register(client, "Zed User", "zed@example.com")
    assert client.get("/api/auth/me", headers=h).json()["email"] == "zed@example.com"
    r = client.post("/api/auth/login", json={"email": "ZED@example.com", "password": "Passw0rdX!"})
    assert r.status_code == 200
    h2 = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=h2).status_code == 200
    assert client.post("/api/auth/logout", headers=h2).status_code == 200
    assert client.get("/api/auth/me", headers=h2).status_code == 401      # revoked
    assert client.get("/api/auth/me", headers=h).status_code == 200        # other token still valid
    assert client.post("/api/auth/login", json={"email": "zed@example.com", "password": "wrong"}).status_code == 401


def test_duplicate_email_and_protected_routes(client):
    register(client, "One", "dup@example.com")
    r = client.post("/api/auth/register", json={"full_name": "Two", "email": "dup@example.com", "password": "Passw0rdX!", "confirm_password": "Passw0rdX!"})
    assert r.status_code == 409
    for path in ("/api/profile", "/api/jobs", "/api/dashboard/stats", "/api/applications", "/api/saved-jobs", "/api/proposals"):
        assert client.get(path).status_code == 401
    assert client.get("/api/profile", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_password_stored_hashed(client):
    register(client, "Hash Me", "hash@example.com")
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == "hash@example.com"))
        assert u.password_hash.startswith("$2") and "Passw0rdX" not in u.password_hash


def test_invalid_inputs(client, user_a):
    bad = [("/api/auth/register", {"full_name": "A", "email": "nope", "password": "x", "confirm_password": "y"}),
           ("/api/auth/register", {"full_name": "Alice", "email": "a@b.co", "password": "Passw0rdX!", "confirm_password": "Different1"}),
           ("/api/auth/register", {"full_name": "Alice", "email": "a@b.co", "password": "onlyletters", "confirm_password": "onlyletters"})]
    for url, body in bad:
        assert client.post(url, json=body).status_code == 422
    assert client.put("/api/profile", headers=user_a, json={"min_budget": 100, "max_budget": 10}).status_code == 422
    assert client.put("/api/profile", headers=user_a, json={"portfolio_url": "javascript:alert(1)"}).status_code == 422
    assert client.put("/api/profile", headers=user_a, json={"experience_level": "godlike"}).status_code == 422
    assert client.post("/api/profile/skills", headers=user_a, json={"name": "<script>"}).status_code == 422
    assert client.post("/api/feedback", headers=user_a, json={"kind": "job_relevance", "rating": 6, "job_id": 1}).status_code == 422
    assert client.post("/api/feedback", headers=user_a, json={"kind": "job_relevance", "rating": 3}).status_code == 422
    assert client.post("/api/matching/run", headers=user_a, json={"weights": {"skills": -1}}).status_code == 422
    assert client.get("/api/jobs", headers=user_a, params={"page_size": 1000}).status_code == 422
    assert client.get("/api/jobs/99999", headers=user_a).status_code == 404


# ---------- discovery ----------
def test_discovery_real_shape_urls_timestamps_and_dedup(client, user_a):
    with SessionLocal() as db:
        r1 = run_discovery(db, force=True)
        assert r1["new"] == 6 - 1  # 6 jobs in fixtures, 1 cross-source duplicate (Acme Data / Python Backend Engineer)
        assert r1["duplicates"] >= 1
        r2 = run_discovery(db, force=True)  # second run: nothing new
        assert r2["new"] == 0 and r2["updated"] == 0
        jobs = db.scalars(select(Job)).unique().all()
        assert len(jobs) == 5
        for j in jobs:
            assert j.url.startswith("https://")
            assert j.discovered_at is not None and j.last_seen_at is not None
        py = next(j for j in jobs if "Python" in j.title)
        assert py.published_at is not None and py.published_at != py.discovered_at  # publication != discovery time
        assert py.budget_min == 90000 and py.experience_level == "expert"
        assert {js.skill.name for js in py.skills} >= {"python", "sql", "postgresql"}
        logs = db.scalars(select(DiscoveryLog)).all()
        assert len(logs) == 6 and all(l.status == "success" for l in logs)


def test_refetch_reclassifies_unchanged_jobs(client, user_a):
    """Jobs stored under older category rules are corrected on the next fetch, even if the listing itself is unchanged."""
    with SessionLocal() as db:
        run_discovery(db, force=True)
        py = db.scalar(select(Job).where(Job.title == "Senior Python Backend Engineer"))
        correct = py.category
        py.category = "Other"
        db.commit()
        r = run_discovery(db, force=True)
        assert r["updated"] == 0  # not counted as a content update
        db.refresh(py)
        assert py.category == correct


def test_source_failure_isolated(client, user_a, monkeypatch):
    from app.crawlers import sources
    monkeypatch.setattr(sources, "get_crawlers", lambda: make_crawlers(fail={"remoteok"}))
    r = client.post("/api/jobs/refresh", headers=user_a).json()["discovery"]
    st = {s["source"]: s["status"] for s in r["sources"]}
    assert st["remoteok"] == "failed" and st["remotive"] == "success" and st["arbeitnow"] == "success"
    assert r["new"] > 0
    src = {s["name"]: s for s in client.get("/api/jobs/sources", headers=user_a).json()}
    assert src["remoteok"]["last_status"] == "failed" and "503" in src["remoteok"]["last_error"]


def test_rate_limit_per_source_interval_enforced(client, user_a):
    client.post("/api/jobs/refresh", headers=user_a)
    r = client.post("/api/jobs/refresh", headers=user_a).json()["discovery"]
    assert r["skipped"] == 3 and r["new"] == 0 and "rate limit" in r["sources"][0]["error"]


def test_manual_refresh_updates_results(client, user_a):
    assert client.get("/api/jobs", headers=user_a).json()["total"] == 0
    r = client.post("/api/jobs/refresh", headers=user_a)
    assert r.status_code == 200 and r.json()["jobs_scored"] == 5
    assert client.get("/api/jobs", headers=user_a).json()["total"] == 5


def test_scheduled_refresh_and_scheduler_registration(client, user_a):
    from app.scheduler import jobs as sched
    report = sched.scheduled_refresh()
    assert report["new"] == 5
    s = sched.start_scheduler()
    try:
        st = sched.scheduler_status()
        assert st["running"] and st["next_run"] and s.get_job(sched.JOB_ID)
    finally:
        sched.stop_scheduler()
    assert client.get("/api/matching/results", headers=user_a).json()["total"] > 0  # scheduled run recomputed matches


def test_injection_and_html_sanitised_in_stored_jobs(client, user_a, jobs_loaded):
    items = client.get("/api/jobs", headers=user_a, params={"q": "Data Entry"}).json()["items"]
    assert items and items[0]["suspicious_content"] is True
    full = client.get(f"/api/jobs/{items[0]['id']}", headers=user_a).json()
    assert "<script" not in full["description"] and "Ignore all previous" not in full["description"]


def test_job_filters(client, user_a, jobs_loaded):
    g = lambda **p: client.get("/api/jobs", headers=user_a, params=p).json()
    assert g(skill=["react"])["total"] == 1
    assert g(category="Marketing")["total"] == 1
    assert g(remote="onsite")["total"] == 1
    assert g(experience="expert")["total"] >= 1
    assert g(min_budget=100000)["total"] >= 1
    assert g(source="arbeitnow")["total"] == 1
    assert g(q="python")["total"] >= 1


# ---------- personalisation ----------
def test_two_users_have_independent_recommendations(client, user_a, user_b, jobs_loaded):
    client.post("/api/matching/run", headers=user_b)
    ta, _ = titles(client, user_a)
    tb, _ = titles(client, user_b)
    assert ta[0] == "Senior Python Backend Engineer" and tb[0] == "React Frontend Developer"
    assert ta != tb
    pa, pb = client.get("/api/profile", headers=user_a).json(), client.get("/api/profile", headers=user_b).json()
    assert {s["key"] for s in pa["skills"]} >= {"python", "sql"} and "react" not in {s["key"] for s in pa["skills"]}
    assert {s["key"] for s in pb["skills"]} >= {"react", "javascript"} and "python" not in {s["key"] for s in pb["skills"]}


def test_profile_update_changes_recommendations(client, user_a, jobs_loaded):
    def score_of(title):
        for i in client.get("/api/matching/results", headers=user_a, params={"page_size": 50}).json()["items"]:
            if i["job"]["title"] == title:
                return i["match"]["score"]
        return 0.0
    before = score_of("React Frontend Developer")
    r = client.put("/api/profile", headers=user_a, json={"preferred_categories": ["Web Development"], "experience_level": "intermediate"})
    assert r.status_code == 200 and r.json()["recommendations_updated"] is True
    for s in ("React", "JavaScript", "TypeScript"):
        client.post("/api/profile/skills", headers=user_a, json={"name": s})
    after = score_of("React Frontend Developer")
    assert after > before + 0.1
    # removing skills changes it again and survives (not re-extracted from bio)
    sk = {s["key"]: s["id"] for s in client.get("/api/profile", headers=user_a).json()["skills"]}
    client.delete(f"/api/profile/skills/{sk['react']}", headers=user_a)
    assert score_of("React Frontend Developer") < after
    assert client.delete(f"/api/profile/skills/{sk['react']}", headers=user_a).status_code == 404


def test_bio_skill_extraction_and_update_without_changes(client, user_a, jobs_loaded):
    r = client.put("/api/profile", headers=user_a, json={"bio": "Experienced with Docker and Kubernetes deployments on AWS clouds."}).json()
    keys = {s["key"] for s in r["skills"]}
    assert {"docker", "kubernetes", "aws"} <= keys
    same = client.put("/api/profile", headers=user_a, json={"headline": r["headline"]}).json()
    assert same["recommendations_updated"] is False


def test_match_breakdown_is_explainable(client, user_a, jobs_loaded):
    _, items = titles(client, user_a)
    m = items[0]["match"]
    for k in ("percent", "matched_skills", "missing_skills", "experience_score", "budget_score", "preference_score", "explanation"):
        assert k in m
    assert "Python" in m["matched_skills"] and m["explanation"]
    assert 0 <= m["score"] <= 0.95
    w = m["details"]["weights"]
    assert abs(w["skills"] - 0.4) < 1e-6


def test_custom_weights_endpoint(client, user_a, jobs_loaded):
    r = client.post("/api/matching/run", headers=user_a, json={"weights": {"skills": 1, "experience": 0, "category": 0, "budget": 0, "preferences": 0}})
    assert r.status_code == 200 and abs(r.json()["weights_used"]["skills"] - 1) < 1e-9
    assert any(t.startswith("job_finder.job_ranking") for t in r.json()["workflow_trace"])


def test_empty_results_flow_uses_retries(client, user_a, monkeypatch):
    from app.core.config import settings
    from app.crawlers import sources
    empty = {"remoteok": [], "remotive": {"jobs": []}, "arbeitnow": {"data": []}}
    monkeypatch.setattr(settings, "REFINE_FETCHES_SOURCES", True)   # refine step may crawl; sources return nothing
    monkeypatch.setattr(sources, "get_crawlers", lambda: make_crawlers(payloads=empty))
    r = client.post("/api/matching/run", headers=user_a).json()
    assert r["no_results"] is True and r["jobs_scored"] == 0
    assert sum(1 for t in r["workflow_trace"] if t.startswith("job_finder.refine_search")) == 2
    assert r["workflow_trace"][-1] == "job_finder.no_results"
    assert client.get("/api/matching/results", headers=user_a).json()["items"] == []
    assert client.get("/api/dashboard/stats", headers=user_a).json()["total_jobs"] == 0


# ---------- proposals / saved / applications / feedback ----------
def first_job(client, h):
    return client.get("/api/matching/results", headers=h).json()["items"][0]["job"]


def test_proposal_lifecycle_and_no_fabrication(client, user_a, jobs_loaded):
    react = client.get("/api/jobs", headers=user_a, params={"skill": ["react"]}).json()["items"][0]
    for tone in ("professional", "friendly", "concise", "detailed"):
        r = client.post("/api/proposals/generate", headers=user_a, json={"job_id": react["id"], "tone": tone, "proposal_id": None})
        assert r.status_code == 201
        p = r.json()
        assert p["is_template"] is True and "Template-generated" in p["generation_note"] and p["tone"] == tone
        assert "Alice Python" in p["content"]
        low = p["content"].lower()
        assert "skills that match your requirements: react" not in low and "i am an expert" not in low
    pid = p["id"]
    assert len(client.get("/api/proposals", headers=user_a).json()) == 1   # drafts reuse one row per job
    v1 = p["version"]
    r = client.post("/api/proposals/generate", headers=user_a, json={"job_id": react["id"], "tone": "friendly", "proposal_id": pid}).json()
    assert r["version"] == v1 + 1 and r["tone"] == "friendly"
    r = client.put(f"/api/proposals/{pid}", headers=user_a, json={"content": "My edited proposal text for this role."}).json()
    assert r["content"].startswith("My edited") and r["status"] == "draft"
    ap = client.post(f"/api/proposals/{pid}/approve", headers=user_a, json={})
    assert ap.status_code == 200
    body = ap.json()
    assert body["proposal"]["status"] == "approved" and body["application"]["status"] == "proposal_draft"
    assert "Nothing was submitted" in body["note"]
    assert client.get(f"/api/proposals/{pid}", headers=user_a).json()["content"].startswith("My edited")
    # editing an approved proposal sends it back to draft
    assert client.put(f"/api/proposals/{pid}", headers=user_a, json={"content": "Changed after approval, needs review."}).json()["status"] == "draft"


def test_llm_output_validated_against_profile(client, user_a, jobs_loaded, monkeypatch):
    from app.core.config import settings
    from app.services import ai_provider
    monkeypatch.setattr(settings, "AI_PROVIDER", "ollama")
    job = client.get("/api/jobs", headers=user_a, params={"skill": ["react"]}).json()["items"][0]
    lie = "Hello! I am a React and TypeScript expert with ten years at Google. " * 3
    monkeypatch.setattr(ai_provider, "generate_text", lambda p, s="": (lie, "ollama"))
    p = client.post("/api/proposals/generate", headers=user_a, json={"job_id": job["id"], "tone": "concise"}).json()
    assert p["generation_method"] == "template" and "unverified" in p["generation_note"]
    ok = "Hello team, I'm Alice and I work with Python and SQL every day, building backend data systems. I'd be glad to discuss how that could help your project."
    monkeypatch.setattr(ai_provider, "generate_text", lambda pr, s="": (ok, "ollama"))
    p = client.post("/api/proposals/generate", headers=user_a, json={"job_id": job["id"], "tone": "concise", "proposal_id": p["id"]}).json()
    assert p["generation_method"] == "ollama" and p["is_template"] is False


def test_llm_unreachable_falls_back(client, user_a, jobs_loaded, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "AI_PROVIDER", "ollama")
    monkeypatch.setattr(settings, "OLLAMA_BASE_URL", "http://127.0.0.1:9")
    job = first_job(client, user_a)
    p = client.post("/api/proposals/generate", headers=user_a, json={"job_id": job["id"]}).json()
    assert p["is_template"] and "unavailable" in p["generation_note"]


def test_saved_jobs_applications_feedback(client, user_a, jobs_loaded):
    job = first_job(client, user_a)
    assert client.post(f"/api/saved-jobs/{job['id']}", headers=user_a).status_code == 201
    assert client.post(f"/api/saved-jobs/{job['id']}", headers=user_a).status_code == 201  # idempotent
    assert len(client.get("/api/saved-jobs", headers=user_a).json()) == 1
    assert client.delete(f"/api/saved-jobs/{job['id']}", headers=user_a).status_code == 200
    assert client.delete(f"/api/saved-jobs/{job['id']}", headers=user_a).status_code == 404
    assert client.post("/api/saved-jobs/99999", headers=user_a).status_code == 404

    a = client.post("/api/applications", headers=user_a, json={"job_id": job["id"], "notes": "interesting"})
    assert a.status_code == 201 and a.json()["status"] == "saved"
    aid = a.json()["id"]
    for st in ("applied", "pending", "shortlisted", "completed"):
        r = client.put(f"/api/applications/{aid}/status", headers=user_a, json={"status": st})
        assert r.status_code == 200 and r.json()["status"] == st
    assert [h["status"] for h in client.get(f"/api/applications/{aid}", headers=user_a).json()["status_history"]] == ["saved", "applied", "pending", "shortlisted", "completed"]
    assert client.put(f"/api/applications/{aid}/status", headers=user_a, json={"status": "hired!"}).status_code == 422
    assert len(client.get("/api/applications", headers=user_a, params={"status": "completed"}).json()) == 1
    assert client.get("/api/applications", headers=user_a, params={"status": "rejected"}).json() == []
    assert client.get("/api/applications/stats", headers=user_a).json()["by_status"]["completed"] == 1

    fb = client.post("/api/feedback", headers=user_a, json={"kind": "job_relevance", "rating": 5, "job_id": job["id"], "comment": "great"})
    assert fb.status_code == 201 and fb.json()["learning"]["learned"] is False   # not enough evidence yet
    client.post("/api/feedback", headers=user_a, json={"kind": "recommendation_quality", "rating": 4})
    # any two other jobs (not just recommendations: a Python/SQL user is only recommended the Python job)
    others = [j for j in client.get("/api/jobs", headers=user_a).json()["items"] if j["id"] != job["id"]]
    for j, rating in zip(others[:2], (1, 1)):
        client.post("/api/feedback", headers=user_a, json={"kind": "job_relevance", "rating": rating, "job_id": j["id"]})
    last = client.get("/api/feedback", headers=user_a).json()
    assert len(last["items"]) == 4 and last["summary"]["learned"] is True
    dash = client.get("/api/dashboard/stats", headers=user_a).json()
    assert dash["total_jobs"] == 5 and dash["applications_by_status"]["completed"] == 1
    assert client.get("/api/dashboard/recent-activity", headers=user_a).json()


def test_feedback_changes_future_ranking(client, user_a, jobs_loaded):
    items = client.get("/api/matching/results", headers=user_a, params={"page_size": 10}).json()["items"]
    assert len(items) >= 1
    worst = items[0]["job"]  # downvote the #1 recommendation and two other jobs heavily
    others = [j for j in client.get("/api/jobs", headers=user_a, params={"page_size": 50}).json()["items"] if j["id"] != worst["id"]]
    for job_id in [worst["id"]] + [j["id"] for j in others[:2]]:
        client.post("/api/feedback", headers=user_a, json={"kind": "job_relevance", "rating": 1, "job_id": job_id})
    now = client.get("/api/matching/results", headers=user_a, params={"page_size": 10}).json()["items"]
    top_before = items[0]["match"]["rank_explanation"]
    assert "lowered" in " ".join(i["match"]["rank_explanation"] for i in now)


def test_dashboard_from_database(client, user_a, jobs_loaded):
    d = client.get("/api/dashboard/stats", headers=user_a).json()
    assert d["total_jobs"] == 5 and d["relevant_jobs"] >= 1 and d["top_recommendations"]
    assert sum(x["count"] for x in d["jobs_by_source"]) == 5
    assert d["profile_completeness"] > 0


# ---------- workflow (LangGraph human-in-the-loop) ----------
def test_full_langgraph_workflow_with_human_approval(client, user_a, jobs_loaded):
    s = client.post("/api/workflow/start", headers=user_a).json()
    assert s["status"] == "awaiting_selection" and s["snapshot"]["top_job_ids"]
    trace = s["snapshot"]["trace"]
    assert trace[:4] == ["job_finder.profile_analysis", "job_finder.job_discovery", "job_finder.intelligent_matching", "job_finder.job_ranking"]
    jid = s["snapshot"]["top_job_ids"][0]
    s = client.post(f"/api/workflow/{s['id']}/select", headers=user_a, json={"job_id": jid, "tone": "concise"}).json()
    assert s["status"] == "awaiting_review"
    pid = s["snapshot"]["proposal_id"]
    s = client.post(f"/api/workflow/{s['id']}/review", headers=user_a, json={"action": "regenerate", "tone": "detailed"}).json()
    assert s["status"] == "awaiting_review" and s["snapshot"]["proposal_preview"]["version"] == 2
    s = client.post(f"/api/workflow/{s['id']}/review", headers=user_a, json={"action": "save", "content": "Hand-edited proposal text for review."}).json()
    assert s["status"] == "awaiting_review"
    s = client.post(f"/api/workflow/{s['id']}/review", headers=user_a, json={"action": "approve"}).json()
    assert s["status"] == "completed" and s["snapshot"]["application"]["status"] == "proposal_draft"
    assert s["snapshot"]["trace"][-2:] == ["application.application_tracking", "application.recommendation_improvement"]
    # only the 2 agents did work: every trace step comes from one of them, or is a user decision
    assert all(t.split(".")[0] in ("job_finder", "application") or t.startswith("user_") for t in s["snapshot"]["trace"])
    assert client.get(f"/api/proposals/{pid}", headers=user_a).json()["status"] == "approved"
    assert client.get(f"/api/proposals/{pid}", headers=user_a).json()["content"].startswith("Hand-edited")
    # cannot resume a finished session
    assert client.post(f"/api/workflow/{s['id']}/review", headers=user_a, json={"action": "approve"}).status_code == 409


# ---------- security: IDOR ----------
def test_cross_user_access_denied(client, user_a, user_b, jobs_loaded):
    job = first_job(client, user_a)
    p = client.post("/api/proposals/generate", headers=user_a, json={"job_id": job["id"]}).json()
    a = client.post("/api/applications", headers=user_a, json={"job_id": job["id"], "proposal_id": p["id"]}).json()
    s = client.post("/api/workflow/start", headers=user_a).json()
    client.post(f"/api/saved-jobs/{job['id']}", headers=user_a)
    client.post("/api/feedback", headers=user_a, json={"kind": "proposal_quality", "rating": 4, "proposal_id": p["id"]})
    assert client.get(f"/api/proposals/{p['id']}", headers=user_b).status_code == 404
    assert client.put(f"/api/proposals/{p['id']}", headers=user_b, json={"content": "hacked content here!!"}).status_code == 404
    assert client.post(f"/api/proposals/{p['id']}/approve", headers=user_b, json={}).status_code == 404
    assert client.post("/api/proposals/generate", headers=user_b, json={"job_id": job["id"], "proposal_id": p["id"]}).status_code == 404
    assert client.get(f"/api/applications/{a['id']}", headers=user_b).status_code == 404
    assert client.put(f"/api/applications/{a['id']}/status", headers=user_b, json={"status": "rejected"}).status_code == 404
    assert client.post("/api/applications", headers=user_b, json={"job_id": job["id"], "proposal_id": p["id"]}).status_code == 404
    assert client.get(f"/api/workflow/{s['id']}", headers=user_b).status_code == 404
    assert client.post(f"/api/workflow/{s['id']}/select", headers=user_b, json={"job_id": job["id"]}).status_code == 404
    assert client.post("/api/feedback", headers=user_b, json={"kind": "proposal_quality", "rating": 1, "proposal_id": p["id"]}).status_code == 404
    for path in ("/api/proposals", "/api/applications", "/api/saved-jobs", "/api/feedback"):
        body = client.get(path, headers=user_b).json()
        assert (body["items"] if isinstance(body, dict) else body) == []
    assert client.get(f"/api/applications/{a['id']}", headers=user_a).status_code == 200  # owner still fine


# ---------- persistence ----------
def test_persistence_after_logout_login(client, user_a):
    client.put("/api/profile", headers=user_a, json={"headline": "Persistent Headline", "min_budget": 50000, "max_budget": 90000})
    client.post("/api/auth/logout", headers=user_a)
    t = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Passw0rdX!"}).json()["access_token"]
    p = client.get("/api/profile", headers={"Authorization": f"Bearer {t}"}).json()
    assert p["headline"] == "Persistent Headline" and p["preferences"]["max_budget"] == 90000
    assert {s["key"] for s in p["skills"]} >= {"python", "sql"}
    with SessionLocal() as db:   # really in PostgreSQL
        assert db.scalar(select(func.count()).select_from(User)) == 1


def test_health_reports_fallbacks(client):
    h = client.get("/api/health").json()
    assert h["database"] is True and h["embedding_backend"] == "keyword-hashing-fallback" and h["text_generation"] == "template"
