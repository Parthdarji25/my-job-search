# ADR 4: Official job APIs only, with a public_only flag

This decision says which job sites we read, and how their rules are kept.

```mermaid
flowchart LR
  O[Official<br/>job APIs]:::ext --> A[One adapter<br/>for each]:::api --> Q{Only for<br/>public pages?}:::api
  Q -->|yes| P[Public page]:::web
  Q -->|no| F[Public page, your<br/>feed and AI]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```

The diagram shows that the rule of a source is applied once, for all screens.

**Status:** accepted, 2027-01-01

**Context.** Some sources restrict showing their jobs behind a login or passing them on.

**Decision.** One adapter per official API. A `public_only` flag in the source registry is enforced in the repository queries for feeds, AI and statistics, not in the screens.

**Consequences**
- A new screen cannot leak restricted jobs by forgetting a filter.
- Large job sites are missing. Users paste the job text instead.

**Rejected:** scraping, which breaks site terms and breaks often.
