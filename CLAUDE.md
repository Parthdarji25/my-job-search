# JobPilot

AI job tracker: FastAPI and LangGraph backend, Next.js web app, Astro learning site. Runs on free tiers. Backend and AI come first.

## Read at the start of every session and phase
1. `docs/PROGRESS.md`, then `docs/COVERAGE.md` (once they exist)
2. Only the section you need of `job-tracker-claude-code-prompt.md` (Phases 0 to 5) or `job-tracker-part-2-advanced-skills.md` (Phases 6 to 10)

`job-tracker-one-shot.md` holds the rules for running without stops.

## Layout
- `apps/api` Python API, agents, AI router, ingestion
- `apps/web` Next.js app
- `apps/learn` learning and documentation site
- `labs` separate experiments; the app never imports them
- `docs` architecture, decisions, runbook

## Commands
Create these in Phase 1 and keep this list correct.
- `make dev` start everything locally
- `make demo` the same with a made-up person, in a database of its own that is new at every start
- `make check` lint, types, unit and integration tests
- `make e2e` Playwright on desktop and mobile, then a backup and its restore
- `make evals` agent evals with recorded responses
- `make image` build the API image and run it like a host, within 512 MB
- `make pictures` take the pictures of the start page and the user guide again

## Rules that always apply
- Dependencies go one way: API, services, repositories. Agents call tools, tools call services, never SQL.
- `user_id` comes from the session, never from a request body or a model.
- Another user's resource returns 404. Every user-owned route has a test for it.
- Agents never write user data. They create a proposal that the user approves.
- Personal data goes only to providers confirmed as not training on API data. Gemini gets public job text only.
- `public_only` jobs stay out of signed-in feeds, AI input and statistics.
- No scraping, logging in to, or applying on job sites.
- Secrets come from the environment. Never print or commit them.
- "Done" needs evidence: a passing test, command output or screenshot. Otherwise say "not verified".
- Fix the cause of a failing test. Never skip, weaken or delete it.
- Build only what the prompts ask for. Other ideas go in `docs/BACKLOG.md`.

## Project skills and reviewers
Use the matching skill in `.claude/skills` before starting that kind of work. Reviewers in `.claude/agents` only report; you fix and re-run the checks. Run each once per phase, not after every change:
- `security-reviewer`: Phases 1, 2, 4 and 6
- `ai-reviewer`: Phases 4 and 6
- `design-reviewer`: Phases 2, 3, 5 and 7

## Keep in compaction
Current phase, unfinished coverage rows, failing checks, decisions not yet written down.

## Rules for the run
One-shot run of Phases 0 to 10. Full text: `job-tracker-one-shot.md`. Re-read it with `docs/PROGRESS.md` and `docs/COVERAGE.md` at the start of each phase.
- Phase 0 plan, screen designs and each next phase are approved in advance. Do not wait for "continue".
- Make sensible choices and record each in `docs/DECISIONS.md` with a one-line reason.
- Stack dependencies are approved. Anything else must be needed, free, maintained and recorded.
- Schema may change through migrations; only test data exists.
- Backend and AI first in each phase. If usage runs low, finish those first. Nothing is dropped.
- Start Phase 6 only when every Phase 0 to 5 row is done, not verified live, or blocked.
- Before closing a phase, compare its coverage rows with the code. NEVER shorten, merge or drop a requirement.
- Subagents only for independent work, at most 3 at once. Review their work and run the checks yourself.
- Work on `main`, small commits. Phase end: checks, secret scan, PROGRESS, commit, tag `phase-N`, push, read CI.
- NEVER force push, rewrite pushed history, commit `.env`, or weaken, skip or delete a test.
- No `origin` or push rejected: commit locally, note it, continue.
- Missing keys: use fixtures and fakes, record the live check in `docs/TODO-HUMAN.md`, mark "not verified live".
- After 3 failed fixes: record in `docs/BLOCKERS.md`, flag the feature off, mark the phase "partial", continue.
- Stop only if: a secret was committed or pushed; the next step costs money, deploys, creates a cloud resource or touches files outside this folder; the foundation cannot work.
- After an interruption: read this file, PROGRESS and `git log`, run the checks, continue from the first unfinished item.
- Finish with `docs/FINAL-REPORT.md`, pushed.

## This computer
- Docker runs inside WSL: `wsl -d Ubuntu -- docker ...`. Containers not named `jobpilot-*` belong to other projects: never touch them.
- JobPilot ports: Postgres 55432, API 8100, web 3100, learn 4321.
- 8 GB RAM: run light checks in parallel, but only one build, browser run or container build at a time.
