# Upgrade path

This page lists which limit each paid plan removes, so you pay only for what bothers you.

```mermaid
flowchart LR
  F[Everything free]:::api -->|the wait is annoying| R[1. Render]:::api
  R -->|database is full<br/>or out of traffic| N[2. Neon]:::data
  N -->|AI stops<br/>too early| A[3. AI services]:::ext
  A -->|you earn money<br/>with it| V[4. Vercel]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```

The diagram shows the order that helps most people first. Prices were read on the official pages on 2027-01-02.

| What you notice | Plan that removes it | Price | What you get |
|---|---|---|---|
| The first visit takes one to two minutes | Render, smallest paid [instance](https://render.com/pricing) ("Less than 1 CPU") | $7 a month | The API never sleeps and starts faster. The memory stays at 512 MB |
| The database is full, or its traffic is used up | Neon [Launch](https://neon.com/pricing) | By use: $0.35 per GB and month, $0.106 per hour of one compute unit | More space, 500 GB of traffic, 7 days of history, and it need not sleep |
| AI says that today's amount is used up | Cloudflare [Workers Paid](https://developers.cloudflare.com/workers-ai/platform/pricing/) | At least $5 a month, then $0.011 per 1,000 Neurons | The backup model answers as long as you pay. 10,000 Neurons a day stay free |
| The same | Groq [Developer](https://console.groq.com/docs/rate-limits) | By use | Higher limits for the first model. Your account page shows them |
| You want to earn money with it | Vercel [Pro](https://vercel.com/pricing) | $20 a month for each person who deploys | Commercial use. Hobby does not allow it. Arbeitnow's terms need an agreement then, too |
| More than 5,000 crash reports | Sentry [Team](https://sentry.io/pricing/) | $26 to $29 a month | 50,000 reports |
| The repository becomes private | GitHub Actions | About 2,000 minutes a month stay free | The job collection, the backup and the tests share them |

## What to change here

| After you upgrade | Change |
|---|---|
| Render | In `render.yaml`, replace `plan: free`. Nothing else |
| Neon | On GitHub, raise the variable `MAX_ACTIVE_JOBS` if you want more jobs |
| Cloudflare, Groq | Put your new limits into `apps/api/app/ai/models.yaml`. The app stops at these numbers, whatever your plan allows |
| Gemini | Leave it as it is. With billing, Google no longer uses the texts to improve its products. But JobPilot's rule stays: Gemini gets public job texts only |

## What no plan changes

The API runs as **one process**, and it counts the requests of each visitor in its own memory. Before you run two of them, these counts must move into the database. Everything else is ready for it: the database makes sure that a save, an approval and an AI run happen once, whoever asks.
