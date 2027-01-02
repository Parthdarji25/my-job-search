import type { Route } from "@playwright/test";

import { expect, test } from "./helpers";

test("messy pasted questions are cleaned, checked, then saved", { tag: "@core" }, async ({ app, page }) => {
  const { application } = await app.add({ stage: "interview" });
  await page.goto(`/applications/${application.id}?tab=questions`);
  const text = Array.from({ length: 50 }, (_, n) => `${n + 1}) Question number ${n + 1}?\n\n`).join("");
  await page.getByLabel("Add the questions you were asked").locator("visible=true").fill(text);
  await page.getByRole("button", { name: "Check questions" }).locator("visible=true").click();
  const check = page.getByRole("dialog", { name: "Save 50 questions?" });
  await expect(check.getByLabel("Question 1", { exact: true })).toHaveValue("Question number 1?");
  await check.getByRole("button", { name: "Save questions" }).click();
  await expect(page.getByText("50 questions were saved.")).toBeVisible();
  await expect(page.getByText("Date not set").locator("visible=true").first()).toBeVisible();
  await page.goto("/questions");
  await expect(page.getByText("Question number 7?")).toBeVisible();
});

test("deleting a round says how many questions it holds and can be undone", async ({ app, page }) => {
  const { application } = await app.add({ stage: "interview" });
  await app.post(`/api/applications/${application.id}/questions`, { questions: ["One?", "Two?"] });
  await page.goto(`/applications/${application.id}`);
  await page.getByRole("tab", { name: "Interviews" }).click();
  await page.getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("round was deleted with 2 questions.")).toBeVisible();
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByText("2 questions recorded")).toBeVisible();
});

test("an interview in another timezone shows both times", async ({ app, page }) => {
  const { application } = await app.add({ stage: "interview" });
  await app.post(`/api/applications/${application.id}/interviews`, { kind: "hr", starts_at: "2030-03-10T15:00:00Z", timezone: "America/New_York" });
  await page.goto(`/applications/${application.id}`);
  await page.getByRole("tab", { name: "Interviews" }).click();
  await expect(page.getByRole("tabpanel").getByText("20:30")).toBeVisible();
  await expect(page.getByText("11:00 in America/New York")).toBeVisible();
});

test("home finishes a reminder", { tag: "@core" }, async ({ app, page }) => {
  const { application } = await app.add({ stage: "applied" });
  await app.post("/api/tasks", { title: "Ask for an update", due_at: "2026-01-02T10:00:00Z", application_id: application.id });
  await page.goto("/home");
  await page.getByRole("button", { name: "Mark done: Ask for an update" }).click();
  await expect(page.getByText("Done: Ask for an update.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Today" })).toHaveCount(0);
});

test("home opens an interview on its round, and a finished follow-up can come back", async ({ app, page }) => {
  const { application } = await app.add({ stage: "interview", next_follow_up_at: "2026-01-02T10:00:00Z", description: "Build payment services." });
  await app.post(`/api/applications/${application.id}/interviews`, { kind: "hr", starts_at: new Date(Date.now() + 864e5).toISOString() });
  await page.goto("/home");
  await page.getByRole("button", { name: "Mark done: Backend Engineer" }).click();
  await expect(page.getByRole("heading", { name: "Today" })).toHaveCount(0);
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByText("Follow up: Backend Engineer")).toBeVisible();
  await page.getByRole("region", { name: "Upcoming interviews" }).getByRole("link").click();
  await expect(page.getByRole("tab", { name: "Interviews" })).toHaveAttribute("aria-selected", "true");
  await page.getByRole("button", { name: "Job description" }).click();
  await expect(page.getByText("Build payment services.")).toBeVisible();
  await page.getByRole("button", { name: /^HR round/ }).click();
  await expect(page.getByRole("button", { name: "Add round" })).toBeVisible();
});

test("practice hides the answer and plans the next time", async ({ app, page }) => {
  const { application } = await app.add({ stage: "interview" });
  const [question] = await app.post<{ id: string }[]>(`/api/applications/${application.id}/questions`, { questions: ["What is an index?"] });
  await app.request.patch(`/api/questions/${question!.id}`, { data: { practice_again: true, my_answer: "A sorted copy." }, headers: { Origin: "http://localhost:3101" } });
  await page.goto("/questions/practice");
  await expect(page.getByText("What is an index?")).toBeVisible();
  await expect(page.getByText("A sorted copy.")).toHaveCount(0);
  await page.getByRole("button", { name: "Show answer" }).click();
  await expect(page.getByText("A sorted copy.")).toBeVisible();
  await page.getByRole("button", { name: "Poor" }).click();
  await expect(page.getByText(/You will see it again/)).toBeVisible();
});

