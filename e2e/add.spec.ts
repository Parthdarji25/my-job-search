import { expect, test } from "./helpers";

test("a tracked job warns, opens the old one or is added anyway", async ({ app, page }) => {
  await app.add();
  await page.goto("/board");
  await app.openAdd();
  const form = page.getByRole("dialog", { name: "Add a job" });
  await form.getByLabel("Job title").fill("Backend engineer");
  await form.getByLabel("Company").fill("Juniper Kettle");
  await form.getByRole("button", { name: "Save job" }).click();
  await expect(form.getByText("You already track")).toBeVisible();
  await expect(form.getByRole("link", { name: "Open it" })).toHaveAttribute("href", /applications/);
  await form.getByRole("button", { name: "Add anyway" }).click();
  await expect(page.getByText("was added to Saved")).toBeVisible();
});

test("a draft survives a reload, and is gone after saving", async ({ app, page }) => {
  await page.goto("/board");
  await app.openAdd();
  await page.getByLabel("Job title").fill("Half-typed job");
  await page.reload();
  await app.openAdd();
  await expect(page.getByText("We restored what you typed earlier.")).toBeVisible();
  await expect(page.getByLabel("Job title")).toHaveValue("Half-typed job");
  await page.getByLabel("Company").fill("Acorn");
  await page.getByRole("button", { name: "Save job" }).click();
  await expect(page.getByText("was added to Saved")).toBeVisible();
  await app.openAdd();
  await expect(page.getByLabel("Job title")).toHaveValue("");
});

test("an ended session signs in again and restores the draft", async ({ app, page, context }) => {
  const email = `${crypto.randomUUID()}@example.com`;
  await app.post("/api/auth/test", { email });
  await page.goto("/board");
  await app.openAdd();
  await page.getByLabel("Job title").fill("Kept job");
  await page.getByLabel("Company").fill("Acorn");
  await context.clearCookies();
  await page.getByRole("button", { name: "Save job" }).click();
  await expect(page).toHaveURL(/sign-in\?next=%2Fboard/);
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Sign in for testing" }).click();
  await expect(page).toHaveURL(/\/board$/);
  await app.openAdd();
  await expect(page.getByLabel("Job title")).toHaveValue("Kept job");
});

test("save and add another keeps the source and date", async ({ app, page }) => {
  await page.goto("/board");
  await app.openAdd();
  const form = page.getByRole("dialog", { name: "Add a job" });
  await form.getByText("I already applied").click();
  await form.getByLabel("Job title").fill("First");
  await form.getByLabel("Company").fill("Acorn");
  await form.getByLabel("Applied on").fill("2026-02-03");
  await form.getByText("More details").click();
  await form.getByLabel("Found on").fill("Referral");
  await form.getByRole("button", { name: "Save and add another" }).click();
  await expect(form.getByText("First at Acorn was added").last()).toBeVisible();
  await expect(form.getByLabel("Job title")).toHaveValue("");
  await expect(form.getByLabel("Applied on")).toHaveValue("2026-02-03");
  await expect(form.getByLabel("Found on")).toHaveValue("Referral");
});

test("contact, note and follow-up are saved with the job", async ({ app, page }) => {
  await page.goto("/board");
  await app.openAdd();
  const form = page.getByRole("dialog", { name: "Add a job" });
  await form.getByLabel("Job title").fill("Full record");
  await form.getByLabel("Company").fill("Acorn");
  await form.getByText("More details").click();
  await form.getByLabel("Next follow-up").fill("2030-02-03T10:00");
  await form.getByLabel("Contact name").fill("Asha Rao");
  await form.getByLabel("Contact email").fill("asha@example.com");
  await form.getByLabel("Note").fill("Met at a meetup");
  await form.getByRole("button", { name: "Save job" }).click();
  await page.getByRole("link", { name: "Full record" }).click();
  await expect(page.getByText("Asha Rao")).toBeVisible();
  await expect(page.getByText(/3 Feb/)).toBeVisible();
  await page.getByRole("tab", { name: "Notes" }).click();
  await expect(page.getByText("Met at a meetup")).toBeVisible();
});

test("server field errors appear on the field and nothing is lost", async ({ app, page }) => {
  await page.goto("/board");
  await app.openAdd();
  const form = page.getByRole("dialog", { name: "Add a job" });
  await form.getByLabel("Job title").fill("Engineer");
  await form.getByLabel("Company").fill("Acorn");
  await form.getByText("More details").click();
  await form.getByLabel("Salary from").fill("200");
  await form.getByLabel("Salary to").fill("100");
  await form.getByRole("button", { name: "Save job" }).click();
  await expect(form.getByText("The maximum must be at least the minimum.")).toBeVisible();
  await expect(form.getByLabel("Salary to")).toHaveAttribute("aria-invalid", "true");
  await expect(form.getByLabel("Job title")).toHaveValue("Engineer");
});

test("keyboard: N opens, Ctrl+Enter saves, Ctrl+K finds", async ({ page, app, isMobile }) => {
  test.skip(isMobile, "Keyboard shortcuts are for desktop");
  await app.add({ title: "Findable role" });
  await page.goto("/board");
  await expect(page.getByRole("link", { name: "Findable role" })).toBeVisible();
  await page.keyboard.press("n");
  await page.keyboard.type("Typed job");
  await page.getByLabel("Company").fill("Acorn");
  await page.keyboard.press("Control+Enter");
  await expect(page.getByText("Typed job at Acorn was added")).toBeVisible();
  await page.keyboard.press("Control+k");
  await page.keyboard.type("findable");
  await expect(page.getByRole("option", { name: /Findable role/ })).toBeVisible();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/applications\//);
});
