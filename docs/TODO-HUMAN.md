# Things only you can do

Each item lists the exact variable names. Until done, the matching check is "not verified live".

| # | What | Variables | Unlocks |
|---|---|---|---|
| 1 | Create a Groq key and turn on Zero Data Retention | `GROQ_API_KEY` | Live AI check |
| 2 | Create a Cloudflare Workers AI token | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Live backup model and embeddings |
| 3 | Create a Gemini key | `GEMINI_API_KEY` | Live public job extraction |
| 3a | Add the same AI keys as repository secrets, so the job collection can fill in details and make vectors | `GEMINI_API_KEY`, `GROQ_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Skills from any listing, match by meaning |
| 3b | Record real answers for the evals: put the keys of 1 and 2 in `.env`, run `node scripts/task.mjs evals --evals-record` (about 20 minutes, made-up people only), read `apps/api/tests/evals/report.md`, then commit both. If a backup scores better than the first model, swap them in `app/ai/models.yaml` | `GROQ_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Real model scores |
| 3c | Optional: use a model on your own computer. Install Ollama, run `ollama pull qwen3:4b` (about 2.5 GB), set `OLLAMA_URL=http://localhost:11434` in `.env`, start the API, then ask the assistant something. The whole model is loaded into memory, so close other programs first | `OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_EMBEDDING_MODEL` | Live check of Ollama |
| 4 | Register for the Adzuna API | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Adzuna jobs |
| 5 | Create Google and GitHub OAuth apps | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | Real sign-in |
| 6 | After deploying, check how many proxies add to `X-Forwarded-For`, and whether Render can be reached directly | `TRUSTED_PROXY_HOPS` | Fair rate limits |
| 7 | Turn on the job collection, after the Neon database exists: add the three repository secrets, then set the repository **variable** `INGEST_ENABLED` to `true` | `DATABASE_URL`, `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | New jobs every six hours |
| 7b | Turn on the nightly backup. First run `pnpm install --filter jobpilot`, then `node scripts/backup.mjs keys <folder outside this repository>`. Keep the private key in your password manager: without it nobody can open a backup, and with it anyone can. Put the printed public key into the repository **variable** `BACKUP_PUBLIC_KEY`, and Neon's direct address (the one without `-pooler`) into the repository **secret** `DATABASE_DIRECT_URL`. Then set the variable `BACKUP_ENABLED` to `true`, start "Back up the database" once by hand under Actions, download the file, and restore it: `node scripts/backup.mjs restore <file.age> <key file>` | `BACKUP_PUBLIC_KEY`, `DATABASE_DIRECT_URL`, `BACKUP_ENABLED` | A backup every night |
| 7a | Optional: create a free Sentry account (choose the region European Union if you want the reports stored there; it cannot be changed later), make one project of the type FastAPI, and put its DSN on Render and into the repository secrets. In Sentry, open Settings, Security & Privacy, and switch off the storing of IP addresses. To see it work, run `python -m app.jobs.report_test` in `apps/api` with the DSN in your terminal | `SENTRY_DSN` | Email about crashes |
| 8 | Read the drafts of `/privacy` and `/terms`, add your contact address, and remove the word "Draft" | none | Public launch |
| 9 | Set the public address of the web app, used in the sitemap and in shared links | `SITE_URL` | Search engines and link previews |
| 10 | Choose a name before launch: several job trackers are already called JobPilot | `NEXT_PUBLIC_APP_NAME`, `APP_NAME` | Public launch without confusion |
