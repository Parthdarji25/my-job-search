# API

This page lists every address of the API. The program `app.jobs.api_docs` writes it from the code.

```mermaid
flowchart LR
  B[Browser]:::web -->|cookie| A["/api/..."]:::api
  A -->|2xx| D[Data]:::data
  A -->|4xx or 5xx| E[One error shape]:::api
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
```

The diagram shows that every failure looks the same:
`{"error": {"code", "message", "fields", "request_id"}}`.

- Everything except sign-in, health and the calendar link needs the session cookie. Without it the answer is 401.
- Another user's record answers 404.
- Changes must come from the JobPilot website, checked by the `Origin` header.
- Lists return `items` and `next_cursor`. Send `cursor` to get the next page.
- Creating an application accepts an `Idempotency-Key` header, so a retry does not create a second one.

## Health

| Method | Address | What it does |
|---|---|---|
| `GET` | `/api/health/live` | The process is up. Does not touch the database, so it never wakes Neon. |
| `GET` | `/api/health/ready` | The database answers. |
| `POST` | `/api/errors` | The web app says where it broke: the kind of error and the places in our code, without any text. |

## Auth

| Method | Address | What it does |
|---|---|---|
| `GET` | `/api/auth/options` | Options |
| `GET` | `/api/auth/me` | Me |
| `GET` | `/api/auth/visitor` | For pages that need no login. Being signed out is a normal answer here, not an error. |
| `GET` | `/api/auth/{provider}/start` | Start |
| `POST` | `/api/auth/{provider}/link` | Start connecting another sign-in method. A POST, so another website cannot trigger it. |
| `GET` | `/api/auth/{provider}/callback` | Callback |
| `POST` | `/api/auth/test` | Sign in without a provider, for automated tests. Production refuses to start with this enabled. |
| `POST` | `/api/auth/sign-out` | Sign Out |
| `POST` | `/api/auth/sign-out-everywhere` | Sign Out Everywhere |

## Applications

| Method | Address | What it does |
|---|---|---|
| `POST` | `/api/applications` | Create Application |
| `GET` | `/api/applications` | List Applications |
| `GET` | `/api/applications/counts` | Stage Counts |
| `GET` | `/api/applications/{application_id}` | Get Application |
| `PATCH` | `/api/applications/{application_id}` | Update Application |
| `DELETE` | `/api/applications/{application_id}` | Delete Application |
| `POST` | `/api/applications/{application_id}/stage` | Change Stage |
| `POST` | `/api/applications/{application_id}/stage/undo` | Undo Stage |
| `POST` | `/api/applications/{application_id}/restore` | Restore Application |
| `GET` | `/api/applications/{application_id}/events` | Application History |

## Interviews

| Method | Address | What it does |
|---|---|---|
| `POST` | `/api/applications/{application_id}/interviews` | Add Round |
| `GET` | `/api/applications/{application_id}/interviews` | List Rounds |
| `POST` | `/api/applications/{application_id}/questions` | Add Questions Without Round |
| `PATCH` | `/api/interviews/{interview_id}` | Update Round |
| `DELETE` | `/api/interviews/{interview_id}` | Delete Round |
| `POST` | `/api/interviews/{interview_id}/restore` | Restore Round |
| `POST` | `/api/interviews/{interview_id}/questions` | Add Questions |
| `POST` | `/api/questions/preview` | Preview Questions |
| `GET` | `/api/questions` | Question Bank |
| `GET` | `/api/questions/topics` | Question Topics |
| `GET` | `/api/questions/practice` | Practice Next |
| `PATCH` | `/api/questions/{question_id}` | Update Question |
| `DELETE` | `/api/questions/{question_id}` | Delete Question |
| `POST` | `/api/questions/{question_id}/restore` | Restore Question |
| `GET` | `/api/questions/{question_id}/similar` | Similar Questions |
| `POST` | `/api/questions/{question_id}/practice` | Practice |

## Notes and contacts

