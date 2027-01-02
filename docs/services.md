# Services

This page lists each service, what it owns and which errors it raises. Services hold the rules; routers only call them.

```mermaid
flowchart LR
  R[Router]:::api --> S[Service]:::api --> P[Repository]:::api --> D[(Postgres)]:::data
  S -->|domain error| E[One error handler]:::api --> J[JSON error]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
```

The diagram shows one call. Services never import FastAPI.

## AuthService
Owns sign-in identities and sessions. File: `apps/api/app/services/auth.py`. Uses `UserRepository`, `SessionRepository` and `IdempotencyRepository`.

| Method | Purpose | Errors |
|---|---|---|
| `sign_in` | Sign in with a verified identity, or connect it to the signed-in account | `account_link_required`, `conflict`, `not_found` |
| `authenticate` | Turn a cookie value into a user | `not_signed_in` |
| `connected_providers` | List connected sign-in methods | none |
| `sign_out` | End one session | none |
| `sign_out_everywhere` | End all of the user's sessions | none |
| `clean_up` | Delete sessions that ended, and what protects against double saves after 30 days | none |

## ApplicationService
Owns tracked applications: creating, editing, stages, duplicates, history and undo. File: `apps/api/app/services/applications.py`. Uses `ApplicationRepository`, `IdempotencyRepository`, `JobRepository`, `ResumeRepository` and `ProposalRepository`.

| Method | Purpose | Errors |
|---|---|---|
| `create` | Track a saved or already applied job | `invalid_input`, `duplicate`, `conflict`, `limit_reached` |
| `save_listing` | Track a public listing in one click; a second click finds the first record | `not_found`, `duplicate`, `limit_reached` |
| `notices` | Say what is worth knowing, such as an applied date before the posting date | none |
| `get` | One application | `not_found` |
| `update` | Change the sent fields when the version still matches | `not_found`, `version_conflict`, `invalid_input` |
| `change_stage` | Move to any stage and record it | `not_found`, `version_conflict`, `invalid_input` |
| `undo_stage` | Take back the latest move | `not_found`, `version_conflict`, `conflict` |
| `delete` | Hide an application, end the suggestions that wait for it, and say how many questions it holds | `not_found` |
| `restore` | Bring it back | `not_found` |
| `history` | One page of what happened, newest first | `not_found`, `invalid_input` |
| `mentioned_in` | The applications that a text, such as an email, is about | none |
| `stage_counts` | Number in each stage | none |
| `listing_closed` | Whether the source no longer lists the saved job | none |
| `list_page` | One page for the board and tables | `invalid_input` |

### Add an applied job
```mermaid
sequenceDiagram
  %% kinds: B web, S api, D data
  participant B as Browser
  participant S as Application<br/>Service
  participant D as Postgres
  B->>S: title, company, date, retry key
  S->>S: check date, link and salary
  S->>D: claim the retry key
  Note over S,D: a second request waits here and gets the same record
  S->>D: look for a duplicate
  S->>D: save private job, application and event
  S-->>B: saved application
```
This shows one save. All writes happen in one transaction.

### Move a stage
```mermaid
sequenceDiagram
  %% kinds: B web, S api, D data
  participant B as Browser
  participant S as Application<br/>Service
  participant D as Postgres
  B->>S: new stage and version 4
  S->>D: update where version is 4
  alt still version 4
    S->>D: add event
    S-->>B: version 5
  else another version
    S-->>B: 409, compare both versions
  end
```
This shows why two tabs cannot overwrite each other.

## InterviewService
Owns interview rounds, questions asked, the question bank and practice. File: `apps/api/app/services/interviews.py`. Uses `InterviewRepository` and `ApplicationRepository`.

