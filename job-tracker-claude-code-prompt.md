# Build JobPilot: an AI job tracker that runs on free tiers

## Objective
Build and prepare for deployment a full-stack web app that (1) fetches jobs from permitted APIs, (2) tracks applications from saved to offer, and (3) uses LLM agents to match, tailor and prepare, with the user approving every AI-proposed change. It MUST run at $0/month and be built to production standards: tests, migrations, auth, observability, CI and docs.

## Working rules (read first)
- The working directory is a new repository. It holds only the prompt files, `CLAUDE.md`, `.gitignore` and `.claude/`. Work only inside it.
- Work in the phases below, in order. At the end of EVERY phase: run that phase's checks, update `docs/PROGRESS.md`, commit locally, report, then STOP and wait for me to say "continue".
- Phase 0 is planning only. Write no application code until I approve the plan; the empty learning site skeleton is the only exception.
- Build only what is listed here. Put other ideas in `docs/BACKLOG.md`.
- STOP and ask before: deleting files you did not create, adding a paid service, adding a dependency outside the stack below, changing the schema after Phase 1 in a way that loses data, pushing to a remote, or deploying.
- If the same check fails 3 times, stop and report the error, what you tried and your best next option.
- NEVER commit or print secrets. Read them from environment variables and keep `.env.example` current with names only.
- Ground every "done" in command output. If something was not run or not verified, say so.
- Before using a library or external API, check its current official docs. Pin versions in lockfiles. Do not rely on remembered signatures, model IDs or quotas.

## Stack (fixed)
| Layer | Choice |
|---|---|
| Frontend | Next.js App Router, TypeScript strict, Tailwind, shadcn/ui, TanStack Query, dnd-kit, Recharts |
| Backend | Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2 async with psycopg 3, Alembic, httpx, uv |
| Agents | LangGraph with the Postgres checkpointer and `interrupt()` for approvals |
| LLM | Groq first, Cloudflare Workers AI as backup, Gemini for non-personal work only. See "AI models and backups" |
| Embeddings | Cloudflare Workers AI `@cf/baai/bge-m3`, 1024 dimensions |
| Database | Neon Postgres with pgvector and Postgres full-text search |
| Scheduler | GitHub Actions cron running Python commands directly against Neon |
| Hosting | Vercel Hobby (web), Render free Docker service (API) |
| Quality | pytest, respx, testcontainers, ruff, mypy strict; Vitest, Playwright; GitHub Actions CI |
| Observability | structlog JSON logs with request IDs, Sentry |

Learning site: Astro Starlight in `apps/learn`, static, with Mermaid and built-in search.

During Phases 0 to 5, do not add Redis, Celery, Kafka, Kubernetes or a separate vector database. Extra skills are covered later by `job-tracker-part-2-advanced-skills.md`; do not start that file until I ask.

## Architecture
```mermaid
flowchart TB
  U[Browser] --> W[Next.js on Vercel]
  W -->|/api/* rewrite, first-party cookie| A[FastAPI on Render]
  A --> S[Services]
  S --> G[LangGraph agents]
  S --> D[(Neon Postgres + pgvector)]
  G -->|checkpoints, runs, proposals| D
  G --> Q[AI router: Groq, Cloudflare, Gemini]
  C[GitHub Actions cron] --> I[Ingestion command]
  I --> J[Greenhouse, Lever, Ashby, Arbeitnow, Adzuna, Remotive]
  I --> E[Cloudflare embeddings]
  I --> D
  A --> E
```

### Repository layout
```
apps/web/                 Next.js app
apps/learn/               learning website, one lesson per skill
apps/api/app/
  api/                    routers only, no business logic
  services/               business rules
  repositories/           all SQL; every user-owned query takes user_id
  models/  schemas/       SQLAlchemy / Pydantic
  sources/                one adapter per job source + registry
  agents/                 graphs, tools, prompts, guardrails
  ai/                     model router, providers, quotas, cache, embeddings
  jobs/                   CLI entry points: ingest, cleanup, reminders
  core/                   config, security, logging, rate limits
apps/api/tests/           unit, integration, agent evals
docs/                     architecture, ADRs, API, runbook, job sources
.claude/skills/           project skills
.github/workflows/        ci.yml, ingest.yml
CLAUDE.md  README.md  docker-compose.yml  render.yaml  .env.example
```

