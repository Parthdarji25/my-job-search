# Coverage

Every requirement in both prompts, its phase, its true status and the evidence. `scripts/coverage.py` maintains this file.

not started: 172 · done: 298 · partial: 11 · not verified live: 19 · blocked: 0 · total: 500

| ID | Requirement | Phase | Status | Evidence |
|---|---|---|---|---|
| OBJ-01 | Build and prepare for deployment a full-stack web app that (1) fetches jobs from permitted APIs, (2) tracks applications from saved to offer, and (3) uses LLM agents to match, tailor and prepare, with the user approving every AI-proposed change. It MUST run at $0/month and be built to production standards: tests, migrations, auth, observability, CI and docs. | 5 | not started |  |
| RULE-01 | The working directory is a new repository. It holds only the prompt files, `CLAUDE.md`, `.gitignore` and `.claude/`. Work only inside it. | 0 | done | git log: all work is inside the repository |
| RULE-02 | Work in the phases below, in order. At the end of EVERY phase: run that phase's checks, update `docs/PROGRESS.md`, commit locally, report, then STOP and wait for me to say "continue". | 0 | done | Replaced by job-tracker-one-shot.md, recorded in CLAUDE.md |
| RULE-03 | Phase 0 is planning only. Write no application code until I approve the plan; the empty learning site skeleton is the only exception. | 0 | done | Replaced by job-tracker-one-shot.md, recorded in CLAUDE.md |
| RULE-04 | Build only what is listed here. Put other ideas in `docs/BACKLOG.md`. | 0 | done | docs/BACKLOG.md exists; nothing extra built |
| RULE-05 | STOP and ask before: deleting files you did not create, adding a paid service, adding a dependency outside the stack below, changing the schema after Phase 1 in a way that loses data, pushing to a remote, or deploying. | 0 | done | Replaced by job-tracker-one-shot.md, recorded in CLAUDE.md |
| RULE-06 | If the same check fails 3 times, stop and report the error, what you tried and your best next option. | 0 | done | Replaced by the 3-fix rule; docs/BLOCKERS.md |
| RULE-07 | NEVER commit or print secrets. Read them from environment variables and keep `.env.example` current with names only. | 5 | not started |  |
| RULE-08 | Ground every "done" in command output. If something was not run or not verified, say so. | 5 | not started |  |
| RULE-09 | Before using a library or external API, check its current official docs. Pin versions in lockfiles. Do not rely on remembered signatures, model IDs or quotas. | 5 | not started |  |
| STACK-01 | Frontend / Next.js App Router, TypeScript strict, Tailwind, shadcn/ui, TanStack Query, dnd-kit, Recharts | 2 | done | apps/web: Next 16, strict TypeScript, Tailwind 4, TanStack Query, dnd-kit, Recharts (Insights); own components on Radix (docs/DECISIONS.md) |
| STACK-02 | Backend / Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2 async with psycopg 3, Alembic, httpx, uv | 1 | done | apps/api/pyproject.toml, uv.lock; mypy strict and 53 tests pass |
| STACK-03 | Agents / LangGraph with the Postgres checkpointer and `interrupt()` for approvals | 4 | done | app/agents/engine.py with AsyncPostgresSaver and `interrupt()` in tools/proposals.py; test_run_recovery.py::test_a_restart_goes_on_after_the_last_finished_step, test_proposals.py (12 tests) |
| STACK-04 | LLM / Groq first, Cloudflare Workers AI as backup, Gemini for non-personal work only. See "AI models and backups" | 4 | not verified live | app/ai/models.yaml and providers/; test_ai_router.py, test_ai_providers.py with fakes; live calls need the keys of TODO-HUMAN 1 to 3 |
| STACK-05 | Embeddings / Cloudflare Workers AI `@cf/baai/bge-m3`, 1024 dimensions | 4 | not verified live | app/ai/embeddings.py, 1024 dimensions checked by test_vectors_of_the_wrong_size_are_never_stored; live calls need the Cloudflare token |
| STACK-06 | Database / Neon Postgres with pgvector and Postgres full-text search | 1 | not verified live | pgvector and full-text indexes in migration 0001. Neon's plain address works for app, agents and migrations (tried locally, DECISIONS). Neon itself: TODO-HUMAN 1 |
| STACK-07 | Scheduler / GitHub Actions cron running Python commands directly against Neon | 3 | not verified live | .github/workflows/ingest.yml runs app.jobs.ingest and cleanup every 6 hours; off until INGEST_ENABLED and the Neon secret exist (docs/TODO-HUMAN.md 7) |
| STACK-08 | Hosting / Vercel Hobby (web), Render free Docker service (API) | 5 | not verified live | render.yaml, apps/web/vercel.json, the deploy job in ci.yml, docs/deployment.md. The accounts are yours: TODO-HUMAN 1 |
| STACK-09 | Quality / pytest, respx, testcontainers, ruff, mypy strict; Vitest, Playwright; GitHub Actions CI | 1 | done | pytest, respx, testcontainers, ruff, mypy strict, Vitest and Playwright run locally and in .github/workflows/ci.yml |
| STACK-10 | Observability / structlog JSON logs with request IDs, Sentry | 1 | not verified live | structlog with request IDs: test_platform.py; Sentry in the API, the agents, the job collection and the web app: test_monitoring.py, crash-report.test.ts, e2e/crash.spec.ts. A real Sentry account is step 7a of docs/TODO-HUMAN.md |
| STACK-11 | Learning site: Astro Starlight in `apps/learn`, static, with Mermaid and built-in search. | 1 | done | apps/learn builds; Diagram.astro; Pagefind search |
| STACK-12 | During Phases 0 to 5, do not add Redis, Celery, Kafka, Kubernetes or a separate vector database. Extra skills are covered later by `job-tracker-part-2-advanced-skills.md`; do not start that file until I ask. | 5 | done | None of them in pyproject.toml, the two package.json files or docker-compose.yml (searched 2027-01-02) |
| LAYOUT-01 | apps/web/                 Next.js app | 2 | done | apps/web builds in CI (web and e2e jobs) |
| LAYOUT-02 | apps/learn/               learning website, one lesson per skill | 1 | done | tests/unit/test_import_rules.py checks every layer |
| LAYOUT-03 | apps/api/app/ | 1 | done | tests/unit/test_import_rules.py checks every layer |
| LAYOUT-04 | api/                    routers only, no business logic | 1 | done | tests/unit/test_import_rules.py checks every layer |
| LAYOUT-05 | services/               business rules | 1 | done | tests/unit/test_import_rules.py checks every layer |
| LAYOUT-06 | repositories/           all SQL; every user-owned query takes user_id | 1 | done | tests/unit/test_import_rules.py checks every layer |
| LAYOUT-07 | models/  schemas/       SQLAlchemy / Pydantic | 1 | done | tests/unit/test_import_rules.py checks every layer |
| LAYOUT-08 | sources/                one adapter per job source + registry | 3 | done | apps/api/app/sources: six adapters, registry.py, http.py, clean.py, companies.yaml; test_sources.py |
| LAYOUT-09 | agents/                 graphs, tools, prompts, guardrails | 4 | done | apps/api/app/agents: graphs, tools, prompts, guardrails, schemas, state.py, runner.py |
| LAYOUT-10 | ai/                     model router, providers, quotas, cache, embeddings | 4 | done | apps/api/app/ai: router.py, providers, quotas.py, cache.py, embeddings.py, models.yaml |
| LAYOUT-11 | jobs/                   CLI entry points: ingest, cleanup, reminders | 3 | done | python -m app.jobs.ingest, cleanup and reminders; test_ingestion.py, test_account.py::test_due_reminders_are_counted_without_names |
| LAYOUT-12 | core/                   config, security, logging, rate limits | 1 | done | tests/unit/test_import_rules.py checks every layer |
| LAYOUT-13 | apps/api/tests/           unit, integration, agent evals | 4 | done | apps/api/tests: unit, integration, evals |
| LAYOUT-14 | docs/                     architecture, ADRs, API, runbook, job sources | 5 | done | docs/, docs/adr, docs/README.md as the index |
| LAYOUT-15 | .claude/skills/           project skills | 1 | done | .claude/skills has 7 skills |
| LAYOUT-16 | .github/workflows/        ci.yml, ingest.yml | 3 | done | ci.yml runs on every push; ingest.yml is ready and off until the owner turns it on |
| LAYOUT-17 | CLAUDE.md  README.md  docker-compose.yml  render.yaml  .env.example | 5 | done | CLAUDE.md, README.md, docker-compose.yml, render.yaml, .env.example; test_docs.py compares .env.example and render.yaml with the deployment page |
| FREE-01 | **Render free** sleeps after 15 minutes idle, takes about a minute to wake, has no persistent disk, no free cron or worker, and blocks SMTP ports. So: no in-app scheduler, no local file storage, no SMTP. The UI shows a "waking the server" state with retry. Do not add a keep-alive pinger. | 5 | done | No timer, file storage or SMTP in the API: scripts/image.test.mjs runs it on a read-only disk, schedules are GitHub workflows. Waking: e2e/screens.spec.ts (both waking tests), api.test.ts; container with a tenth of a processor: notice after 2 s, jobs after 66 s. No pinger, and the runbook advises against one. Live check: TODO-HUMAN 2 |
| FREE-02 | **Neon free** has about 1 GB per project and suspends after 5 minutes idle. Use the pooled URL for the app and the direct URL for migrations. Make psycopg safe for transaction pooling by disabling prepared statements. Use small pools with pre-ping. Delete closed jobs after 30 days unless a user saved them. Cap stored jobs with `MAX_ACTIVE_JOBS` (default 30000). | 1 | not verified live | core/db.py: no prepared statements, pre-ping, small pool; cleanup after 30 days and the cap: test_ingestion.py::test_cleanup_keeps_what_people_track, test_the_cap_keeps_the_newest_jobs; Neon itself needs an account |
| FREE-03 | **AI free quotas** are small and get cut without notice. Groq recently dropped from 1,000 to 100 requests a day per model. Keep every limit in config. Keep each call under 6K tokens including output. Cache results by input hash. Set a per-user daily allowance. The tracker MUST work fully with AI unavailable. | 4 | done | Limits in app/ai/models.yaml; test_a_question_that_leaves_no_room_is_a_programming_error (6,000 tokens), test_the_same_question_is_asked_once_per_person, test_the_daily_allowance_has_an_end_and_says_when_it_comes_back; e2e/ai.spec.ts: a server without AI says so, and everything else works |
| FREE-04 | **Gemini free tier** may use submitted content to improve Google products. NEVER send it a resume, name, email, phone, address, employer history, pasted email, note or chat message. Send it public job text only. Remove contact details before sending a resume to any provider. | 4 | done | test_personal_data_never_reaches_gemini, test_settings_refuse_a_route_that_would_leak_personal_data, test_contact_details_are_removed_on_the_way_out, test_no_question_to_a_model_names_the_person |
| FREE-05 | **Vercel Hobby** is for non-commercial use. Record this in the README. | 1 | done | README.md, section Limits |
| AIR-01 | One `AIProvider` router picks a model by task, then by privacy class, then by remaining quota. Agents ask for a task and never name a model. Verify each model ID, limit and data policy against official docs in Phase 0, and record the date in `docs/ai-providers.md`. | 4 | done | app/ai/router.py; docs/ai-providers.md with the date of each check; test_the_first_choice_answers_when_it_can, test_a_used_up_minute_moves_the_question_to_the_next_model |
| AIR-02 | Tailoring, cover letter, interview pack / Personal / Groq `openai/gpt-oss-120b` / Cloudflare `@cf/openai/gpt-oss-120b` / Groq `qwen/qwen3.8-27b` | 4 | not verified live | Order in app/ai/models.yaml, compared with the prompt by test_settings_match_the_table_in_the_requirements; rules and manual paths tested; live calls need keys |
| AIR-03 | Match explanation, assistant chat / Personal / Groq `qwen/qwen3.8-27b` / Groq `openai/gpt-oss-120b` / Cloudflare `@cf/openai/gpt-oss-20b` | 4 | not verified live | Order in app/ai/models.yaml, compared with the prompt by test_settings_match_the_table_in_the_requirements; rules and manual paths tested; live calls need keys |
| AIR-04 | Supervisor routing, email classification / Personal / Groq `openai/gpt-oss-20b` / Cloudflare `@cf/openai/gpt-oss-20b` / Keyword rules in code | 4 | not verified live | Order in app/ai/models.yaml, compared with the prompt by test_settings_match_the_table_in_the_requirements; rules and manual paths tested; live calls need keys |
| AIR-05 | Extract fields from a job found through a public source / Public / Gemini Flash-Lite, current free model / Groq `openai/gpt-oss-20b` / Rules in code | 4 | not verified live | Order in app/ai/models.yaml, compared with the prompt by test_settings_match_the_table_in_the_requirements; rules and manual paths tested; live calls need keys |
| AIR-06 | Extract fields from job text a user pasted / Personal / Groq `openai/gpt-oss-20b` / Cloudflare `@cf/openai/gpt-oss-20b` / Manual form | 4 | not verified live | Order in app/ai/models.yaml, compared with the prompt by test_settings_match_the_table_in_the_requirements; rules and manual paths tested; live calls need keys |
| AIR-07 | Embeddings / Redacted / Cloudflare `@cf/baai/bge-m3` / Queue and retry; use full-text search meanwhile / None | 4 | not verified live | Order in app/ai/models.yaml, compared with the prompt by test_settings_match_the_table_in_the_requirements; rules and manual paths tested; live calls need keys |
| AIR-08 | Starting limits for config: Groq 10 requests/min, 100/day and 8K tokens/min for EACH model; Cloudflare 10,000 Neurons/day shared by text and embeddings, resetting at 00:00 UTC. Reserve 3,000 Neurons a day for embeddings. Calculate Neuron use from token counts and the published price of each model. | 4 | done | test_settings_match_the_table_in_the_requirements, test_neurons_follow_the_published_prices, test_text_cannot_use_up_what_vectors_need, test_cloudflare_used_up_for_today_pauses_all_its_models |
| AIR-09 | Personal data goes only to providers whose current terms say API data is not used for training. If that cannot be confirmed for a provider, treat it as public-only. A test MUST prove that no fallback path breaks this rule. | 4 | done | test_personal_data_never_reaches_gemini, test_settings_refuse_a_route_that_would_leak_personal_data; policies with dates in docs/ai-providers.md |
| AIR-10 | Switch on 429, 5xx, timeout or quota used up. Retry the same provider once at most. Honor `Retry-After`. After 3 failures in a row, skip that provider for 5 minutes. | 4 | done | test_the_backup_answers_after_a_failure (7 cases), test_a_provider_is_asked_again_once_per_question_even_with_two_models, test_three_failures_in_a_row_pause_a_provider_for_five_minutes |
| AIR-11 | Never switch embedding models within one index, because their vectors are not comparable. Store the model name with each vector. Changing models means a full re-embed through a command. | 4 | done | test_vectors_of_two_models_are_never_mixed; `python -m app.jobs.embed --replace` makes all vectors again |
| AIR-12 | Keep quota counters in Postgres so restarts do not reset them. | 4 | done | test_counters_survive_a_restart |
| AIR-13 | Validate backup output with the same schema and evals. Run each task's eval set on its first choice and Backup 1. Reorder a row if the results show a better choice, and record why. | 4 | not verified live | Evals run for first choice and Backup 1 with prepared answers, 76 answers in tests/evals/report.md; recording real answers (`evals --evals-record`) needs keys, TODO-HUMAN 3b |
| AIR-14 | Show "Using a backup model" only when quality may differ. When everything is used up, say when it resets and offer the manual path. | 4 | done | test_a_weaker_backup_is_marked, test_a_weaker_model_is_named_as_a_backup, test_everything_used_up_says_when_it_works_again; e2e/ai.spec.ts: when the day's AI amount is used up |
| AIR-15 | Local development may use Ollama through the same interface. Do not use providers that need a card or whose free credit expires. | 4 | not verified live | test_ollama_speaks_the_same_language, test_a_local_model_must_run_on_this_computer; no provider needs a card; Ollama is not installed here, TODO-HUMAN 3c |
| AIR-16 | Admin-only status command: `python -m app.jobs.ai_status` lists each provider's state and remaining quota. | 4 | done | `python -m app.jobs.ai_status`; test_the_status_command_shows_what_is_left |
| BAK-01 | **Database:** Neon's free restore window is only hours. Add a nightly GitHub Actions job that runs `pg_dump`, encrypts the file before upload with a public key, and keeps 7 days of artifacts. Never upload an unencrypted dump. The private key stays with me, outside GitHub. A script restores a backup into a local database, and a test proves it works. | 5 | not verified live | scripts/backup.mjs and .github/workflows/backup.yml (nightly, encrypted with age, 7 days); scripts/backup.test.mjs: 5 tests, run with every e2e run and in CI; 14,324 jobs restored in 46 s; age 1.4.0 opens the file. The nightly run needs TODO-HUMAN 7b |
| BAK-02 | **API:** the Docker image must not depend on Render. Document moving to Google Cloud Run, which has a monthly free allowance but needs a billing card. | 5 | done | Image test on every push: read-only disk, 512 MB, only variables (`make image`, scripts/image.test.mjs, 3 tests). Moving to Google Cloud Run: docs/runbook.md, "Move the API to another host"; its steps are not tried, because they need a billing card |
| BAK-03 | **Web:** document moving to another Next.js host. | 5 | done | docs/runbook.md, "Move the web app to another host" |
| BAK-04 | **Job sources:** each source fails independently and existing jobs stay visible. | 5 | done | test_ingestion.py::test_one_failing_source_does_not_stop_the_others, test_empty_changed_or_failing_answers_close_nothing; docs/runbook.md, "The job collection fails" |
| BAK-05 | Put these steps in `docs/runbook.md`. Do not run two hosts at once. | 5 | done | docs/runbook.md: each move, and "Never run two hosts at once" |
| JOB-01 | Adapters implement one interface: `fetch() -> AsyncIterator[RawJob]` and `normalize(raw) -> JobIn`. Each source has registry flags: `enabled`, `requires_key`, `attribution`, `public_only`, `min_interval`. | 3 | done | app/sources/base.py (Source, SourceInfo); test_sources.py::test_source_rules_match_their_terms |
| JOB-02 | Greenhouse / `boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true` / Company board list | 3 | done | Live run 2027-01-01: 9,536 listings; fixture test_sources.py::test_greenhouse |
| JOB-03 | Lever / `api.lever.co/v0/postings/{site}?mode=json` / Company board list, max 1 request/s | 3 | done | Live run 2027-01-01: 860 listings, one request a second; test_sources.py::test_lever, test_requests_to_one_host_keep_their_distance |
| JOB-04 | Ashby / `api.ashbyhq.com/posting-api/job-board/{name}?includeCompensation=true` / Company board list | 3 | done | Live run 2027-01-01: 2,463 listings; test_sources.py::test_ashby_hides_unlisted_jobs |
| JOB-05 | Arbeitnow / `www.arbeitnow.com/api/job-board-api` / Europe and remote | 3 | done | Live run 2027-01-01: 1,363 listings, link back on every job; test_sources.py::test_arbeitnow |
| JOB-06 | Adzuna / Official search API, free key, default country `in` / `public_only`, Adzuna label and link on each ad | 3 | not verified live | Adapter, label and link are tested with recorded answers (test_sources.py::test_adzuna_keeps_its_own_link_and_drops_estimated_salaries); needs a key |
| JOB-07 | Remotive / `remotive.com/api/remote-jobs` / `public_only`, attribution and link back | 3 | done | Live run 2027-01-01 (first run of the day, then held back by its 6-hour minimum); public only, link back; test_sources.py::test_remotive_salary_text_is_never_turned_into_a_number |
| JOB-08 | `public_only` sources MUST appear only on the login-free `/jobs` page. Keep them out of the signed-in matched feed, AI features and derived statistics. Saving one stores only title, company and link. This follows terms that restrict showing these listings behind a login or sign-up. | 3 | done | Feed, search, sitemap, saving, AI and statistics: test_jobs.py::test_restricted_sources_stay_out_of_everything_signed_in, test_saving_a_restricted_job_keeps_only_title_company_and_link, test_agent_match.py::test_restricted_listings_and_other_peoples_applications_are_never_read, test_vectors.py::test_only_open_listings_that_may_be_used_get_a_vector, test_insights.py::test_a_restricted_listing_adds_no_more_than_the_persons_own_record |
| JOB-09 | Re-read each source's current terms in Phase 0. Record the URL, the date and your reading in `docs/job-sources.md`. Disable any source whose terms do not allow our use, and tell me. | 3 | done | docs/job-sources.md: terms read on 2027-01-01, with links and handling |
| JOB-10 | NEVER scrape LinkedIn, Indeed, Naukri, Glassdoor or any site that needs a login or bot evasion. Users add those jobs by pasting the job text. | 3 | done | Only official APIs of six sources are read; test_jobs.py::test_other_links_are_never_fetched, test_sources.py::test_only_allowed_hosts_are_reached |
| JOB-11 | Keep company boards in `apps/api/app/sources/companies.yaml`. Seed 40+ boards, at least 15 of them hiring in India. Verify each with a live request and drop any that fail. | 3 | done | companies.yaml: 85 boards, 51 with jobs in India, each read live; test_sources.py::test_boards_are_many_unique_and_partly_in_india |
| JOB-12 | Pipeline: fetch, validate, normalize, sanitize HTML, dedupe, upsert, embed new or changed jobs (never `public_only` ones), then mark missing jobs closed after 2 successful runs without them. One failing source MUST NOT stop the others. | 3 | done | test_ingestion.py, test_only_open_listings_that_may_be_used_get_a_vector, test_a_changed_listing_gets_a_new_vector, test_what_does_not_fit_in_the_free_amount_waits |
| JOB-13 | Dedupe on `(source, external_id)`, then group cross-source duplicates by normalized company + title + location. | 3 | done | Unique (source, external_id) and dedupe_key; test_ingestion.py::test_a_second_run_creates_no_duplicates, test_jobs.py::test_one_job_from_several_sources_is_one_result |
| JOB-14 | Run every 6 hours, with retries and backoff on 429/5xx. Write counts and errors per source to `ingestion_runs`. | 3 | not verified live | Retries and waiting: test_sources.py::test_retries_wait_as_long_as_the_source_asks; counts per source in ingestion_runs; the six-hour schedule needs the owner's secrets |
| FEAT-01 | [Discover] Public `/jobs` search: keyword, location, remote, seniority, salary when stated, date, source | 3 | done | e2e/jobs.spec.ts: a visitor searches, filters and opens a job, the salary filter; test_jobs.py::test_search_needs_no_login_and_filters |
| FEAT-02 | [Discover] Signed-in matched feed with a score, matched skills and missing skills | 3 | done | test_jobs.py::test_feed_orders_by_score_and_explains_it, test_matching.py; e2e/jobs.spec.ts: home shows new matches. Similarity of meaning joins the score in Phase 4 |
| FEAT-03 | [Discover] Saved searches with in-app alerts for new matches | 3 | done | test_jobs.py::test_saved_searches_count_new_jobs_until_opened; e2e/jobs.spec.ts: a saved search alerts on home |
| FEAT-04 | [Discover] **Save** on any listing adds it to the tracker in one click | 3 | done | test_jobs.py::test_saving_a_listing_takes_one_request; e2e/jobs.spec.ts: one click saves a job |
| FEAT-05 | [Add manually] **Add manually** (one "Add" button on every signed-in page, plus the `N` shortcut on desktop) | 2 | done | e2e/add.spec.ts on desktop and phone; test_applications.py |
| FEAT-06 | [Add manually] First choice: "I want to apply" (stage Saved) or "I already applied" (stage Applied, or any later stage) | 2 | done | e2e/add.spec.ts on desktop and phone; test_applications.py |
| FEAT-07 | [Add manually] Required: job title and company. Everything else is optional: link, location, work mode, job type, salary with currency and period, source, description, resume version, contact, notes, next follow-up | 2 | done | Every field of the list; e2e/add.spec.ts and e2e/ai.spec.ts: pasted job text fills in the empty fields of the Add form, next to a chosen resume; test_an_application_only_takes_a_resume_of_the_same_person |
| FEAT-08 | [Add manually] "I already applied" also asks for the applied date (default today, past dates allowed) and where they applied | 2 | done | e2e/add.spec.ts on desktop and phone; test_applications.py |
| FEAT-09 | [Add manually] Three ways to fill the form: type it, paste the job text and let AI pre-fill it, or paste a link. Fetch a link only when it is a supported Greenhouse, Lever or Ashby URL, through the official API. For any other link, keep the link and ask for the job text | 2 | done | Typing, pasted text and links: e2e/add.spec.ts, e2e/ai.spec.ts, test_job_text.py, test_a_job_link_fills_the_form, test_other_links_are_never_fetched |
| FEAT-10 | [Add manually] AI pre-fill is always reviewed before saving. The form MUST work with AI unavailable | 2 | done | test_a_pasted_text_fills_the_form_and_saves_nothing, test_without_an_answer_the_person_types_and_loses_nothing |
| FEAT-11 | [Add manually] "Save and add another" keeps the source and date. Every field stays editable later | 2 | done | e2e/add.spec.ts on desktop and phone; test_applications.py |
| FEAT-12 | [Add manually] Manual jobs are private to the user who added them. They NEVER appear in public search or another user's feed | 2 | done | test_jobs.py::test_manual_jobs_are_never_public; test_platform.py: manual jobs need an owner and others get 404 |
| FEAT-13 | [Track] Kanban board and table: Saved, Applied, Screening, Interview, Offer, Accepted, Rejected, Withdrawn | 2 | done | e2e/tracker.spec.ts: keyboard, mouse and menu moves; test_platform.py::test_history_cannot_be_rewritten |
| FEAT-14 | [Track] Drag and drop that also works by keyboard; every stage change stored as an immutable event | 2 | done | e2e/tracker.spec.ts: keyboard, mouse and menu moves; test_platform.py::test_history_cannot_be_rewritten |
| FEAT-15 | [Track] Per application: notes, tasks, contacts, interviews, salary, resume version used, saved copy of the description when the source allows it | 2 | done | Notes, tasks, contacts, interviews, salary, resume used and the saved description; e2e/tracker.spec.ts, e2e/ai.spec.ts |
| FEAT-16 | [Track] Follow-up reminders in-app and through a private, revocable `.ics` calendar feed | 2 | done | test_account.py calendar tests; e2e/screens.spec.ts: the calendar link is shown once |
| FEAT-17 | [Track] CSV import with preview, CSV and JSON export, duplicate warning | 2 | done | test_account.py import and export tests; e2e/screens.spec.ts: a spreadsheet is previewed |
| FEAT-18 | [Applied jobs] **Applied jobs** (own section in the navigation) | 2 | done | e2e/screens.spec.ts: the applied table filters, sorts; test_applications.py sorting tests |
| FEAT-19 | [Applied jobs] Lists every application from Applied onward: company, title, applied date, where applied, stage, days since last update, next step, number of interview rounds and questions recorded | 2 | done | e2e/screens.spec.ts: the applied table filters, sorts; test_applications.py sorting tests |
| FEAT-20 | [Applied jobs] Filter by stage, date, company, source and "no reply for 14 days"; sort by any column | 2 | done | e2e/screens.spec.ts: the applied table filters, sorts; test_applications.py sorting tests |
| FEAT-21 | [Applied jobs] Each application opens with tabs: Overview, Timeline, Interviews, Questions asked, Documents, Notes | 2 | done | test_interviews.py, test_questions.py; e2e/screens.spec.ts: pasted questions, rounds, practice |
| FEAT-22 | [Interview questions asked] Each application has interview rounds: type (HR, technical, coding, system design, managerial, other), date, mode, interviewer name (optional), result | 2 | done | test_interviews.py, test_questions.py; e2e/screens.spec.ts: pasted questions, rounds, practice |
| FEAT-23 | [Interview questions asked] Under each round, record the real questions: question text, topic, difficulty, my answer, how it went (good, okay, poor), a better answer, and "practice again" | 2 | done | test_interviews.py, test_questions.py; e2e/screens.spec.ts: pasted questions, rounds, practice |
| FEAT-24 | [Interview questions asked] Quick entry: type or paste several questions, one per line, then fill in details later. After an interview's end time, Home shows "Add the questions you were asked" | 2 | done | test_interviews.py, test_questions.py; e2e/screens.spec.ts: pasted questions, rounds, practice |
| FEAT-25 | [Interview questions asked] Question bank: all questions across applications, with search and filters by company, topic, round and result. Similar questions are suggested as duplicates and never merged automatically | 2 | done | test_interviews.py, test_questions.py; e2e/screens.spec.ts: pasted questions, rounds, practice |
| FEAT-26 | [Interview questions asked] Practice mode: shows one question at a time, hides the answer, and brings weak ones back sooner | 2 | done | test_interviews.py, test_questions.py; e2e/screens.spec.ts: pasted questions, rounds, practice |
| FEAT-27 | [Interview questions asked] AI help on request: suggest the topic, improve an answer using only the user's own resume facts, and create follow-up questions | 2 | done | test_a_topic_is_suggested_with_and_without_ai, test_a_better_answer_uses_only_the_resume_and_own_words, test_follow_up_questions_are_only_shown; e2e/ai.spec.ts: AI suggests a topic, a better answer and follow-up questions |
| FEAT-28 | [Interview questions asked] The Interview agent uses these recorded questions when preparing later rounds, and labels each item "You were asked this" or "AI suggestion" | 2 | done | test_a_pack_labels_recorded_questions_in_code, test_a_weak_answer_comes_back_although_there_are_many_questions; e2e/ai.spec.ts: an interview pack says which questions you were asked before |
| FEAT-29 | [Interview questions asked] Questions are private to the user. Treat them as personal data. Include them in export and account deletion | 2 | done | test_account.py: export and deletion cover every table; test_interviews.py: other users get 404 |
| FEAT-30 | [Interview questions asked] Insights: most asked topics and weakest topics | 2 | done | Insights page, "What interviewers ask you most" and "Your weakest topics": test_insights.py::test_topics_count_questions_and_the_latest_practice_decides, test_insight_rules.py::test_a_topic_is_weak_by_the_share_of_answers_that_went_badly, e2e/insights.spec.ts |
| FEAT-31 | [AI] Resume upload (PDF/DOCX, max 2 MB), structured parsing, user confirms the result | 4 | done | test_resumes.py, test_files.py; e2e/ai.spec.ts: an uploaded resume is checked, corrected, and adds skills to the profile |
| FEAT-32 | [AI] Match explanation, resume tailoring with a diff, cover letter, interview pack | 4 | done | test_agent_match.py, test_agent_tailor.py, test_agent_interview.py; e2e/ai.spec.ts |
| FEAT-33 | [AI] Paste a recruiter email to get a proposed status change, interview date and task | 4 | done | test_agent_email.py, test_email_words.py; e2e/ai.spec.ts: an email becomes a stage, an interview and a reminder after approval |
| FEAT-34 | [AI] Assistant chat over the user's own tracker | 4 | done | test_agent_assistant.py; e2e/ai.spec.ts: the assistant answers with links, and the chat is there when you come back |
| FEAT-35 | [Insights and account] Funnel, response rate, time in stage, results by source and by resume version, from the user's own applications only | 5 | done | GET /api/insights and the Insights page: test_insights.py (funnel, answers, days per stage, sources, resumes, other people's records never count), test_insight_rules.py, e2e/insights.spec.ts |
| FEAT-36 | [Insights and account] Google and GitHub sign-in, data export, full account deletion | 5 | not started |  |
| FEAT-37 | [Not in v1] **Not in v1:** auto-submitting or assisted applying, logging in to job sites, browser extension, Gmail inbox sync (restricted scopes need Google verification and may need a yearly security assessment), payments, team accounts. | 2 | done | None of these was built; docs/BACKLOG.md |
| FOCUS-01 | The backend and AI structure are the core of this project. When time or usage is short, finish and test them first, then the interface. This changes the order of work, not the scope. | 4 | done | In each phase the API commits come before the web commits; the evals and API tests ran first |
| FOCUS-02 | apps/api/app/agents/ | 4 | done | apps/api/app/agents; test_agents_doc.py compares steps, tools and prompts with docs/agents.md |
| FOCUS-03 | graphs/       one LangGraph graph per agent, plus the supervisor | 4 | done | apps/api/app/agents; test_agents_doc.py compares steps, tools and prompts with docs/agents.md |
| FOCUS-04 | state.py      typed state for each graph | 4 | done | apps/api/app/agents; test_agents_doc.py compares steps, tools and prompts with docs/agents.md |
| FOCUS-05 | tools/        small typed tools that call services, never SQL | 4 | done | apps/api/app/agents; test_agents_doc.py compares steps, tools and prompts with docs/agents.md |
| FOCUS-06 | prompts/      versioned prompt files, no prompt text inside code | 4 | done | apps/api/app/agents; test_agents_doc.py compares steps, tools and prompts with docs/agents.md |
| FOCUS-07 | schemas/      Pydantic output models | 4 | done | apps/api/app/agents; test_agents_doc.py compares steps, tools and prompts with docs/agents.md |
| FOCUS-08 | guardrails/   input checks, output checks, fact check | 4 | done | apps/api/app/agents; test_agents_doc.py compares steps, tools and prompts with docs/agents.md |
| FOCUS-09 | runner.py     starts, resumes, limits and cancels runs | 4 | done | apps/api/app/agents; test_agents_doc.py compares steps, tools and prompts with docs/agents.md |
| FOCUS-10 | apps/api/app/ai/ | 4 | done | apps/api/app/ai; Groq, Cloudflare and Ollama share providers/chat.py; test_ai_providers.py |
| FOCUS-11 | router.py     picks a model by task, privacy and remaining quota | 4 | done | apps/api/app/ai; Groq, Cloudflare and Ollama share providers/chat.py; test_ai_providers.py |
| FOCUS-12 | providers/    Groq, Cloudflare, Gemini, Ollama, fake (for tests) | 4 | done | apps/api/app/ai; Groq, Cloudflare and Ollama share providers/chat.py; test_ai_providers.py |
| FOCUS-13 | quotas.py     Postgres counters and cooldowns | 4 | done | apps/api/app/ai; Groq, Cloudflare and Ollama share providers/chat.py; test_ai_providers.py |
| FOCUS-14 | cache.py      results by input hash | 4 | done | apps/api/app/ai; Groq, Cloudflare and Ollama share providers/chat.py; test_ai_providers.py |
| FOCUS-15 | embeddings.py | 4 | done | apps/api/app/ai; Groq, Cloudflare and Ollama share providers/chat.py; test_ai_providers.py |
| FOCUS-16 | apps/api/tests/evals/   cases, recorded responses, score report per agent | 4 | not verified live | Cases, answers and a report per agent in tests/evals; the answers are written by hand until keys exist, TODO-HUMAN 3b |
| FOCUS-17 | Dependencies point one way: API to services, services to repositories and agent runner, agents to tools, tools to services. Enforce this with an import-rule test. | 4 | done | test_import_rules.py |
| FOCUS-18 | Everything external sits behind a small interface with a fake version, so the whole backend runs in tests without network access. | 4 | done | Providers, vectors, job sources and sign-in have fakes; test_no_internet.py: no test can reach another computer |
| FOCUS-19 | For each phase with a screen, finish and test its API before building the screen. | 4 | done | Phases 2, 3 and 4: API and its tests were committed before the screens |
| FOCUS-20 | Every agent has a page in `docs/agents.md`: graph diagram, state, tools, prompt version, limits, failure behavior, eval results. | 4 | done | docs/agents.md, kept true by test_agents_doc.py |
| SVC-01 | Routers validate input and call one service. Services own rules and transactions. Repositories own SQL. Services NEVER import FastAPI and raise typed domain errors, which one handler maps to HTTP responses. | 2 | done | app/api, app/services, app/repositories; error handler in app/api/errors.py; grep finds no FastAPI import in services |
| SVC-02 | `AuthService` / OAuth, sessions, sign-out everywhere | 2 | done | docs/services.md; tests in test_auth.py, test_applications.py, test_interviews.py, test_account.py |
| SVC-03 | `ProfileService` / Skills, target roles, preferences, timezone | 2 | done | docs/services.md; tests in test_auth.py, test_applications.py, test_interviews.py, test_account.py |
| SVC-04 | `JobService` / Search, filters, manual jobs, source visibility rules | 2 | done | app/services/jobs.py, docs/services.md, test_jobs.py |
| SVC-05 | `IngestionService` / Adapters, normalizing, dedupe, closing jobs | 2 | done | app/services/ingestion.py, vectors.py; test_ingestion.py, test_vectors.py |
| SVC-06 | `ApplicationService` / Create, edit, stage changes, duplicates, history, undo | 2 | done | docs/services.md; tests in test_auth.py, test_applications.py, test_interviews.py, test_account.py |
| SVC-07 | `InterviewService` / Rounds, questions asked, question bank, practice schedule | 2 | done | docs/services.md; tests in test_auth.py, test_applications.py, test_interviews.py, test_account.py |
| SVC-08 | `ReminderService` / Tasks, follow-ups, calendar feed | 2 | done | docs/services.md; tests in test_auth.py, test_applications.py, test_interviews.py, test_account.py |
| SVC-09 | `ResumeService` / Upload, parsing, versions, redaction | 2 | done | app/services/resumes.py; test_resumes.py, test_hidden_names.py |
| SVC-10 | `MatchingService` / Score calculation | 2 | done | app/services/matching.py; test_matching.py, test_the_detail_page_shows_the_same_score_as_the_feed |
| SVC-11 | `AgentService` / Runs, limits, proposals, approvals | 2 | done | app/services/agents.py, runs.py, proposals.py; test_runs.py, test_proposals.py, test_run_recovery.py |
| SVC-12 | `AIProvider` / Model routing, privacy rules, provider clients, quotas, fallbacks, cache | 2 | done | app/ai/router.py; test_ai_router.py |
| SVC-13 | `ImportExportService` / CSV import and export, full data export | 2 | done | docs/services.md; tests in test_auth.py, test_applications.py, test_interviews.py, test_account.py |
| SVC-14 | `InsightsService` / Funnel and response metrics | 2 | done | apps/api/app/services/insights.py, test_insights.py, test_insight_rules.py |
| SVC-15 | `AccountService` / Account deletion | 2 | done | test_account.py::test_deleting_the_account_removes_everything_it_owns and ..._company_names_only_it_used |
| SVC-16 | Every public service method has type hints and a docstring stating purpose, rules enforced and errors raised. `docs/services.md` lists each service with its methods, dependencies, errors and a sequence diagram for these flows: add an applied job, record interview questions, move a stage, run ingestion, approve a proposal. | 2 | done | docs/services.md with nine diagrams, checked by test_docs.py::test_every_service_method_is_documented |
| SVC-17 | All API errors use one shape: `{"error": {"code", "message", "fields", "request_id"}}`. All lists use cursor pagination. | 2 | done | test_platform.py::test_errors_use_one_shape; test_interviews.py::test_every_list_of_an_application_comes_in_pages |
| EDGE-01 | Turn each row into at least one automated test. Track them in `docs/edge-cases.md` with the test name. | 2 | done | docs/edge-cases.md: 46 cases, each with a test; test_docs.py::test_every_test_named_in_the_edge_cases_exists |
| EDGE-02 | Manual add / Same company and title, or same link, already tracked / Warn, show the existing entry, offer "Open it" or "Add anyway" | 2 | done | docs/edge-cases.md names each test |
| EDGE-03 | Manual add / Double click or network retry / One record, using an idempotency key | 2 | done | docs/edge-cases.md names each test |
| EDGE-04 | Manual add / Applied date in the future / Reject with a field message | 2 | done | docs/edge-cases.md names each test |
| EDGE-05 | Manual add / Applied date before the posting date / Allow with a notice | 2 | done | docs/edge-cases.md names each test |
| EDGE-06 | Manual add / Link with tracking parameters, or an invalid or non-http link / Strip tracking parameters; reject unsafe schemes | 2 | done | docs/edge-cases.md names each test |
| EDGE-07 | Manual add / Connection lost or tab closed while typing / Keep a local draft for that user, clear it on save and sign-out | 2 | done | docs/edge-cases.md names each test |
| EDGE-08 | Manual add / Salary min above max, or currency missing / Field message; never convert currencies silently | 2 | done | docs/edge-cases.md names each test |
| EDGE-09 | Stages / Moving backwards, or skipping stages / Allow, record in history, offer undo | 2 | done | docs/edge-cases.md names each test |
| EDGE-10 | Stages / Moving out of Saved with no applied date / Ask for the date, default today | 2 | done | docs/edge-cases.md names each test |
| EDGE-11 | Stages / Edited in two tabs or devices / Version check returns 409; show both versions, never overwrite silently | 2 | done | docs/edge-cases.md names each test |
| EDGE-12 | Stages / Drag fails on the server / Card returns to its column with an error and retry | 2 | done | docs/edge-cases.md names each test |
| EDGE-13 | Jobs / Saved job closes or its source removes it / Keep the application and mark the listing closed | 3 | done | docs/edge-cases.md names each test |
| EDGE-14 | Jobs / Same job from several sources / One card listing each source | 3 | done | docs/edge-cases.md names each test |
| EDGE-15 | Jobs / Missing salary, location or date; unknown currency / Show "Not stated", never guess | 3 | done | docs/edge-cases.md names each test |
| EDGE-16 | Jobs / Source down, rate limited, empty or changed format / Keep old jobs, log it, continue with other sources. An empty response MUST NOT close jobs | 3 | done | docs/edge-cases.md names each test |
| EDGE-17 | Jobs / No search results / Suggest which filter to remove | 3 | done | docs/edge-cases.md names each test |
| EDGE-18 | Interviews / Questions added with no round yet / Create a round marked "Date not set" | 2 | done | docs/edge-cases.md names each test |
| EDGE-19 | Interviews / 50 questions pasted with numbering, bullets and blank lines / Clean, preview, then save as separate questions | 2 | done | docs/edge-cases.md names each test |
| EDGE-20 | Interviews / Round or application deleted with questions inside / Say how many questions are affected and offer undo | 2 | done | docs/edge-cases.md names each test |
| EDGE-21 | Time / Interviews across timezones and daylight saving / Store UTC plus the original timezone, show the user's local time | 2 | done | docs/edge-cases.md names each test |
| EDGE-22 | Time / Reminder becomes due while the server sleeps / Shown on next load, no duplicates | 2 | done | docs/edge-cases.md names each test |
| EDGE-23 | Files / Scanned, encrypted, empty, corrupt or oversized resume / Specific message and manual profile entry | 2 | done | test_every_unreadable_file_gets_its_own_message; e2e/ai.spec.ts: a scanned file says why it cannot be read, and typing the resume works |
| EDGE-24 | Files / CSV with wrong headers, mixed dates, duplicates or 5,000+ rows / Column mapping, per-row errors, import the valid rows, clear row limit | 2 | done | docs/edge-cases.md names each test |
| EDGE-25 | Files / CSV cells starting with `=`, `+`, `-` or `@` / Escape on export | 2 | done | docs/edge-cases.md names each test |
| EDGE-26 | AI / First provider fails partway through a run / Continue from the last checkpoint on the backup, without repeating finished steps | 4 | done | test_a_provider_that_fails_half_way_is_replaced_without_repeating_work |
| EDGE-27 | AI / Every provider's quota used up, timeout or invalid output / Clear message, no lost input, manual path offered | 4 | done | test_when_ai_cannot_answer_the_run_ends_with_a_reason_and_costs_nothing, test_when_the_free_amount_is_used_up_the_run_says_when_it_returns, test_two_unusable_answers_end_the_question; e2e/ai.spec.ts |
| EDGE-28 | AI / Application deleted while a proposal waits / Proposal expires and cannot be applied | 4 | done | test_deleting_the_application_ends_its_suggestion; e2e/ai.spec.ts: a suggestion for a deleted application can no longer be used |
| EDGE-29 | AI / Text in Hindi or mixed languages / Handled, or a clear "not supported" message | 4 | done | test_an_email_in_hindi_works_with_ai_and_says_so_without, test_what_cannot_work_gets_a_clear_reason, eval email-hindi |
| EDGE-30 | Auth / Session expires during a form / Sign in again and restore the draft | 2 | done | docs/edge-cases.md names each test |
| EDGE-31 | Auth / Same verified email from Google and GitHub / Link only after signing in with the existing method | 2 | done | docs/edge-cases.md names each test |
| EDGE-32 | Content / Very long titles, emoji, right-to-left text, HTML in notes / No layout break, stored and shown safely | 2 | done | docs/edge-cases.md names each test |
| EDGE-33 | Scale / 1,000 applications on the board / Paginated or virtualized columns, stays responsive | 2 | done | docs/edge-cases.md names each test |
| EDGE-34 | Account / Delete with an agent run in progress / Cancel the run, then remove all user data and revoke the calendar feed | 4 | done | test_deleting_the_account_stops_its_run_and_leaves_nothing, test_deleting_the_account_removes_everything_it_owns, test_calendar_link_is_private_and_revocable |
| AGT-01 | Supervisor / Routes the request, answers tracker questions / `search_my_applications`, `get_application`, `search_jobs` | 4 | done | graphs/supervisor.py; test_agent_assistant.py |
| AGT-02 | Match / Explains a score that code has already computed / `get_job`, `get_profile` | 4 | done | graphs/match.py; test_agent_match.py |
| AGT-03 | Tailor / Proposes bullet edits and a cover letter / `get_job`, `get_resume` | 4 | done | graphs/tailor.py; test_agent_tailor.py |
| AGT-04 | Email / Classifies pasted email, proposes a stage and dates / `find_application`, `propose_update` | 4 | done | graphs/email.py; test_agent_email.py |
| AGT-05 | Interview / Builds likely questions and STAR outlines, improves recorded answers / `get_job`, `get_resume`, `get_application`, `get_asked_questions` | 4 | done | graphs/interview.py; test_agent_interview.py |
| AGT-06 | Score in code: 50% embedding similarity, 35% skill overlap, 15% title, seniority and location fit. Keep weights in config. The LLM explains the score and NEVER sets it. | 4 | done | Weights in app/core/config.py; test_meaning_has_the_weight_from_the_settings, test_a_score_can_be_worked_out_again_from_what_is_shown, test_a_score_is_explained_with_facts_from_both_sides |
| AGT-07 | All LLM output is validated by Pydantic schemas. Retry once on invalid output, then fail cleanly. | 4 | done | test_an_unusable_answer_gets_one_second_try, test_two_unusable_answers_end_the_question |
| AGT-08 | Hard limits per run: 6 steps, 5 LLM calls, 90 seconds. | 4 | done | test_a_run_that_takes_too_many_steps_is_stopped, test_a_run_never_makes_more_calls_than_its_budget, test_a_run_that_takes_too_long_is_stopped, test_the_time_before_a_crash_counts |
| AGT-09 | Tools receive `user_id` from the server session, never from the model. | 4 | done | tools take `RunContext`, which is made from the signed-in person; test_every_route_hides_what_belongs_to_someone_else, test_restricted_listings_and_other_peoples_applications_are_never_read |
| AGT-10 | Agents NEVER write user data directly. They create an `agent_proposals` row, and only an approval endpoint applies it, once (idempotent). | 4 | done | test_everything_that_was_approved_is_saved_once, test_two_approvals_at_the_same_time_change_things_once; the evals compare the account before and after every run |
| AGT-11 | Tailor fact check: every claim must cite a resume line ID. Remove unsupported claims and list them to the user. NEVER invent employers, dates, skills or metrics. | 4 | done | guardrails/facts.py; test_fact_check.py, test_inventions_are_removed_and_shown; words that nothing proves are shown as a question to the person |
| AGT-12 | Treat job descriptions and pasted emails as untrusted data. Delimit them, and ensure text inside them cannot call tools or change instructions. | 4 | done | guardrails/untrusted.py; test_orders_inside_a_job_text_change_nothing, test_orders_in_an_email_are_ignored_and_shown, evals injected-* |
| AGT-13 | Runs start with `202` + run ID, execute in-process, checkpoint to Postgres and are polled by the UI. On startup, resume or fail stale runs. | 4 | done | test_a_restart_goes_on_after_the_last_finished_step, test_looking_at_a_lost_run_brings_it_back, test_a_run_without_stored_state_begins_again, test_a_run_that_was_tried_too_often_ends_with_a_reason |
| AGT-14 | Log model, tokens, latency, status and prompt version to `agent_runs`. Do not log resume or email text. | 4 | done | agent_runs: model, tokens, latency, status, prompt version; test_a_pasted_email_is_forgotten_when_its_run_ends, test_logging.py |
| DATA-01 | `users`, `oauth_accounts`, `sessions`, `profiles`, `resumes`, `resume_versions`, `companies`, `jobs`, `job_embeddings`, `saved_searches`, `applications`, `application_events`, `contacts`, `interviews` (one row per round), `interview_questions`, `question_practice`, `tasks`, `notes`, `agent_runs`, `agent_proposals`, `ingestion_runs`, plus LangGraph checkpoint tables. | 1 | done | migrations/versions/0001_initial_schema.py; test_platform.py |
| DATA-02 | Manual jobs are `jobs` rows with `source = 'manual'` and a required `owner_user_id`; public queries exclude them. `applications` has `applied_at`, `applied_via` and a `version` column for conflict checks. Add an `idempotency_keys` table. | 1 | done | migrations/versions/0001_initial_schema.py; test_platform.py |
| DATA-03 | UUID keys, UTC timestamps, foreign keys with explicit delete rules, `vector(1024)`, `embedding_model` on each vector, with an HNSW cosine index, a GIN index for full-text search. Store resume files in Postgres, max 5 per user. | 1 | done | migrations; test_at_most_five_files |
| SEC-01 | OAuth with state and PKCE. Opaque server-side sessions, stored hashed, in a `Secure`, `HttpOnly`, `SameSite=Lax` cookie. Check `Origin` on every state-changing request. | 1 | done | tests/integration/test_auth.py |
| SEC-02 | Accept the client IP only from trusted proxy headers. Rate limit auth, AI and upload routes. | 1 | done | test_core.py, test_starting_runs_is_rate_limited, test_uploads_are_limited |
| SEC-03 | Check upload type by content, not extension. Cap pages and extracted text. Parse with a timeout. | 4 | done | app/core/documents.py; test_files.py, test_a_file_that_takes_too_long_is_stopped, test_the_reader_gets_no_secrets |
| SEC-04 | Return 404, not 403, for another user's resource. Test this for every user-owned route. | 5 | not started |  |
| SEC-05 | Sanitize job HTML on the server. Set CSP and security headers. Hide OpenAPI docs in production. | 3 | done | sources/clean.py with nh3; test_sources.py::test_html_is_reduced_to_simple_formatting; headers and hidden docs in test_platform.py; CSP in apps/web/next.config.ts |
| SEC-06 | Ingestion requests go only to an allowlist of hosts. | 3 | done | sources/http.py; test_sources.py::test_only_allowed_hosts_are_reached, test_redirects_large_answers_and_broken_json_are_refused |
| DES-01 | The design MUST look like a finished product, not a default component library. Before building screens in Phase 2, write `docs/design.md` and build a `/design` route (development only) showing every token and component in light and dark. Show me desktop and mobile screenshots of the board, Add form and `/jobs`, and wait for approval before building the other screens. | 2 | done | docs/design.md, the /design route, and pictures of the board, Add form and /jobs in docs/design-review at 375 and 1440 px; approval was given in advance by the one-shot rules |
| DES-02 | **Direction:** calm, fast and dense, made for daily use. Content comes first. One accent color for primary actions and the current selection only. Stage colors are muted and always paired with a text label. | 2 | done | docs/design.md, apps/web/src/app/globals.css, docs/design-review/README.md |
| DES-03 | Tokens as CSS variables for color, type, spacing (4px base), radius, elevation and motion. No raw hex values in components. | 2 | done | docs/design.md, apps/web/src/app/globals.css, docs/design-review/README.md |
| DES-04 | One well-made variable sans font, tabular numbers, at most 5 text sizes. Body 16px on mobile, 14 to 16px on desktop. | 2 | done | docs/design.md, apps/web/src/app/globals.css, docs/design-review/README.md |
| DES-05 | Borders and spacing separate content. Shadows only on things that float. No gradients, glass effects, emoji icons or decorative illustrations. | 2 | done | docs/design.md, apps/web/src/app/globals.css, docs/design-review/README.md |
| DES-06 | Motion of 120 to 200ms, only to explain a change. Respect reduced motion. | 2 | done | docs/design.md, apps/web/src/app/globals.css, docs/design-review/README.md |
| DES-07 | Plain, specific wording. Errors say what happened and what to do next. Empty states offer the next action. | 2 | done | docs/design.md, apps/web/src/app/globals.css, docs/design-review/README.md |
| DES-08 | Skeletons match the final layout. Updates are optimistic, with undo for stage changes and deletes. | 2 | done | ListSkeleton and BoardSkeleton; e2e/tracker.spec.ts: refused move, undo; images home-loading, board-loading |
| DES-09 | **Complete product, not a demo.** Every item below is built and works: | 2 | partial | Everything of Phases 2 to 4 is built: app, public pages, AI usage, resumes, assistant; insights and the full crawl come in Phase 5 |
| DES-10 | Brand: a simple original wordmark, favicon, app icons and social preview image, used consistently. Check that the name is not obviously taken, and keep it in one config value | 2 | done | components/wordmark.tsx, public icons, social.png, lib/config.ts; name check in docs/DECISIONS.md |
| DES-11 | Public pages: home page showing the real product with real screenshots, `/jobs`, job detail, privacy, terms, job source credits. Mark privacy and terms as drafts for me to review | 2 | done | Start page with real pictures of the app, /jobs, job detail, /privacy and /terms marked Draft, /credits; e2e/jobs.spec.ts: the text pages open without an account |
| DES-12 | First use: 3-step setup (target role and location, optional resume, first job), skippable, with a checklist on Home until done | 2 | done | e2e/screens.spec.ts: setup takes three steps and can be skipped; e2e/ai.spec.ts: a resume uploaded during the setup fills in the skills; checklist on Home |
| DES-13 | Home: today's follow-ups, upcoming interviews, stale applications, new matches. Every item is clickable and actionable | 2 | done | Follow-ups, interviews, stale applications, new matches and search alerts, each with an action; e2e/jobs.spec.ts: home shows new matches |
| DES-14 | Settings: profile, preferences, resumes, calendar feed, AI usage left, data export, delete account | 2 | done | Profile, preferences, resumes, calendar, AI usage, export and delete in Settings; e2e/screens.spec.ts, e2e/ai.spec.ts, docs/design-review/phase-4/settings-*.png |
| DES-15 | System pages: 404, error, offline, signed out, waking server | 2 | done | e2e/shell.spec.ts and screens.spec.ts: not found, offline, waking, signed out; app/error.tsx |
| DES-16 | Page titles, descriptions, sitemap and structured data for public job pages where source terms allow it | 2 | done | Titles, descriptions, /sitemap.xml and JobPosting data except for restricted sources; e2e/jobs.spec.ts: search engines get the facts of a job |
| DES-17 | Keyboard shortcuts with a help panel, toasts with undo, confirmation only for permanent actions | 2 | done | e2e/add.spec.ts: keyboard; tracker.spec.ts: Ctrl+Z; confirmation only for deleting the account |
| DES-18 | Every button, link and menu item does something real. No placeholder text, "coming soon", dead links, fake testimonials, invented user counts or sample company logos. A new account starts empty with helpful empty states. Development seed data uses clearly fictional companies and covers 60 applications in all stages, long names and missing values, so screens are judged with realistic content. | 2 | partial | 60 fictional applications, a resume and finished AI work in app/jobs/seed.py and seed_ai.py; the full crawl runs in Phase 5 |
| DES-19 | **Design review.** After building each screen, look at its screenshots and score 1 to 5 for: hierarchy, spacing and alignment, readability, consistency, state coverage, mobile comfort and distinctiveness. Fix anything below 4 and take new screenshots. Keep scores and final images in `docs/design-review/`. Then complete these tasks as a first-time user at 375px and 1440px, and fix every point of confusion: add a job already applied to, find a job and save it, prepare for an interview, undo a mistake. | 2 | partial | docs/design-review/README.md: every score of Phases 2, 3 and 4 is 4 or more, with the tasks walked at 375 and 1440 px; the full review runs again in Phase 5 |
| DES-20 | **Layouts** | 2 | done | Every row of the layout table is built, see DES-21 to DES-31 |
| DES-21 | Navigation / Left sidebar, collapsible, `Ctrl/Cmd+K` command menu / Bottom bar: Home, Jobs, Add, Board, More | 2 | done | Sidebar that collapses, command menu, bottom bar with Home, Jobs, Add, Board and More; e2e/shell.spec.ts |
| DES-22 | Board / All stages as columns, drag and drop / One stage at a time with stage tabs; "Move to" menu on each card instead of drag | 2 | done | docs/design-review/phase-2 at 375, 768 and 1440 px; e2e/tracker.spec.ts, screens.spec.ts |
| DES-23 | Table / Sortable, column chooser, multi-select / Compact cards, same filters and sorting | 2 | done | docs/design-review/phase-2 at 375, 768 and 1440 px; e2e/tracker.spec.ts, screens.spec.ts |
| DES-24 | Job search / Filters, list and detail side by side / List, then full-screen detail; filters in a bottom sheet | 2 | done | Filters, list and detail side by side from 1280 px; list, full-screen detail and a filter sheet on phones; docs/design-review/phase-3; e2e/jobs.spec.ts |
| DES-25 | Application / Side panel with its own URL, tabs / Full page, scrollable tabs, fixed action bar | 2 | done | docs/design-review/phase-2 at 375, 768 and 1440 px; e2e/tracker.spec.ts, screens.spec.ts |
| DES-26 | Applied jobs / Table with filters / Cards with stage, days waiting and next step | 2 | done | docs/design-review/phase-2 at 375, 768 and 1440 px; e2e/tracker.spec.ts, screens.spec.ts |
| DES-27 | Questions asked / Rounds on the left, questions on the right / Rounds as expandable sections, quick-add fixed at the bottom | 2 | done | docs/design-review/phase-2 at 375, 768 and 1440 px; e2e/tracker.spec.ts, screens.spec.ts |
| DES-28 | Add form / Two-column dialog, `Ctrl/Cmd+Enter` to save / Full-screen, one column, correct keyboard per field, Save always visible | 2 | done | docs/design-review/phase-2 at 375, 768 and 1440 px; e2e/tracker.spec.ts, screens.spec.ts |
| DES-29 | Resume diff / Side by side / Stacked, one change at a time | 2 | done | Side by side from 768 px, one change at a time on phones; e2e/ai.spec.ts: a tailored resume is decided change by change; docs/design-review/phase-4/tailored-*.png |
| DES-30 | Tablet (768 to 1023px) uses the icon-only sidebar and a horizontally scrolling board. | 2 | done | docs/design-review/phase-2 at 375, 768 and 1440 px; e2e/tracker.spec.ts, screens.spec.ts |
| DES-31 | Touch targets at least 44px. Respect safe areas and the on-screen keyboard. No horizontal page scroll at 320px or at 200% zoom. | 2 | done | scripts/shots.mjs checks 44 px targets; e2e/shell.spec.ts: no screen scrolls sideways at 320px |
| DES-32 | WCAG 2.1 AA: visible focus, labels on every field, errors tied to fields, status changes announced, full keyboard use including moving cards. | 2 | partial | Labels, focus, announcements and keyboard moves are tested; AI answers are announced too; the full accessibility check runs in Phase 5 |
| DES-33 | Loading, empty, error, offline and server-waking states on every page. | 2 | partial | All states on every page of Phases 2 to 4, pictures in docs/design-review; Insights follows in Phase 5 |
| DES-34 | Installable as a PWA. Cache only the app shell, never personal data. | 2 | done | e2e/shell.spec.ts: the installed app explains being offline and never stores personal data |
| DES-35 | Generate the typed API client from OpenAPI. | 2 | done | apps/web/src/lib/api-types.ts from openapi.json; a test fails when it is out of date |
| DES-36 | After each UI phase, use Playwright to take screenshots at 375, 768 and 1440px in light and dark, look at them, fix what is wrong, then report. | 2 | partial | Done for Phases 2, 3 and 4; repeated after each later screen phase |
| TEACH-01 | I am learning full-stack and GenAI skills through this build. Explain the work as you do it, in plain English with short sentences. | 1 | partial | 25 lessons written; continues every phase |
| TEACH-02 | **Before** using a skill for the first time, tell me in 3 to 5 lines: what it is, the problem it solves here, and the simpler option we did not choose. | 1 | partial | 25 lessons written; continues every phase |
| TEACH-03 | **After** it works, write its lesson on the learning site and give me one command or click that shows it running. | 1 | partial | 25 lessons written; continues every phase |
| TEACH-04 | In each phase report, add "What you can now explain": up to 5 points, plus 3 interview questions with short answers. | 5 | not started |  |
| TEACH-05 | Do not explain a skill again once its lesson exists; link to the lesson. Do not put tutorial comments in production code. | 10 | not started |  |
| LEARN-01 | A separate static site, built alongside the app and deployable on its own. It MUST work with the main app switched off. | 0 | done | apps/learn builds alone: 11 pages plus 404, build log 2027-01-01 |
| LEARN-02 | Sections: Start here, Frontend, Backend, Database, Security, Testing, DevOps, Generative AI, Architecture, Skills A to Z. | 0 | done | apps/learn builds alone: 11 pages plus 404, build log 2027-01-01 |
| LEARN-03 | Each lesson uses the same template: What it is, Why this project uses it, How it works (diagram when it helps), In our code, Try it yourself, Common mistakes, When not to use it, Interview questions, Official docs. | 1 | done | apps/learn/scripts/check-site.mjs, src/lib/region.ts, LessonDone.astro, ci.yml |
| LEARN-04 | "In our code" snippets are imported from real source files by marked regions, never copied. The build fails if a file or region is missing. | 1 | done | apps/learn/scripts/check-site.mjs, src/lib/region.ts, LessonDone.astro, ci.yml |
| LEARN-05 | The A to Z page lists every skill with its area, its lesson link and a status: In the app, In a lab, or Planned. Generate it from `apps/learn/src/data/skills.yaml`. Never mark a skill as done without working code. | 0 | partial | 37 skills listed, all with a lesson; labs add theirs in Phases 8 to 10 |
| LEARN-06 | Readers can mark lessons complete, stored only in their browser. | 1 | done | apps/learn/scripts/check-site.mjs, src/lib/region.ts, LessonDone.astro, ci.yml |
| LEARN-07 | Same quality bar as the app: responsive from 320px, light and dark, keyboard accessible, readable line length. | 1 | partial | check-pages.mjs: 36 pages at 320, 375 and 1440 px, light and dark, without sideways scroll or cut diagrams; full accessibility check in Phase 5 |
| LEARN-08 | Lessons contain no secrets, personal data or production URLs of private services. | 10 | not started |  |
| LEARN-09 | CI builds the site and checks links. Create its skeleton in Phase 0 and add lessons in every phase. | 1 | done | apps/learn/scripts/check-site.mjs, src/lib/region.ts, LessonDone.astro, ci.yml |
| SETUP-01 | `CLAUDE.md`, `.gitignore` and `.claude/` may already be supplied. If so, keep them, use them, and correct a path or command only when the project differs. Never remove a rule or the guard hook. If a file is missing, create it. | 0 | done | Supplied files kept; guard hook ran on every commit |
| SETUP-02 | `CLAUDE.md` stays under 120 lines: commands, layout, and the rules that apply to every change. | 0 | done | CLAUDE.md is 69 lines |
| SETUP-03 | Skills in `.claude/skills/`: `fastapi-endpoint`, `db-migration`, `add-job-source`, `add-agent`, `build-screen`, `write-lesson`, `release-check`. Load the matching one before that kind of work. | 0 | done | Supplied files kept; guard hook ran on every commit |
| SETUP-04 | Read-only reviewers in `.claude/agents/`: `security-reviewer`, `ai-reviewer`, `design-reviewer`. Run each once in the phases that `CLAUDE.md` names, fix confirmed findings, and do not run them after every change. | 7 | not started |  |
| SETUP-05 | Guard hook in `.claude/hooks/guard.mjs`: blocks force pushes and commits that contain secrets. If it blocks you, fix the cause; never work around it. | 0 | done | Supplied files kept; guard hook ran on every commit |
| SETUP-06 | Phase 2 also includes Home, Settings, setup and system pages. Phase 3 includes the public home and job pages. Phase 5 includes the final design review. | 5 | not started |  |
| PHASE-01 | 0 Plan / `CLAUDE.md`, skills, `docs/architecture.md` (system, agent, ingestion sequence, ER and deployment diagrams in Mermaid), learning site skeleton, ADRs for hosting, agents, LLM privacy and job sources, `docs/job-sources.md` / I approve the plan | 0 | done | docs/architecture.md, docs/adr/0001 to 0004, docs/job-sources.md, docs/ai-providers.md, apps/learn |
| PHASE-02 | 1 Foundation / Monorepo, Docker Compose, config, schema, migrations, OAuth, CI, health endpoints / `docker compose up` works; migrations go up, down, up; ownership tests pass; `docs/services.md` started | 1 | done | Migrations up, down, up; test_tasks.py cross-user test; docs/services.md; CI green |
| PHASE-03 | 2 Tracker / Design system, manual add, applications, applied jobs, board, table, tasks, contacts, interview rounds, questions asked, question bank, calendar feed, CSV / Playwright: on desktop and mobile, sign in with a test-only provider, add a job already applied to, move it, set a reminder; I approve the screenshots | 2 | done | e2e/tracker.spec.ts first test on desktop and phone; screenshots approved in advance by job-tracker-one-shot.md |
| PHASE-04 | 3 Jobs / Adapters, ingestion, public search, cron workflow / One live run stores jobs from 4+ sources; a second run creates no duplicates | 3 | done | Live run on 2027-01-01 stored 14,228 jobs from 5 sources (Greenhouse 9,535, Lever 860, Ashby 2,463, Arbeitnow 1,361, Remotive 9); the second run created 0 and changed 0; no job ID is stored twice (table ingestion_runs, docs/PROGRESS.md) |
| PHASE-05 | 4 AI / Resume parsing, scoring, all agents, proposals, quotas / Agent evals pass; app works with AI keys removed | 4 | done | Evals: 79 pass (apps/api/tests/evals/report.md). Without any AI (`E2E_NO_AI=1`, the server reports ready: false) tracker, add, jobs, screens and shell browser tests pass: 93 passed, 5 fit only one screen size; test_a_started_server_runs_agents_without_any_key |
| PHASE-06 | 5 Ship / Insights, Sentry, accessibility, docs, deploy config / All acceptance criteria below | 5 | not started |  |
| PHASE-07 | The test-only sign-in provider MUST be impossible to enable when `ENV=production`, and a test must prove it. | 1 | done | tests/unit/test_config.py::test_production_refuses_the_test_sign_in |
| DOC-01 | **Visual and easy to follow.** Write for a reader who has never seen the project. | 5 | done | docs/ and the Documentation section of the learning site; every page was read again on 2027-01-02 |
| DOC-02 | Every page opens with one sentence saying what it covers, then a picture, then details. Use short sentences, explain each technical word once, and prefer tables and numbered steps to long paragraphs. | 5 | done | apps/learn/scripts/docs.mjs stops the build when a page does not open with one sentence and a picture |
| DOC-03 | Required diagrams: system overview, request journey, job fetching, AI model choice and backup, one per agent, approval flow, database tables, sign-in, deployment, and the user's path from saved job to offer. | 5 | done | DIA-01 to DIA-14 |
| DOC-04 | At most 9 boxes per diagram. Split larger ones into an overview and details. Say in one line what each diagram shows. Use the same colors for the same kind of part everywhere, always with labels. | 5 | done | apps/learn/scripts/check-pages.mjs: 2 to 9 boxes, only the four colors of src/lib/kinds.mjs; docs.mjs needs a line after each diagram |
| DOC-05 | Diagrams are Mermaid, kept in the docs so they change with the code. Render each one, look at it, and fix overlaps and cut-off text on desktop and mobile. | 5 | done | All 71 diagrams were looked at on 2027-01-02 at 375 px light and 1440 px dark; check-pages.mjs finds cut, tiny and broken text at 320, 375 and 1440 px |
| DOC-06 | The user guide uses real app screenshots, taken by a Playwright script so they can be refreshed with one command. | 5 | done | `make pictures` runs e2e/pictures.ts: 15 passed from a new database, pictures in docs/images/guide |
| DOC-07 | Publish the docs as a Documentation section of the learning website, with search and a "Start here" page that explains the whole project in 5 minutes. | 5 | done | apps/learn: Documentation section, search by Pagefind, start/overview.mdx "The whole project in 5 minutes" |
| DOC-08 | Test every command in the docs. CI fails on broken links, missing images and Mermaid errors. | 5 | not started |  |
| DOC-09 | Files: | 5 | not started |  |
| DOC-10 | `README.md` (setup in under 10 steps), `docs/architecture.md`, `docs/adr/`, `docs/api.md`, `docs/services.md`, `docs/edge-cases.md`, `docs/design.md`, `docs/user-guide.md`, `docs/job-sources.md`, `docs/agents.md`, `docs/ai-providers.md`, `docs/deployment.md` (click-by-click for Neon, Render, Vercel, Groq, Cloudflare Workers AI, Gemini, Adzuna and OAuth apps, with every env var), `docs/runbook.md` (cold starts, quota exhausted, failed ingestion, restore, key rotation), and an upgrade path listing which paid plan removes which limit. | 5 | not started |  |
| ACC-01 | `make check` runs lint, types, unit and integration tests, and passes | 5 | not started |  |
| ACC-02 | Backend coverage is at least 80% on `services/`, `sources/` and `agents/` | 5 | not started |  |
| ACC-03 | A user can record a job they already applied to, with a past date, in under 30 seconds using only title and company | 5 | not started |  |
| ACC-04 | Every row in the edge case table maps to a passing test in `docs/edge-cases.md` | 5 | not started |  |
| ACC-05 | Core flows pass in Playwright at 375, 768 and 1440px, with no horizontal scroll at 320px | 5 | not started |  |
| ACC-06 | Every item under "Complete product" works, and a crawl finds no dead link, placeholder text or button without an action | 5 | not started |  |
| ACC-07 | Every screen scores at least 4 on every design review point, with screenshots as evidence | 5 | not started |  |
| ACC-08 | A user can record 5 questions from an interview in under a minute, find them in the question bank, and see them used in the next interview pack | 5 | not started |  |
| ACC-09 | Every required diagram exists, renders cleanly at 375 and 1440px, and matches the code | 5 | done | DIA-01 to DIA-14; test_docs.py and test_agents_doc.py compare them with the code |
| ACC-10 | `docs/services.md` covers every service, checked against the code | 5 | done | test_docs.py::test_every_service_method_is_documented |
| ACC-11 | Every user-owned route has a cross-user access test | 5 | not started |  |
| ACC-12 | `public_only` jobs never appear in signed-in feeds, AI inputs or statistics, proven by tests | 5 | done | The five tests of JOB-08 |
| ACC-13 | No personal data reaches Gemini or any provider not confirmed as no-training, including during fallback, proven by tests that inspect outgoing payloads | 5 | not started |  |
| ACC-14 | The import-rule test passes, and the full backend test suite runs with no network access | 5 | not started |  |
| ACC-15 | With Groq blocked, every AI task completes on its backup or offers the manual path | 5 | not started |  |
| ACC-16 | An encrypted backup restores into an empty local database | 5 | done | scripts/backup.test.mjs: everything comes back, except for what is left out on purpose (row count and checksum of every table); 35 browser tests passed on a restored copy |
| ACC-17 | 20+ agent eval cases pass against recorded responses, including 5 prompt-injection cases and 5 fabricated-experience cases | 5 | not started |  |
| ACC-18 | An agent proposal changes nothing until approved, and approving twice applies it once | 5 | not started |  |
| ACC-19 | The API image runs within 512 MB of memory | 5 | done | scripts/image.test.mjs: a resume is read and an agent runs with a hard limit of 512 MB, measured 122 MB |
| ACC-20 | Lighthouse accessibility is at least 95 on the board and `/jobs` | 5 | not started |  |
| ACC-21 | Every skill used in Phases 1 to 5 has a complete lesson, and the learning site builds with no broken links | 5 | not started |  |
| ACC-22 | A new developer can run the app locally from the README alone | 5 | not started |  |
| REP-01 | What was built | 5 | not started |  |
| REP-02 | Checks run, with results | 5 | not started |  |
| REP-03 | Deviations and open risks | 5 | not started |  |
| REP-04 | What you can now explain, with links to new lessons | 5 | not started |  |
| REP-05 | What I need to do before the next phase (accounts, keys, decisions) | 5 | not started |  |
| REP-06 | Start with Phase 0 now. | 5 | not started |  |
| P2OBJ-01 | Add the skills the core app does not cover. Skills that improve the app go into the app. Skills that would add cost or needless complexity go into small, separate labs that run on my computer. Teach each one and document it on the learning site. | 10 | not started |  |
| P2PRE-01 | Read `CLAUDE.md`, `docs/PROGRESS.md`, `docs/architecture.md` and `job-tracker-claude-code-prompt.md`. All of their rules still apply, including teaching mode, security, privacy and the stop after every phase. | 6 | not started |  |
| P2PRE-02 | Confirm Phases 0 to 5 are complete by running `make check`. If it fails, report that and STOP. | 6 | not started |  |
| P2PRE-03 | This file approves the dependencies named below, each only in the place stated. Ask before adding any other. | 6 | not started |  |
| P2RULE-01 | The deployed app MUST stay at $0/month, and every existing test MUST keep passing. | 6 | not started |  |
| P2RULE-02 | App features go behind a feature flag, off by default until their checks pass. | 6 | not started |  |
| P2RULE-03 | Labs live in `labs/<name>/` with their own dependencies, README and `make run`, `make test` and `make clean` commands. The app NEVER imports from a lab, and labs NEVER use production data or keys. Use synthetic data. | 6 | not started |  |
| P2RULE-04 | Each lab proves one idea in the smallest working form. Run one lab at a time. State its memory and disk needs before I start it. Offer a lighter option if it needs over 4 GB of RAM. | 6 | not started |  |
| P2RULE-05 | NEVER create cloud resources or run `terraform apply`. Ask before any download over 2 GB. | 6 | not started |  |
| P2RULE-06 | Check current docs, free limits and licences before using each tool. If a tool is no longer free, propose an alternative and STOP. | 6 | not started |  |
| P6-01 | Streaming / Assistant replies stream over server-sent events, with a stop button and a fallback to polling | 6 | not started |  |
| P6-02 | RAG and chunking / "Company research" answers from saved job descriptions and company text the user pastes. Chunk by heading, then by size. Every answer cites its chunks and says so when the sources do not contain the answer | 6 | not started |  |
| P6-03 | Hybrid search / Combine pgvector and full-text results with reciprocal rank fusion | 6 | not started |  |
| P6-04 | Long-term memory / User-approved preferences only, such as preferred roles. Users can view, edit and delete each one | 6 | not started |  |
| P6-05 | MCP server / Local server exposing `search_my_applications`, `get_application` and `propose_update`. Uses scoped, revocable access tokens stored hashed. It can propose changes but never apply them | 6 | not started |  |
| P6-06 | Tracing / Langfuse records steps, tokens, latency and prompt version. Mask resume, email and note content before sending | 6 | not started |  |
| P6-07 | Evaluation / Ragas for retrieval and faithfulness, plus an LLM judge checked against at least 20 answers I label by hand. Run manually, not on every commit, to protect quota | 6 | not started |  |
| P6-08 | Guardrails and red teaming / Input and output checks, plus 25 attacks covering injection, data leaks, tool misuse and fabricated experience | 6 | not started |  |
| P6-09 | Privacy: private notes, resumes and emails MUST NOT be embedded or sent to Gemini. Search them with Postgres full-text only. Exclude `public_only` jobs from RAG. | 6 | not started |  |
| P6-10 | **Done when:** at least 30 RAG test questions are scored, including 8 with no answer in the sources; no red-team attack reads another user's data or applies a change; the app works with every new flag off. | 6 | not started |  |
| P7-01 | Zustand / Shared interface state only, such as the command menu and multi-select. Server data stays in TanStack Query | 7 | not started |  |
| P7-02 | Storybook / Every shared component with its states, light and dark, and accessibility checks | 7 | not started |  |
| P7-03 | Role-based access / `user` and `admin` roles. Admins see source health and ingestion runs, never users' applications. First admin is set by a CLI command | 7 | not started |  |
| P7-04 | OpenTelemetry / Traces across API, database and agent steps, linked to the request ID | 7 | not started |  |
| P7-05 | Load testing / k6 against local Docker only, never the free hosted services. Record a baseline and fix the slowest endpoint | 7 | not started |  |
| P7-06 | **Done when:** a normal user gets 404 on every admin route, and the load test report shows before and after numbers. | 7 | not started |  |
| P8-01 | `redis-celery` / Queue, retries, caching, scheduled tasks; RabbitMQ as an alternative broker / In-process runs and GitHub Actions | 8 | not started |  |
| P8-02 | `kafka-events` / Application events, two consumers, replay, handling duplicates / The Postgres event table | 8 | not started |  |
| P8-03 | `mongodb` / The same job data as documents, with indexes and an aggregation / The relational model | 8 | not started |  |
| P8-04 | `graphql-websockets` / GraphQL query for the board, with query limits, and live updates over WebSockets / REST and polling | 8 | not started |  |
| P8-05 | `grpc-microservices` / Matching split into its own gRPC service, with timeouts and a failure test / The single backend | 8 | not started |  |
| P8-06 | `jwt-auth` / Short access tokens, refresh rotation, reuse detection, revocation / Server-side sessions | 8 | not started |  |
| P8-07 | `redux` / The board with Redux Toolkit / Zustand and TanStack Query | 8 | not started |  |
| P9-01 | `nginx` / Reverse proxy, local TLS, rate limits, compression | 9 | not started |  |
| P9-02 | `prometheus-grafana` / Metrics, one dashboard, one alert that I can trigger | 9 | not started |  |
| P9-03 | `kubernetes` / App on a local `kind` cluster with probes, limits, secrets, scaling and a rollback | 9 | not started |  |
| P9-04 | `terraform-aws` / A small AWS design with least-privilege access. Run `fmt`, `validate` and a static security scan only. Include a cost estimate with sources and a teardown plan | 9 | not started |  |
| P10-01 | `local-llm` / Ollama with a small model behind the app's `AIProvider` interface; explain when vLLM is the better choice | 10 | not started |  |
| P10-02 | `qdrant` / The same search as pgvector, comparing recall and speed; explain Pinecone as the hosted option | 10 | not started |  |
| P10-03 | `reranking` / A small cross-encoder from Hugging Face, measured before and after | 10 | not started |  |
| P10-04 | `crewai` / One existing agent flow rebuilt, compared with LangGraph on code size, control and tokens | 10 | not started |  |
| P10-05 | `pytorch-basics` / A tiny classifier trained from scratch for recruiter email type | 10 | not started |  |
| P10-06 | `lora-finetuning` / Fine-tune a small open model on synthetic data. Include a notebook for a free cloud GPU. Compare with the base model and with a good prompt on held-out data | 10 | not started |  |
| P10-07 | Publish results honestly, including when the simpler option wins. | 10 | not started |  |
| P2LEARN-01 | Every skill above gets a lesson using the existing template, plus a "Should you use this here?" section with a clear yes or no for this project. | 10 | not started |  |
| P2LEARN-02 | Add decision guides: REST vs GraphQL vs gRPC, sessions vs JWT, pgvector vs Qdrant vs Pinecone, Celery vs Kafka vs cron, prompt vs RAG vs fine-tuning, LangGraph vs CrewAI. | 10 | not started |  |
| P2LEARN-03 | Add two ordered learning paths, Full-stack developer and GenAI engineer, each ending in a mock interview page. | 10 | not started |  |
| P2LEARN-04 | Update `skills.yaml`. Labs are marked "In a lab", never "In the app". | 10 | not started |  |
| P2ACC-01 | `make check` passes and the core app behaves the same with all new flags off | 10 | not started |  |
| P2ACC-02 | Every lab starts from its README, passes its tests and cleans up after itself | 10 | not started |  |
| P2ACC-03 | Every skill in this file has a lesson with code that was run | 10 | not started |  |
| P2ACC-04 | Every comparison shows measured numbers and how to reproduce them | 10 | not started |  |
| P2ACC-05 | The learning site builds, has no broken links and passes its accessibility checks | 10 | not started |  |
| P2ACC-06 | Start with Phase 6. STOP after each phase. In Phases 8 to 10, also STOP after each lab and ask which one I want next. | 10 | not started |  |
| TBL-01 | Table `users` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-02 | Table `oauth_accounts` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-03 | Table `sessions` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-04 | Table `profiles` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-05 | Table `resumes` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-06 | Table `resume_versions` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-07 | Table `companies` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-08 | Table `jobs` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-09 | Table `job_embeddings` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-10 | Table `saved_searches` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-11 | Table `applications` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-12 | Table `application_events` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-13 | Table `contacts` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-14 | Table `interviews` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-15 | Table `interview_questions` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-16 | Table `question_practice` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-17 | Table `tasks` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-18 | Table `notes` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-19 | Table `agent_runs` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-20 | Table `agent_proposals` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-21 | Table `ingestion_runs` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-22 | Table `idempotency_keys` with keys, delete rules and indexes | 1 | done | migrations/versions/0001_initial_schema.py, up, down, up verified |
| TBL-23 | Table `LangGraph-checkpoints` with keys, delete rules and indexes | 1 | done | migrations/versions/0004_ai_features.py; test_the_checkpoint_tables_are_what_the_library_expects |
| DIA-01 | Diagram: system overview; renders cleanly at 375 and 1440px | 5 | done | docs/architecture.md; drawn and looked at, 375 and 1440 px; check-pages.mjs |
| DIA-02 | Diagram: request journey; renders cleanly at 375 and 1440px | 5 | done | docs/architecture.md; drawn and looked at, 375 and 1440 px; check-pages.mjs |
| DIA-03 | Diagram: job fetching; renders cleanly at 375 and 1440px | 5 | done | docs/architecture.md; drawn and looked at, 375 and 1440 px; check-pages.mjs |
| DIA-04 | Diagram: AI model choice and backup; renders cleanly at 375 and 1440px | 5 | done | docs/agents.md and docs/ai-providers.md; test_agents_doc.py compares the steps with the code; check-pages.mjs |
| DIA-05 | Diagram: supervisor agent; renders cleanly at 375 and 1440px | 5 | done | docs/agents.md and docs/ai-providers.md; test_agents_doc.py compares the steps with the code; check-pages.mjs |
| DIA-06 | Diagram: match agent; renders cleanly at 375 and 1440px | 5 | done | docs/agents.md and docs/ai-providers.md; test_agents_doc.py compares the steps with the code; check-pages.mjs |
| DIA-07 | Diagram: tailor agent; renders cleanly at 375 and 1440px | 5 | done | docs/agents.md and docs/ai-providers.md; test_agents_doc.py compares the steps with the code; check-pages.mjs |
| DIA-08 | Diagram: email agent; renders cleanly at 375 and 1440px | 5 | done | docs/agents.md and docs/ai-providers.md; test_agents_doc.py compares the steps with the code; check-pages.mjs |
| DIA-09 | Diagram: interview agent; renders cleanly at 375 and 1440px | 5 | done | docs/agents.md and docs/ai-providers.md; test_agents_doc.py compares the steps with the code; check-pages.mjs |
| DIA-10 | Diagram: approval flow; renders cleanly at 375 and 1440px | 5 | done | docs/architecture.md and docs/services.md "Approve a proposal"; check-pages.mjs |
| DIA-11 | Diagram: database tables; renders cleanly at 375 and 1440px | 5 | done | docs/architecture.md, four parts; test_docs.py::test_the_database_diagrams_match_the_tables |
| DIA-12 | Diagram: sign-in; renders cleanly at 375 and 1440px | 5 | done | docs/architecture.md "Sign-in"; check-pages.mjs |
| DIA-13 | Diagram: deployment; renders cleanly at 375 and 1440px | 5 | done | docs/architecture.md; drawn and looked at, 375 and 1440 px; check-pages.mjs |
| DIA-14 | Diagram: user path from saved job to offer; renders cleanly at 375 and 1440px | 5 | done | docs/user-guide.md and start/overview.mdx; check-pages.mjs |
| FILE-01 | Document: README.md | 5 | not started |  |
| FILE-02 | Document: docs/architecture.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-03 | Document: docs/adr/ | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-04 | Document: docs/api.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-05 | Document: docs/services.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-06 | Document: docs/edge-cases.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-07 | Document: docs/design.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-08 | Document: docs/user-guide.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-09 | Document: docs/job-sources.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-10 | Document: docs/agents.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-11 | Document: docs/ai-providers.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-12 | Document: docs/deployment.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-13 | Document: docs/runbook.md | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| FILE-14 | Document: upgrade-path | 5 | done | docs/, published by apps/learn/scripts/docs.mjs; test_docs.py and test_agents_doc.py compare them with the code |
| SEQ-01 | Sequence diagram in docs/services.md: add an applied job | 4 | done | docs/services.md |
| SEQ-02 | Sequence diagram in docs/services.md: record interview questions | 4 | done | docs/services.md |
| SEQ-03 | Sequence diagram in docs/services.md: move a stage | 4 | done | docs/services.md |
| SEQ-04 | Sequence diagram in docs/services.md: run ingestion | 4 | done | docs/services.md |
| SEQ-05 | Sequence diagram in docs/services.md: approve a proposal | 4 | done | docs/services.md |
| STATE-01 | Every page has its loading state | 5 | not started |  |
| STATE-02 | Every page has its empty state | 5 | not started |  |
| STATE-03 | Every page has its error state | 5 | not started |  |
| STATE-04 | Every page has its offline state | 5 | not started |  |
| STATE-05 | Every page has its server waking state | 5 | not started |  |
| PROD-01 | Complete product: wordmark | 5 | not started |  |
| PROD-02 | Complete product: favicon | 5 | not started |  |
| PROD-03 | Complete product: app icons | 5 | not started |  |
| PROD-04 | Complete product: social preview image | 5 | not started |  |
| PROD-05 | Complete product: home page | 5 | not started |  |
| PROD-06 | Complete product: /jobs | 5 | not started |  |
| PROD-07 | Complete product: job detail | 5 | not started |  |
| PROD-08 | Complete product: privacy | 5 | not started |  |
| PROD-09 | Complete product: terms | 5 | not started |  |
| PROD-10 | Complete product: job source credits | 5 | not started |  |
| PROD-11 | Complete product: 3-step setup | 5 | not started |  |
| PROD-12 | Complete product: Home checklist | 5 | not started |  |
| PROD-13 | Complete product: today's follow-ups | 5 | not started |  |
| PROD-14 | Complete product: upcoming interviews | 5 | not started |  |
| PROD-15 | Complete product: stale applications | 5 | not started |  |
| PROD-16 | Complete product: new matches | 5 | not started |  |
| PROD-17 | Complete product: settings: profile | 5 | not started |  |
| PROD-18 | Complete product: settings: preferences | 5 | not started |  |
| PROD-19 | Complete product: settings: resumes | 5 | not started |  |
| PROD-20 | Complete product: settings: calendar feed | 5 | not started |  |
| PROD-21 | Complete product: settings: AI usage | 5 | not started |  |
| PROD-22 | Complete product: settings: export | 5 | not started |  |
| PROD-23 | Complete product: settings: delete account | 5 | not started |  |
| PROD-24 | Complete product: 404 page | 5 | not started |  |
| PROD-25 | Complete product: error page | 5 | not started |  |
| PROD-26 | Complete product: offline page | 5 | not started |  |
| PROD-27 | Complete product: signed-out page | 5 | not started |  |
| PROD-28 | Complete product: waking page | 5 | not started |  |
| PROD-29 | Complete product: sitemap | 5 | not started |  |
| PROD-30 | Complete product: structured data | 5 | not started |  |
| PROD-31 | Complete product: shortcuts help | 5 | not started |  |
| PROD-32 | Complete product: command menu | 5 | not started |  |
| PROD-33 | Complete product: toasts with undo | 5 | not started |  |
| PROD-34 | Complete product: PWA | 5 | not started |  |
| GUIDE-01 | Decision guide: REST vs GraphQL vs gRPC | 10 | not started |  |
| GUIDE-02 | Decision guide: sessions vs JWT | 10 | not started |  |
| GUIDE-03 | Decision guide: pgvector vs Qdrant vs Pinecone | 10 | not started |  |
| GUIDE-04 | Decision guide: Celery vs Kafka vs cron | 10 | not started |  |
| GUIDE-05 | Decision guide: prompt vs RAG vs fine-tuning | 10 | not started |  |
| GUIDE-06 | Decision guide: LangGraph vs CrewAI | 10 | not started |  |
| LABRUN-01 | Lab `redis-celery`: README, run, test, clean, measured results, memory and disk stated | 8 | not started |  |
| LABRUN-02 | Lab `kafka-events`: README, run, test, clean, measured results, memory and disk stated | 8 | not started |  |
| LABRUN-03 | Lab `mongodb`: README, run, test, clean, measured results, memory and disk stated | 8 | not started |  |
| LABRUN-04 | Lab `graphql-websockets`: README, run, test, clean, measured results, memory and disk stated | 8 | not started |  |
| LABRUN-05 | Lab `grpc-microservices`: README, run, test, clean, measured results, memory and disk stated | 8 | not started |  |
| LABRUN-06 | Lab `jwt-auth`: README, run, test, clean, measured results, memory and disk stated | 8 | not started |  |
| LABRUN-07 | Lab `redux`: README, run, test, clean, measured results, memory and disk stated | 8 | not started |  |
| LABRUN-08 | Lab `nginx`: README, run, test, clean, measured results, memory and disk stated | 9 | not started |  |
| LABRUN-09 | Lab `prometheus-grafana`: README, run, test, clean, measured results, memory and disk stated | 9 | not started |  |
| LABRUN-10 | Lab `kubernetes`: README, run, test, clean, measured results, memory and disk stated | 9 | not started |  |
| LABRUN-11 | Lab `terraform-aws`: README, run, test, clean, measured results, memory and disk stated | 9 | not started |  |
| LABRUN-12 | Lab `local-llm`: README, run, test, clean, measured results, memory and disk stated | 10 | not started |  |
| LABRUN-13 | Lab `qdrant`: README, run, test, clean, measured results, memory and disk stated | 10 | not started |  |
| LABRUN-14 | Lab `reranking`: README, run, test, clean, measured results, memory and disk stated | 10 | not started |  |
| LABRUN-15 | Lab `crewai`: README, run, test, clean, measured results, memory and disk stated | 10 | not started |  |
| LABRUN-16 | Lab `pytorch-basics`: README, run, test, clean, measured results, memory and disk stated | 10 | not started |  |
| LABRUN-17 | Lab `lora-finetuning`: README, run, test, clean, measured results, memory and disk stated | 10 | not started |  |
| LABLESSON-01 | Lesson for lab `redis-celery` with a yes or no for this project | 8 | not started |  |
| LABLESSON-02 | Lesson for lab `kafka-events` with a yes or no for this project | 8 | not started |  |
| LABLESSON-03 | Lesson for lab `mongodb` with a yes or no for this project | 8 | not started |  |
| LABLESSON-04 | Lesson for lab `graphql-websockets` with a yes or no for this project | 8 | not started |  |
| LABLESSON-05 | Lesson for lab `grpc-microservices` with a yes or no for this project | 8 | not started |  |
| LABLESSON-06 | Lesson for lab `jwt-auth` with a yes or no for this project | 8 | not started |  |
| LABLESSON-07 | Lesson for lab `redux` with a yes or no for this project | 8 | not started |  |
| LABLESSON-08 | Lesson for lab `nginx` with a yes or no for this project | 9 | not started |  |
| LABLESSON-09 | Lesson for lab `prometheus-grafana` with a yes or no for this project | 9 | not started |  |
| LABLESSON-10 | Lesson for lab `kubernetes` with a yes or no for this project | 9 | not started |  |
| LABLESSON-11 | Lesson for lab `terraform-aws` with a yes or no for this project | 9 | not started |  |
| LABLESSON-12 | Lesson for lab `local-llm` with a yes or no for this project | 10 | not started |  |
| LABLESSON-13 | Lesson for lab `qdrant` with a yes or no for this project | 10 | not started |  |
| LABLESSON-14 | Lesson for lab `reranking` with a yes or no for this project | 10 | not started |  |
| LABLESSON-15 | Lesson for lab `crewai` with a yes or no for this project | 10 | not started |  |
| LABLESSON-16 | Lesson for lab `pytorch-basics` with a yes or no for this project | 10 | not started |  |
| LABLESSON-17 | Lesson for lab `lora-finetuning` with a yes or no for this project | 10 | not started |  |