| Method | Purpose | Errors |
|---|---|---|
| `add_round` | Add a round, stored in UTC with its timezone | `not_found` |
| `rounds` | One page of an application's rounds with questions | `not_found`, `invalid_input` |
| `update_round` | Change the sent fields | `not_found`, `invalid_input` |
| `delete_round` | Hide a round and say how many questions it holds | `not_found` |
| `restore_round` | Bring it back | `not_found` |
| `preview_questions` | Clean pasted text without saving | none |
| `add_questions` | Record questions under a round | `not_found` |
| `add_questions_without_round` | Use the round without a date, made if needed | `not_found` |
| `update_question` | Change the sent fields | `not_found` |
| `delete_question` | Hide a question | `not_found` |
| `restore_question` | Bring it back | `not_found` |
| `bank` | Search all questions | `invalid_input` |
| `asked_before` | Questions of one application, then others from the same company, for the Interview agent | `not_found` |
| `question` | One question with its application | `not_found` |
| `topics` | Topics in use | none |
| `similar` | Suggest possible repeats, never merge | `not_found` |
| `practice_next` | The next question, weak ones first | none |
| `practice` | Record an answer and plan its return | `not_found` |

### Record interview questions
```mermaid
sequenceDiagram
  %% kinds: B web, S api, D data
  participant B as Browser
  participant S as Interview<br/>Service
  participant D as Postgres
  B->>S: pasted text
  S-->>B: clean list, nothing saved
  B->>S: the list you approved
  opt no round chosen
    S->>D: find or make a round without a date
  end
  S->>D: save each question
  S-->>B: saved questions
```
This shows the two steps: preview first, then save.

## DetailService
Owns notes and contacts of an application. File: `apps/api/app/services/details.py`. Uses `DetailRepository` and `ApplicationRepository`.

| Method | Purpose | Errors |
|---|---|---|
| `add` | Add an entry | `not_found` |
| `list_page` | One page of entries, newest first | `not_found`, `invalid_input` |
| `update` | Replace an entry | `not_found` |
| `delete` | Delete an entry | `not_found` |

## ReminderService
Owns tasks, follow-ups, the Home page and the calendar feed. File: `apps/api/app/services/reminders.py`. Uses `TaskRepository`, `ReminderRepository`, `ProfileRepository` and `ApplicationRepository`.

| Method | Purpose | Errors |
|---|---|---|
| `create_task` | Add a task, optionally for an application | `not_found` |
| `list_tasks` | One page of tasks, newest first | `invalid_input` |
| `get_task` | One task | `not_found` |
| `update_task` | Change the sent fields; completing twice keeps the first time | `not_found` |
| `delete_task` | Delete a task | `not_found` |
| `home` | What needs attention today, in the user's timezone | none |
| `count_due` | How much is due for everyone, without any text, for `python -m app.jobs.reminders` | none |
| `calendar_enabled` | Whether a calendar link works | none |
| `new_calendar_token` | Make a private link and end the earlier one | none |
| `revoke_calendar` | End the link | none |
| `calendar` | Write the feed for a link | `not_found` |

## InsightsService
Owns the numbers of the Insights page. File: `apps/api/app/services/insights.py`. Uses `InsightsRepository` and `ApplicationRepository`. It reads only what the person recorded, never the table of listings, and it stores nothing.

| Method | Purpose | Errors |
|---|---|---|
| `overview` | Funnel, answers, days per stage, results by source and by resume, and topics of interview questions | none |

### How one application is counted
```mermaid
flowchart TB
  E[History of the stages]:::data --> U[Drop moves that were undone]:::api
  U --> B[Drop stages that a later move corrected]:::api
  B --> A[Put Applied on the day you gave]:::api
  A --> F[Furthest stage reached]:::api
  I[Interview rounds]:::data --> F
  F --> N[Funnel and results]:::web
  A --> T[Days between two known dates]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
```
This shows how the history of one application becomes numbers. A day that nobody recorded is left out, never guessed.

## ProfileService
Owns skills, target roles, preferences and timezone. File: `apps/api/app/services/profile.py`. Uses `ProfileRepository`.

| Method | Purpose | Errors |
|---|---|---|
| `get` | The user's profile | `not_found` |
| `update` | Change the sent fields | `not_found` |

