# JobPilot part 2: advanced full-stack and GenAI skills

## Objective
Add the skills the core app does not cover. Skills that improve the app go into the app. Skills that would add cost or needless complexity go into small, separate labs that run on my computer. Teach each one and document it on the learning site.

## Before you start
- Read `CLAUDE.md`, `docs/PROGRESS.md`, `docs/architecture.md` and `job-tracker-claude-code-prompt.md`. All of their rules still apply, including teaching mode, security, privacy and the stop after every phase.
- Confirm Phases 0 to 5 are complete by running `make check`. If it fails, report that and STOP.
- This file approves the dependencies named below, each only in the place stated. Ask before adding any other.

## Rules for this part
- The deployed app MUST stay at $0/month, and every existing test MUST keep passing.
- App features go behind a feature flag, off by default until their checks pass.
- Labs live in `labs/<name>/` with their own dependencies, README and `make run`, `make test` and `make clean` commands. The app NEVER imports from a lab, and labs NEVER use production data or keys. Use synthetic data.
- Each lab proves one idea in the smallest working form. Run one lab at a time. State its memory and disk needs before I start it. Offer a lighter option if it needs over 4 GB of RAM.
- NEVER create cloud resources or run `terraform apply`. Ask before any download over 2 GB.
- Check current docs, free limits and licences before using each tool. If a tool is no longer free, propose an alternative and STOP.

## Phase 6: GenAI features in the app
| Skill | Build |
|---|---|
| Streaming | Assistant replies stream over server-sent events, with a stop button and a fallback to polling |
| RAG and chunking | "Company research" answers from saved job descriptions and company text the user pastes. Chunk by heading, then by size. Every answer cites its chunks and says so when the sources do not contain the answer |
| Hybrid search | Combine pgvector and full-text results with reciprocal rank fusion |
| Long-term memory | User-approved preferences only, such as preferred roles. Users can view, edit and delete each one |
| MCP server | Local server exposing `search_my_applications`, `get_application` and `propose_update`. Uses scoped, revocable access tokens stored hashed. It can propose changes but never apply them |
| Tracing | Langfuse records steps, tokens, latency and prompt version. Mask resume, email and note content before sending |
| Evaluation | Ragas for retrieval and faithfulness, plus an LLM judge checked against at least 20 answers I label by hand. Run manually, not on every commit, to protect quota |
| Guardrails and red teaming | Input and output checks, plus 25 attacks covering injection, data leaks, tool misuse and fabricated experience |

Privacy: private notes, resumes and emails MUST NOT be embedded or sent to Gemini. Search them with Postgres full-text only. Exclude `public_only` jobs from RAG.

**Done when:** at least 30 RAG test questions are scored, including 8 with no answer in the sources; no red-team attack reads another user's data or applies a change; the app works with every new flag off.

## Phase 7: Full-stack features in the app
| Skill | Build |
|---|---|
| Zustand | Shared interface state only, such as the command menu and multi-select. Server data stays in TanStack Query |
| Storybook | Every shared component with its states, light and dark, and accessibility checks |
| Role-based access | `user` and `admin` roles. Admins see source health and ingestion runs, never users' applications. First admin is set by a CLI command |
| OpenTelemetry | Traces across API, database and agent steps, linked to the request ID |
| Load testing | k6 against local Docker only, never the free hosted services. Record a baseline and fix the slowest endpoint |

**Done when:** a normal user gets 404 on every admin route, and the load test report shows before and after numbers.

## Phase 8: Backend and data labs
| Lab | Shows | Compare with the app |
|---|---|---|
| `redis-celery` | Queue, retries, caching, scheduled tasks; RabbitMQ as an alternative broker | In-process runs and GitHub Actions |
| `kafka-events` | Application events, two consumers, replay, handling duplicates | The Postgres event table |
| `mongodb` | The same job data as documents, with indexes and an aggregation | The relational model |
| `graphql-websockets` | GraphQL query for the board, with query limits, and live updates over WebSockets | REST and polling |
| `grpc-microservices` | Matching split into its own gRPC service, with timeouts and a failure test | The single backend |
| `jwt-auth` | Short access tokens, refresh rotation, reuse detection, revocation | Server-side sessions |
| `redux` | The board with Redux Toolkit | Zustand and TanStack Query |

## Phase 9: DevOps labs
| Lab | Shows |
|---|---|
| `nginx` | Reverse proxy, local TLS, rate limits, compression |
| `prometheus-grafana` | Metrics, one dashboard, one alert that I can trigger |
| `kubernetes` | App on a local `kind` cluster with probes, limits, secrets, scaling and a rollback |
| `terraform-aws` | A small AWS design with least-privilege access. Run `fmt`, `validate` and a static security scan only. Include a cost estimate with sources and a teardown plan |

## Phase 10: AI model labs
| Lab | Shows |
|---|---|
| `local-llm` | Ollama with a small model behind the app's `AIProvider` interface; explain when vLLM is the better choice |
| `qdrant` | The same search as pgvector, comparing recall and speed; explain Pinecone as the hosted option |
| `reranking` | A small cross-encoder from Hugging Face, measured before and after |
| `crewai` | One existing agent flow rebuilt, compared with LangGraph on code size, control and tokens |
| `pytorch-basics` | A tiny classifier trained from scratch for recruiter email type |
| `lora-finetuning` | Fine-tune a small open model on synthetic data. Include a notebook for a free cloud GPU. Compare with the base model and with a good prompt on held-out data |

Publish results honestly, including when the simpler option wins.

## Learning site additions
- Every skill above gets a lesson using the existing template, plus a "Should you use this here?" section with a clear yes or no for this project.
- Add decision guides: REST vs GraphQL vs gRPC, sessions vs JWT, pgvector vs Qdrant vs Pinecone, Celery vs Kafka vs cron, prompt vs RAG vs fine-tuning, LangGraph vs CrewAI.
- Add two ordered learning paths, Full-stack developer and GenAI engineer, each ending in a mock interview page.
- Update `skills.yaml`. Labs are marked "In a lab", never "In the app".

## Acceptance criteria
- [ ] `make check` passes and the core app behaves the same with all new flags off
- [ ] Every lab starts from its README, passes its tests and cleans up after itself
- [ ] Every skill in this file has a lesson with code that was run
- [ ] Every comparison shows measured numbers and how to reproduce them
- [ ] The learning site builds, has no broken links and passes its accessibility checks

Start with Phase 6. STOP after each phase. In Phases 8 to 10, also STOP after each lab and ask which one I want next.
