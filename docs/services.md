# Services

This page lists each service, what it owns and which errors it raises. Services hold the rules; routers only call them.

```mermaid
flowchart LR
  R[Router] --> S[Service] --> P[Repository] --> D[(Postgres)]
  S -->|domain error| E[One error handler] --> J[JSON error]
```

The diagram shows one call. Services never import FastAPI.

## AuthService
Owns sign-in identities and sessions. File: `apps/api/app/services/auth.py`. Uses `UserRepository` and `SessionRepository`.

| Method | Purpose | Errors |
|---|---|---|
| `sign_in` | Sign in with a verified identity, or connect it to the signed-in account | `account_link_required`, `conflict`, `not_found` |
| `authenticate` | Turn a cookie value into a user | `not_signed_in` |
| `connected_providers` | List connected sign-in methods | none |
| `sign_out` | End one session | none |
| `sign_out_everywhere` | End all of the user's sessions | none |

## ReminderService
Owns tasks and follow-ups. File: `apps/api/app/services/reminders.py`. Uses `TaskRepository`.

| Method | Purpose | Errors |
|---|---|---|
| `create_task` | Add a task, optionally for an application | `not_found` |
| `list_tasks` | One page of tasks, newest first | `invalid_input` |
| `get_task` | One task | `not_found` |
| `update_task` | Change the sent fields; completing twice keeps the first time | `not_found` |
| `delete_task` | Delete a task | `not_found` |
