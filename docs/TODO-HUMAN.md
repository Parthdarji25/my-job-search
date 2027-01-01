# Things only you can do

Each item lists the exact variable names. Until done, the matching check is "not verified live".

| # | What | Variables | Unlocks |
|---|---|---|---|
| 1 | Create a Groq key and turn on Zero Data Retention | `GROQ_API_KEY` | Live AI check |
| 2 | Create a Cloudflare Workers AI token | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Live backup model and embeddings |
| 3 | Create a Gemini key | `GEMINI_API_KEY` | Live public job extraction |
| 4 | Register for the Adzuna API | `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Adzuna jobs |
| 5 | Create Google and GitHub OAuth apps | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | Real sign-in |
| 6 | After deploying, check how many proxies add to `X-Forwarded-For`, and whether Render can be reached directly | `TRUSTED_PROXY_HOPS` | Fair rate limits |
| 7 | Choose a name before launch: several job trackers are already called JobPilot | `NEXT_PUBLIC_APP_NAME`, `APP_NAME` | Public launch without confusion |
