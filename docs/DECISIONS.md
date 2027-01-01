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
| 2027-01-01 | Components are our own, built on Radix (the base of shadcn/ui), not copied shadcn/ui files | The brief refuses default component styling; behavior and accessibility come from the same library |
| 2027-01-01 | An application opens in a side panel through a Next.js intercepting route | The address is real: a reload or a shared link shows the full page, and Back closes the panel |
| 2027-01-01 | Phones move cards with a menu instead of dragging | The brief asks for it, and eight columns do not fit a phone |
| 2027-01-01 | The service worker stores only hashed build files, icons and the offline page | Pages and API answers can hold personal data |
| 2027-01-01 | Browser tests use ports 3101 and 8101 and the database `jobpilot_e2e` | They can run beside `make dev` without touching its data |
| 2027-01-01 | The API keeps idle connections for 75 seconds | The web server reused connections the API had just closed, which caused rare 500 answers |
| 2027-01-01 | Browser tests wait up to 15 seconds | The API answers in 20 to 50 ms, but this 8 GB computer stalls while starting browsers |
| 2027-01-01 | A request may send at most 4 MB | One huge request must not fill the 512 MB of the free server; the largest import is 3 MB |
| 2027-01-01 | An account holds at most 10,000 applications, with deleted ones counted for 30 days | The free database has about 1 GB for everyone; the Phase 3 cleanup removes deleted ones after 30 days |
| 2027-01-01 | Deleting an account also deletes company names only that account used | A typed company name can be private, and companies have no owner column |
| 2027-01-01 | The calendar feed has its own web route instead of the general rewrite | Next.js logs the full address of a failed rewrite, and this address is a secret |
| 2027-01-01 | Hosting logs can still show the calendar address | A calendar app can only send the secret in the address; the user can replace the link at any time |
| 2027-01-01 | Ctrl+Z runs the newest Undo | Messages sit outside an open panel, so the keyboard could not reach their button |
