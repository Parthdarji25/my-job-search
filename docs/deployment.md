# Put JobPilot online

This page takes you from this repository to your own JobPilot on the internet, click by click, without paying anything.

```mermaid
flowchart LR
  P[You push<br/>a change]:::web --> T[GitHub runs<br/>all tests]:::ext
  T --> M[GitHub updates<br/>the tables]:::ext
  M --> R[Render starts<br/>the new API]:::api
  P --> V[Vercel builds<br/>the web app]:::web
  V -->|/api| R
  R --> N[(Neon<br/>Postgres)]:::data
  M --> N
  S[GitHub, on a<br/>schedule]:::ext -->|jobs, backup| N
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
  classDef api fill:#dcfce7,stroke:#15803d,color:#111827
  classDef data fill:#e5e7eb,stroke:#4b5563,color:#111827
  classDef ext fill:#ffedd5,stroke:#c2410c,color:#111827
```

The diagram shows what happens after each push, once everything below is set up.

## Before you start

- You need a GitHub account with this repository in it. If it belongs to someone else, press **Fork** first, then open the **Actions** tab and switch the workflows on.
- Every plan used here is free. If a page asks for a card, stop and check that you chose the free plan.
- Put each key into a password manager as soon as you see it. Some are shown only once. Never paste a key into a file, an issue or a chat.
- Steps 1 to 4 give you a working site. Steps 5 to 9 each switch on one more part, in any order.

> The names of buttons come from the official pages, read on 2027-01-02. Nobody has tried these steps with real accounts yet. If a page looks different, follow its meaning, and check the result at the end of the step.