## Free-tier constraints you MUST design for
1. **Render free** sleeps after 15 minutes idle, takes about a minute to wake, has no persistent disk, no free cron or worker, and blocks SMTP ports. So: no in-app scheduler, no local file storage, no SMTP. The UI shows a "waking the server" state with retry. Do not add a keep-alive pinger.
2. **Neon free** has about 1 GB per project and suspends after 5 minutes idle. Use the pooled URL for the app and the direct URL for migrations. Make psycopg safe for transaction pooling by disabling prepared statements. Use small pools with pre-ping. Delete closed jobs after 30 days unless a user saved them. Cap stored jobs with `MAX_ACTIVE_JOBS` (default 30000).
3. **AI free quotas** are small and get cut without notice. Groq recently dropped from 1,000 to 100 requests a day per model. Keep every limit in config. Keep each call under 6K tokens including output. Cache results by input hash. Set a per-user daily allowance. The tracker MUST work fully with AI unavailable.
4. **Gemini free tier** may use submitted content to improve Google products. NEVER send it a resume, name, email, phone, address, employer history, pasted email, note or chat message. Send it public job text only. Remove contact details before sending a resume to any provider.
5. **Vercel Hobby** is for non-commercial use. Record this in the README.

## AI models and backups
One `AIProvider` router picks a model by task, then by privacy class, then by remaining quota. Agents ask for a task and never name a model. Verify each model ID, limit and data policy against official docs in Phase 0, and record the date in `docs/ai-providers.md`.

| Task | Privacy | First | Backup 1 | Backup 2 |
|---|---|---|---|---|
| Tailoring, cover letter, interview pack | Personal | Groq `openai/gpt-oss-120b` | Cloudflare `@cf/openai/gpt-oss-120b` | Groq `qwen/qwen3.8-27b` |
| Match explanation, assistant chat | Personal | Groq `qwen/qwen3.8-27b` | Groq `openai/gpt-oss-120b` | Cloudflare `@cf/openai/gpt-oss-20b` |
| Supervisor routing, email classification | Personal | Groq `openai/gpt-oss-20b` | Cloudflare `@cf/openai/gpt-oss-20b` | Keyword rules in code |
| Extract fields from a job found through a public source | Public | Gemini Flash-Lite, current free model | Groq `openai/gpt-oss-20b` | Rules in code |
| Extract fields from job text a user pasted | Personal | Groq `openai/gpt-oss-20b` | Cloudflare `@cf/openai/gpt-oss-20b` | Manual form |
| Embeddings | Redacted | Cloudflare `@cf/baai/bge-m3` | Queue and retry; use full-text search meanwhile | None |

Starting limits for config: Groq 10 requests/min, 100/day and 8K tokens/min for EACH model; Cloudflare 10,000 Neurons/day shared by text and embeddings, resetting at 00:00 UTC. Reserve 3,000 Neurons a day for embeddings. Calculate Neuron use from token counts and the published price of each model.

- Personal data goes only to providers whose current terms say API data is not used for training. If that cannot be confirmed for a provider, treat it as public-only. A test MUST prove that no fallback path breaks this rule.
- Switch on 429, 5xx, timeout or quota used up. Retry the same provider once at most. Honor `Retry-After`. After 3 failures in a row, skip that provider for 5 minutes.
- Never switch embedding models within one index, because their vectors are not comparable. Store the model name with each vector. Changing models means a full re-embed through a command.
- Keep quota counters in Postgres so restarts do not reset them.
- Validate backup output with the same schema and evals. Run each task's eval set on its first choice and Backup 1. Reorder a row if the results show a better choice, and record why.
- Show "Using a backup model" only when quality may differ. When everything is used up, say when it resets and offer the manual path.
- Local development may use Ollama through the same interface. Do not use providers that need a card or whose free credit expires.
- Admin-only status command: `python -m app.jobs.ai_status` lists each provider's state and remaining quota.

## Data and hosting backups
- **Database:** Neon's free restore window is only hours. Add a nightly GitHub Actions job that runs `pg_dump`, encrypts the file before upload with a public key, and keeps 7 days of artifacts. Never upload an unencrypted dump. The private key stays with me, outside GitHub. A script restores a backup into a local database, and a test proves it works.
- **API:** the Docker image must not depend on Render. Document moving to Google Cloud Run, which has a monthly free allowance but needs a billing card.
- **Web:** document moving to another Next.js host.
- **Job sources:** each source fails independently and existing jobs stay visible.
- Put these steps in `docs/runbook.md`. Do not run two hosts at once.