## ImportExportService
Owns CSV import and export, and the full data export. File: `apps/api/app/services/import_export.py`. Uses `ApplicationRepository`, `AccountRepository` and `DetailRepository`.

| Method | Purpose | Errors |
|---|---|---|
| `preview` | Show what an import would do | `invalid_input` |
| `run` | Import valid rows, skip those already tracked | `invalid_input`, `limit_reached` |
| `export_csv` | Applications as a safe CSV | none |
| `export_all` | Every record the user owns, oldest first | none |

## AccountService
Owns account deletion. File: `apps/api/app/services/account.py`. Uses `AccountRepository`, `UserRepository`, `RunRepository` and the `AgentRunner`.

| Method | Purpose | Errors |
|---|---|---|
| `delete` | Stop the person's agents, then remove the account, everything it owns and company names only it used | `invalid_input`, `not_found` |

## ResumeService
Owns resumes: upload, reading, versions, and the copy without contact details that AI may see. File: `apps/api/app/services/resumes.py`. Uses `ResumeRepository`, `ProfileRepository` and `UserRepository`.

| Method | Purpose | Errors |
|---|---|---|
| `upload` | Read a PDF or Word file and keep a first version that waits to be checked | `invalid_input` (with the reason), `limit_reached` |
| `create` | Keep a resume that was typed in | `limit_reached` |
| `list_all` | Every resume, with its file name and number of applications | none |
| `get` | One resume with its lines and the skills the profile lacks | `not_found` |
| `update` | Save the checked lines, which also confirms them | `not_found`, `invalid_input` |
| `delete` | Delete a version, and the file when nothing else uses it | `not_found` |
| `file` | The uploaded file, for download | `not_found` |
| `choose` | The resume to work with: the named one or the newest confirmed one | `not_found`, `invalid_input` |
| `safe_lines` | The lines an AI provider may see: no name, email, phone or links | none |
| `safe_texts` | Other texts, such as an email or an answer, without contact details and without the person's name | none |
| `restored` | New wordings with the hidden details put back, next to the old lines | none |
| `signature` | The name to sign a letter with | none |
| `add_tailored` | A copy with approved changes. The first resume stays as it is | `invalid_input`, `limit_reached` |

### Upload a resume
```mermaid
sequenceDiagram
  %% kinds: B web, S api, R api, D data
  participant B as Browser
  participant S as Resume<br/>Service
  participant R as Reader process
  participant D as Postgres
  B->>S: file
  S->>S: size and type, by content
  S->>R: file, 15 seconds, no secrets
  R-->>S: lines, or the reason why not
  S->>S: sections, contact details apart, line IDs
  S->>D: file and unconfirmed version
  S-->>B: lines to check
```
This shows one upload. A file that hangs or breaks the reader stops only that process, never the server.

## JobService
Owns listings: public search, the signed-in feed, saved searches, and who may see which source. File: `apps/api/app/services/jobs.py`. Uses `JobRepository`, `SavedSearchRepository`, `ProfileRepository` and `MatchingService`.

| Method | Purpose | Errors |
|---|---|---|
| `search` | Search every open listing without login; names the filter to remove when nothing fits | `invalid_input` |
| `detail` | One public listing with every place it is listed | `not_found` |
| `feed` | Listings for a signed-in person, best match first | `invalid_input`, `not_found` |
| `feed_detail` | One listing with its score | `not_found` |
| `reading` | One job as an agent reads it: its text, and the score from code. Never a restricted source | `not_found`, `invalid_input` |
| `credits` | The sources and what their terms ask us to show | none |
| `sitemap` | Newest jobs that search engines may list | none |
| `saved_searches` | The user's searches with the number of new jobs | none |
| `save_search` | Keep a search, at most 20 | `conflict` |
| `update_search` | Rename it or change its filters | `not_found` |
| `open_search` | Mark its jobs as seen | `not_found` |
| `delete_search` | Delete it | `not_found` |

Sources marked `public_only` appear in `search` and `detail` only. The feed, saved searches and sitemap leave them out in the query itself.

