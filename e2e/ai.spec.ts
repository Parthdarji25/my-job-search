import { byHand, DESCRIPTION, expect, type Page, pdf, RESUME, test } from "./helpers";

// The agents run for real in these tests. The answers of the AI models are the files in e2e/ai-answers.

const INVITATION = `Hi Nila,

Thank you for applying as Backend Engineer at Juniper Kettle. We would like to invite you to a technical interview.

It will be a video call on 15 January 2030 at 15:00 IST and takes 60 minutes. Please send two questions about the team by 12 January 2030.

Asha Rao`;

const openMenuItem = async (page: Page, name: string) => {
  await page.getByRole("button", { name: "More actions" }).click();
  await page.getByRole("menuitem", { name }).click();
};

const PAPER = pdf([
  "Nila Marrow",
  "nila@example.com | +91 98765 43210",
  "SUMMARY",
  "Backend developer with 5 years of Python",
  "WORK EXPERIENCE",
  "Software Engineer, Lantern Works, Mar 2022 - Present",
  "- Built a biling service in Python and FastAPI",
  "SKILLS",
  "Python, FastAPI, PostgreSQL",
]);

test("an uploaded resume is checked, corrected, and adds skills to the profile", async ({ app, page }) => {
  expect(app.mobile).toBeDefined();
  await page.goto("/settings");
  await page.getByLabel("Upload a resume").setInputFiles(PAPER);
  await expect(page.getByRole("heading", { name: "Check your resume" })).toBeVisible();
  await expect(page.getByText("Nila Marrow, nila@example.com, +91 98765 43210")).toBeVisible();
  await page.getByRole("button", { name: /Built a biling service/ }).click();
  await page.getByLabel("Text", { exact: true }).fill("Built a billing service in Python and FastAPI");
  await page.getByRole("button", { name: "Done" }).click();
  await page.getByRole("button", { name: "Everything is right, save it" }).click();
  await expect(page.getByText("is ready. AI can use it now.")).toBeVisible();
  await page.getByRole("button", { name: "Add 3 skills to my profile" }).click();
  await expect(page.getByText("The skills are in your profile.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Built a billing service in Python and FastAPI")).toBeVisible();
  await page.goto("/settings");
  await expect(page.getByLabel("Skills")).toHaveValue("Python, FastAPI, PostgreSQL");
  await expect(page.getByRole("link", { name: /From cv\.pdf/ })).toBeVisible();
});

test("a resume uploaded during the setup fills in the skills", async ({ app, page }) => {
  expect(app.mobile).toBeDefined();
  await page.goto("/setup");
  await page.getByLabel("Role you want").fill("Backend engineer");
  await page.getByRole("button", { name: "Save and continue" }).click();
  await page.getByLabel("Upload your resume").setInputFiles(pdf([]));
  await expect(page.getByText("You can also type your resume in")).toHaveCount(1);
  await expect(page.getByText("typing your main skills below is enough")).toBeVisible();
  await page.getByLabel("Upload your resume").setInputFiles(PAPER);
  await expect(page.getByText("We read cv.pdf and found 3 skills.")).toBeVisible();
  await expect(page.getByLabel("Your main skills")).toHaveValue("Python, FastAPI, PostgreSQL");
  await page.getByRole("button", { name: "Save and continue" }).click();
  await page.getByRole("button", { name: "Finish without a job" }).click();
  await expect(page).toHaveURL(/home/);
  await page.goto("/settings");
  await expect(page.getByLabel("Skills")).toHaveValue("Python, FastAPI, PostgreSQL");
});

