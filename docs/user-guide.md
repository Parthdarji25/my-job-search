# User guide

This page shows how to run your job search with JobPilot, from the first saved job to an offer.

```mermaid
flowchart LR
  S[Saved]:::web --> A[Applied]:::web --> C[Screening]:::web --> I[Interview]:::web --> O[Offer]:::web --> Y[Accepted]:::web
  A --> R[Rejected or<br/>withdrawn]:::web
  I -->|next round| I
  classDef web fill:#dbeafe,stroke:#1d4ed8,color:#111827
```

The way of one application through its stages. It can skip a stage, go back, and end at any point.

The numbers in the pictures belong to the steps below them. All people and companies in the pictures are made up.

## Sign in and set up
1. Open the site and choose **Continue with Google** or **Continue with GitHub**. There is no password to remember.
2. Say which role you want, and where. This decides which jobs fit you.
3. Upload your resume, or type your main skills.
4. Add your first job, or [import a spreadsheet](#bring-your-spreadsheet).

You can skip every step and change everything later in **Settings**.

## Home shows what needs you today

![Home with the number of applications in each stage, suggestions that wait for a decision, reminders for today, and the next interviews](images/guide/home.webp)

1. **Your stages.** Choose a number to see those applications.
2. **Waiting for your decision.** Suggestions from AI. Nothing changes before you say yes.
3. **Today.** Your reminders. Late ones are red.
4. **Upcoming interviews.** Further down, Home asks for the questions of your last interviews and lists applications that had no news for 14 days.

## Add a job
Choose **Add** on any page, or press **N**.

![The form to add a job, with I already applied chosen, a title, a company and a date in the past](images/guide/add.webp)

1. Say whether you have applied. A job you want goes to **Saved**. A job you applied to goes to **Applied**, or to the stage it has reached.
2. Type the job title and the company. Nothing else is required.
3. Did you apply earlier? Change the date.
4. Save. **Save and add another** keeps the date and the place where you found the job, which helps with a long list.

The form can also fill itself in:

| You have | Do this | What happens |
|---|---|---|
| A link from Greenhouse, Lever or Ashby | Paste it and choose **Fill in** | The official listing fills in the form |
| The text of a job ad | Choose **Or paste the job text** | AI fills in the fields that are still empty. Check them before you save |
| Any other link | Paste it, and the job text below it | The link is kept. JobPilot does not read pages of other job sites |

If you already track the job, the form says so and offers to open it. If you close the page too early, your text is still there when you come back.

## Find jobs

![The list of jobs on the left and one job on the right, with a saved search and the table that explains the score](images/guide/jobs.webp)

1. Search by job, skill or company, and by place. **Filters** has more: remote, level, salary, date and source.
2. Keep a search with **Save this search**. It then counts new jobs, here and on Home.
3. See how well a job fits you, and how the score is made. Skills count most.
4. Save the job. It goes to your board, with its description if the source allows a copy.

New jobs arrive every six hours from official sources. **Apply** opens the page of the company. JobPilot never applies for you.

## Move applications forward

![The board with the columns Saved, Applied and Screening](images/guide/board.webp)

1. Drag a card by its handle into another stage.

| You use | Move a card like this |
|---|---|
| A mouse | Drag the handle |
| A phone | Tap the two arrows on the card, then the stage |
| Only the keyboard | Go to the handle, press space, choose with the arrow keys, press space again |

Was it the wrong stage? **Undo** is there for ten seconds.

Choose a card to open the application.

![One application with its stage, six tabs, details and a form for reminders](images/guide/application.webp)

1. You can change the stage here too.
2. The tabs keep everything about this application together.
3. Set a reminder. It shows on Home when its day comes.

| Tab | What is in it |
|---|---|
| Overview | Details, reminders and the people you talk to |
| Timeline | Everything that happened, with dates. Nobody can change it later |
| Interviews | Each round: type, date, interviewer and result |
| Questions asked | What they asked you in each round |
| Documents | The resume you used, your letter, and the saved job description |
| Notes | Your own notes. AI never gets them |

**Applied jobs** in the menu lists everything you sent, with a filter for **No reply for 14 days**. **All applications** shows every stage in one table. There you can sort, filter, and move many at once.

## See interviews in your calendar
1. Open **Settings**, then **Calendar feed**, and choose **Create link**.
2. Copy the link. It is shown only once.
3. In Google Calendar, Outlook or Apple Calendar, add a calendar **from a link** and paste it.

Interviews and reminders then appear there, and stay up to date. Anyone with the link can read them. **Replace link** or **Turn off** ends the old link at once.

## Write down what they asked you
Do this soon after the interview, while you remember.

![The questions of one interview round, with three new questions pasted below them](images/guide/questions.webp)

1. Choose the round. If there is none yet, we make one.
2. Type or paste the questions, one on each line.
3. Check them.

![The same three questions without numbers and dashes, ready to save](images/guide/questions-check.webp)

Numbers and dashes are gone. Correct a question or remove it, then save.

Later you can add more with **Edit**: the topic, how hard it was, what you answered, how it went, and a better answer.

## Practice
The **Question bank** holds the questions of all your interviews.

![The question bank with filters for company, topic, round and result](images/guide/question-bank.webp)

Filter it by company before the next round. **Find similar** shows where you heard almost the same question. Then choose **Practice**.

![One question in practice, with the saved answer and the choices poor, okay and good](images/guide/practice.webp)

Say your answer out loud before you show the saved one. Then say how it went:

| How it went | The question comes back |
|---|---|
| Poor | Tomorrow |
| Okay | After 3 days |
| Good | After 7 days, then after 14, 28, and so on |

## Let AI help
AI works for you in the background, and three rules always hold:

- **It changes nothing alone.** Each result waits until you save it.
- **It may use only your own facts.** Your resume proves them, or you confirm them.
- **It never sees who you are.** Your name, email, phone number and address are taken out first.

You have 15 AI runs a day. **Settings** shows how many are left. Without AI, everything else on this page still works.

### Add your resume
Upload it in **Settings**, as PDF or Word with up to 2 MB.

![What was read from a resume, line by line, with a button to save it](images/guide/resume.webp)

Check what we read, and select a line to correct it. AI uses a resume only after you have saved it here.

### Fit your resume to a job
Open the application, then **Documents**, and choose **Suggest changes for this job**. The job description must be there.

![Suggested changes next to the current lines of the resume, one of them with the question Is this true](images/guide/tailored.webp)

1. Some sentences were left out because your resume does not prove them. Open this line to read them.
2. Decide for each change whether you want it. **Change the wording** lets you write it yourself.
3. **Is this true?** marks words that come from the job and not from you. Switch the change on only if they are true.

Saving makes a new version of your resume. The old one stays as it was. A cover letter waits further down the page.

### Understand a match
Choose **Explain this match** on a job.

![An explanation of a match: what speaks for you, what is missing, and a next step](images/guide/match.webp)

The score comes from code and does not change. AI only explains it.

### Paste an email from a recruiter
Choose **Paste an email** on Home.

![What was read from an invitation: a new stage, an interview with date and time, and a reminder](images/guide/email.webp)

1. The sentence from the email that this rests on.
2. Switch off what you do not want, and correct the rest.
3. Save, or change nothing.

The email itself is not kept.

### Prepare for the next round
Open the application, then **Interviews**, and choose **Prepare with AI**.

![Likely questions for the next round, labeled You were asked this or AI suggestion](images/guide/prepare.webp)

Questions you were really asked come first, with your weak ones at the top. Each item says where it comes from.

### Ask the assistant
Ask about your own applications in plain words.

![The assistant lists five applications that got no reply for 14 days](images/guide/assistant.webp)

Choose a row to open the application. You can also ask for jobs, or paste an email here.

## See what works

![Insights: how many applications got an answer, and how far applications get](images/guide/insights.webp)

**Insights** counts only your own applications. It shows how far they get, how long each step takes, which source and which resume bring answers, and which topics are hard for you.

## On a phone

![Three phone screens: Home, the board with one stage at a time, and the form to add a job](images/guide/phone.webp)

Everything works on a phone. The bar at the bottom has the places you need most, and **More** has the rest. To get an icon next to your other apps, open the menu of your browser and choose **Add to Home Screen**.

## On a keyboard

| Press | To |
|---|---|
| N | Add a job |
| Ctrl or Cmd, and K | Go to a page or find an application |
| Ctrl or Cmd, and Enter | Save the open form |
| Ctrl or Cmd, and Z | Undo the last move or delete while its message shows |
| G, then H | Home |
| G, then J | Jobs |
| G, then B | Board |
| G, then A | Applied jobs |
| G, then Q | Question bank |
| G, then I | Insights |
| G, then S | Assistant |
| ? | Show this list |

## Your data belongs to you

### Bring your spreadsheet
Save it as CSV. Then open **All applications** and choose **Import CSV**.

![A preview of three rows from a spreadsheet, with the columns that were recognized and one row that is already tracked](images/guide/import.webp)

Check which column is which, and how dates are written. Rows you already track are left out. Nothing is saved before you choose **Add**.

### Take it with you, or delete it
- **Settings**, then **Your data**, downloads everything. The CSV file opens in a spreadsheet, and the JSON file holds every record.
- **Settings**, then **Delete account**, removes every application, question, note and file. It cannot be undone.

## When something goes wrong

| You see | It means | Do this |
|---|---|---|
| Waking the server | The server sleeps when nobody uses it | Wait one or two minutes. The page loads by itself |
| You are offline | Your connection is gone | Stay on the page. What you typed is still there, and you can save it later |
| This application was changed somewhere else | You edited it in another tab or on another device | Compare both versions and choose what to keep |
| AI is not set up on this server | Nobody added keys for AI | Do the step by hand. The page says how |
| This file has no text in it | The resume is a picture, for example a scan | Save it from Word as PDF, or type it in |
| We keep this link, but cannot read that site | The site has no official way to read jobs | Paste the job text below the link |
