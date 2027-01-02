# Documentation

This page helps you find the right page for your question.

```mermaid
flowchart LR
  U[You use the app]:::web --> G[User guide]:::data
  C[You change code]:::web --> A[Architecture]:::data --> S[Services, API,<br/>Agents, Design]:::data
  O[You put it online]:::web --> D[Deployment]:::data --> R[Runbook]:::data
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
```

The diagram shows where to begin. To set the project up on your computer, read the [README](../README.md).

## Every page

| Page | What it answers |
|---|---|
| [User guide](user-guide.md) | How do I track applications, prepare for interviews and use AI? |
| [Architecture](architecture.md) | Which parts are there, and how do they work together? |
| [Agents](agents.md) | What may AI do, and what happens when it fails? |
| [AI providers](ai-providers.md) | Which AI model sees which data? |
| [Job sources](job-sources.md) | Where do jobs come from, and what is allowed? |
| [Services](services.md) | Which rule lives where, and which errors can happen? |
| [API](api.md) | Which addresses does the server have? |
| [Design](design.md) | Which colors, sizes and components do screens use? |
| [Edge cases](edge-cases.md) | What happens in awkward situations, and which test proves it? |
| [Deployment](deployment.md) | How do I put it online? |
| [Runbook](runbook.md) | What do I do when something breaks? |
| [Upgrade path](upgrade-path.md) | Which paid plan removes which limit? |

Four pages explain the big decisions: [hosting](adr/0001-hosting.md), [agents](adr/0002-agents.md), [privacy](adr/0003-llm-privacy.md) and [job sources](adr/0004-job-sources.md). Smaller ones, each with its reason, are in the [list of decisions](DECISIONS.md).

## Colors in the diagrams

| Color | Means |
|---|---|
| Blue | You, and what you see in the browser |
| Green | Our own code on the server |
| Gray | Stored data: database, files, documents |
| Orange | A service that belongs to someone else |

Every box also has a label, so you never need the color to understand a diagram.