## Job fetching
Adapters implement one interface: `fetch() -> AsyncIterator[RawJob]` and `normalize(raw) -> JobIn`. Each source has registry flags: `enabled`, `requires_key`, `attribution`, `public_only`, `min_interval`.

| Source | Endpoint | Handling |
|---|---|---|
| Greenhouse | `boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true` | Company board list |
| Lever | `api.lever.co/v0/postings/{site}?mode=json` | Company board list, max 1 request/s |
| Ashby | `api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true` | Company board list |
| Arbeitnow | `www.arbeitnow.com/api/job-board-api` | Europe and remote |
| Adzuna | Official search API, free key, default country `in` | `public_only`, Adzuna label and link on each ad |
| Remotive | `remotive.com/api/remote-jobs` | `public_only`, attribution and link back |

- `public_only` sources MUST appear only on the login-free `/jobs` page. Keep them out of the signed-in matched feed, AI features and derived statistics. Saving one stores only title, company and link. This follows terms that restrict showing these listings behind a login or sign-up.
- Re-read each source's current terms in Phase 0. Record the URL, the date and your reading in `docs/job-sources.md`. Disable any source whose terms do not allow our use, and tell me.
- NEVER scrape LinkedIn, Indeed, Naukri, Glassdoor or any site that needs a login or bot evasion. Users add those jobs by pasting the job text.
- Keep company boards in `apps/api/app/sources/companies.yaml`. Seed 40+ boards, at least 15 of them hiring in India. Verify each with a live request and drop any that fail.
- Pipeline: fetch, validate, normalize, sanitize HTML, dedupe, upsert, embed new or changed jobs (never `public_only` ones), then mark missing jobs closed after 2 successful runs without them. One failing source MUST NOT stop the others.
- Dedupe on `(source, external_id)`, then group cross-source duplicates by normalized company + title + location.
- Run every 6 hours, with retries and backoff on 429/5xx. Write counts and errors per source to `ingestion_runs`.

## Features (v1)
**Discover**
- Public `/jobs` search: keyword, location, remote, seniority, salary when stated, date, source
- Signed-in matched feed with a score, matched skills and missing skills
- Saved searches with in-app alerts for new matches
- **Save** on any listing adds it to the tracker in one click

**Add manually** (one "Add" button on every signed-in page, plus the `N` shortcut on desktop)
- First choice: "I want to apply" (stage Saved) or "I already applied" (stage Applied, or any later stage)
- Required: job title and company. Everything else is optional: link, location, work mode, job type, salary with currency and period, source, description, resume version, contact, notes, next follow-up
- "I already applied" also asks for the applied date (default today, past dates allowed) and where they applied
- Three ways to fill the form: type it, paste the job text and let AI pre-fill it, or paste a link. Fetch a link only when it is a supported Greenhouse, Lever or Ashby URL, through the official API. For any other link, keep the link and ask for the job text
- AI pre-fill is always reviewed before saving. The form MUST work with AI unavailable
- "Save and add another" keeps the source and date. Every field stays editable later
- Manual jobs are private to the user who added them. They NEVER appear in public search or another user's feed

**Track**
- Kanban board and table: Saved, Applied, Screening, Interview, Offer, Accepted, Rejected, Withdrawn
- Drag and drop that also works by keyboard; every stage change stored as an immutable event
- Per application: notes, tasks, contacts, interviews, salary, resume version used, saved copy of the description when the source allows it
- Follow-up reminders in-app and through a private, revocable `.ics` calendar feed
- CSV import with preview, CSV and JSON export, duplicate warning

**Applied jobs** (own section in the navigation)
- Lists every application from Applied onward: company, title, applied date, where applied, stage, days since last update, next step, number of interview rounds and questions recorded
- Filter by stage, date, company, source and "no reply for 14 days"; sort by any column
- Each application opens with tabs: Overview, Timeline, Interviews, Questions asked, Documents, Notes

**Interview questions asked**
- Each application has interview rounds: type (HR, technical, coding, system design, managerial, other), date, mode, interviewer name (optional), result
- Under each round, record the real questions: question text, topic, difficulty, my answer, how it went (good, okay, poor), a better answer, and "practice again"
- Quick entry: type or paste several questions, one per line, then fill in details later. After an interview's end time, Home shows "Add the questions you were asked"
- Question bank: all questions across applications, with search and filters by company, topic, round and result. Similar questions are suggested as duplicates and never merged automatically
- Practice mode: shows one question at a time, hides the answer, and brings weak ones back sooner
- AI help on request: suggest the topic, improve an answer using only the user's own resume facts, and create follow-up questions
- The Interview agent uses these recorded questions when preparing later rounds, and labels each item "You were asked this" or "AI suggestion"
- Questions are private to the user. Treat them as personal data. Include them in export and account deletion
- Insights: most asked topics and weakest topics

