---
name: release-check
description: Check that a phase is finished, then commit, tag and push it. Use at the end of every phase and before any deployment.
---

# Close a phase
1. Run `make check`, `make e2e` and, if AI code changed, `make evals`. Read the output.
2. Run migrations up, down, up on a clean database.
3. Compare each `docs/COVERAGE.md` row for this phase with the code. "Done" needs evidence.
4. Compare `.env.example` with the variables the code reads.
5. Build the API image and check it stays within 512 MB. Build the learning site.
6. Run the reviewers that `CLAUDE.md` lists for this phase. Fix every high finding, then run the checks again.
7. Update `docs/PROGRESS.md`: done, partial, not verified live, next step.
8. Check `git status` and the staged changes for secrets and stray files.
9. Commit, tag `phase-N` and push if the current run allows it. Never force push.
10. Read the GitHub Actions result and fix failures before the next phase.

Report: what was built, checks with results, what is partial or unverified, what the user can now explain, what the user must do.
