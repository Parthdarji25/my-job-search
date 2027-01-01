# Progress

Read this first after an interruption. Status per phase: done, partial or not started.

| Phase | Status | Exit check | Result |
|---|---|---|---|
| 0 Plan | done | Plan approved | Approved in advance by `job-tracker-one-shot.md` |
| 1 Foundation | done | Compose works; migrations up, down, up; ownership tests; services.md started | 53 tests pass; API uses 77 MB of 512 MB; security review: 4 findings, all fixed |
| 2 Tracker | done | Playwright on desktop and mobile | 174 API tests, 22 web tests, 63 browser tests pass (5 skipped: each fits only one screen size); API uses 76 MB of 512 MB; migrations up, down, up; security review: 5 findings, all fixed; design review: every score 4 or more |
| 3 Jobs | done | Live run from 4+ sources, no duplicates on the second | Live run on 2027-01-01: 14,228 jobs from 5 sources; the second run added 0 and changed 0. 276 API tests, 52 web tests, 93 browser tests pass (5 skipped: each fits only one screen size); API uses 84 MB of 512 MB; migrations up, down, up; design review: every score 4 or more. Not verified live: Adzuna (needs a key) and the six-hour schedule (needs Neon) |
| 4 AI | not started | Evals pass; app works without AI keys | |
| 5 Ship | not started | All acceptance criteria | |
| 6 GenAI features | not started | 30 RAG questions scored; 25 attacks hold | |
| 7 Full-stack features | not started | Admin routes 404; load test before and after | |
| 8 Backend labs | not started | Each lab runs, tests, cleans | |
| 9 DevOps labs | not started | Each lab runs, tests, cleans | |
| 10 AI labs | not started | Each lab runs, tests, cleans | |

## Next step
Phase 4, in this order:
1. AI router in `apps/api/app/ai`: providers (Groq, Cloudflare, Gemini, Ollama, fake), limits in a config file, counters and pauses in Postgres, cache, embeddings, `python -m app.jobs.ai_status`
2. Resumes: upload, parsing, versions, redaction, line IDs
3. Embeddings for jobs and resumes, joined to `MatchingService`
4. Agents in `apps/api/app/agents`: shared runner with Postgres checkpoints, then Match, Tailor, Email, Interview, Supervisor; proposals and approval
5. Evals with recorded answers (`make evals`), AI edge cases, `docs/agents.md`
6. Screens: resumes, AI pre-fill, tailoring with the resume diff, assistant, AI usage in Settings
7. Lessons, security and AI review, tag `phase-4`

Rows of Phases 1 to 3 that wait for later parts are marked partial in `docs/COVERAGE.md` with the phase that finishes them.

## How to resume
1. `node scripts/task.mjs check` (or `make check`)
2. `python scripts/coverage.py sum` for what is left
