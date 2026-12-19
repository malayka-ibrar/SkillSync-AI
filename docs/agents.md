# The two agents (LangGraph)
Shared typed state: `backend/app/graph/state.py`. Graph: `backend/app/graph/workflow.py`.

```
START -> job_finder_agent -> END (recommend mode, or no suitable jobs)
                          -> await_selection [interrupt: you pick a job]
      -> application_agent (writes proposal) -> review_gate [interrupt: you review it]
review_gate: approve    -> application_agent (records application + learns from feedback) -> END
             regenerate -> application_agent (rewrites) | save -> review_gate | limit (5) -> END
```
Entry modes: `recommend` (profile edits, refresh, /matching/run), `full` (human-in-the-loop sessions), `proposal` (/proposals/generate, goes straight to the application agent), `approve` (/proposals/{id}/approve, same).

| # | Agent | File | Steps it runs (as shown in the workflow trace) | Notes |
|---|---|---|---|---|
| 1 | Job Finder | `agents/job_finder_agent.py` | `job_finder.profile_analysis` → `job_discovery` → `intelligent_matching` → `job_ranking` | Extracts skills from your own text (respects skills you removed); runs crawlers when asked, source intervals enforced; weights 40/25/15/10/10 (configurable), score capped at 95% when info is missing; ranking = 80% match + 15% freshness + 5% learned feedback, duplicates removed. If nothing is suitable it widens the search itself (`refine_search`, up to 2 retries with a relaxed threshold, optional re-crawl), then reports `no_results` |
| 2 | Application | `agents/application_agent.py` | `application.proposal_generation`; after approval `application.application_tracking` → `recommendation_improvement` | Template fallback; LLM output validated against the profile. Statuses are user-controlled; learning only after 3+ job ratings |

`await_selection` and `review_gate` are not agents: they only pause the workflow until you decide.

Scores come from `services/matching.py` (plain Python). No LLM is ever asked for a number.

How the match score is built:
* **Skills** = 55% coverage + 25% depth + 20% text similarity. *Coverage* is the share of the job's listed skills you have, with soft skills counting half and one extra "unlisted requirement" added, so a job that lists only one skill is 1 of 2, not a perfect fit. *Depth* is how many of your skills the job uses (full at 4, or all of yours if you list fewer). Jobs with no recognisable skills are capped at 30%.
* **Skill-fit gate**: experience, category, budget and preferences count fully only once the skill score reaches 60%; with no skill fit they count 40% of their weight. This stops jobs you can't do from ranking on location or category alone. (Off if you set the skills weight to 0.)
* **Category**: preferred category 100%, a category your skills point to 70%, a neighbouring tech category 50%, otherwise 10%. A bare "engineer"/"developer" title counts as Software Development only when the job lists a technical skill; stored jobs are re-classified on their next fetch.
