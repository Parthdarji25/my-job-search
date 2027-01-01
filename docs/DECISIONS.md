# Decisions

Choices made during the build, with the reason for each.

| Date | Decision | Reason |
|---|---|---|
| 2027-01-01 | Local Postgres runs in Docker inside WSL on port 55432 | Docker is only installed there, and another project uses 5432 |
| 2027-01-01 | `make` targets call `node scripts/task.mjs` | `make` is not installed on this computer, so both ways run the same commands |
| 2027-01-01 | Job descriptions live in their own table, left out of backups with the embeddings | Neon's free plan allows 5 GB of traffic a month; both can be rebuilt |
| 2027-01-01 | An application keeps its own title, company, link and permitted description | The application survives when its job is closed and deleted |
| 2027-01-01 | No `JobPosting` data on Remotive and Adzuna pages | Remotive forbids passing its jobs to Google Jobs |
| 2027-01-01 | Gemini model is `gemini-3.5-flash-lite` | Newest stable Flash-Lite text model in the official list |
| 2027-01-01 | `qwen/qwen3.8-27b` stays first for match and chat, though Groq lists it as preview | The brief names it; its backup is a production model |
| 2027-01-01 | pnpm installs Node 22.24.0 inside the project | Astro 7 needs 22.23.4 or newer and the computer has 22.14 |
| 2027-01-01 | The API image defaults to `ENV=production` | A forgotten variable must fail safe |
| 2027-01-01 | Connecting a second sign-in method starts with a POST | A GET could be triggered by another website |
| 2027-01-01 | Errors are logged by type, without message or traceback | Database errors can quote the user's text |
| 2027-01-01 | Keep "JobPilot" as a working name, in one config value per app | Other products use it, and renaming is the owner's choice |
| 2027-01-01 | `docs/api.md` and the web client are generated from the code | They cannot drift; a test fails when they are out of date |
| 2027-01-01 | Bulk import skips the ORM | 5,000 rows went from about 8 seconds to 3.5 on this computer |
| 2027-01-01 | The web app uses TypeScript 5.9, not 7 | The API type generator needs the older compiler interface |
