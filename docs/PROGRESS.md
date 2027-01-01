# Progress

Read this first after an interruption. Status per phase: done, partial or not started.

| Phase | Status | Exit check | Result |
|---|---|---|---|
| 0 Plan | done | Plan approved | Approved in advance by `job-tracker-one-shot.md` |
| 1 Foundation | done | Compose works; migrations up, down, up; ownership tests; services.md started | 53 tests pass; API uses 77 MB of 512 MB; security review: 4 findings, all fixed |
| 2 Tracker | done | Playwright on desktop and mobile | 174 API tests, 22 web tests, 63 browser tests pass (5 skipped: each fits only one screen size); API uses 76 MB of 512 MB; migrations up, down, up; security review: 5 findings, all fixed; design review: every score 4 or more |
| 3 Jobs | not started | Live run from 4+ sources, no duplicates on the second | |
| 4 AI | not started | Evals pass; app works without AI keys | |
| 5 Ship | not started | All acceptance criteria | |
| 6 GenAI features | not started | 30 RAG questions scored; 25 attacks hold | |
| 7 Full-stack features | not started | Admin routes 404; load test before and after | |
| 8 Backend labs | not started | Each lab runs, tests, cleans | |
| 9 DevOps labs | not started | Each lab runs, tests, cleans | |
| 10 AI labs | not started | Each lab runs, tests, cleans | |

## Next step
Phase 3, in this order:
1. Source adapters with fixtures, in `apps/api/app/sources`. `companies.yaml` is ready: 85 boards, 51 with jobs in India, all checked live
2. Ingestion service and `python -m app.jobs.ingest`; cleanup job. Cleanup also removes applications deleted more than 30 days ago (the message about the 10,000 limit promises it)
3. Job search API, save in one click, saved searches with alerts, links to Greenhouse, Lever and Ashby jobs in the Add form
4. Public screens: home, `/jobs`, job detail, credits, privacy, terms; the Jobs tab on phones
5. Live run from 4 or more sources twice, cron workflow, lessons, design review, tag `phase-3`

Rows of Phase 2 that wait for later parts are marked partial in `docs/COVERAGE.md` with the phase that finishes them.

## How to resume
1. `node scripts/task.mjs check` (or `make check`)
2. `python scripts/coverage.py sum` for what is left
