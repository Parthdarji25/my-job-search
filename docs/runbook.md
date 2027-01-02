# Runbook

This page says what to do when something does not work, when a key must change, or when a part must move to another host.

```mermaid
flowchart TB
  A[Something is wrong]:::web --> B{Does the<br/>site open?}:::web
  B -->|no| V[Vercel:<br/>Deployments, Logs]:::web
  B -->|yes, without data| W{Still, after<br/>3 minutes?}:::api
  W -->|no| S[It slept.<br/>Nothing to do]:::api
  W -->|yes| R[Render:<br/>Logs, Deploys]:::api
  R -->|database| N[Neon:<br/>Monitoring]:::data
  B -->|yes, only AI is off| Q[Free amount<br/>used up]:::ext
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```

The diagram leads you to the host where the reason is written down.

| You see | Go to |
|---|---|
| "Waking the server" for a minute or two | [The first visit is slow](#the-first-visit-is-slow) |
| The server stays away | [The API does not answer](#the-api-does-not-answer) |
| "The free AI amount for today is used up" | [AI has stopped](#ai-has-stopped) |
| No new jobs | [The job collection fails](#the-job-collection-fails) |
| Lost or damaged data | [Bring the database back](#bring-the-database-back) |
| A bad new version | [Go back to the version before](#go-back-to-the-version-before) |
| A key was seen by someone else | [Change a key](#change-a-key) |

Every error message in the app has a request ID. Search for it in Render's **Logs** to find the line that belongs to it. Render keeps logs for 7 days.

## The first visit is slow

**You see** "Waking the server" and a counter.

**Why:** Render stops the API after 15 minutes without a visitor. To start it again takes one to two minutes: our own part was measured at 66 seconds with a tenth of a processor. Neon sleeps after 5 minutes too, but wakes much faster.

**Do this:** wait. The page repeats its requests for about three minutes and then shows **Try again**. Reading `/jobs` and job pages needs the API as well.

Do not use a service that calls your site every few minutes to keep it awake. It would use up the 750 free hours a month and Neon's computing time. To get rid of the wait, see the [upgrade path](upgrade-path.md).

## The API does not answer

Look at these places in this order.

1. Render, **Deploys**: did the newest one fail? The old version keeps running then. Open it to read why.
2. Render, **Logs**: the last lines before it stopped.

   | In the log | Reason and answer |
   |---|---|
   | `WEB_ORIGIN must use https`, `TRUSTED_PROXY_HOPS must be set` | The API refuses to start with such a value. Correct it under **Environment** |
   | `database_unavailable` on every request | Wrong `DATABASE_URL`, or Neon is off: see point 3 |
   | `unhandled_error` with `"sqlstate": "42P01"` | The tables are missing. On GitHub, run **Actions**, **CI** again |
   | `unhandled_error` with a `place` | A mistake in our code, at this file and line. [Go back to the version before](#go-back-to-the-version-before) |
   | Nothing at all | Render has paused the service. Its page says why, such as 750 hours used up |

3. Neon, your project: has it used up its 5 GB of traffic or its computing time? Then it stays off until the next month, or until you [upgrade](upgrade-path.md).

## AI has stopped

**You see** that the free amount for today is used up, or "Using a backup model".

**Why:** each AI service gives a small amount each day, and each person has 15 runs a day. When the first service has nothing left, the next one answers. When all are empty, the app says when they return and offers the way by hand. Nothing that was typed is lost.

**Do this:**
1. To see what is left, run this in `apps/api`, with `DATABASE_URL` and the AI keys in your terminal: `uv run python -m app.jobs.ai_status`.
2. Usually: wait for the next day.
3. If a service changed its limits, correct the numbers in `apps/api/app/ai/models.yaml` and push. The same file decides which model does what.
4. If a model was withdrawn, its service answers with an error and the backup takes over. Replace its name in the same file, then run the evals: `make evals`.

## The job collection fails

**You see** no new jobs, or an email from GitHub about **Collect jobs**.

1. On GitHub, open **Actions**, **Collect jobs**, and the newest run. The step `app.jobs.ingest` prints one line for each source.

   | You see | Answer |
   |---|---|
   | No runs at all | GitHub stops schedules after 60 days without activity. Open **Collect jobs** and press **Enable workflow** |
   | One source failed | Nothing to do. The others were read, and its jobs stay open. It is tried again in six hours |
   | One source fails for days | It changed or closed its interface. See [Job sources](job-sources.md) |
   | Every source failed | Check `DATABASE_URL` in the repository secrets |

2. To try one source now: **Run workflow**, or in `apps/api`: `uv run python -m app.jobs.ingest --source lever --now`.

A source that answers with nothing never closes jobs. So old jobs stay visible while it is broken.

## The database is full

**You see** errors when something is saved, and Neon says that 1 GB is reached.

1. Lower the number of jobs: on GitHub, set the variable `MAX_ACTIVE_JOBS` to `15000`. No more jobs are added above it.
2. Start **Collect jobs** once. Its last step deletes listings that closed 30 days ago, AI runs after 90 days, and sessions that ended.

Your applications are small. 1,000 of them with their history take about 1 MB, as much as 40 job listings.

## Bring the database back

There are two ways. Use the first one for a mistake that just happened.

**A. Neon's own history, up to 6 hours back**
1. In Neon, choose your branch, then **Backup & Restore**, **Restore from history**.
2. Choose a time before the mistake, press **Next**, read the summary, and press **Restore**.

The address stays the same. Neon keeps the state before the restore as a second branch.

**B. The nightly backup, up to 7 days back**
1. On GitHub, open **Actions**, **Back up the database**, choose a night, and download `database`. It is a zip file with one `.age` file in it.
2. Look at it on your own computer first: `node scripts/backup.mjs restore FILE.age KEYFILE`. This fills a new local database called `jobpilot_restored` and prints its address.
3. To put it online, make a new, empty database in Neon and restore into it. Set `RESTORE_DATABASE_URL` to its **direct** address in your terminal, then run the same command.
4. Put the new addresses into every place that uses them: see `DATABASE_URL` and `DATABASE_DIRECT_URL` under [Change a key](#change-a-key).
5. Delete again what people had deleted. Their accounts are back, and they must not be:
   1. In Render's **Logs**, search for `account deleted` and copy every `user_id` that is newer than the backup.
   2. In Neon's SQL editor, run `DELETE FROM users WHERE id IN ('ID', 'ID');`. Everything that belongs to them goes too.
6. Start **Collect jobs** once. The texts of the listings are not in a backup, and it brings them back.

Afterwards everyone must sign in again, because sessions are not in a backup. Everything else is as it was on that night. CI restores a backup on every push and compares each table with the original.

## Go back to the version before

| Part | How |
|---|---|
| Web app | Vercel, **Deployments**: open the menu of an older one and choose **Promote to Production** |
| API | Render, **Deploys**: choose **Rollback** next to an older one, then **Rollback to this deploy** |
| Code | `git revert COMMIT` and push. Never rewrite what was pushed |

The tables do not go back by themselves, and they need not: old code works with new tables, because a migration only adds. If a migration itself was wrong, write a new one that corrects it.

## Change a key

Do this when someone else may have seen a key, and after someone who knew it has left. The order matters: make the new key, put it in place, check that it works, and only then delete the old one. If a key was **leaked**, delete the old one first and accept that the part stops for a few minutes.

| Key | Make a new one | Put it here | What people notice |
|---|---|---|---|
| Database password | Neon: your branch, **Roles**, **Reset password** | Render: `DATABASE_URL`. GitHub secrets: `DATABASE_URL`, `DATABASE_DIRECT_URL` | The old one ends at once, so the app stops until all are changed |
| `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_SECRET` | On the page of the OAuth client | Render | Nothing. Who is signed in stays signed in |
| `GROQ_API_KEY`, `CLOUDFLARE_API_TOKEN`, `GEMINI_API_KEY` | On the pages in [step 6](deployment.md#6-ai-groq-cloudflare-and-gemini) | Render and GitHub secrets | Nothing |
| `ADZUNA_APP_KEY` | Adzuna's developer page | GitHub secret | Nothing |
| `RENDER_DEPLOY_HOOK_URL` | Render, **Settings**, **Deploy Hook**, **Regenerate hook** | GitHub secret | Nothing |
| `SENTRY_DSN` | Sentry, **Client Keys (DSN)** | Render and GitHub secret | Nothing |
| Backup keys | `node scripts/backup.mjs keys NEWFOLDER` | GitHub variable `BACKUP_PUBLIC_KEY` | Nothing. Keep the old private key for 7 days, because older backups need it |

**A key was committed to the repository?** Deleting the line is not enough: everyone can read the history. Make the key worthless first, then replace it.

**To sign everyone out at once,** run `DELETE FROM sessions;` in Neon's SQL editor.

## Move the API to another host

The API is an ordinary container image. It needs the variables of the [settings table](deployment.md#every-setting) and a Postgres database, and it keeps no files. CI proves this on every push: `make image` starts the image with a read-only disk and 512 MB of memory.

> **Never run two hosts at once.** Each process counts the requests of a visitor on its own, so with two of them every limit doubles. The older one would also keep writing to tables that it does not know any more.

**Google Cloud Run** is the way out if Render's free plan ends. With the command below, 240,000 processor seconds a month [are free](https://cloud.google.com/run/pricing), about 66 hours in which the API is awake. It needs a billing account with a card. Nobody has tried these steps yet, so read [Google's own guide](https://cloud.google.com/run/docs/deploying-source-code) next to them.

1. In the Google Cloud console, make a project, connect a billing account, and set a **budget alert** of 1 dollar.
2. Suspend the service on Render, at the end of its **Settings** page.
3. In this repository, run:

   ```
   gcloud run deploy jobpilot-api --source apps/api --region asia-southeast1 --allow-unauthenticated --memory 512Mi --max-instances 1 --no-cpu-throttling
   ```

   - `--max-instances 1` keeps the rule of one process.
   - `--no-cpu-throttling` lets an AI run go on after the answer to your click was sent. Google then counts all the time in which the API is awake, so watch the costs in the first days.
4. Add the same variables that Render has.
5. On Vercel, change `API_ORIGIN` to the new address and redeploy.
6. In `.github/workflows/ci.yml`, the job `deploy` tells Render to start a new version. Replace that one step.

## Move the web app to another host

Any host that runs Next.js 16 works. The app uses no service that only Vercel has.

- **Netlify:** import the repository, set the package directory to `apps/web`, and add the variables of the web app. Then change `WEB_ORIGIN` on Render, and the callback addresses of the sign-in clients.
- **Your own server:** in `apps/web`, run `pnpm build`, then `pnpm start`. Put a web server with https in front of it.

Two things must stay true: the browser reaches the API through the address of the site (`/api/...`), and that address is the one in `WEB_ORIGIN`. Otherwise nobody can sign in.

## Move the database

Any Postgres 17 with the extension `vector` works. Make a backup, restore it into the new database as in [way B](#bring-the-database-back), and change the addresses.
