# ADR 1: Vercel, Render and Neon on free plans

This decision says where each part runs, and what free hosting costs us in other ways.

```mermaid
flowchart LR
  V[Web app<br/>on Vercel]:::web --> R[API<br/>on Render]:::api --> N[(Postgres<br/>on Neon)]:::data
  G[GitHub Actions]:::ext -->|on a schedule| N
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```

The diagram shows the four hosts. Each one can be replaced without the others.

**Status:** accepted, 2027-01-01

**Context.** JobPilot must cost $0 a month. Render's free service sleeps after 15 minutes, Neon's free plan holds 1 GB and allows 5 GB of traffic a month, and Vercel Hobby is for non-commercial use.

**Decision.** Web on Vercel, API as a Docker image on Render, Postgres on Neon, scheduled work on GitHub Actions.

**Consequences**
- The first request after a quiet period takes one to two minutes, so the UI has a "waking the server" state. Our own part of it is 66 seconds on a tenth of a processor.
- No file, timer or background worker may live in the API process beyond one request or run.
- Neon's traffic limit matters as much as its storage. Backups leave out data that can be rebuilt: job descriptions and embeddings.

**Rejected:** one paid server (costs money), Google Cloud Run (needs a billing card; documented as the way out).