## MatchingService
Owns the match score: the meaning of the texts, skill overlap, and the fit of title, level and place. File: `apps/api/app/services/matching.py`. It reads no database and calls no model. The weights are `MATCH_WEIGHT_MEANING`, `MATCH_WEIGHT_SKILLS` and `MATCH_WEIGHT_FIT`. `MATCH_MEANING_LOW` and `MATCH_MEANING_HIGH` are the similarities that count as 0 and as 100.

| Method | Purpose | Errors |
|---|---|---|
| `wishes` | Prepare a profile once for many jobs | none |
| `meaning` | Spread the similarity of two vectors over 0 to 1 | none |
| `score` | Compare one job with a profile; a part with nothing to compare is left out. No score for a profile without skills and roles | none |

## JobLinkService
Fills the Add form from a Greenhouse, Lever or Ashby link through their official API. It saves nothing. File: `apps/api/app/services/job_links.py`. Uses the adapters in `app/sources`.

| Method | Purpose | Errors |
|---|---|---|
| `read` | Read a supported link; any other link is never fetched | `not_found`, `unavailable` |

## VectorService
Owns vectors: which listings wait for one, making them, and how alike a profile and a listing are. File: `apps/api/app/services/vectors.py`. Uses `VectorRepository` and the `Embedder` of `app/ai`.

| Method | Purpose | Errors |
|---|---|---|
| `embed_jobs` | Give new and changed listings a vector until the free amount is used up | `conflict` when the model changed |
| `waiting` | Count the listings without a current vector | none |
| `replace_model` | Delete the vectors of another model, so all are made again | none |
| `of_profile` | The vector of roles, skills and headline, made when they change | none: without a model the score goes without it |
| `similarities` | How alike listings are to a vector | none |

## ExtractionService
Owns reading job text with AI: a text that a person pasted, and missing details of public listings. File: `apps/api/app/services/extraction.py`. Uses `EnrichmentRepository`, `AllowanceRepository` and `AIProvider`.

| Method | Purpose | Errors |
|---|---|---|
| `read_pasted` | Fill the Add form with what a pasted text states. Saves nothing | `ai_unavailable`, `ai_answer`, `ai_limit`, `ai_allowance`: the form still works by hand |
| `enrich` | Read listings whose details the rules could not find, and fill empty fields with what the text states | none: it stops and goes on next time |

## IngestionService
Owns fetching, checking, storing and closing listings, and the cleanup. File: `apps/api/app/services/ingestion.py`. Uses the adapters in `app/sources` and `IngestionRepository`. Run it in `apps/api` with `uv run python -m app.jobs.ingest` and `uv run python -m app.jobs.cleanup`.

| Method | Purpose | Errors |
|---|---|---|
| `run` | Read every active source; a failing one never stops the others | `ValueError` for an unknown source |
| `run_source` | Read one source and record the run | none, failures are written to `ingestion_runs` |
| `clean_up` | Delete old closed listings, removed applications, unused companies and old run records | none |

### Run ingestion
```mermaid
sequenceDiagram
  %% kinds: J ext, I api, A ext, D data
  participant J as GitHub<br/>Actions
  participant I as Ingestion<br/>Service
  participant A as Source API
  participant D as Postgres
  J->>I: run
  loop each source, then each board
    I->>A: read open jobs, with retries
    alt readable answer
      I->>D: add new jobs, update changed ones
      I->>D: count a miss for jobs not seen, close after 2
    else error, empty or unknown format
      I->>D: note the error, close nothing
    end
  end
  I->>D: write the counts of the run
```
This shows one run. Each board is stored on its own, so a broken one loses nothing else.

## AgentService
Owns runs of the agents: starting, limits, reading and cancelling them, and decisions about proposals. File: `apps/api/app/services/agents.py`. Uses `RunRepository`, `ProposalRepository`, `AllowanceRepository`, `ProposalService`, `AIProvider` and the `AgentRunner`. Each agent has its own page in [agents.md](agents.md).

