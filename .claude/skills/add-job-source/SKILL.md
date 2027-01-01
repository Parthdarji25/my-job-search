---
name: add-job-source
description: Add or change a job source adapter (Greenhouse, Lever, Ashby, Arbeitnow, Adzuna, Remotive or a new one). Use for any job fetching or ingestion work.
---

# Add a job source
1. **Terms first.** Read the current terms. Record the URL, date and your reading in `docs/job-sources.md`. If our use is not clearly allowed, leave it disabled and say so.
2. Use only an official API or feed. No HTML scraping, no login, no bot evasion.
3. Write `fetch()` and `normalize()` in `sources/`. Set `enabled`, `requires_key`, `attribution`, `public_only` and `min_interval`. Add the host to the allowlist.
4. Save a small real response as a test fixture, with personal data removed.
5. Missing salary, location or date stays empty. Never guess.
6. Sanitize HTML and strip tracking parameters from links.

## Tests, all required
- Normal response, missing fields, changed format
- 429 and 5xx with backoff; one failing source does not stop the others
- An empty response closes no jobs
- A second run creates no duplicates
- `public_only` jobs stay out of signed-in feeds, AI input and statistics

Finish with one live run. Report the counts, or mark it "not verified live".