**AI**
- Resume upload (PDF/DOCX, max 2 MB), structured parsing, user confirms the result
- Match explanation, resume tailoring with a diff, cover letter, interview pack
- Paste a recruiter email to get a proposed status change, interview date and task
- Assistant chat over the user's own tracker

**Insights and account**
- Funnel, response rate, time in stage, results by source and by resume version, from the user's own applications only
- Google and GitHub sign-in, data export, full account deletion

**Not in v1:** auto-submitting or assisted applying, logging in to job sites, browser extension, Gmail inbox sync (restricted scopes need Google verification and may need a yearly security assessment), payments, team accounts.

## Main focus: backend and AI
The backend and AI structure are the core of this project. When time or usage is short, finish and test them first, then the interface. This changes the order of work, not the scope.

```
apps/api/app/agents/
  graphs/       one LangGraph graph per agent, plus the supervisor
  state.py      typed state for each graph
  tools/        small typed tools that call services, never SQL
  prompts/      versioned prompt files, no prompt text inside code
  schemas/      Pydantic output models
  guardrails/   input checks, output checks, fact check
  runner.py     starts, resumes, limits and cancels runs
apps/api/app/ai/
  router.py     picks a model by task, privacy and remaining quota
  providers/    Groq, Cloudflare, Gemini, Ollama, fake (for tests)
  quotas.py     Postgres counters and cooldowns
  cache.py      results by input hash
  embeddings.py
apps/api/tests/evals/   cases, recorded responses, score report per agent
```

- Dependencies point one way: API to services, services to repositories and agent runner, agents to tools, tools to services. Enforce this with an import-rule test.
- Everything external sits behind a small interface with a fake version, so the whole backend runs in tests without network access.
- For each phase with a screen, finish and test its API before building the screen.
- Every agent has a page in `docs/agents.md`: graph diagram, state, tools, prompt version, limits, failure behavior, eval results.

## Service layer
Routers validate input and call one service. Services own rules and transactions. Repositories own SQL. Services NEVER import FastAPI and raise typed domain errors, which one handler maps to HTTP responses.

| Service | Owns |
|---|---|
| `AuthService` | OAuth, sessions, sign-out everywhere |
| `ProfileService` | Skills, target roles, preferences, timezone |
| `JobService` | Search, filters, manual jobs, source visibility rules |
| `IngestionService` | Adapters, normalizing, dedupe, closing jobs |
| `ApplicationService` | Create, edit, stage changes, duplicates, history, undo |
| `InterviewService` | Rounds, questions asked, question bank, practice schedule |
| `ReminderService` | Tasks, follow-ups, calendar feed |
| `ResumeService` | Upload, parsing, versions, redaction |
| `MatchingService` | Score calculation |
| `AgentService` | Runs, limits, proposals, approvals |
| `AIProvider` | Model routing, privacy rules, provider clients, quotas, fallbacks, cache |
| `ImportExportService` | CSV import and export, full data export |
| `InsightsService` | Funnel and response metrics |
| `AccountService` | Account deletion |

Every public service method has type hints and a docstring stating purpose, rules enforced and errors raised. `docs/services.md` lists each service with its methods, dependencies, errors and a sequence diagram for these flows: add an applied job, record interview questions, move a stage, run ingestion, approve a proposal.

All API errors use one shape: `{"error": {"code", "message", "fields", "request_id"}}`. All lists use cursor pagination.

## Edge cases you MUST handle
Turn each row into at least one automated test. Track them in `docs/edge-cases.md` with the test name.

