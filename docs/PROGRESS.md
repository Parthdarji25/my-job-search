# Progress

Read this first after an interruption. Status per phase: done, partial or not started.

| Phase | Status | Exit check | Result |
|---|---|---|---|
| 0 Plan | done | Plan approved | Approved in advance by `job-tracker-one-shot.md` |
| 1 Foundation | done | Compose works; migrations up, down, up; ownership tests; services.md started | 53 tests pass; API uses 77 MB of 512 MB; security review: 4 findings, all fixed |
| 2 Tracker | in progress | Playwright on desktop and mobile | |
| 3 Jobs | not started | Live run from 4+ sources, no duplicates on the second | |
| 4 AI | not started | Evals pass; app works without AI keys | |
| 5 Ship | not started | All acceptance criteria | |
| 6 GenAI features | not started | 30 RAG questions scored; 25 attacks hold | |
| 7 Full-stack features | not started | Admin routes 404; load test before and after | |
| 8 Backend labs | not started | Each lab runs, tests, cleans | |
| 9 DevOps labs | not started | Each lab runs, tests, cleans | |
| 10 AI labs | not started | Each lab runs, tests, cleans | |

## Next step
Phase 2 backend is done: applications, interviews, questions, practice, notes, contacts, tasks, Home, profile, calendar feed, CSV, export, account deletion.

Next, in order:
1. `docs/services.md` and `docs/api.md` for the new services, with sequence diagrams
2. `docs/design.md`, `apps/web` with tokens, components and the typed API client
3. Board, Add form, then the other Phase 2 screens with Playwright tests and screenshots
4. Security and design reviews, lessons, tag `phase-2`

## How to resume
1. `node scripts/task.mjs check` (or `make check`)
2. `python scripts/coverage.py sum` for what is left
