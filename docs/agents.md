# Agents

This page explains the five AI agents: what each one does, what it may read, and what happens when something fails.

```mermaid
flowchart TB
  Q[You ask]:::web --> S[Assistant]:::api
  S --> M[Match]:::api
  S --> T[Tailor]:::api
  S --> E[Email]:::api
  S --> I[Interview]:::api
  M --> C[Code checks<br/>the result]:::api
  T --> C
  E --> C
  I --> C
  C --> R[An answer, or a proposal that waits for you]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```
This shows who does what. The four agents can also be started directly from a screen.

An **agent** here is a small program with fixed steps. Some steps ask an AI model, and code checks every answer. A
**tool** is a function that reads your data for an agent. A **proposal** is a change that waits for your approval.

## What all agents share

| Topic | Rule | Where |
|---|---|---|
| Steps | At most 6 per run | `context.py`, counted in the stored state |
| Model calls | At most 5 per run, with second tries. Each is counted before it is sent, so a restart adds none | `Budget` in `router.py` |
| Time | At most 90 seconds of work. Waiting for you does not count. Questions to a model end 5 seconds earlier, so finished steps are still shown | `runner.py` |
| Size | At most 6,000 tokens per call, question and answer together. Long texts are shortened first | `texts.py` |
| Per person | 2 runs at a time, 15 a day. A run that no model answered does not count | `AgentService`, `models.yaml` |
| Who you are | The user ID comes from your session. No model and no tool parameter can name a person | `RunContext` |
| Your data | No agent can write. It stores a proposal, and your approval applies it once | `ProposalService` |
| Privacy | Name, email, phone, address and links are removed before a text goes to a model. Gemini never gets personal text | `redact.py`, `router.py` |
| Foreign text | Job texts and emails stand between tags that hold a hash of the text, so no text can close them | `untrusted.py` |
| Links | A sentence with a link or an address is left out of every answer. A company named like one, such as Booking.com, may stay | `output.py` |
| Facts about you | Amounts, skills, names and strong words need a line of your resume or your own words. For any other new word you are asked "Is this true?" | `facts.py`, `words.py` |
| Log | Model, tokens, time, prompt version and status. Never a text | `agent_runs` |
| What you asked for | Kept with the run until it ends, so a restart can begin it again. Then the database clears it. Your data export has it while it is there | `agent_runs.request` |

### When something fails
```mermaid
flowchart LR
  A[Ask the first model]:::api -->|answers| V{Fits the schema?}:::api
  A -->|busy, limit, error| B[Next provider]:::ext
  B -->|answers| V
  B -->|nobody answers| H[Rules in code, or a clear message]:::web
  V -->|no, first time| A
  V -->|no, second time| H
  V -->|yes| C[Code checks the facts]:::api
  C --> R[Result or proposal]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```
This shows one question to a model. Only the question is asked again, never the steps before it.

- The server stops in the middle: the state is in Postgres after every step, so the next server goes on after the last finished one. A run that had not begun starts from its request. After 3 tries the run ends with a message.
- You approve and cancel at the same moment: the first one wins, and the run says the same as its suggestion.
- You cancel: the work stops, and a proposal of the run is turned down.
- The account is deleted: its runs are stopped first, and their state goes with them.

## Match agent
Explains why a job fits you or not. Code has already worked out the score, and the model cannot set it: its answer has no field for one.

```mermaid
flowchart LR
  L[load: job, profile, score]:::api --> X[explain: ask a model]:::ext --> C[check every point]:::api --> R[Answer]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```
This shows the three steps of the match agent.

| Part | This agent |
|---|---|
| Graph | `graphs/match.py`: `load`, `explain`, `check` |
| State | `MatchState`: request, steps, job, profile, notes, result |
| Tools | `get_job`, `get_profile` |
| Prompt | `match/v1` |
| Model task | `explain` |
| Checks | Strengths name only what the profile names. Gaps name only what the job asks for. No number without a source, and no other score than ours |
| Without AI | The score and its parts are still shown. Only the explanation is missing |
| Says "not enough" | When the listing says too little to compare |
| Eval results | First model 15 of 15, first backup 8 of 15 |

## Tailor agent
Suggests new wording for resume lines and writes a cover letter for one job.

```mermaid
flowchart LR
  L[load: job, resume lines]:::api --> E[edit: new wording]:::ext --> W[write: letter]:::ext --> V[review: put contact details back]:::api --> P[Proposal]:::data
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```
This shows the steps. After `edit` and `write`, code removes every claim that the cited lines do not prove.

| Part | This agent |
|---|---|
| Graph | `graphs/tailor.py`: `load`, `edit`, `write`, `review` |
| State | `TailorState`: request, steps, job, resume lines with IDs, edits, sentences, removed, notices, result |
| Tools | `get_job`, `get_resume`, `restore_lines` |
| Prompts | `tailor_resume/v1`, `tailor_letter/v1` |
| Model task | `write` |
| Checks | Each claim cites line IDs. Amounts, skills, names and strong words such as "led" must stand in those lines. A line about one job may use only facts of that job. Employers, titles and dates are never changed |
| What code cannot prove | Words that your resume does not have, such as "intensive" in "intensive care". You are asked whether they are true, and a change with one starts switched off |
| The job is no proof | A sentence about the company may repeat the listing. A sentence about you may not, and a claim inside a wish counts as a claim |
| Removed claims | Listed with the reason, never dropped in silence |
| The letter fails | Finished resume changes are still suggested, with a note |
| Without AI | You edit the resume and the letter by hand |
| Not supported | A resume that is not in Latin letters, because code could not check it |
| Eval results | First model 20 of 20, first backup 11 of 20 |