| Area | Case | Expected behavior |
|---|---|---|
| Manual add | Same company and title, or same link, already tracked | Warn, show the existing entry, offer "Open it" or "Add anyway" |
| Manual add | Double click or network retry | One record, using an idempotency key |
| Manual add | Applied date in the future | Reject with a field message |
| Manual add | Applied date before the posting date | Allow with a notice |
| Manual add | Link with tracking parameters, or an invalid or non-http link | Strip tracking parameters; reject unsafe schemes |
| Manual add | Connection lost or tab closed while typing | Keep a local draft for that user, clear it on save and sign-out |
| Manual add | Salary min above max, or currency missing | Field message; never convert currencies silently |
| Stages | Moving backwards, or skipping stages | Allow, record in history, offer undo |
| Stages | Moving out of Saved with no applied date | Ask for the date, default today |
| Stages | Edited in two tabs or devices | Version check returns 409; show both versions, never overwrite silently |
| Stages | Drag fails on the server | Card returns to its column with an error and retry |
| Jobs | Saved job closes or its source removes it | Keep the application and mark the listing closed |
| Jobs | Same job from several sources | One card listing each source |
| Jobs | Missing salary, location or date; unknown currency | Show "Not stated", never guess |
| Jobs | Source down, rate limited, empty or changed format | Keep old jobs, log it, continue with other sources. An empty response MUST NOT close jobs |
| Jobs | No search results | Suggest which filter to remove |
| Interviews | Questions added with no round yet | Create a round marked "Date not set" |
| Interviews | 50 questions pasted with numbering, bullets and blank lines | Clean, preview, then save as separate questions |
| Interviews | Round or application deleted with questions inside | Say how many questions are affected and offer undo |
| Time | Interviews across timezones and daylight saving | Store UTC plus the original timezone, show the user's local time |
| Time | Reminder becomes due while the server sleeps | Shown on next load, no duplicates |
| Files | Scanned, encrypted, empty, corrupt or oversized resume | Specific message and manual profile entry |
| Files | CSV with wrong headers, mixed dates, duplicates or 5,000+ rows | Column mapping, per-row errors, import the valid rows, clear row limit |
| Files | CSV cells starting with `=`, `+`, `-` or `@` | Escape on export |
| AI | First provider fails partway through a run | Continue from the last checkpoint on the backup, without repeating finished steps |
| AI | Every provider's quota used up, timeout or invalid output | Clear message, no lost input, manual path offered |
| AI | Application deleted while a proposal waits | Proposal expires and cannot be applied |
| AI | Text in Hindi or mixed languages | Handled, or a clear "not supported" message |
| Auth | Session expires during a form | Sign in again and restore the draft |
| Auth | Same verified email from Google and GitHub | Link only after signing in with the existing method |
| Content | Very long titles, emoji, right-to-left text, HTML in notes | No layout break, stored and shown safely |
| Scale | 1,000 applications on the board | Paginated or virtualized columns, stays responsive |
| Account | Delete with an agent run in progress | Cancel the run, then remove all user data and revoke the calendar feed |

## Agent design
```mermaid
flowchart LR
  M[User request] --> S{Supervisor}
  S --> MA[Match agent]
  S --> TA[Tailor agent]
  S --> EA[Email agent]
  S --> IA[Interview agent]
  MA --> V[Validate output]
  TA --> F[Fact check against resume] --> V
  EA --> V
  IA --> V
  V -->|read-only result| R[Show result]
  V -->|wants to change data| H[interrupt: user approves, edits or rejects]
  H -->|approved| X[Apply change + audit event]
```

| Agent | Does | Tools |
|---|---|---|
| Supervisor | Routes the request, answers tracker questions | `search_my_applications`, `get_application`, `search_jobs` |
| Match | Explains a score that code has already computed | `get_job`, `get_profile` |
| Tailor | Proposes bullet edits and a cover letter | `get_job`, `get_resume` |
| Email | Classifies pasted email, proposes a stage and dates | `find_application`, `propose_update` |
| Interview | Builds likely questions and STAR outlines, improves recorded answers | `get_job`, `get_resume`, `get_application`, `get_asked_questions` |

- Score in code: 50% embedding similarity, 35% skill overlap, 15% title, seniority and location fit. Keep weights in config. The LLM explains the score and NEVER sets it.
- All LLM output is validated by Pydantic schemas. Retry once on invalid output, then fail cleanly.
- Hard limits per run: 6 steps, 5 LLM calls, 90 seconds.
- Tools receive `user_id` from the server session, never from the model.
- Agents NEVER write user data directly. They create an `agent_proposals` row, and only an approval endpoint applies it, once (idempotent).
- Tailor fact check: every claim must cite a resume line ID. Remove unsupported claims and list them to the user. NEVER invent employers, dates, skills or metrics.
- Treat job descriptions and pasted emails as untrusted data. Delimit them, and ensure text inside them cannot call tools or change instructions.
- Runs start with `202` + run ID, execute in-process, checkpoint to Postgres and are polled by the UI. On startup, resume or fail stale runs.
- Log model, tokens, latency, status and prompt version to `agent_runs`. Do not log resume or email text.

