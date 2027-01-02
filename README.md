# JobPilot

JobPilot finds jobs from official job APIs, tracks your applications, and uses AI to help you prepare. You approve every change that AI suggests.

![The board of a made-up person, with applications in columns from Saved to Offer](apps/web/public/product/board-wide-light.webp)

It runs on free plans. The server is FastAPI with LangGraph and Postgres, the web app is Next.js, and a [learning site](apps/learn) in Astro explains every skill behind it.

## Try it on your computer

You need [Docker](https://docs.docker.com/get-started/get-docker/), [Node.js 22.12 or newer](https://nodejs.org), [pnpm](https://pnpm.io/installation) and [uv](https://docs.astral.sh/uv/getting-started/installation/). On Windows, Docker may be installed inside WSL.

1. `git clone https://github.com/Parthdarji25/my-job-search.git`
2. `cd my-job-search`
3. `pnpm install`
4. `node scripts/task.mjs demo`
5. When both servers are ready, open <http://localhost:3100/sign-in> and sign in as `demo@example.com`.

The demo needs no account and no key. Its person, jobs and AI answers are made up, and every start begins with the same data. The [user guide](docs/user-guide.md) leads you through the screens.

## Use it for your own search

`node scripts/task.mjs dev` starts JobPilot with an empty database that keeps what you save. Keys go into a file named `.env` in this folder, one `NAME=value` on each line. Git ignores that file.

| To | Do this |
|---|---|
| Sign in | Write `TEST_SIGN_IN_ENABLED=true`. This works on your own computer only. For a Google or GitHub button, follow [step 5](docs/deployment.md#5-sign-in-google-or-github) with `http://localhost:3100` as the address |
| Get real jobs | Run `uv run python -m app.jobs.ingest` in the folder `apps/api`. It needs no key |
| Use AI | Create free keys: [step 6](docs/deployment.md#6-ai-groq-cloudflare-and-gemini). Without them, everything else works |
| Put it online | Follow the [deployment guide](docs/deployment.md) |

## Commands

| Command | What it does |
|---|---|
| `make demo` | Start everything with a made-up person. Nothing is kept |
| `make dev` | Start everything for your own use |
| `make check` | Lint, types, unit and integration tests |
| `make e2e` | Browser tests on a desktop and a phone screen, then a backup and its restore |
| `make evals` | Run the AI agents with stored answers and write their scores |
| `make image` | Build the image of the API and run it within 512 MB of memory |
| `make pictures` | Take the pictures of the start page and the user guide again |
| `make learn` | Build the learning site and check its pages and links |

No `make`? Use `node scripts/task.mjs check` and so on. They are the same commands.

To run only some API tests, name the file: `node scripts/task.mjs test tests/unit/test_guardrails.py`. To read the learning site on your computer, run `pnpm --filter @jobpilot/learn dev` and open <http://localhost:4321>.

## Find your way

| Read | For |
|---|---|
| [User guide](docs/user-guide.md) | What you can do, screen by screen |
| [Architecture](docs/architecture.md) | The parts and how they fit together |
| [Services](docs/services.md) | What each service does |
| [API](docs/api.md) | Every address of the server. With `make dev` you can also try them at <http://127.0.0.1:8100/api/docs> |
| [Agents](docs/agents.md) | What each AI agent does, and how it is checked |
| [AI providers](docs/ai-providers.md) | Which AI models see which data |
| [Job sources](docs/job-sources.md) | Where jobs come from and what is allowed |
| [Edge cases](docs/edge-cases.md) | Every awkward situation and the test for it |
| [All documentation](docs/README.md) | Everything else |

## Limits

JobPilot is **non-commercial**. Vercel Hobby and the Arbeitnow API both require that.