test("a scanned file says why it cannot be read, and typing the resume works", async ({ app, page }) => {
  expect(app.mobile).toBeDefined();
  await page.goto("/settings");
  await page.getByLabel("Upload a resume").setInputFiles(pdf([]));
  await expect(page.getByRole("alert").filter({ hasText: "it is probably a scan or a picture" })).toBeVisible();
  await page.getByRole("link", { name: "Type it in" }).click();
  await page.getByRole("region", { name: "Experience" }).getByRole("button", { name: "Add a line" }).click();
  await page.getByLabel("Text", { exact: true }).fill("Cook, The Lindworm, 2020 - 2024\n- Made desserts for 200 guests");
  await page.getByRole("button", { name: "Done" }).click();
  await page.getByRole("button", { name: "Save resume" }).click();
  await expect(page.getByRole("heading", { name: "My resume" })).toBeVisible();
  await expect(page.getByRole("button", { name: /Made desserts for 200 guests/ })).toBeVisible();
});

test("a removed resume line comes back with Undo and keeps later corrections", async ({ app, page }) => {
  const { id } = await app.post<{ id: string }>("/api/resumes", RESUME);
  await page.goto(`/resumes/${id}`);
  await page.getByRole("button", { name: /Wrote tests for the payment code/ }).click();
  await page.getByRole("button", { name: "Remove", exact: true }).click();
  await page.getByRole("button", { name: /Moved the order tables/ }).click();
  await page.getByLabel("Text", { exact: true }).fill("Moved all tables to PostgreSQL");
  await page.getByRole("button", { name: "Done" }).click();
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByRole("button", { name: /Wrote tests for the payment code/ })).toBeVisible();
  await expect(page.getByRole("button", { name: /Moved all tables to PostgreSQL/ })).toBeVisible();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Your changes were saved.")).toBeVisible();
});

test("a tailored resume is decided change by change, and the old version stays", { tag: "@core" }, async ({ app, page }) => {
  const { id: resume } = await app.post<{ id: string }>("/api/resumes", RESUME);
  const { application } = await app.add({ description: DESCRIPTION });
  await page.goto(`/applications/${application.id}?tab=documents`);
  await page.getByRole("button", { name: "Suggest changes for this job" }).click();
  await page.getByRole("link", { name: "Review and save" }).click();
  await expect(page.getByRole("heading", { name: "Resume and letter for this job" })).toBeVisible();
  // The fact check took out what the resume does not prove, and says so.
  await page.getByText("2 sentences were left out").click();
  await expect(page.getByText("I have led a team of 12 people.")).toBeVisible();
  await expect(page.getByText("Because of: Kubernetes")).toBeVisible();
  if (app.mobile) {
    await expect(page.getByRole("heading", { name: "Change 1 of 3" })).toBeVisible();
    await page.getByRole("button", { name: "Use it" }).click();
    await expect(page.getByText("Is this true?")).toBeVisible();
    await page.getByRole("button", { name: "Skip" }).click();
    await expect(page.getByLabel("Cover letter")).toHaveValue(/Dear Juniper Kettle team/);
    await page.getByRole("button", { name: "Use it" }).click();
    await expect(page.getByRole("heading", { name: "Your choices" })).toBeVisible();
  } else {
    await expect(page.getByRole("checkbox", { name: /Built an order API/ })).toBeChecked();
    // Words that only the job uses need the person, so this one starts switched off.
    await expect(page.getByText("Is this true?")).toBeVisible();
    await expect(page.getByRole("checkbox", { name: /Moved the order data models/ })).not.toBeChecked();
  }
  await page.getByLabel("Name of the new version").fill("CV for Juniper Kettle");
  await page.getByRole("button", { name: "Save 1 change and the letter" }).click();
  await expect(page.getByLabel("Resume used").locator("option:checked")).toHaveText("CV for Juniper Kettle");
  await expect(page.getByText("Dear Juniper Kettle team,")).toBeVisible();
  await page.getByRole("link", { name: "Open it" }).click();
  await expect(page.getByRole("button", { name: /Built an order API in Python/ })).toBeVisible();
  await expect(page.getByRole("button", { name: /Moved the order tables to PostgreSQL/ })).toBeVisible();
  await page.goto(`/resumes/${resume}`);
  await expect(page.getByRole("button", { name: /Built an order service in Python/ })).toBeVisible();
  await page.goto(`/applications/${application.id}?tab=timeline`);
  await expect(page.getByText("suggested by AI and approved by you").first()).toBeVisible();
});