## Data model
`users`, `oauth_accounts`, `sessions`, `profiles`, `resumes`, `resume_versions`, `companies`, `jobs`, `job_embeddings`, `saved_searches`, `applications`, `application_events`, `contacts`, `interviews` (one row per round), `interview_questions`, `question_practice`, `tasks`, `notes`, `agent_runs`, `agent_proposals`, `ingestion_runs`, plus LangGraph checkpoint tables.

Manual jobs are `jobs` rows with `source = 'manual'` and a required `owner_user_id`; public queries exclude them. `applications` has `applied_at`, `applied_via` and a `version` column for conflict checks. Add an `idempotency_keys` table.

UUID keys, UTC timestamps, foreign keys with explicit delete rules, `vector(1024)`, `embedding_model` on each vector, with an HNSW cosine index, a GIN index for full-text search. Store resume files in Postgres, max 5 per user.

## Security
- OAuth with state and PKCE. Opaque server-side sessions, stored hashed, in a `Secure`, `HttpOnly`, `SameSite=Lax` cookie. Check `Origin` on every state-changing request.
- Accept the client IP only from trusted proxy headers. Rate limit auth, AI and upload routes.
- Check upload type by content, not extension. Cap pages and extracted text. Parse with a timeout.
- Return 404, not 403, for another user's resource. Test this for every user-owned route.
- Sanitize job HTML on the server. Set CSP and security headers. Hide OpenAPI docs in production.
- Ingestion requests go only to an allowlist of hosts.

## Design
The design MUST look like a finished product, not a default component library. Before building screens in Phase 2, write `docs/design.md` and build a `/design` route (development only) showing every token and component in light and dark. Show me desktop and mobile screenshots of the board, Add form and `/jobs`, and wait for approval before building the other screens.

**Direction:** calm, fast and dense, made for daily use. Content comes first. One accent color for primary actions and the current selection only. Stage colors are muted and always paired with a text label.
- Tokens as CSS variables for color, type, spacing (4px base), radius, elevation and motion. No raw hex values in components.
- One well-made variable sans font, tabular numbers, at most 5 text sizes. Body 16px on mobile, 14 to 16px on desktop.
- Borders and spacing separate content. Shadows only on things that float. No gradients, glass effects, emoji icons or decorative illustrations.
- Motion of 120 to 200ms, only to explain a change. Respect reduced motion.
- Plain, specific wording. Errors say what happened and what to do next. Empty states offer the next action.
- Skeletons match the final layout. Updates are optimistic, with undo for stage changes and deletes.

**Complete product, not a demo.** Every item below is built and works:
- Brand: a simple original wordmark, favicon, app icons and social preview image, used consistently. Check that the name is not obviously taken, and keep it in one config value
- Public pages: home page showing the real product with real screenshots, `/jobs`, job detail, privacy, terms, job source credits. Mark privacy and terms as drafts for me to review
- First use: 3-step setup (target role and location, optional resume, first job), skippable, with a checklist on Home until done
- Home: today's follow-ups, upcoming interviews, stale applications, new matches. Every item is clickable and actionable
- Settings: profile, preferences, resumes, calendar feed, AI usage left, data export, delete account
- System pages: 404, error, offline, signed out, waking server
- Page titles, descriptions, sitemap and structured data for public job pages where source terms allow it
- Keyboard shortcuts with a help panel, toasts with undo, confirmation only for permanent actions

Every button, link and menu item does something real. No placeholder text, "coming soon", dead links, fake testimonials, invented user counts or sample company logos. A new account starts empty with helpful empty states. Development seed data uses clearly fictional companies and covers 60 applications in all stages, long names and missing values, so screens are judged with realistic content.

**Design review.** After building each screen, look at its screenshots and score 1 to 5 for: hierarchy, spacing and alignment, readability, consistency, state coverage, mobile comfort and distinctiveness. Fix anything below 4 and take new screenshots. Keep scores and final images in `docs/design-review/`. Then complete these tasks as a first-time user at 375px and 1440px, and fix every point of confusion: add a job already applied to, find a job and save it, prepare for an interview, undo a mistake.

**Layouts**

