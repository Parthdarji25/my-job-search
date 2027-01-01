# Job sources

This page records where jobs come from, what each source allows, and how JobPilot follows it. Terms read on **2027-01-01**.

```mermaid
flowchart LR
  A[Greenhouse, Lever, Ashby, Arbeitnow] --> F[Signed-in feed, AI and public page]
  B[Adzuna, Remotive] --> P[Public page only]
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

## Open points for you
- Greenhouse, Lever and Ashby publish these APIs for careers pages. Their API docs state no limit on third-party reading, but also give no explicit permission. If a company objects, remove its line from `companies.yaml`.
- Adzuna needs a free key. Until one is set, the source stays off.
