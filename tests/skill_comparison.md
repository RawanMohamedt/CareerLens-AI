# Skill comparison: Junior Python Backend Developer

Inputs: `tests/fixtures/backend_jd.json` and `tests/fixtures/backend_cv_*.json`. The `outputs/*.json` files named in the plan are not in the repository (`outputs/` is git-ignored), so these fixtures rebuild the same job. The fixtures are test data, not Rawan's real CV.

Engine settings read from `matching_engine.py`: weights skills 45, responsibilities 25, experience 20, education 10 (the old 60/25/10/5 is out of date). Skill match 0.72, review 0.55, responsibility 0.48, education field 0.40. ACCEPTANCE_THRESHOLD 85 is the cut for `Accepted for Interview` (below 60 is at best `Needs Review`). Nothing was changed.

## Partial-match CV (CV skills: Python Programming, Django, PostgreSQL, Git, Teamwork)

| Required Skill | CV Skill | Status before | Status after | Observation |
|---|---|---|---|---|
| Python | Python Programming | Matched | Matched | 'Python Programming' is the same skill as 'Python'. |
| FastAPI OR Django | Django | Matched | Matched | CV lists 'Django'. Alternative 'Django' of 'FastAPI OR Django' is enough. |
| SQL databases | PostgreSQL | Missing | Matched | 'PostgreSQL' is a specific SQL tool, so it covers 'SQL databases'. |
| Docker | Not found | Missing | Missing | No CV skill matches this requirement. |

## Scores before and after (same CVs, same job, offline similarity)

| Case | Score before | Score after | Missing before | Missing after | Final status after |
|---|---|---|---|---|---|
| strong | 78.86 | 87.86 | SQL databases | - | Accepted for Interview |
| partial | 60.22 | 71.47 | SQL databases, Docker | Docker | Potentially Suitable |
| weak | 31.65 | 31.65 | Python, FastAPI OR Django, SQL databases, Docker | Python, FastAPI OR Django, SQL databases, Docker | Rejected |

With the embedding model loaded the scores are strong 83.83 -> 92.83, partial 67.5 -> 78.75, weak 30.93 -> 30.93.

## Root causes

- `PostgreSQL` vs `SQL databases`: rule matching. Names had no shared words, and the semantic fallback does not run offline. A specific database was not treated as a kind of SQL. Fixed by a one-way implication map (skill normalization).
- `FastAPI OR Django`: worked on main only by accident, because requirements of 3 words or fewer match when they contain a CV skill. `Python or Java or Go` (5 words) failed. Fixed by splitting on OR, any one alternative is enough (rule matching).
- Spelling variants (`Postgres`, `JS`, `REST API` vs `REST APIs`, `RESTful`): skill normalization had no alias table. Fixed.
- `Python` vs `Python Programming` and `SQL` vs `SQL databases` already matched on current main. If they showed as missing in the earlier run, that run used the old code or a CV where the skill was not extracted (CV extraction stage), which can only be checked with that run's JSON.
- `Docker` is genuinely absent in the partial and weak CVs and stays missing.