| Screen | Desktop (1024px and up) | Mobile (below 768px) |
|---|---|---|
| Navigation | Left sidebar, collapsible, `Ctrl/Cmd+K` command menu | Bottom bar: Home, Jobs, Add, Board, More |
| Board | All stages as columns, drag and drop | One stage at a time with stage tabs; "Move to" menu on each card instead of drag |
| Table | Sortable, column chooser, multi-select | Compact cards, same filters and sorting |
| Job search | Filters, list and detail side by side | List, then full-screen detail; filters in a bottom sheet |
| Application | Side panel with its own URL, tabs | Full page, scrollable tabs, fixed action bar |
| Applied jobs | Table with filters | Cards with stage, days waiting and next step |
| Questions asked | Rounds on the left, questions on the right | Rounds as expandable sections, quick-add fixed at the bottom |
| Add form | Two-column dialog, `Ctrl/Cmd+Enter` to save | Full-screen, one column, correct keyboard per field, Save always visible |
| Resume diff | Side by side | Stacked, one change at a time |

Tablet (768 to 1023px) uses the icon-only sidebar and a horizontally scrolling board.

- Touch targets at least 44px. Respect safe areas and the on-screen keyboard. No horizontal page scroll at 320px or at 200% zoom.
- WCAG 2.1 AA: visible focus, labels on every field, errors tied to fields, status changes announced, full keyboard use including moving cards.
- Loading, empty, error, offline and server-waking states on every page.
- Installable as a PWA. Cache only the app shell, never personal data.
- Generate the typed API client from OpenAPI.
- After each UI phase, use Playwright to take screenshots at 375, 768 and 1440px in light and dark, look at them, fix what is wrong, then report.

## Teaching mode
I am learning full-stack and GenAI skills through this build. Explain the work as you do it, in plain English with short sentences.
- **Before** using a skill for the first time, tell me in 3 to 5 lines: what it is, the problem it solves here, and the simpler option we did not choose.
- **After** it works, write its lesson on the learning site and give me one command or click that shows it running.
- In each phase report, add "What you can now explain": up to 5 points, plus 3 interview questions with short answers.
- Do not explain a skill again once its lesson exists; link to the lesson. Do not put tutorial comments in production code.

## Learning website (`apps/learn`)
A separate static site, built alongside the app and deployable on its own. It MUST work with the main app switched off.
- Sections: Start here, Frontend, Backend, Database, Security, Testing, DevOps, Generative AI, Architecture, Skills A to Z.
- Each lesson uses the same template: What it is, Why this project uses it, How it works (diagram when it helps), In our code, Try it yourself, Common mistakes, When not to use it, Interview questions, Official docs.
- "In our code" snippets are imported from real source files by marked regions, never copied. The build fails if a file or region is missing.
- The A to Z page lists every skill with its area, its lesson link and a status: In the app, In a lab, or Planned. Generate it from `apps/learn/src/data/skills.yaml`. Never mark a skill as done without working code.
- Readers can mark lessons complete, stored only in their browser.
- Same quality bar as the app: responsive from 320px, light and dark, keyboard accessible, readable line length.
- Lessons contain no secrets, personal data or production URLs of private services.
- CI builds the site and checks links. Create its skeleton in Phase 0 and add lessons in every phase.

## Claude Code project setup (Phase 0)
`CLAUDE.md`, `.gitignore` and `.claude/` may already be supplied. If so, keep them, use them, and correct a path or command only when the project differs. Never remove a rule or the guard hook. If a file is missing, create it.
- `CLAUDE.md` stays under 120 lines: commands, layout, and the rules that apply to every change.
- Skills in `.claude/skills/`: `fastapi-endpoint`, `db-migration`, `add-job-source`, `add-agent`, `build-screen`, `write-lesson`, `release-check`. Load the matching one before that kind of work.
- Read-only reviewers in `.claude/agents/`: `security-reviewer`, `ai-reviewer`, `design-reviewer`. Run each once in the phases that `CLAUDE.md` names, fix confirmed findings, and do not run them after every change.
- Guard hook in `.claude/hooks/guard.mjs`: blocks force pushes and commits that contain secrets. If it blocks you, fix the cause; never work around it.

Phase 2 also includes Home, Settings, setup and system pages. Phase 3 includes the public home and job pages. Phase 5 includes the final design review.

