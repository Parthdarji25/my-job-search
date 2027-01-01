---
name: db-migration
description: Create or change a database table, column, index or constraint with Alembic in apps/api. Use for any SQLAlchemy model change.
---

# Change the schema
1. Change the model. Use a UUID key, UTC timestamps, explicit foreign key delete rules, and constraints for values the database can check.
2. Autogenerate the migration, then read every line. Autogenerate misses renames, vector and full-text indexes, and enum changes.
3. Add an index for each new filter, sort or foreign key that a real query uses.
4. Write a working downgrade.
5. On a table with data: add nullable, backfill, then make it required.
6. Run upgrade, downgrade, upgrade on a clean database and on one with seed data.
7. Migrations use the direct database URL, never the pooled one.

User-owned tables must also be added to data export and account deletion, with a test.

Finish with `make check` and an updated database diagram in `docs/architecture.md`.
