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