test("an email becomes a stage, an interview and a reminder after approval", async ({ app, page }) => {
  const { application } = await app.add({ stage: "applied" });
  await page.goto("/home");
  await page.getByRole("button", { name: "Paste an email" }).click();
  await page.getByLabel("Email from a recruiter").fill(INVITATION);
  await page.getByRole("button", { name: "Read the email" }).click();
  await expect(page.getByLabel("Starts")).toHaveValue("2030-01-15T15:00");
  await expect(page.getByLabel("When")).toHaveValue(/^2030-01-12/);
  const before = await (await app.request.get(`/api/applications/${application.id}`)).json();
  expect(before.stage).toBe("applied");
  await page.getByRole("button", { name: "Save 3 changes" }).click();
  await expect(page.getByText("Backend Engineer was updated.")).toBeVisible();
  await page.getByRole("button", { name: "Open", exact: true }).click();
  await expect(page).toHaveURL(/\/applications\//);
  await expect(page.getByRole("combobox", { name: "Stage" })).toHaveValue("interview");
  await expect(page.getByText("Send two questions about the team")).toBeVisible();
  await expect(page.getByRole("button", { name: /Technical round/ })).toBeVisible();
});

test("without an answer from AI, simple rules read the email and nothing changes on no", async ({ app, page }) => {
  const { application } = await app.add({ stage: "applied" });
  await page.goto(`/applications/${application.id}`);
  if (app.mobile) await openMenuItem(page, "Paste an email about this job");
  else await page.getByRole("button", { name: "Paste an email" }).click();
  await page.getByLabel("Email from a recruiter").fill("Dear Nila, unfortunately we have decided to go ahead with other candidates. We wish you all the best.");
  await page.getByRole("button", { name: "Read the email" }).click();
  await expect(page.getByText("Worked out with simple rules, without AI.")).toBeVisible();
  await expect(page.getByLabel("Move to")).toHaveValue("rejected");
  await page.getByRole("button", { name: "Change nothing" }).click();
  await expect(page.getByText("Nothing was changed.")).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Stage" })).toHaveValue("applied");
});

test("an interview pack says which questions you were asked before", { tag: "@core" }, async ({ app, page }) => {
  await app.post("/api/resumes", RESUME);
  const { application } = await app.add({ stage: "interview", description: DESCRIPTION });
  await app.post(`/api/applications/${application.id}/questions`, { questions: ["What is an index?"] });
  await page.goto(`/applications/${application.id}?tab=interviews`);
  await page.getByRole("button", { name: "Prepare with AI" }).click();
  const asked = page.getByRole("listitem").filter({ hasText: "You were asked this" });
  await expect(asked).toContainText("What is an index?");
  await expect(page.getByText("AI suggestion")).toHaveCount(2);
  await page.getByText("Outline from your resume").click();
  await expect(page.getByText("It worked without downtime.")).toBeVisible();
  // It is still there after a reload, because the server keeps it.
  await page.reload();
  await expect(asked).toContainText("What is an index?");
});

test("five questions are saved in under a minute, and the bank and the next interview pack have them", { tag: "@core" }, async ({ app, page }) => {
  await app.post("/api/resumes", RESUME);
  const { application } = await app.add({ stage: "interview", description: DESCRIPTION });
  const asked = ["What is an index?", "What does ACID mean?", "How do you find a slow query?", "Why do you want to leave?", "When can you start?"];
  await page.goto("/board");
  await expect(page.getByRole("link", { name: "Backend Engineer" })).toBeVisible();
  const started = Date.now();
  await page.getByRole("link", { name: "Backend Engineer" }).click();
  await page.getByRole("tab", { name: "Questions asked" }).click();
  await page.getByLabel("Add the questions you were asked").filter({ visible: true }).fill(asked.join("\n"));
  await page.getByRole("button", { name: "Check questions" }).filter({ visible: true }).click();
  await page.getByRole("dialog", { name: "Save 5 questions?" }).getByRole("button", { name: "Save questions" }).click();
  await expect(page.getByText("5 questions were saved.")).toBeVisible();
  const clicks = 5;
  expect((Date.now() - started) / 1000 + byHand(asked.join("\n"), clicks)).toBeLessThan(60);

  await page.goto("/questions");
  for (const question of asked) await expect(page.getByText(question)).toBeVisible();

  await page.goto(`/applications/${application.id}?tab=interviews`);
  await page.getByRole("button", { name: "Prepare with AI" }).click();
  const recorded = page.getByRole("listitem").filter({ hasText: "You were asked this" });
  await expect(recorded).toHaveCount(5);
  for (const [n, question] of asked.entries()) await expect(recorded.nth(n)).toContainText(question);
});

test("AI suggests a topic, a better answer and follow-up questions", async ({ app, page }) => {
  await app.post("/api/resumes", RESUME);
  const { application } = await app.add({ stage: "interview" });
  await app.post(`/api/applications/${application.id}/questions`, { questions: ["How does an index help?"] });
  await page.goto(`/applications/${application.id}?tab=questions`);
  await page.getByRole("button", { name: /AI help with/ }).locator("visible=true").click();
  const help = page.getByRole("dialog", { name: "Help with this question" });
  await help.getByRole("button", { name: "Suggest a topic" }).click();
  await expect(help.getByLabel("Suggested topic")).toHaveValue("Databases");
  await help.getByRole("button", { name: "Save topic" }).click();
  await expect(page.getByText("The topic is now Databases.")).toBeVisible();
  await help.getByRole("button", { name: "Improve my answer" }).click();
  await expect(help.getByLabel("Suggested answer")).toHaveValue(/At Lantern Works I moved the order tables/);
  await expect(help.getByLabel("Suggested answer")).not.toHaveValue(/90%/);
  await help.getByRole("button", { name: "Save this answer" }).click();
  await expect(page.getByText("Saved as your better answer.")).toBeVisible();
  await help.getByRole("button", { name: "Suggest follow-up questions" }).click();
  await expect(help.getByText("What is a composite index?")).toBeVisible();
});

test("the assistant answers with links, and the chat is there when you come back", async ({ app, page }) => {
  await app.add({ stage: "interview" });
  await page.goto("/assistant");
  await page.getByRole("button", { name: "What is in the interview stage?" }).click();
  await expect(page.getByText("You have 1 application in the interview stage")).toBeVisible();
  await page.getByRole("link", { name: /Backend Engineer, Juniper Kettle/ }).click();
  await expect(page).toHaveURL(/\/applications\//);
  await page.goBack();
  await expect(page.getByText("You have 1 application in the interview stage")).toBeVisible();
  await page.getByLabel("Your question or an email").fill(INVITATION);
  await page.getByRole("button", { name: "Ask" }).click();
  await expect(page.getByRole("button", { name: /^Save \d changes$/ })).toBeVisible();
  await page.getByRole("button", { name: "Start again" }).click();
  await page.getByRole("button", { name: "Find remote Python jobs" }).click();
  await expect(page.getByText("These open jobs are remote and name Python.")).toBeVisible();
  await expect(page.getByRole("link", { name: /Backend Engineer, Internal Tools/ })).toBeVisible();
});

test("pasted job text fills in the empty fields of the Add form, next to a chosen resume", async ({ app, page }) => {
  const { id: resume } = await app.post<{ id: string }>("/api/resumes", RESUME);
  await page.goto("/board");
  await app.openAdd();
  const form = page.getByRole("dialog", { name: "Add a job" });
  await form.getByLabel("Job title").fill("My own title");
  await form.getByRole("button", { name: "Or paste the job text" }).click();
  await form.getByLabel("Job description").fill("Quiet Turbine looks for a Platform Engineer in Pune, hybrid, Full-time. The salary is INR 24 to 36 lakh a year. You know Python and Docker.");
  await form.getByRole("button", { name: "Fill in from this text" }).click();
  await expect(form.getByText(/^Filled in by AI: /)).toBeVisible();
  await expect(form.getByLabel("Company")).toHaveValue("Quiet Turbine");
  await expect(form.getByLabel("Job title")).toHaveValue("My own title");
  await form.getByText(/^More details/).click();
  await form.getByLabel("Resume used").selectOption({ label: RESUME.name });
  await form.getByRole("button", { name: "Save job" }).click();
  await expect(page.getByText("was added to Saved")).toBeVisible();
  const { items } = await (await app.request.get("/api/applications")).json();
  const saved = await (await app.request.get(`/api/applications/${items[0].id}`)).json();
  expect(saved.resume_version_id).toBe(resume);
});

test("the match is explained in words, and the score stays the one from code", async ({ app, page }) => {
  await app.request.patch("/api/profile", { data: { skills: ["Python"], target_roles: ["Backend Engineer"] }, headers: { Origin: "http://localhost:3101" } });
  const { application } = await app.add({ description: DESCRIPTION });
  await page.goto(`/applications/${application.id}`);
  await page.getByRole("button", { name: "Explain how this job fits me" }).click();
  await expect(page.getByRole("status").getByText("The answer is ready.")).toBeAttached();
  await expect(page.getByText("Python is the skill this job names first")).toBeVisible();
  await expect(page.getByText("The job names Kubernetes, and your profile does not.")).toBeVisible();
});

const usage = (values: Record<string, unknown>) => ({ json: { ready: true, used: 3, limit: 15, resets_at: "2030-01-02T00:00:00Z", again_at: null, ...values } });

test("a server without AI says so, and everything else works", async ({ app, page }) => {
  await page.route("**/api/agents/usage", (route) => route.fulfill(usage({ ready: false })));
  await app.post("/api/resumes", RESUME);
  const { application } = await app.add({ description: DESCRIPTION });
  await page.goto("/settings");
  await expect(page.getByText("AI is not set up on this server. Everything else works without it.")).toBeVisible();
  await page.goto(`/applications/${application.id}?tab=documents`);
  await expect(page.getByText("AI is not set up on this server.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Suggest changes for this job" })).toHaveCount(0);
  await page.getByRole("button", { name: "Write one" }).click();
  await page.getByLabel("Your letter").fill("Dear team, I would like to work with you.");
  await page.getByRole("button", { name: "Save letter" }).click();
  await expect(page.getByText("The cover letter was saved.")).toBeVisible();
});

test("when the day's AI amount is used up, it says when it starts again and keeps the text", async ({ app, page }) => {
  await app.add({ stage: "applied" });
  await page.route("**/api/agents/runs", (route) =>
    route.fulfill({ status: 429, json: { error: { code: "ai_allowance", message: "You have used your 15 AI runs for today.", fields: { again_at: "2030-01-02T00:00:00Z" } } } }),
  );
  await page.goto("/home");
  await page.getByRole("button", { name: "Paste an email" }).click();
  await page.getByLabel("Email from a recruiter").fill(INVITATION);
  await page.getByRole("button", { name: "Read the email" }).click();
  await expect(page.getByText("You have used your 15 AI runs for today. AI is available again on")).toBeVisible();
  await expect(page.getByLabel("Email from a recruiter")).toHaveValue(INVITATION);
});

test("a suggestion for a deleted application can no longer be used", async ({ app, page }) => {
  await app.post("/api/resumes", RESUME);
  const { application } = await app.add({ description: DESCRIPTION });
  const run = await app.runAgent({ agent: "tailor", application_id: application.id });
  await app.request.delete(`/api/applications/${application.id}`, { headers: { Origin: "http://localhost:3101" } });
  await page.goto(`/suggestions/${run}`);
  await expect(page.getByText("This suggestion can no longer be used.")).toBeVisible();
});
