# Progress

Read this first after an interruption. Status per phase: done, partial or not started.

| Phase | Status | Exit check | Result |
|---|---|---|---|
| 0 Plan | done | Plan approved | Approved in advance by `job-tracker-one-shot.md` |
| 1 Foundation | in progress | Compose works; migrations up, down, up; ownership tests; services.md started | Migrations and tests pass locally |
| 2 Tracker | not started | Playwright on desktop and mobile | |
| 3 Jobs | not started | Live run from 4+ sources, no duplicates on the second | |
| 4 AI | not started | Evals pass; app works without AI keys | |
| 5 Ship | not started | All acceptance criteria | |
| 6 GenAI features | not started | 30 RAG questions scored; 25 attacks hold | |
| 7 Full-stack features | not started | Admin routes 404; load test before and after | |
| 8 Backend labs | not started | Each lab runs, tests, cleans | |
| 9 DevOps labs | not started | Each lab runs, tests, cleans | |
| 10 AI labs | not started | Each lab runs, tests, cleans | |

## Next step
Finish Phase 1: image memory check, README, services.md, first lessons, security review.

## How to resume
1. `node scripts/task.mjs check` (or `make check`)
2. `python scripts/coverage.py sum` for what is left