test("a spreadsheet is previewed before anything is saved", async ({ app, page }) => {
  await app.add();
  await page.goto("/import");
  await page.getByLabel("Or paste the rows").fill("Role,Employer,Applied\nData Engineer,Acorn,03/11/2026\nBackend Engineer,Juniper Kettle,\n,No title,");
  await page.getByRole("button", { name: "Preview" }).click();
  await expect(page.getByText("1 will be added")).toBeVisible();
  await expect(page.getByText("1 row needs fixing")).toBeVisible();
  await page.getByRole("button", { name: "Add 1 application" }).click();
  await expect(page.getByText("1 application was added")).toBeVisible();
});

test("the applied table filters, sorts and keeps both in the address", async ({ app, page, isMobile }) => {
  await app.add({ stage: "applied", company: "Zebra" });
  await app.add({ stage: "offer", title: "Designer", company: "Acorn" });
  await app.add({ title: "Only saved", company: "Birch" });
  await page.goto("/applied");
  await expect(page.getByRole("link", { name: "Designer" }).locator("visible=true")).toBeVisible();
  await expect(page.getByText("Only saved")).toHaveCount(0);
  await page.getByRole("button", { name: "Filter" }).click();
  await page.getByRole("dialog").getByLabel("Stage").selectOption("offer");
  await page.getByRole("button", { name: "Show results" }).click();
  await expect(page).toHaveURL(/stage=offer/);
  await expect(page.getByText("Zebra")).toHaveCount(0);
  if (!isMobile) {
    await page.getByRole("button", { name: "Company" }).click();
    await expect(page.getByRole("columnheader", { name: "Company" })).toHaveAttribute("aria-sort", "ascending");
  }
  await page.getByLabel("Search title or company").fill("nothing like this");
  await expect(page.getByText("Nothing matches these filters")).toBeVisible();
});

test("setup takes three steps and can be skipped", { tag: "@core" }, async ({ app, page }) => {
  await page.goto("/setup");
  await page.getByLabel("Role you want").fill("Backend engineer");
  await page.getByRole("button", { name: "Save and continue" }).click();
  await page.getByRole("button", { name: "Skip", exact: true }).click();
  await page.getByRole("button", { name: "Add a job" }).click();
  await page.getByLabel("Job title").fill("First job");
  await page.getByLabel("Company").fill("Acorn");
  await page.getByRole("button", { name: "Save job" }).click();
  await page.getByRole("button", { name: "Finish" }).click();
  await expect(page).toHaveURL(/home/);
  await expect(page.getByRole("heading", { name: "Get started" })).toHaveCount(0);
  expect(app.mobile).toBeDefined();
});

test("the calendar link is shown once and can be turned off", async ({ app, page }) => {
  await page.goto("/settings");
  await page.getByRole("button", { name: "Create link" }).click();
  const link = await page.getByLabel("Your private link").inputValue();
  expect((await app.request.get(new URL(link).pathname)).status()).toBe(200);
  await page.getByRole("button", { name: "Turn off" }).click();
  await expect(page.getByText("The calendar link no longer works.")).toBeVisible();
  expect((await app.request.get(new URL(link).pathname)).status()).toBe(404);
});

test("deleting the account needs the email and signs out", async ({ app, page }) => {
  const email = `${crypto.randomUUID()}@example.com`;
  await app.post("/api/auth/test", { email });
  await page.goto("/settings");
  await page.getByRole("button", { name: "Delete account" }).click();
  await page.getByLabel("Type your email to confirm").fill("wrong@example.com");
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByLabel("Type your email to confirm").fill(email);
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page).toHaveURL(/sign-in/);
});

test("a request that the host holds back while the server wakes explains itself", async ({ app, page }) => {
  const held = async (route: Route) => {
    await new Promise((later) => setTimeout(later, 8000));
    await route.continue();
  };
  await page.route("**/api/auth/me", held, { times: 1 });
  await page.goto("/home");
  const notice = page.getByText("Waking the server.");
  await expect(notice).toBeVisible({ timeout: 7500 });
  await expect(page.getByText("Get started")).toBeVisible();
  await expect(notice).toBeHidden();
  expect(app.mobile).toBeDefined();
});

test("offline and waking servers explain themselves", async ({ app, page }) => {
  await page.route("**/api/home", (route) => route.fulfill({ status: 503, json: {} }), { times: 1 });
  await page.route("**/api/auth/me", (route) => route.fulfill({ status: 503, json: {} }), { times: 1 });
  await page.goto("/home");
  await expect(page.getByText("Waking the server.")).toBeVisible();
  await expect(page.getByText("Get started")).toBeVisible();
  await page.context().setOffline(true);
  await page.getByRole("link", { name: "Board" }).locator("visible=true").first().click();
  await expect(page.getByText("You are offline").first()).toBeVisible({ timeout: 15_000 });
  await page.context().setOffline(false);
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("Your board is empty")).toBeVisible();
  expect(app.mobile).toBeDefined();
});