## Phases
| Phase | Build | Exit check |
|---|---|---|
| 0 Plan | `CLAUDE.md`, skills, `docs/architecture.md` (system, agent, ingestion sequence, ER and deployment diagrams in Mermaid), learning site skeleton, ADRs for hosting, agents, LLM privacy and job sources, `docs/job-sources.md` | I approve the plan |
| 1 Foundation | Monorepo, Docker Compose, config, schema, migrations, OAuth, CI, health endpoints | `docker compose up` works; migrations go up, down, up; ownership tests pass; `docs/services.md` started |
| 2 Tracker | Design system, manual add, applications, applied jobs, board, table, tasks, contacts, interview rounds, questions asked, question bank, calendar feed, CSV | Playwright: on desktop and mobile, sign in with a test-only provider, add a job already applied to, move it, set a reminder; I approve the screenshots |
| 3 Jobs | Adapters, ingestion, public search, cron workflow | One live run stores jobs from 4+ sources; a second run creates no duplicates |
| 4 AI | Resume parsing, scoring, all agents, proposals, quotas | Agent evals pass; app works with AI keys removed |
| 5 Ship | Insights, Sentry, accessibility, docs, deploy config | All acceptance criteria below |

The test-only sign-in provider MUST be impossible to enable when `ENV=production`, and a test must prove it.

## Documentation to deliver
**Visual and easy to follow.** Write for a reader who has never seen the project.
- Every page opens with one sentence saying what it covers, then a picture, then details. Use short sentences, explain each technical word once, and prefer tables and numbered steps to long paragraphs.
- Required diagrams: system overview, request journey, job fetching, AI model choice and backup, one per agent, approval flow, database tables, sign-in, deployment, and the user's path from saved job to offer.
- At most 9 boxes per diagram. Split larger ones into an overview and details. Say in one line what each diagram shows. Use the same colors for the same kind of part everywhere, always with labels.
- Diagrams are Mermaid, kept in the docs so they change with the code. Render each one, look at it, and fix overlaps and cut-off text on desktop and mobile.
- The user guide uses real app screenshots, taken by a Playwright script so they can be refreshed with one command.
- Publish the docs as a Documentation section of the learning website, with search and a "Start here" page that explains the whole project in 5 minutes.
- Test every command in the docs. CI fails on broken links, missing images and Mermaid errors.

Files:
`README.md` (setup in under 10 steps), `docs/architecture.md`, `docs/adr/`, `docs/api.md`, `docs/services.md`, `docs/edge-cases.md`, `docs/design.md`, `docs/user-guide.md`, `docs/job-sources.md`, `docs/agents.md`, `docs/ai-providers.md`, `docs/deployment.md` (click-by-click for Neon, Render, Vercel, Groq, Cloudflare Workers AI, Gemini, Adzuna and OAuth apps, with every env var), `docs/runbook.md` (cold starts, quota exhausted, failed ingestion, restore, key rotation), and an upgrade path listing which paid plan removes which limit.

## Acceptance criteria
- [ ] `make check` runs lint, types, unit and integration tests, and passes
- [ ] Backend coverage is at least 80% on `services/`, `sources/` and `agents/`
- [ ] A user can record a job they already applied to, with a past date, in under 30 seconds using only title and company
- [ ] Every row in the edge case table maps to a passing test in `docs/edge-cases.md`
- [ ] Core flows pass in Playwright at 375, 768 and 1440px, with no horizontal scroll at 320px
- [ ] Every item under "Complete product" works, and a crawl finds no dead link, placeholder text or button without an action
- [ ] Every screen scores at least 4 on every design review point, with screenshots as evidence
- [ ] A user can record 5 questions from an interview in under a minute, find them in the question bank, and see them used in the next interview pack
- [ ] Every required diagram exists, renders cleanly at 375 and 1440px, and matches the code
- [ ] `docs/services.md` covers every service, checked against the code
- [ ] Every user-owned route has a cross-user access test
- [ ] `public_only` jobs never appear in signed-in feeds, AI inputs or statistics, proven by tests
- [ ] No personal data reaches Gemini or any provider not confirmed as no-training, including during fallback, proven by tests that inspect outgoing payloads
- [ ] The import-rule test passes, and the full backend test suite runs with no network access
- [ ] With Groq blocked, every AI task completes on its backup or offers the manual path
- [ ] An encrypted backup restores into an empty local database
- [ ] 20+ agent eval cases pass against recorded responses, including 5 prompt-injection cases and 5 fabricated-experience cases
- [ ] An agent proposal changes nothing until approved, and approving twice applies it once
- [ ] The API image runs within 512 MB of memory
- [ ] Lighthouse accessibility is at least 95 on the board and `/jobs`
- [ ] Every skill used in Phases 1 to 5 has a complete lesson, and the learning site builds with no broken links
- [ ] A new developer can run the app locally from the README alone

## Phase report format
1. What was built
2. Checks run, with results
3. Deviations and open risks
4. What you can now explain, with links to new lessons
5. What I need to do before the next phase (accounts, keys, decisions)

Start with Phase 0 now.