| Part | Host | What the free plan means for you |
|---|---|---|
| Database | [Neon](https://neon.com) | 1 GB, 5 GB of traffic a month, sleeps after 5 minutes |
| API | [Render](https://render.com) | A tenth of a processor, 512 MB of memory, sleeps after 15 minutes, needs one to two minutes to wake up |
| Web app | [Vercel](https://vercel.com) | For **non-commercial** use only |
| Tests, job collection, backup | GitHub Actions | Free for public repositories |

## 1. Database: Neon

1. Sign up at [neon.com](https://neon.com) and press **New Project**.
2. Project name: `jobpilot`. Postgres version: **17**, because the backup uses the same version. Region: **Singapore**, the same as in `render.yaml`. The region cannot be changed later. Press **Create project**.
3. Press **Connect**. Switch **Connection pooling** on and copy the address. This is your `DATABASE_URL`. It has `-pooler` in it.
4. Switch **Connection pooling** off and copy the address again. This is your `DATABASE_DIRECT_URL`.

**Result:** two addresses that start with `postgresql://`. Each contains a password, so treat both like one.

Why two? Many short visits share a few connections through the pooled address. Changing tables and making a backup need a connection of their own.

## 2. Tables: GitHub

1. In your repository, open **Settings**, **Secrets and variables**, **Actions**.
2. On the tab **Secrets**, press **New repository secret** and add `DATABASE_URL` and `DATABASE_DIRECT_URL`.
3. On the tab **Variables**, press **New repository variable** and add `DEPLOY_ENABLED` with the value `true`.
4. Open the tab **Actions**, choose **CI** on the left, and press **Run workflow**.

**Result:** the run turns green. Its last job, `deploy`, says "The database is ready".

## 3. API: Render

1. Sign up at [render.com](https://render.com) with your GitHub account.
2. Press **New**, **Blueprint**, and **Connect** next to your repository. Render reads the file `render.yaml`.
3. It asks for three values:

   | Name | Value |
   |---|---|
   | `WEB_ORIGIN` | `https://NAME.vercel.app`, with the name you want for your site. You take this name in step 4 |
   | `DATABASE_URL` | The pooled address from step 1 |
   | `TRUSTED_PROXY_HOPS` | `1` for now. Step 10 shows how to find the right number |

4. Press **Deploy Blueprint** and wait until the service is live.
5. Open the service and copy its address. It ends with `.onrender.com`. Add `/api/health/ready` to it and open that page.
6. On the **Settings** page of the service, find **Deploy Hook** and copy its address. Add it on GitHub as the secret `RENDER_DEPLOY_HOOK_URL`. Whoever has this address can restart your API, so keep it private.

**Result:** the page of point 5 shows `{"status":"ok"}`. From now on, every push that passes all tests starts a new version by itself.

## 4. Web app: Vercel

1. Sign up at [vercel.com](https://vercel.com) with your GitHub account.
2. Press **Create New**, **Project**, then **Import** next to your repository.
3. Project name: the `NAME` of step 3.
4. Press **Edit** next to **Root Directory** and choose `apps/web`.
5. Open **Environment Variables** and add:

   | Name | Value |
   |---|---|
   | `API_ORIGIN` | The address of your API, such as `https://jobpilot-api.onrender.com`, without a slash at the end |
   | `SITE_URL` | `https://NAME.vercel.app` |
   | `NEXT_PUBLIC_APP_NAME` | Optional: the name to show instead of JobPilot. Several job trackers already have that name |

6. Press **Deploy**.
7. Compare the address that Vercel gave you with `NAME`. If it is different, correct `WEB_ORIGIN` on Render and `SITE_URL` on Vercel. The API refuses changes that come from any other address.

**Result:** your site opens, and the page `/jobs` loads. The first time, it may say "Waking the server" for a minute or two.

> A changed variable works only after a new deployment. On Render, press **Environment**, change it, and choose **Save and deploy**. On Vercel, change it under **Settings**, **Environment Variables**, then press **Redeploy** in the menu of the newest deployment.

## 5. Sign-in: Google or GitHub

One of them is enough. Each needs the address of your site with a fixed ending.

**GitHub**
1. On GitHub, click your picture, then **Settings**, **Developer settings**, **OAuth apps**, **New OAuth App**.
2. Homepage URL: `https://NAME.vercel.app`. Authorization callback URL: `https://NAME.vercel.app/api/auth/github/callback`.
3. Press **Register application**, then make a client secret.
4. On Render, open **Environment** and add `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET`.

**Google**
1. Open the [Google Auth Platform](https://console.cloud.google.com/auth/overview) and make a project.
2. Under **Branding**, enter the name of your app and your email address.
3. Under **Audience**, choose **External** and press **Publish app**. JobPilot asks only for the name and the email address.
4. Under **Clients**, press **Create client**, type **Web application**. Authorized redirect URI: `https://NAME.vercel.app/api/auth/google/callback`.
5. Copy the client ID and the secret. The secret is shown only once.
6. On Render, add `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`. Google may need some minutes, sometimes hours, until the client works.

**Result:** the sign-in page shows a button for each provider, and you can sign in.

## 6. AI: Groq, Cloudflare and Gemini

Without these keys everything else works, and the AI buttons explain what you can do by hand.

| Service | Where | Keys |
|---|---|---|
| Groq | [Keys](https://console.groq.com/keys): press **Create API Key**. Then switch on **Zero Data Retention** under [Data Controls](https://console.groq.com/settings/data-controls) | `GROQ_API_KEY` |
| Cloudflare | In the [dashboard](https://dash.cloudflare.com), open **Workers AI**, **Use REST API**, **Create a Workers AI API Token**. The account ID is on the same page | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` |
| Gemini | [API keys](https://aistudio.google.com/api-keys): press **Create API key**. Leave billing off | `GEMINI_API_KEY` |

1. Add all four values on Render, under **Environment**.
2. Add the same four on GitHub as repository secrets. The job collection uses them to find skills and to compare meaning.

Gemini only ever gets the public text of job listings. The free plan may use what it reads to improve Google's products, so the API refuses to send it anything personal. [Which model sees what](ai-providers.md)

**Result:** sign in, open the assistant and ask it something. It answers in whole sentences.

## 7. Jobs: the collection and Adzuna

1. Optional: register at [developer.adzuna.com](https://developer.adzuna.com/signup). Add the ID and the key on GitHub as the secrets `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`. Adzuna's jobs appear only on the public page, because its terms say so.
2. On GitHub, add the variable `INGEST_ENABLED` with the value `true`.
3. Open **Actions**, **Collect jobs**, **Run workflow**. After that it runs by itself every six hours.

**Result:** `/jobs` shows thousands of jobs. [How the collection works](job-sources.md)

## 8. Backup: a copy every night

1. On your computer, in this repository, run `pnpm install --filter jobpilot`.
2. Run `node scripts/backup.mjs keys FOLDER`, with a folder outside this repository.
3. Move the private key into your password manager. Without it nobody can open a backup, and with it anyone can.
4. On GitHub, add the **variable** `BACKUP_PUBLIC_KEY` with the key that the command printed.
5. Add the variable `BACKUP_ENABLED` with the value `true`.
6. Open **Actions**, **Back up the database**, **Run workflow**.

**Result:** the run has a file called `database` at the bottom of its page. Restore it once, so you know that it works: [Restore a backup](runbook.md#bring-the-database-back).

## 9. Crash reports: Sentry (optional)

1. Sign up at [sentry.io](https://sentry.io). Data storage location: choose the European Union if you want the reports kept there. It cannot be changed later.
2. Press **Create Project** and choose **FastAPI**.
3. Copy the DSN. You find it later under **Project Settings**, **SDK Setup**, **Client Keys (DSN)**.
4. In **Organization Settings**, **Security & Privacy**, switch off the storing of IP addresses.
5. Add `SENTRY_DSN` on Render and as a GitHub secret.

**Result:** an email when something breaks. A report names the place in the code and never what a person wrote.

## 10. Last checks

1. **Fair limits.** Open `/jobs` on your site once. On Render, open **Logs** and look for a line with `"route": "/jobs"`. In it stands `"forwarded":` and a number. Put this number into `TRUSTED_PROXY_HOPS`. Otherwise all visitors share one limit.
2. **Your own words.** Read `/privacy` and `/terms`, add a contact address, and remove the word "Draft".
3. **The tracker.** Sign in, add a job you applied to, move it, and delete it again.
4. **Your phone.** Open the site on your phone and add it to the home screen.

## Every setting

**Where** says which host needs it: R is Render, V is Vercel, G is GitHub (secret or variable), L is your own computer.

| Name | Where | What it is | Without it |
|---|---|---|---|
| `DATABASE_URL` | R, G secret | Neon's pooled address | Nothing works |
| `DATABASE_DIRECT_URL` | G secret | Neon's direct address, for tables and backups | No new tables, no backup |
| `WEB_ORIGIN` | R | The address of your site. Changes from any other site are refused | The API does not start |
| `TRUSTED_PROXY_HOPS` | R | How many addresses a request collects on its way | The API does not start |
| `API_ORIGIN` | V | The address of the API | The site finds no server |
| `SITE_URL` | V | The address of your site, for search engines and shared links | They point to `localhost` |
| `NEXT_PUBLIC_APP_NAME` | V | The name shown on the site | JobPilot |
| `APP_NAME` | R | The name of the calendar that people subscribe to | JobPilot |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | R | Sign-in with Google | No Google button |
| `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | R | Sign-in with GitHub | No GitHub button |
| `GROQ_API_KEY` | R, G secret | The first AI service | The next one answers |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | R, G secret | The second AI service, and the comparison of meaning | Fewer AI answers, a score from skills only |
| `GEMINI_API_KEY` | R, G secret | Reads public job texts | Groq reads them |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | G secret | One more source of jobs | The other sources remain |
| `ADZUNA_COUNTRY` | G variable | Country of Adzuna's jobs, two letters | `in`, India |
| `MAX_ACTIVE_JOBS` | G variable | Most open jobs to keep | 30,000 |
| `INGEST_ENABLED`, `BACKUP_ENABLED`, `DEPLOY_ENABLED` | G variable | `true` switches the job collection, the backup or the deployment on | It stays off |
| `BACKUP_PUBLIC_KEY` | G variable | Locks the backups | No backup |
| `RENDER_DEPLOY_HOOK_URL` | G secret | Starts a new version of the API | Deploy by hand on Render |
| `SENTRY_DSN` | R, G secret | Crash reports | None are sent |
| `SESSION_DAYS` | R | How long a sign-in lasts | 30 days |
| `DB_POOL_SIZE` | R | Open database connections | 3 |
| `MATCH_WEIGHT_MEANING`, `MATCH_WEIGHT_SKILLS`, `MATCH_WEIGHT_FIT` | R | How much meaning, skills and wishes count in a score | 50, 35 and 15 |
| `MATCH_MEANING_LOW`, `MATCH_MEANING_HIGH` | R | The similarity that counts as 0 and as 100 | 0.35 and 0.75 |
| `ENV`, `PORT` | R | Set for you, by the image and by `render.yaml` | |
| `RELEASE` | R, G | Set for you: the version that runs, for crash reports | |
| `RESTORE_DATABASE_URL` | L | An empty database for a backup | It goes into a local one |
| `TEST_SIGN_IN_ENABLED` | L | Sign in without a provider. Production refuses to start with it | |
| `OLLAMA_URL`, `OLLAMA_MODEL`, `OLLAMA_EMBEDDING_MODEL` | L | AI on your own computer. Production refuses to start with it | |
| `AI_FAKE_ANSWERS` | L | Ready answers for browser tests. Production refuses to start with it | |

## How a change goes live

1. You push to `main`. GitHub runs every test.
2. When all have passed, the job `deploy` changes the tables, then tells Render to start this version.
3. The old API keeps working until the new one answers. For these minutes the old code meets the new tables. So a change of the tables must never take away what the old code still uses: add first, remove in a later version.
4. Vercel builds the web app at the same time and does not wait for the tests. To make it wait, open **Deployment Checks** in the settings of the project, press **Add Checks**, and choose the job `deploy`.

When something goes wrong, the [runbook](runbook.md) helps. When the free plans become too small, see the [upgrade path](upgrade-path.md).

## The learning site (optional)

It is a second project on Vercel, and it works when everything else is switched off.

1. Press **Create New**, **Project**, and import the same repository again.
2. Choose the root directory `apps/learn`. It needs no variables. Press **Deploy**.