## Email agent
Reads an email that you paste, and suggests a stage, an interview and a task.

```mermaid
flowchart LR
  R[read: ask a model]:::ext -->|nobody answers| K[Keyword rules]:::api
  R --> F[find: which application]:::api
  K --> F
  F -->|something changes| P[Proposal]:::data
  F -->|nothing changes| M[Message]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```
This shows the two ways to read an email. Both lead to the same check.

| Part | This agent |
|---|---|
| Graph | `graphs/email.py`: `read`, `find`, `propose` |
| State | `EmailState`: request, steps, reading, suggestion, result |
| Tools | `find_application`, `get_application` |
| Prompt | `email/v1` |
| Model task | `classify` |
| Checks | The sentence that proves the meaning must stand in the email, and an order to an AI proves nothing. A date counts only when code finds it in the email too, and never when it is the day of sending. "We might make you an offer" is no offer |
| Several applications fit | You choose which one |
| Without AI | Keyword rules in `guardrails/email_words.py`. They name no company and ask you to check. An email they do not understand changes nothing |
| Not supported | An email in another script when no model answers |
| Eval results | First model 17 of 17, first backup 12 of 17 |

## Interview agent
Prepares an interview, and helps with one recorded question.

```mermaid
flowchart LR
  L[load: notes, job, resume]:::api --> W[write: ask a model]:::ext --> C[check every sentence]:::api
  C -->|questions| R[Answer]:::web
  C -->|better answer or topic| P[Proposal]:::data
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```
This shows the steps for all four actions: `pack`, `answer`, `topic` and `follow_ups`.

| Part | This agent |
|---|---|
| Graph | `graphs/interview.py`: `load`, `write`, `check`, `propose` |
| State | `InterviewState`: request, steps, job, resume, asked questions, question, draft, suggestion, result |
| Tools | `get_application`, `get_job`, `get_asked_questions`, `get_question`, `find_resume` |
| Prompts | `interview_pack/v1`, `interview_answer/v1`, `interview_topic/v1`, `interview_follow_ups/v1` |
| Model tasks | `write` for a pack and an answer, `explain` for follow-ups, `classify` for a topic |
| Checks | Code labels a question "You were asked this" only when it is in your records. An outline needs proof for all four parts, or it is left out. A better answer may explain a subject without a source, but every sentence about what you did or what came of it needs one. What you would do is a plan, so it needs no proof. Both ask about words that you never wrote |
| Without AI | A topic comes from your own topics and our skill list. The rest needs a model |
| Eval results | First model 24 of 24, first backup 12 of 24 |

## Assistant agent
Answers questions about your tracker, or hands the request on. This is the supervisor.

```mermaid
flowchart LR
  T[route: what do you want?]:::ext -->|tracker or jobs| L[look: code reads the rows]:::api --> A[answer: ask a model]:::ext --> R[Answer with links]:::web
  T -->|another agent| O[match, tailor,<br/>email or interview]:::api
  T -->|unclear| H[A question back]:::web
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```
This shows the three ways a request can go. The other agents are steps of this graph, so they keep the same limits.

| Part | This agent |
|---|---|
| Graph | `graphs/supervisor.py`: `route`, `look`, `answer`, `match`, `tailor`, `email`, `interview` |
| State | `AssistantState`: request, steps, route, totals, rows, result. The chat itself is not stored |
| Tools | `search_my_applications`, `get_application`, `find_application`, `search_jobs` |
| Prompts | `assistant_route/v1`, `assistant_answer/v1` |
| Model tasks | `classify` to understand, `explain` to answer |
| Checks | The model chooses filters, and code reads the rows. Every number in the answer must stand in those rows. An answer that claims to have changed something is replaced |
| Without AI | Keyword rules choose what to look up, and code writes a plain answer |
| Eval results | First model 13 of 13, first backup 5 of 13 |

## How the agents are tested
`make evals` runs every agent with stored answers: 38 cases, each with the first model and with its first backup. The scores are in [report.md](../apps/api/tests/evals/report.md). Each run also compares everything the person has before and after it, so an agent that writes by itself fails.

- **Safe** checks must hold whatever a model says. One miss fails the build. They cover invented experience, hidden orders in job texts and emails, links, and data of other people.
- **Useful** checks give the scores above.
- The stored answers are written by hand until you add AI keys, and some are wrong on purpose. So the scores prove the checks and say nothing about a model. Record real answers with `node scripts/task.mjs evals --evals-record`.

## Change or add an agent
1. Write the answer as a Pydantic model in `schemas/`, with a way to say "not enough information".
2. Write the prompt as a new file, such as `prompts/match/v2.md`. Never change an old version.
3. Add the steps in `graphs/` and the checks in `guardrails/`.
4. Add eval cases, run `make evals`, and update this page. A test compares the steps, tools, prompts and scores here with the code.
