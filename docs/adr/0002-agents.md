# ADR 2: LangGraph inside the API, with proposals

**Status:** accepted, 2027-01-01

**Context.** AI work has several steps, can fail partway, and must never change data on its own. There is no free worker to run it on.

**Decision.** One LangGraph graph per agent, run in the API process and checkpointed to Postgres. An agent that wants a change writes an `agent_proposals` row and stops at `interrupt()`. Only the approval endpoint applies it, once.

**Consequences**
- A restart loses no finished step. Startup resumes or fails stale runs.
- Each run is limited to 6 steps, 5 model calls and 90 seconds.

**Rejected:** plain function calls (no resume or approval pause), Celery (needs a worker and a broker).
