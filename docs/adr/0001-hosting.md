# ADR 1: Vercel, Render and Neon on free plans

**Status:** accepted, 2027-01-01

**Context.** JobPilot must cost $0 a month. Render's free service sleeps after 15 minutes, Neon's free plan holds 1 GB and allows 5 GB of traffic a month, and Vercel Hobby is for non-commercial use.

**Decision.** Web on Vercel, API as a Docker image on Render, Postgres on Neon, scheduled work on GitHub Actions.

**Consequences**
- The first request after a quiet period takes one to two minutes, so the UI has a "waking the server" state. Our own part of it is 66 seconds on a tenth of a processor.
- No file, timer or background worker may live in the API process beyond one request or run.
- Neon's traffic limit matters as much as its storage. Backups leave out data that can be rebuilt: job descriptions and embeddings.

**Rejected:** one paid server (costs money), Google Cloud Run (needs a billing card; documented as the way out).