| Method | Purpose | Errors |
|---|---|---|
| `start` | Check the target, the limits and the allowance, then start a run and return at once | `not_found`, `invalid_input`, `ai_unavailable`, `run_active`, `ai_allowance`, `conflict` |
| `get` | One run with its result or suggestion. A run whose process died goes on | `not_found` |
| `list_page` | Runs, newest first, also for one job, application or question | `invalid_input` |
| `cancel` | Stop a run and turn its suggestion down | `not_found` |
| `usage` | What is left of today's allowance, and when the AI services answer again | none |
| `list_proposals` | Suggestions, newest first | `invalid_input` |
| `approve` | Apply a suggestion through `ProposalService`, then let its run finish | see `ProposalService` |
| `reject` | Turn a suggestion down, then let its run finish | `not_found`, `proposal_closed` |

### Run an agent
```mermaid
sequenceDiagram
  %% kinds: B web, S api, R api, D data
  participant B as Browser
  participant S as Agent<br/>Service
  participant R as Agent<br/>Runner
  participant D as Postgres
  B->>S: start, with an idempotency key
  S->>D: check target and allowance, save the run
  S-->>B: 202 and the run ID
  S->>R: start
  loop each step
    R->>R: read through tools, or ask a model
    R->>D: step, calls, tokens, and the state to go on from
  end
  alt only an answer
    R->>D: result, state and request deleted
  else wants a change
    R->>D: proposal, then nothing in memory any more
  end
  B->>S: ask for the run every second
```
This shows one run. The run lives in Postgres, so a new process can go on after the last finished step.

## ProposalService
Owns suggestions of the agents: storing them, and applying what the person approved. File: `apps/api/app/services/proposals.py`. Uses `ProposalRepository`, `ApplicationRepository`, and on approval `ApplicationService`, `InterviewService`, `ReminderService` and `ResumeService`.

| Method | Purpose | Errors |
|---|---|---|
| `propose` | Store what a run suggests. A step that runs twice stores it once | `not_found` |
| `list_page` | Suggestions, newest first | `invalid_input` |
| `approve` | Save what the person approved, in one transaction and once | `not_found`, `proposal_closed`, `version_conflict`, `invalid_input` |
| `reject` | Turn a suggestion down | `not_found`, `proposal_closed` |
| `expire_old` | End suggestions that were open for 7 days, for `python -m app.jobs.cleanup` | none |

### Approve a proposal
```mermaid
sequenceDiagram
  %% kinds: B web, A api, P api, D data
  participant B as Browser
  participant A as Agent<br/>Service
  participant P as Proposal<br/>Service
  participant D as Postgres
  B->>A: approve, with the edited values and the version
  A->>P: approve
  P->>D: lock the proposal row
  alt already applied
    P-->>B: the same answer, nothing changes
  else no longer open
    P-->>B: 409 proposal_closed
  else open
    P->>D: one transaction: stage, interview, task, history "assistant"
    alt changed since
      D-->>P: nothing saved
      P-->>B: 409 version_conflict
    else
      P->>D: proposal applied, commit
      A->>D: the run goes on after the pause, and ends
      A-->>B: applied
    end
  end
```
This shows one approval. Two approvals at the same time wait for each other at the lock, so the change happens once. A proposal is no longer open when it expired, was rejected, or its application was deleted. "Changed since" means that the application has a newer version than the one the person saw.

## AIProvider
Owns model routing, the privacy rule, free amounts, fallbacks and the cache. It is not in `app/services` but in `apps/api/app/ai/router.py`, because the command line jobs use it too. Uses the clients in `app/ai/providers`, `Quotas` and `Cache`. The models, limits and terms are in [ai-providers.md](ai-providers.md).

| Method | Purpose | Errors |
|---|---|---|
| `ask` | Ask the first model that may see the data and has room left, and check its answer | `ai_unavailable`, `ai_answer`, `ai_limit` |
| `choices` | The models for a task that are set up and may see this data, best first | none |
| `ready` | Whether any model for a task is set up | none |
| `again_at` | When a task can be answered again | none |
| `room` | How many tokens of text fit beside the instructions | none |