| Method | Address | What it does |
|---|---|---|
| `POST` | `/api/applications/{application_id}/notes` | Add Note |
| `GET` | `/api/applications/{application_id}/notes` | List Notes |
| `PUT` | `/api/notes/{note_id}` | Update Note |
| `DELETE` | `/api/notes/{note_id}` | Delete Note |
| `POST` | `/api/applications/{application_id}/contacts` | Add Contact |
| `GET` | `/api/applications/{application_id}/contacts` | List Contacts |
| `PUT` | `/api/contacts/{contact_id}` | Update Contact |
| `DELETE` | `/api/contacts/{contact_id}` | Delete Contact |

## Tasks

| Method | Address | What it does |
|---|---|---|
| `POST` | `/api/tasks` | Create Task |
| `GET` | `/api/tasks` | List Tasks |
| `GET` | `/api/tasks/{task_id}` | Get Task |
| `PATCH` | `/api/tasks/{task_id}` | Update Task |
| `DELETE` | `/api/tasks/{task_id}` | Delete Task |

## Account

| Method | Address | What it does |
|---|---|---|
| `GET` | `/api/home` | Home |
| `GET` | `/api/profile` | Get Profile |
| `PATCH` | `/api/profile` | Update Profile |
| `GET` | `/api/calendar` | Calendar Status |
| `POST` | `/api/calendar` | Return the private link once. Only its hash is kept, so it cannot be shown again. |
| `DELETE` | `/api/calendar` | Revoke Calendar |
| `GET` | `/api/calendar/{token}.ics` | Calendar apps cannot sign in, so the secret in the address is the key. |
| `POST` | `/api/import/preview` | Preview Import |
| `POST` | `/api/import` | Run Import |
| `GET` | `/api/export.csv` | Export Csv |
| `GET` | `/api/export.json` | Export Json |
| `DELETE` | `/api/account` | Delete Account |

## Jobs

| Method | Address | What it does |
|---|---|---|
| `GET` | `/api/jobs` | Search Jobs |
| `GET` | `/api/jobs/sources` | Job Sources |
| `GET` | `/api/jobs/sitemap` | Job Sitemap |
| `GET` | `/api/jobs/{job_id}` | Get Job |
| `POST` | `/api/jobs/{job_id}/save` | Save Job |
| `POST` | `/api/job-links` | Read Job Link |
| `POST` | `/api/job-text` | Read a pasted job text with AI, to fill the Add form. It saves nothing. |
| `GET` | `/api/feed` | Feed |
| `GET` | `/api/feed/{job_id}` | Feed Job |
| `GET` | `/api/saved-searches` | List Saved Searches |
| `POST` | `/api/saved-searches` | Create Saved Search |
| `PUT` | `/api/saved-searches/{search_id}` | Update Saved Search |
| `DELETE` | `/api/saved-searches/{search_id}` | Delete Saved Search |
| `POST` | `/api/saved-searches/{search_id}/seen` | Open Saved Search |

## Resumes

| Method | Address | What it does |
|---|---|---|
| `GET` | `/api/resumes` | List Resumes |
| `POST` | `/api/resumes` | Keep a resume that was typed in. |
| `POST` | `/api/resumes/upload` | Read a PDF or Word file. The result waits until the person has checked it. |
| `GET` | `/api/resumes/{resume_id}` | Get Resume |
| `PUT` | `/api/resumes/{resume_id}` | Save the checked lines, which also confirms them. |
| `DELETE` | `/api/resumes/{resume_id}` | Delete Resume |
| `GET` | `/api/resumes/{resume_id}/file` | The uploaded file, always as a download, so a browser never opens it as a page of this site. |

## Ai

| Method | Address | What it does |
|---|---|---|
| `POST` | `/api/agents/runs` | Start an agent. It works in the background, so ask for the run again until its status says that it ended. |
| `GET` | `/api/agents/runs` | List Runs |
| `GET` | `/api/agents/usage` | Ai Usage |
| `GET` | `/api/agents/runs/{run_id}` | Get Run |
| `POST` | `/api/agents/runs/{run_id}/cancel` | Cancel Run |
| `GET` | `/api/proposals` | List Proposals |
| `POST` | `/api/proposals/{proposal_id}/approve` | Apply a suggestion, as the person changed it. A second approval changes nothing and answers the same. |
| `POST` | `/api/proposals/{proposal_id}/reject` | Reject Proposal |

## Insights

| Method | Address | What it does |
|---|---|---|
| `GET` | `/api/insights` | Get Insights |
