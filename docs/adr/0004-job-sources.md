# ADR 4: Official job APIs only, with a public_only flag

**Status:** accepted, 2027-01-01

**Context.** Some sources restrict showing their jobs behind a login or passing them on.

**Decision.** One adapter per official API. A `public_only` flag in the source registry is enforced in the repository queries for feeds, AI and statistics, not in the screens.

**Consequences**
- A new screen cannot leak restricted jobs by forgetting a filter.
- Large job sites are missing. Users paste the job text instead.

**Rejected:** scraping, which breaks site terms and breaks often.
