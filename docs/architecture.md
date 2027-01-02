# Architecture

This page shows the parts of JobPilot and how they work together.

Colors mean the same thing in every diagram: blue is the browser and web app, green is our API, grey is stored data, orange is an outside service.

## System overview
```mermaid
flowchart TB
  U[Browser]:::web --> W[Next.js on Vercel]:::web
  W -->|/api rewrite| A[FastAPI on Render]:::api
  A --> D[(Neon Postgres)]:::data
  A --> G[LangGraph agents]:::api
  G --> Q[AI providers]:::ext
  C[GitHub Actions]:::ext --> I[Ingestion]:::api
  I --> J[Job source APIs]:::ext
  I --> D
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```
This shows who talks to whom. The browser only ever talks to the web address, so the sign-in cookie is first-party.

## Layers inside the API
```mermaid
flowchart LR
  R[Routers]:::api --> S[Services]:::api
  S --> P[Repositories]:::api --> D[(Postgres)]:::data
  S --> G[Agents]:::api --> T[Tools]:::api --> S
  G --> AI[AI router]:::api
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
```
Calls go one way. Only repositories contain SQL. `tests/unit/test_import_rules.py` fails when a layer imports something it may not.

## Request journey
```mermaid
sequenceDiagram
  participant B as Browser
  participant M as Middleware
  participant R as Router
  participant S as Service
  participant D as Postgres
  B->>M: request with cookie
  M->>M: add request ID, check Origin on changes
  M->>R: allowed
  R->>S: session user and valid input
  S->>D: query filtered by user ID
  D-->>S: rows
  S-->>R: result or domain error
  R-->>B: JSON, or the one error shape
```
This follows one request. The user ID always comes from the session, never from the request.

## Sign-in
```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant P as Google or GitHub
  B->>A: start
  A-->>B: cookie with state and verifier, then redirect
  B->>P: approve
  P-->>B: redirect with code and state
  B->>A: code, state and cookie
  A->>A: compare state
  A->>P: code and verifier
  P-->>A: verified email
  A-->>B: session cookie, only its hash is stored
```
This shows OAuth with state and PKCE. The same email from a second provider is linked only after signing in with the first.

## Job fetching
```mermaid
sequenceDiagram
  participant C as Cron
  participant I as Ingestion
  participant S as Job source
  participant D as Postgres
  C->>I: every 6 hours
  loop each source on its own
    I->>S: fetch, with retry and backoff
    S-->>I: raw jobs
    I->>I: validate, normalize, sanitize, dedupe
    I->>D: insert or update
    I->>D: count misses, close after 2
  end
  I->>D: counts and errors per source
```
This shows one ingestion run. A failed or empty answer never closes jobs.

## Agents
```mermaid
flowchart LR
  M[Request]:::web --> S{Assistant}:::api
  S --> A[Match, Tailor, Email or Interview agent]:::api
  A --> V[Validate and fact check]:::api
  V -->|read only| R[Show result]:::web
  V -->|wants a change| H[Proposal waits for you]:::data
  H -->|approved| X[Apply once, record event]:::api
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
```
This shows that no agent changes your data. Only your approval does. Each agent has its own page in [agents.md](agents.md).

## Database: accounts and tracking
```mermaid
erDiagram
  users ||--|| profiles : has
  users ||--o{ oauth_accounts : "signs in with"
  users ||--o{ sessions : has
  users ||--o{ applications : tracks
  applications ||--o{ application_events : "history"
  applications ||--o{ interviews : has
  interviews ||--o{ interview_questions : records
  interview_questions ||--o{ question_practice : practised
```
This shows your own data. Tasks, notes and contacts also belong to an application. Every table here is deleted with the account.

## Database: jobs
```mermaid
erDiagram
  companies ||--o{ jobs : posts
  jobs ||--o| job_descriptions : has
  jobs ||--o| job_embeddings : has
  jobs |o--o{ applications : "saved as"
  users ||--o{ saved_searches : keeps
```
This shows shared job data. Descriptions and embeddings are separate because they are large and can be rebuilt.

## Database: resumes and AI
```mermaid
erDiagram
  users ||--o{ resumes : uploads
  resumes |o--o{ resume_versions : "read into"
  resume_versions |o--o{ applications : "used for"
  users ||--o| profile_embeddings : has
  users ||--o{ agent_runs : starts
  applications |o--o{ agent_runs : about
  agent_runs ||--o| agent_proposals : suggests
  agent_runs ||--o{ checkpoints : "remembers, until it ends"
```
This shows what the agents use. What you asked for, such as a pasted email, is stored in `agent_runs` and deleted with the checkpoints when the run ends. Four more tables belong to the free amounts: `ai_usage` and `ai_provider_state` count per model, `ai_user_usage` counts per person, and `ai_cache` keeps answers for 30 days.

## Deployment
```mermaid
flowchart LR
  G[GitHub]:::ext -->|every push| V[Vercel: web]:::web
  G -->|after all tests| R[Render: API image]:::api
  G -->|on a schedule| J[Job collection, backup]:::api
  V --> R
  R -->|pooled address| N[(Neon)]:::data
  J --> N
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```
This shows where each part runs. Before a new API starts, GitHub changes the tables over the direct address, because the pooled one shares connections between transactions. [Deployment](deployment.md) leads through the setup, and the [runbook](runbook.md) through problems.
