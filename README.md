# JobPilot

JobPilot finds jobs from official job APIs, tracks your applications, and uses AI to help you prepare. You approve every change AI suggests.

> The project is being built in phases. `docs/PROGRESS.md` says what works today.

## Run it locally

You need Docker, [Node.js 22.12 or newer](https://nodejs.org), [pnpm](https://pnpm.io/installation) and [uv](https://docs.astral.sh/uv/getting-started/installation/). On Windows, Docker may be installed inside WSL.

1. `git clone https://github.com/Parthdarji25/my-job-search.git`
2. `cd my-job-search`
3. `pnpm install`
4. `node scripts/task.mjs dev`

The API answers at <http://127.0.0.1:8100/api/health/ready>, and its documentation is at <http://127.0.0.1:8100/api/docs>. No keys are needed: features that need one stay off.

## Commands

| Command | What it does |
|---|---|
| `make dev` | Start the database, apply migrations and start the servers |
| `make check` | Lint, types, unit and integration tests |
| `make e2e` | Browser tests on a desktop and a phone screen |
| `make evals` | Run the AI agents with stored answers and write their scores |
| `make learn` | Build the learning site and check its links |

No `make`? Use `node scripts/task.mjs dev` and so on. They are the same commands.

To run only some API tests, name the file: `node scripts/task.mjs test tests/unit/test_guardrails.py`.

## Find your way

| Read | For |
|---|---|
| [docs/architecture.md](docs/architecture.md) | The parts and how they fit together |
| [docs/services.md](docs/services.md) | What each service does |
| [docs/job-sources.md](docs/job-sources.md) | Where jobs come from and what is allowed |
| [docs/agents.md](docs/agents.md) | What each AI agent does, and how it is checked |
| [docs/ai-providers.md](docs/ai-providers.md) | Which AI models see which data |
| [docs/edge-cases.md](docs/edge-cases.md) | Every awkward situation and the test for it |

## Limits

JobPilot is **non-commercial**. Vercel Hobby and the Arbeitnow API both require that.
