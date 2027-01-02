# Things only you can do

Each item lists the exact variable names. Until done, the matching check is "not verified live". The steps are in the [deployment guide](deployment.md), click by click.

| # | What | Variables | Unlocks |
|---|---|---|---|
| 1 | Create the database, the tables, the API and the web app: [steps 1 to 4](deployment.md#1-database-neon). Then deploy a small change by pushing it, and check that the new version starts | `DATABASE_URL`, `DATABASE_DIRECT_URL`, `DEPLOY_ENABLED`, `RENDER_DEPLOY_HOOK_URL`, `WEB_ORIGIN`, `API_ORIGIN`, `SITE_URL` | The app online. Live check of Neon, Render and Vercel |
| 2 | Look at your site after it has slept for 15 minutes: does "Waking the server" appear, and how long does it take? | none | Live check of a cold start |
| 3 | Create Google and GitHub OAuth clients: [step 5](deployment.md#5-sign-in-google-or-github) | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | Real sign-in |
| 4 | Create the AI keys, and turn on Zero Data Retention at Groq: [step 6](deployment.md#6-ai-groq-cloudflare-and-gemini) | `GROQ_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `GEMINI_API_KEY` | Live check of all AI, skills from any listing, match by meaning |
| 5 | Record real answers for the evals: put the Groq and Cloudflare keys in `.env`, run `node scripts/task.mjs evals --evals-record` (made-up people only), read `apps/api/tests/evals/report.md`, then commit both. If a backup scores better than the first model, swap them in `app/ai/models.yaml` | `GROQ_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Real model scores |
| 6 | Register for the Adzuna API and turn on the job collection: [step 7](deployment.md#7-jobs-the-collection-and-adzuna) | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `INGEST_ENABLED` | Adzuna jobs, new jobs every six hours |
| 7 | Make the backup keys, turn on the nightly backup, and restore one: [step 8](deployment.md#8-backup-a-copy-every-night) | `BACKUP_PUBLIC_KEY`, `BACKUP_ENABLED` | A backup every night |
| 8 | Read how many addresses a request collects: [step 10](deployment.md#10-last-checks) | `TRUSTED_PROXY_HOPS` | Fair limits for each visitor |
| 9 | Optional: crash reports: [step 9](deployment.md#9-crash-reports-sentry-optional). To see one arrive, run `uv run python -m app.jobs.report_test` in `apps/api` with the DSN in your terminal | `SENTRY_DSN` | Email about crashes |
| 10 | Read the drafts of `/privacy` and `/terms`, add your contact address, and remove the word "Draft" | none | Public launch |
| 11 | Choose a name before launch: several job trackers are already called JobPilot | `NEXT_PUBLIC_APP_NAME`, `APP_NAME` | Public launch without confusion |
| 12 | Optional: use a model on your own computer. Install Ollama, run `ollama pull qwen3:4b` (about 2.5 GB), set `OLLAMA_URL=http://localhost:11434` in `.env`, start the API, then ask the assistant something. The whole model is loaded into memory, so close other programs first | `OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_EMBEDDING_MODEL` | Live check of Ollama |
