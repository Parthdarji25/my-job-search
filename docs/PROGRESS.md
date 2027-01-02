# Progress

Read this first after an interruption. Status per phase: done, partial or not started.

| Phase | Status | Exit check | Result |
|---|---|---|---|
| 0 Plan | done | Plan approved | Approved in advance by `job-tracker-one-shot.md` |
| 1 Foundation | done | Compose works; migrations up, down, up; ownership tests; services.md started | 53 tests pass; API uses 77 MB of 512 MB; security review: 4 findings, all fixed |
| 2 Tracker | done | Playwright on desktop and mobile | 174 API tests, 22 web tests, 63 browser tests pass (5 skipped: each fits only one screen size); API uses 76 MB of 512 MB; migrations up, down, up; security review: 5 findings, all fixed; design review: every score 4 or more |
| 3 Jobs | done | Live run from 4+ sources, no duplicates on the second | Live run on 2027-01-01: 14,228 jobs from 5 sources; the second run added 0 and changed 0. 276 API tests, 52 web tests, 93 browser tests pass (5 skipped: each fits only one screen size); API uses 84 MB of 512 MB; migrations up, down, up; design review: every score 4 or more. Not verified live: Adzuna (needs a key) and the six-hour schedule (needs Neon) |
| 4 AI | done | Evals pass; app works without AI keys | 79 evals pass; 867 API tests, 59 web tests and 124 browser tests pass (6 skipped: each fits only one screen size); with no AI at all (`E2E_NO_AI=1`) the 93 browser tests of the tracker, job search and every other screen pass too. API uses 124 MB of 512 MB; migrations up, down, up; security review: 4 findings, all fixed; AI review: 10 findings, 9 real and fixed, 1 was not a problem; design review: every score 4 or more. Not verified live: the AI providers, recorded evals and Ollama (need keys or a download, see `docs/TODO-HUMAN.md`) |
| 5 Ship | not started | All acceptance criteria | |
| 6 GenAI features | not started | 30 RAG questions scored; 25 attacks hold | |
| 7 Full-stack features | not started | Admin routes 404; load test before and after | |
| 8 Backend labs | not started | Each lab runs, tests, cleans | |
| 9 DevOps labs | not started | Each lab runs, tests, cleans | |
| 10 AI labs | not started | Each lab runs, tests, cleans | |

## Next step
Phase 5, in this order:
1. Insights: `InsightsService` and `GET /api/insights` from the person's own applications and their history, then the screen
2. Sentry in the API and the web app, off without `SENTRY_DSN`, with no personal data in an event
3. Encrypted nightly backup, restore script and a restore test
4. `render.yaml`, deployment guide, runbook, upgrade path, README, user guide with scripted pictures
5. Learning site: "Start here", Documentation section, diagrams in the same colors, lessons for what is new
6. Accessibility (Lighthouse 95 or more on the board and `/jobs`), dead links, coverage of `services/`, `sources/` and `agents/`
7. Full design review, every acceptance criterion, tag `phase-5`

Phase 6 starts only when every row of Phases 0 to 5 is done, not verified live, or blocked. Rows of earlier phases that wait for a part of Phase 5 are marked partial in `docs/COVERAGE.md`.

## How to resume
1. `node scripts/task.mjs check` (or `make check`)
2. `python scripts/coverage.py sum` for what is left
