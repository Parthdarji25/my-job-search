# Decisions

Choices made during the build, with the reason for each.

| Date | Decision | Reason |
|---|---|---|
| 2027-01-01 | Local Postgres runs in Docker inside WSL on port 55432 | Docker is only installed there, and another project uses 5432 |
| 2027-01-01 | `make` targets call `node scripts/task.mjs` | `make` is not installed on this computer, so both ways run the same commands |
| 2027-01-01 | Job descriptions live in their own table, left out of backups with the embeddings | Neon's free plan allows 5 GB of traffic a month; both can be rebuilt |
| 2027-01-01 | An application keeps its own title, company, link and permitted description | The application survives when its job is closed and deleted |
| 2027-01-01 | No `JobPosting` data on Remotive and Adzuna pages | Remotive forbids passing its jobs to Google Jobs |
| 2027-01-01 | Gemini model is `gemini-3.5-flash-lite` | Newest stable Flash-Lite text model in the official list |
| 2027-01-01 | `qwen/qwen3.8-27b` stays first for match and chat, though Groq lists it as preview | The brief names it; its backup is a production model |
| 2027-01-01 | pnpm installs Node 22.24.0 inside the project | Astro 7 needs 22.23.4 or newer and the computer has 22.14 |
| 2027-01-01 | The API image defaults to `ENV=production` | A forgotten variable must fail safe |
| 2027-01-01 | Connecting a second sign-in method starts with a POST | A GET could be triggered by another website |
| 2027-01-01 | Errors are logged by type, without message or traceback | Database errors can quote the user's text |
| 2027-01-01 | Keep "JobPilot" as a working name, in one config value per app | Other products use it, and renaming is the owner's choice |
| 2027-01-01 | `docs/api.md` and the web client are generated from the code | They cannot drift; a test fails when they are out of date |
| 2027-01-01 | Bulk import skips the ORM | 5,000 rows went from about 8 seconds to 3.5 on this computer |
| 2027-01-01 | The web app uses TypeScript 5.9, not 7 | The API type generator needs the older compiler interface |
| 2027-01-01 | Components are our own, built on Radix (the base of shadcn/ui), not copied shadcn/ui files | The brief refuses default component styling; behavior and accessibility come from the same library |
| 2027-01-01 | An application opens in a side panel through a Next.js intercepting route | The address is real: a reload or a shared link shows the full page, and Back closes the panel |
| 2027-01-01 | Phones move cards with a menu instead of dragging | The brief asks for it, and eight columns do not fit a phone |
| 2027-01-01 | The service worker stores only hashed build files, icons and the offline page | Pages and API answers can hold personal data |
| 2027-01-01 | Browser tests use ports 3101 and 8101 and the database `jobpilot_e2e` | They can run beside `make dev` without touching its data |
| 2027-01-01 | The API keeps idle connections for 75 seconds | The web server reused connections the API had just closed, which caused rare 500 answers |
| 2027-01-01 | Browser tests wait up to 15 seconds | The API answers in 20 to 50 ms, but this 8 GB computer stalls while starting browsers |
| 2027-01-01 | A request may send at most 4 MB | One huge request must not fill the 512 MB of the free server; the largest import is 3 MB |
| 2027-01-01 | An account holds at most 10,000 applications, with deleted ones counted for 30 days | The free database has about 1 GB for everyone; the Phase 3 cleanup removes deleted ones after 30 days |
| 2027-01-01 | Deleting an account also deletes company names only that account used | A typed company name can be private, and companies have no owner column |
| 2027-01-01 | The calendar feed has its own web route instead of the general rewrite | Next.js logs the full address of a failed rewrite, and this address is a secret |
| 2027-01-01 | Hosting logs can still show the calendar address | A calendar app can only send the secret in the address; the user can replace the link at any time |
| 2027-01-01 | Ctrl+Z runs the newest Undo | Messages sit outside an open panel, so the keyboard could not reach their button |
| 2027-01-01 | Browser tests run one at a time on this computer | 8 GB of memory; two at once made tests time out |
| 2027-01-01 | Each company board is its own read, with the external ID `board:id` | One broken board must not fail or close the jobs of the others |
| 2027-01-01 | A salary is stored only when the source gives one clear range with a currency | Remotive writes free text and Adzuna estimates; both are ignored, because a guess would be shown as a fact |
| 2027-01-01 | Skills come from a fixed list in the code during collection | No model call for 14,000 jobs; the same text always gives the same skills |
| 2027-01-01 | A job closes after two runs without it, or 30 days unseen | One bad answer must not close jobs, and a removed board must not leave open ones |
| 2027-01-01 | Saving a `public_only` job keeps title, company and link, and no connection to the listing | The terms forbid showing more behind a login |
| 2027-01-01 | Search puts jobs with the words in the title first, then the newest | Ranking by text score costs time for every match, and people look for new jobs |
| 2027-01-01 | One card per job across sources: same company, title and place, with other names for the same place | "Bangalore" and "Bengaluru" are one city |
| 2027-01-01 | The feed scores the 400 likeliest jobs, and leaves out a part with nothing to compare | Scoring every job on each visit is too slow for the free server; a missing part must not count as zero |
| 2027-01-01 | A profile without skills and roles gets no score | A place alone made every remote job a "100% match" |
| 2027-01-01 | The score shows each part and how much it counts | Two percentages without weights looked like a contradiction |
| 2027-01-01 | Visitors use `/jobs`, signed-in people `/matches` | `public_only` sources may appear only on the page without login |
| 2027-01-01 | Restricted jobs get `noindex` and no `JobPosting` data | Remotive forbids passing its jobs to Google Jobs |
| 2027-01-01 | Demo listings are added only when a database has no real ones | Fictional jobs must never mix with real ones |
| 2027-01-01 | Requests to job sites are sent as `job-board-reader/1.0` | The project's name and its owner are private |
| 2027-01-01 | A pasted job link gets one try of 10 seconds, then `no_answer` (502) | Someone is waiting in front of the form and can type instead |
| 2027-01-01 | `GET /api/auth/visitor` always answers 200 | Being signed out is normal on a public page, and a 401 shows as an error in the browser |
| 2027-01-01 | Sign-in returns to the page it started from, kept in the sign-in cookie and limited to our own pages | Saving a job after signing in must not lose the job; other addresses would be an open redirect |
| 2027-01-01 | No automatic save after signing in | A link must not change data |
| 2027-01-01 | Filters show at once and live in the address | A reload, a shared link and the Back button keep them |
| 2027-01-01 | An unknown job page answers 200 with `noindex` | The page starts to arrive before the job is looked up; search engines go by the tag |
| 2027-01-01 | The sitemap is built when asked for | A build without the API must still work |
| 2027-01-01 | Salaries are written in the style of their currency, not of the reader | The server cannot know the reader's language, and both texts must match |
| 2027-01-01 | Every browser test also fails on an uncaught page error | That found two real differences between server and browser text |
| 2027-01-01 | The collection workflow stays off until `INGEST_ENABLED` is `true` | Without the database secret it would fail every six hours |
| 2027-01-01 | `python -m app.jobs.reminders` only counts what is due | Home and the calendar work out reminders when they load, so no schedule can miss or repeat one |
| 2027-01-01 | Groq enforces the JSON shape; Cloudflare gets the shape inside the question | Cloudflare's list of models with a JSON mode does not name gpt-oss |
| 2027-01-01 | Agents choose their next action as structured output, and code calls the tool | Groq cannot combine structured output with tool use, and code can then check every choice |
| 2027-01-01 | Uploaded files are read in a separate process without secrets, with limits for time, memory and pages | A harmful PDF must not reach the server's keys or stop it |
| 2027-01-01 | Resume lines have IDs that are never used twice | A suggestion made yesterday must not change another line today |
| 2027-01-01 | The vector of a person comes from target roles, skills and headline only | Resumes, notes and emails may not be embedded |
| 2027-01-01 | One embedding model per index; `embed --replace` rebuilds it | Vectors of two models cannot be compared |
| 2027-01-01 | Similarity counts from 0.35 (0 points) to 0.75 (100 points) | Two unrelated texts still have a similarity of about 0.3 |
| 2027-01-01 | The feed scores the 400 likeliest jobs and the 200 nearest by meaning | A good match without shared words would never be seen |
| 2027-01-01 | Pay is read by rules first, and an amount of 30,000 or more counts as yearly | Rules cost nothing and never invent a number |
| 2027-01-01 | Gemini reads only listings without known skills or with unclear pay, and never fills in the level | 14,000 listings do not fit into the free amount; a guessed level would lower scores wrongly |
| 2027-01-01 | The checkpoint tables of LangGraph are made by our migration, and triggers delete the state when a run ends | One way to change the database; a pasted email must not stay there |
| 2027-01-01 | Runs work inside the API process, with a sign of life every 10 seconds, and count as lost after 45 | The free plan has no worker; any restart can go on from the last step, at most 3 times |
| 2027-01-01 | One proposal per run, open for 7 days | One decision is easier to understand, and an old one would be out of date |
| 2027-01-01 | Each person gets 15 AI runs a day, 2 at a time; a run that no model answered is given back | The free amounts are shared by everyone |
| 2027-01-01 | Dates in emails come from our own date reader, and the model only points at them | A wrong interview date costs the interview |
| 2027-01-01 | AI answers never contain links or addresses | A job text could make a model pass on a harmful link |
| 2027-01-01 | The chat with the assistant is not stored; the browser sends the last 6 turns | Less personal data to keep |
| 2027-01-01 | AI changes work only for resumes in Latin letters | Code compares names, skills and words to check a claim, and cannot do that in another script |
| 2027-01-01 | Long job texts are shortened to the lines with tasks, skills and wishes | The start is often about the company, so cutting the end would lose what matters |
| 2027-01-01 | Reading a pasted job text is one direct model call that counts as a run | It needs no steps, no approval and no state: you see the form before saving |
| 2027-01-01 | Runs are kept for 90 days, counters for 30 | Long enough to explain what happened, small enough for the free database |
| 2027-01-01 | The web app does not use LangSmith or another tracing service | Prompts hold personal data; `agent_runs` has model, tokens, time and status |
| 2027-01-02 | Plain words that only the job uses are marked, not removed | Code cannot tell a synonym from an invention in a field whose skills we do not list, so the person decides |
| 2027-01-02 | An offer or a rejection needs a sentence without "if" or "might" before it | "If you do not hear from us, you were not selected" was read as a rejection |
| 2027-01-02 | Eval answers are written by hand until there are keys, and marked as such in the report | No live model could be asked; the scores then prove the checks, not a model |
| 2027-01-02 | Evals run with every `make check`, and a changed score fails until the report is written again | A weaker prompt or check must not go unnoticed |
| 2027-01-02 | A resume page is a document whose lines open for correction | A form with 40 fields would hide how the resume reads |
| 2027-01-02 | A resume is saved as PDF through the browser's print, and copied as plain text | No PDF library to keep up to date, and the text stays readable for hiring software |
| 2027-01-02 | Every suggestion has its own address, `/suggestions/<run>` | You can leave, come back, or open it from Home |
| 2027-01-02 | A change with words that only the job uses starts switched off | The safe choice must be the one that needs no click |
| 2027-01-02 | The chat lives in the browser's memory, and a reload or sign-out forgets it | Nothing personal stays behind on a shared computer |
| 2027-01-02 | The resume of an application is chosen under Documents and in the Add form, not in Edit details | One place to change it, beside the AI suggestions for it |
| 2027-01-02 | The field for the job text sits under the link in the Add form | Both fill in the same form, and the link is the shorter way |
| 2027-01-02 | The resume step in the start list on Home is optional and never keeps the list open | Tracking works without a resume |
| 2027-01-02 | Limits of signed-in routes count per person, others per address | People behind one office or phone network blocked each other |
| 2027-01-02 | Prepared answers for tests and demo data run without provider limits or pauses | The limits belong to real providers |
| 2027-01-02 | The demo data runs the real agents with prepared answers | Hand-made results would not match what the agents really store |
| 2027-01-02 | In a spoken answer, "I would count the requests" is a plan, so nobody is asked about it. "Every week I would brief the board" is a deed | A question about a plan is noise, and noise teaches people to skip the questions that matter |
| 2027-01-02 | A spoken answer may explain something without a source, but not tell a result | “An index makes reads faster” is knowledge; “the query was 90% faster” is a claim about you |
| 2027-01-02 | A file chosen before the page is ready is taken too | On a slow phone the upload was lost without a message |
| 2027-01-02 | The save bar of a resume appears only after a change | A button that does nothing looks like work left to do |
| 2027-01-02 | Failing browser tests in CI are written as public notes on the run | They can be read without signing in to GitHub |
| 2027-01-02 | Every word of an AI text about you that your resume does not have is a question to you, not only words from the job | The review found inventions in small letters, such as "fraud checks", that no list of names or skills can catch |
| 2027-01-02 | The job text proves nothing about you | "I built the order service at Tidewater" passed, because the listing of Tidewater has the same words |
| 2027-01-02 | Uploaded files are read one after the other, with 192 MB each | A harmful file fills every limit, and the free server has 512 MB for everything |
| 2027-01-02 | Your name is removed in every spelling we know, from the account and from all resumes | "McDonald" and "O’Brien" reached a provider |
| 2027-01-02 | What a run was asked for is stored with it until it ends | A restart lost runs that had not begun, and the data export could not show what was stored |
| 2027-01-02 | Without AI, an email counts as a rejection, an offer or an invitation only by clear sentences, in a fixed order | "Unfortunately our interviewer is ill" was read as a rejection, and a wrong stage is worse than none |
| 2027-01-02 | A model call is counted before it is sent, and questions end 5 seconds before the run | A crash could add calls, and a slow letter took the finished resume changes with it |
| 2027-01-02 | In the funnel, an application counts for every stage up to the furthest one it reached, also after a rejection | “How far do my applications get?” is the question. The board already shows where they are now |
| 2027-01-02 | An undone move never happened, and a move backwards corrects an earlier one | Companies do not send people back a stage; people drag a card to the wrong column |
| 2027-01-02 | An interview round that was not cancelled counts as an answer, even if the card was never moved | Someone who wrote down two interviews and reads “0 interviews” stops trusting the page |
| 2027-01-02 | Days in a stage are counted only between two known dates, and the middle value is shown with the number of cases | A job added later in the Interview stage has no first day there, and a few very slow cases would spoil an average |
| 2027-01-02 | The response rate is answers divided by all applications, next to how many still wait and how many you withdrew | The three parts add up, so nobody has to guess what a percentage is made of |
| 2027-01-02 | Tailored resumes are counted together under the resume they were made from | Each is used for one job, so one row per file would compare nothing. Together they answer “does tailoring help?” |
| 2027-01-02 | Insights never read the table of listings. An application saved from a source that forbids signed-in use counts with the source “Not recorded” | The terms forbid statistics about those listings, and the application is your own record |
| 2027-01-02 | Insights are worked out on every request and not stored | 5,000 applications take 0.4 s on this laptop and a usual account 0.03 s; a stored copy would be out of date after every move |
| 2027-01-02 | Charts are green, amber and red, never blue, and a test measures every pair of them on both backgrounds | Blue marks what can be pressed, and the colors must stay apart for people who confuse red and green |
| 2027-01-02 | A bar chart takes no keyboard focus | It would add a stop with nothing to do. The label reads every number, and "Show the numbers" opens them as a table |
| 2027-01-02 | The filters of the question bank live in the address | A topic on the Insights page must open its questions, and Back must return to the same list |
| 2027-01-02 | `E2E_NO_AI=1` runs the browser tests with every provider off | "The app works without AI" needs a run without AI, not one test that fakes an answer |
| 2027-01-02 | Sentry gets a report that is built from a list of allowed facts: kind of error, places in our code, route pattern and our own IDs | By default the library also sends messages and local variables, and those can hold a resume. A list of forbidden things always misses one |
| 2027-01-02 | The Sentry library collects nothing by itself. Our code hands over the error at four places | It is clear what can leave, and nothing changes when the library learns to collect more |
| 2027-01-02 | The web app reports crashes to our own API, which passes them on, and does not load the Sentry library | The browser keeps talking only to our site, the key stays private, visitors load nothing extra, and nobody outside can use up the free amount |
| 2027-01-02 | One broken place reports itself once in 10 minutes, and a day has at most 100 reports of the API and 50 of the web app | Sentry's free plan takes 5,000 errors a month |
| 2027-01-02 | Source maps of the web app are public | The source is public already, and without them a crash report names a place in compressed code |
| 2027-01-02 | Scheduled jobs other than the job collection do not use Sentry | They end with an error when they fail, and GitHub sends an email about that |
| 2027-01-02 | Backups are encrypted with `age-encryption`, the JavaScript version of age by its author | One small script works the same on GitHub and Windows, and the standard `age` program opens the files too (tried with 1.4.0) |
| 2027-01-02 | The dump goes straight from Postgres into the encryption | An unencrypted copy never touches a disk, so it cannot be uploaded by mistake |
| 2027-01-02 | Backups leave out job texts, their vectors, kept AI answers and sessions. Waiting AI runs are in them | The first three come back by themselves. A restored session would sign in people who signed out. An approval needs its waiting run |
| 2027-01-02 | A listing without its text counts as changed in the next collection | So a restored database heals itself, whichever program restored it |
| 2027-01-02 | A listing that comes back unchanged keeps the details that AI found | They were overwritten with the gaps of our rules, and the text was never read again |
| 2027-01-02 | The nightly dump reads the whole table of listings, about 38 MB for 14,324 jobs | About 1.1 GB a month, and about 2.4 GB at the limit of 30,000 jobs, of the 5 GB that Neon allows. `pg_dump` cannot leave out columns |
| 2027-01-02 | The database container runs with an init process, here and in CI | Postgres is the first process otherwise, and took a health check that ran out of time for a crash of its own. It restarted in the middle of a restore |
| 2027-01-02 | Browser tests start with a new database every time | The old one had 22,037 applications of earlier runs, which made every run slower and different from CI |
| 2027-01-02 | An undone card goes back to its column at once, without waiting for the lists | The columns load one by one, and a slow one still showed the card, so it was in two places |
| 2027-01-02 | LangGraph loads when the first AI run needs it, or half a minute after the start if a run was interrupted | On a tenth of a processor, Render's free amount, the API answered after 112 s. Without LangGraph and with compiled files it is 66 s, and uses 27 MB less memory |
| 2027-01-02 | The image compiles our Python files when it is built | The service cannot keep files, so every start would compile them again |
| 2027-01-02 | The web app repeats a read for about three minutes while the server wakes | 66 s is our own start. The host needs some time before it, and nothing measured here says how long |
| 2027-01-02 | The waking notice appears when the server is refused, or after 5 seconds without an answer | A host can also hold a request back until the server is awake. Without the notice a page would look broken for a minute |
| 2027-01-02 | A server error without our error code, or a web page in place of data, means that the server is waking | Our API names every error, so such an answer comes from a host in between |
| 2027-01-02 | GitHub starts each deployment: tests, then the database, then Render through its deploy hook | Render can wait for checks by itself, but a job that waits for others may not exist yet when it looks. Then new code would meet old tables |
| 2027-01-02 | `render.yaml` asks only for what the first start needs. Keys for sign-in and AI are added later by hand | A first success after four steps. A change of the file keeps what was added by hand |
| 2027-01-02 | Database, API and web functions all run in Singapore | The closest region that all three offer for the first users in India, and each request crosses between them |
| 2027-01-02 | The request log says how many forwarded addresses came along, never which | The owner can read the right value for `TRUSTED_PROXY_HOPS` after the first deployment, without a tool |
| 2027-01-02 | CI runs the API image with a read-only disk, 512 MB and nothing but variables | It proves that the image depends on no host. Measured: 122 MB after reading a resume and running an agent |
| 2027-01-02 | A start error names the wrong setting and never a value | The library quotes the last settings by default, and those can be keys |
| 2027-01-02 | Sessions that ended are deleted every six hours, and what protects against double saves after 30 days | Nothing removed them before, and no retry comes so late |
| 2027-01-02 | A script copies `docs/` into the learning site when it builds | One source for each page, which stays readable on GitHub |
| 2027-01-02 | Every diagram uses four colors: you, our code, stored data, someone else's service | The same color means the same everywhere, and a check compares the colors that are really drawn |
| 2027-01-02 | Text in a diagram is never smaller than 12 px. On a phone the boxes move closer together instead | Shrunk diagrams fitted the screen, but nobody could read them |
| 2027-01-02 | One Playwright script takes the pictures of the start page and of the user guide | `make pictures` refreshes all of them, always with made-up people |
| 2027-01-02 | `make demo` uses a database of its own, which is made new at every start | A newcomer sees every screen without a key, and the open test sign-in can never reach someone's real applications |
| 2027-01-02 | A test compares the database diagrams with the tables | Diagrams that nobody checks become wrong without anyone noticing |
| 2027-01-02 | The web server of `make dev` and `make demo` listens on this computer only | It listened to the whole network. With the test sign-in on, anyone on the same Wi-Fi could sign in as anyone |
| 2027-01-02 | The data export lists records oldest first | Without an order, two exports of the same data could differ, which once looked like an agent had changed something |
| 2027-01-02 | axe-core runs in the page directly, without the Playwright wrapper | The wrapper opens a second tab for each scan and took 1.3 to 2 seconds. Without it, a scan takes 0.3 to 0.7, so every page and dialog can have one |
| 2027-01-02 | One browser test follows every link from the start page, and checks each page on the way | A list of pages is forgotten when a page is added. The crawl finds it, and reports pages that nothing links to |
| 2027-01-02 | Two older tests at 320 px became part of that crawl | The crawl looks at every page at that width, not only at two |
| 2027-01-02 | Loading, error, offline and waking states of all pages are tested on the phone size only | The states are the same elements at every size. Pictures of the wide sizes are looked at in the design review |
| 2027-01-02 | On a tablet, only the core flows are tested | The layout differs there, the rules do not. All browser tests at three sizes would take 20 minutes |
| 2027-01-02 | Recordings of failed browser tests are made in CI only | They cost time in every test, and here the browser can simply be opened |
| 2027-01-02 | How fast a job or a question can be entered is counted with the keystroke-level model | A robot types in milliseconds. The model gives each key and each look the time that a person needs |
| 2027-01-02 | Coverage is measured inside the database library's greenlets, and CI asks for 80% of `services`, `sources` and `agents` each | Lines after a database call were reported as never run. One limit for all three would let a well-tested part hide a gap |
| 2027-01-02 | Deleting an application answers with the number of questions that go with it | The message can say what is lost, and "Undo" brings them back |
| 2027-01-02 | The API explains a wrong field in our own words, such as "Use at most 500 characters" | The library says what it expected, in the language of programmers |
| 2027-01-02 | Currencies may be written in lower case | "inr" is clear, and refusing it helps nobody |
| 2027-01-02 | A test runs every migration up, down and up again | A downgrade that nobody runs is broken on the day it is needed |
| 2027-01-02 | Lighthouse runs by hand and is not installed | It is large, needs a newer Node than this computer has, and axe checks the same rules on every page in each run |
