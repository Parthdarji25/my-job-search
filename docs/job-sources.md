# Job sources

This page records where jobs come from, what each source allows, and how JobPilot follows it. Terms read on **2027-01-01**.

```mermaid
flowchart LR
  A[Greenhouse, Lever, Ashby, Arbeitnow]:::ext --> F[Signed-in feed, AI and public page]:::web
  B[Adzuna, Remotive]:::ext --> P[Public page only]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```

The diagram shows that two sources are limited to the page that needs no login.

| Source | Our reading | Handling | Source |
|---|---|---|---|
| Greenhouse | Public job board API for published jobs; reading needs no key | Allowed, company board list | [API](https://developers.greenhouse.io/job-board.html) |
| Lever | "All job postings in the `published` state are publicly viewable" | Allowed, at most 1 request/s | [API](https://github.com/lever/postings-api) |
| Ashby | Public endpoint for published postings. Written for a company's own careers page; no term found that forbids other readers | Allowed, listed jobs only | [API](https://developers.ashbyhq.com/docs/public-job-posting-api) |
| Arbeitnow | Free, no key. Requires a link back. Commercial use needs an agreement | Allowed while JobPilot is non-commercial, with a link back | [Terms, section 11](https://www.arbeitnow.com/terms), [API](https://www.arbeitnow.com/blog/job-board-api) |
| Adzuna | Free for a public site with attribution. A licence is needed to show ads behind a login, use full descriptions, or publish figures from them | `public_only`. Snippet only. "Adzuna" label of at least 116 x 23 px on each ad | [Terms](https://developer.adzuna.com/docs/terms_of_service) |
| Remotive | Must link back and name Remotive. Must not be passed to Google Jobs or similar. Must not be used to collect sign-ups. At most 4 requests a day | `public_only`. No structured data. 6-hour minimum interval | [API](https://remotive.com/remote-jobs/api) |

## Rules that follow
- `public_only` jobs never enter the signed-in feed, AI input, embeddings or statistics. Saving one keeps its title, company and link only.
- Job pages from Remotive and Adzuna carry **no `JobPosting` structured data**, because that would pass them to Google Jobs.
- The app never scrapes LinkedIn, Indeed, Naukri, Glassdoor or any page that needs a login.

## How a collection works
Six adapters in `apps/api/app/sources` share one interface. `companies.yaml` names the boards: 85 companies, 51 of them with jobs in India when they were checked on 2027-01-01.

1. Each source is read on its own. When one fails, the others continue.
2. Requests go to allowed hosts only, at least one second apart for each host, with three tries on errors that can pass.
3. A listing is checked, its HTML is reduced to simple formatting, and it is added, updated or left as it is.
4. A job closes after two complete runs without it, or after 30 days in which no run saw it. Empty, failed or mostly broken answers close nothing.
5. At `MAX_ACTIVE_JOBS` open jobs no more are added; when only some fit, the newest are.
6. The cleanup removes jobs that closed 30 days ago unless someone tracks them, and applications that were deleted 30 days ago.

| Command, in `apps/api` | What it does |
|---|---|
| `uv run python -m app.jobs.ingest` | Read every source that is due. Needs no keys, except for Adzuna |
| `uv run python -m app.jobs.ingest --source lever --now` | Read one source and ignore its minimum interval |
| `uv run python -m app.jobs.cleanup` | Remove what nobody needs |

The results of each run are in the table `ingestion_runs`.

Measured on 2027-01-01 from this computer: 14,222 listings from four sources in 5 min 37 s, none of them invalid. A repeated run of Lever read 860 listings, added 0 and changed 0.

## The schedule
`.github/workflows/ingest.yml` runs every six hours once you turn it on (see `docs/TODO-HUMAN.md`). GitHub stops a schedule in a public repository after 60 days without activity. To start it again, open **Actions**, **Collect jobs**, **Enable workflow**.

## Our name towards the sources
Requests are sent as `job-board-reader/1.0`, without the name of this project or its owner.

## Open points for you
- Greenhouse, Lever and Ashby publish these APIs for careers pages. Their API docs state no limit on third-party reading, but also give no explicit permission. If a company objects, remove its line from `companies.yaml`.
- Adzuna needs a free key. Until one is set, the source stays off.
