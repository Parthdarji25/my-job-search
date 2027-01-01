# One-shot run: build all phases, 0 to 10, without stopping

Read `job-tracker-claude-code-prompt.md` (Phases 0 to 5) and `job-tracker-part-2-advanced-skills.md` (Phases 6 to 10). Build all of it, in order, in one continuous run. This file replaces both prompts' stop, approval and push rules. Every other rule, limit and acceptance criterion still applies.

## First step
Add the "Rules for the run" below to the end of the existing `CLAUDE.md`, and create `docs/PROGRESS.md` with every phase and its checks.

Create `docs/COVERAGE.md`: one row for EVERY feature, screen, service, edge case, agent, document, skill, lab, lesson and acceptance criterion in both prompts. Columns: ID, requirement, phase, status, evidence (file and test or screenshot). Go through both files section by section, then a second time to catch misses. Statuses are only: not started, done, partial, not verified live, blocked. "Done" requires evidence.

All three files must survive context compaction. Re-read them at the start of each phase.

## Rules for the run
- I approve the Phase 0 plan, the screen designs and each next phase in advance. Do not wait for "continue".
- Make sensible choices yourself and record each in `docs/DECISIONS.md` with a one-line reason. For designs, take the screenshots, review them against the design section, fix problems and go on.
- Dependencies in the stack are approved. For anything else, prefer what is already installed. If one is truly needed, it must be free, maintained and recorded in `docs/DECISIONS.md`.
- You may change the schema through migrations, because only test data exists.
- Backend and AI structure are the top priority. In each phase, build and test the API, services and agents before the screens. If usage runs low, finish those first. Nothing is dropped.
- The app comes first. Start Phase 6 only when every Phase 0 to 5 row is done, not verified live, or recorded as blocked.
- Before closing a phase, compare its `docs/COVERAGE.md` rows with the code. Finish missing rows before moving on. NEVER shorten, merge or drop a requirement to finish faster.
- Use subagents only for independent work, such as separate labs or lessons, at most 3 at once. Review their work and run the checks yourself.

## Design
Follow the Design section in full, including "Complete product" and "Design review". Build and refine the design system, board, Add form and `/jobs` first, until they score at least 4 on every point, then build the other screens from them. Repeat the full review in Phase 5, and for every new screen in Phases 6 and 7. Working but plain screens do not count as done.

## Labs (Phases 8 to 10)
- Build every lab in the listed order, one at a time. Run its tests, clean it up, commit and go to the next.
- Check free memory and disk first. If a lab needs over 4 GB of free RAM, a download over 2 GB, or a GPU, build the lightest version that runs here. Put the full version in a notebook or instructions, and mark the unrun part "not verified live".
- Report only numbers you measured.
- Work that needs me, such as hand-labelling 20 answers or running a cloud GPU notebook, goes in `docs/TODO-HUMAN.md` with everything prepared.

## Commit and push
- Work on `main`. Commit in small, working steps with clear messages such as `feat(tracker): add manual application form`.
- At the end of each phase: run all checks, fix failures, scan staged files and history for secrets, update `docs/PROGRESS.md`, commit, tag `phase-N`, then push `main` and the tag to `origin`.
- Push a phase only when its checks pass. Then look at the GitHub Actions result and fix any failure before the next phase.
- NEVER force push, rewrite pushed history, commit `.env`, or weaken, skip or delete a test to make it pass.
- If `origin` is missing or a push is rejected, keep committing locally, note it in `docs/PROGRESS.md` and continue.

## Missing keys or accounts
- Do not stop. Build and test against recorded fixtures and fake providers, and use the local Docker database.
- Record the skipped live check in `docs/TODO-HUMAN.md` with the exact steps and variable names. Mark it "not verified live". NEVER report it as passed.

## When something keeps failing
Try up to 3 different fixes. Then record the error and attempts in `docs/BLOCKERS.md`, leave the feature off behind a flag, and continue with work that does not depend on it. A phase with a blocker is marked "partial", never "done". Push it only if the rest of the checks pass.

## Stop only for these
- A secret was committed or pushed
- The next step would cost money, deploy, create a cloud resource, or touch files outside this folder
- The foundation (database, sign-in or test setup) cannot work, so later phases would be built on something broken

## If the run is interrupted
Read `CLAUDE.md`, `docs/PROGRESS.md` and `git log`, run the checks, and continue from the first unfinished item. Do not redo finished work. A full context window or a usage limit is an interruption, not a reason to cut scope.

## Finish
Go through `docs/COVERAGE.md` once more against both prompts and finish any gap. Run every acceptance criterion from both prompts and write `docs/FINAL-REPORT.md` with: coverage totals by status, each criterion and its result with evidence, what is partial or not verified live, decisions made, the ordered list of things I must do to deploy, and links to the lessons. Commit, push and give me a short summary.

Start now and continue until the final report is pushed.
