# ADR 2: LangGraph inside the API, with proposals

This decision says how AI work runs, and why it can never change your data on its own.

```mermaid
flowchart LR
  A[Agent, inside<br/>the API]:::api --> P[Proposal]:::data --> Y{You approve?}:::web
  Y -->|yes| S[Saved once]:::data
  Y -->|no| N[Nothing changes]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
```

The diagram shows that every change passes you.

**Status:** accepted, 2027-01-01

<!-- region: decision -->
**Context.** AI work has several steps, can fail partway, and must never change data on its own. There is no free worker to run it on.

**Decision.** One LangGraph graph per agent, run in the API process and checkpointed to Postgres. An agent that wants a change writes an `agent_proposals` row and stops at `interrupt()`. Only the approval endpoint applies it, once.

**Consequences**
- A restart loses no finished step. Startup resumes or fails stale runs.
- Each run is limited to 6 steps, 5 model calls and 90 seconds.
<!-- endregion: decision -->

**Rejected:** plain function calls (no resume or approval pause), Celery (needs a worker and a broker).
