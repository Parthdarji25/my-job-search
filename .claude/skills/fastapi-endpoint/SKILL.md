---
name: fastapi-endpoint
description: Add or change a FastAPI endpoint in apps/api, including its schema, service, repository and tests. Use for any new route or changed request or response.
---

# Add an endpoint
1. **Schema:** request and response models in `schemas/`. Forbid unknown fields. Never accept `user_id`.
2. **Repository:** SQL only. Every user-owned query takes `user_id` and filters on it.
3. **Service:** rules, transaction and typed domain errors. No FastAPI imports. Docstring states purpose, rules and errors.
4. **Router:** validate, call one service, return the response model. Add rate limits for auth, AI and upload routes.
5. **Writes:** creates accept an idempotency key. Updates check `version` and return 409 on conflict.
6. **Lists:** cursor pagination with a maximum page size.

## Tests, all required
- Success, invalid input, signed out (401), another user's resource (404)
- Conflict or duplicate request, where it applies
- Matching rows of the edge case table

## Finish
Run `make check`, regenerate the typed web client, update `docs/api.md` and `docs/services.md`, then set the coverage row with its test name.
