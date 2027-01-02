import { type Page } from "@playwright/test";

import { expect, test } from "./helpers";

const results = (page: Page) => page.getByRole("region", { name: "Results" });
const jobs = (page: Page) => results(page).getByRole("list", { name: "Jobs", exact: true }).getByRole("link");

/** The fictional listings come from app/jobs/seed_listings.py. */
async function findJob(page: Page, q: string) {
  const { items } = await (await page.request.get(`/api/jobs?q=${encodeURIComponent(q)}`)).json();
  return items[0] as { id: string; title: string; company: string };
}

const width = (page: Page) => page.viewportSize()!.width;
/** Phones and tablets show the list or a job, never both. */
const oneAtATime = (page: Page) => width(page) < 1024;

/** Filters sit beside the list on a wide screen, and otherwise in a sheet. */
async function openFilters(page: Page) {
  if (width(page) >= 1280) return page.getByRole("region", { name: "Filters" });
  await page.getByRole("button", { name: /^Filters/ }).click();
  return page.getByRole("dialog", { name: "Filters" });
}

test("a visitor searches, filters and opens a job without an account", { tag: "@core" }, async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Browse jobs without an account" }).click();
  await expect(page.getByRole("heading", { name: "Jobs", level: 1 })).toBeVisible();
  await page.getByLabel("Job, skill or company").fill("python");
  await expect(page).toHaveURL(/q=python/);
  await page.getByLabel("Place").fill("Bangalore");
  await expect(page).toHaveURL(/location=Bangalore/);
  await expect(jobs(page).filter({ hasText: "Berlin" })).toHaveCount(0);
  await expect(jobs(page).filter({ hasText: "Bengaluru, India" }).first()).toBeVisible();
  const filters = await openFilters(page);
  await filters.getByLabel("Senior", { exact: true }).check();
  await expect(page).toHaveURL(/seniority=senior/);
  if (width(page) < 1280) await filters.getByRole("button", { name: /^Show \d+ jobs?$/ }).click();
  await jobs(page).filter({ hasText: "Banyan Ledger" }).click();
  await expect(page.getByRole("heading", { name: "Senior Backend Engineer", level: 1 })).toBeVisible();
  await expect(page.getByRole("link", { name: /^Apply on Lever/ })).toHaveAttribute("href", /^https:/);
  await expect(page.getByRole("link", { name: "Sign in to save" })).toHaveAttribute("href", /next=%2Fjobs%2F[\w-]+%3Fq%3Dpython%26location%3DBangalore/);
  if (oneAtATime(page)) {
    await expect(results(page)).toBeHidden();
    await page.getByRole("link", { name: "All jobs" }).click();
  }
  await expect(page.getByLabel("Job, skill or company")).toHaveValue("python");
  await expect(jobs(page).filter({ hasText: "Banyan Ledger" })).toBeVisible();
});

test("no result says which filter to remove", async ({ page }) => {
  await page.goto("/jobs?q=django&location=Mumbai");
  await expect(page.getByRole("heading", { name: "No job fits all of this" })).toBeVisible();
  await page.getByRole("button", { name: "Remove the place: 1 job" }).click();
  await expect(page).toHaveURL(/\/jobs\?q=django$/);
  await expect(jobs(page)).toHaveText([/Django Developer/]);
});

test("facts the source does not give say so, and one job from two sources is one card", async ({ page }) => {
  const plain = await findJob(page, "full stack developer");
  await page.goto(`/jobs/${plain.id}`);
  await expect(page.getByText("Not stated")).toHaveCount(4);
  const shared = await findJob(page, "platform engineer");
  await page.goto(`/jobs/${shared.id}?q=platform+engineer`);
  await expect(page.getByRole("heading", { name: "Listed on" })).toBeVisible();
  await expect(page.getByRole("article").getByRole("link", { name: "Jobs by Arbeitnow" })).toBeVisible();
});

test.describe("a reader far from the server", () => {
  test.use({ locale: "de-DE", timezoneId: "America/Los_Angeles" });
  test("gets the same text from the server and the browser", async ({ page }) => {
    const job = await findJob(page, "data engineer");
    await page.goto(`/jobs/${job.id}`);
    // The list beside the job, hidden on phones, holds the same text once it has loaded.
    await expect(page.getByRole("article").getByText("₹20L to ₹32L a year")).toBeVisible();
  });
});

test("search engines get the facts of a job, but not when its source forbids it", async ({ page }) => {
  const open = await findJob(page, "data engineer");
  const html = await (await page.request.get(`/jobs/${open.id}`)).text();
  expect(html).toContain('"@type":"JobPosting"');
  expect(html).toMatch(new RegExp(`<link rel="canonical" href="https?://[^/"]+/jobs/${open.id}"`));
  const restricted = await findJob(page, "django");
  const other = await (await page.request.get(`/jobs/${restricted.id}`)).text();
  expect(other).not.toContain("application/ld+json");
  expect(other).toContain('content="noindex');
  const map = await (await page.request.get("/sitemap.xml")).text();
  expect(map).toContain(open.id);
  expect(map).not.toContain(restricted.id);
  // The page starts to arrive before the job is looked up, so its status is 200. Search engines go by the tag.
  const gone = `/jobs/${crypto.randomUUID()}`;
  expect(await (await page.request.get(gone)).text()).toContain('content="noindex');
  await page.goto(gone);
  await expect(page.getByRole("heading", { name: "This job is gone" })).toBeVisible();
});

test("the text pages open without an account, and the drafts say so", async ({ page }) => {
  await page.goto("/");
  for (const [link, title] of [["Job sources", "Job sources"], ["Privacy", "Privacy"], ["Terms", "Terms"]] as const) {
    await page.getByRole("contentinfo").getByRole("link", { name: link }).click();
    await expect(page.getByRole("heading", { name: title, level: 1 })).toBeVisible();
    await expect(page.getByText("Draft.")).toHaveCount(title === "Job sources" ? 0 : 1);
  }
});

test("signing in to save a job comes back to that job", async ({ page }) => {
  await page.route("**/api/auth/options", (route) => route.fulfill({ json: { providers: ["google", "test"] } }));
  const job = await findJob(page, "data engineer");
  await page.goto(`/jobs/${job.id}?q=data`);
  await page.getByRole("link", { name: "Sign in to save" }).click();
  await expect(page.getByText("Sign in to save this job.")).toBeVisible();
  const back = `/jobs/${job.id}?q=data`;
  await expect(page.getByRole("link", { name: "Continue with Google" })).toHaveAttribute("href", `/api/auth/google/start?next=${encodeURIComponent(back)}`);
  await page.getByLabel("Email").fill(`${crypto.randomUUID()}@example.com`);
  await page.getByRole("button", { name: "Sign in for testing" }).click();
  await expect(page).toHaveURL(back);
  await expect(page.getByRole("button", { name: "Save job" })).toBeVisible();
});

test("an empty profile gets no score, only a way to fill it in", async ({ app, page }) => {
  const { items } = await (await app.request.get("/api/feed")).json();
  await page.goto(`/matches/${items[0].id}`);
  await expect(page.getByRole("heading", { name: "Skills it names" })).toBeVisible();
  await expect(page.getByText(/% match/)).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Add your skills and target role" })).toHaveCount(app.mobile ? 0 : 1);
});

test("one click saves a job, and the list shows it is tracked", { tag: "@core" }, async ({ app, page }) => {
  await page.goto("/matches?q=platform+engineer");
  await jobs(page).first().click();
  await page.getByRole("button", { name: "Save job" }).click();
  await expect(page.getByText(/^Platform Engineer at .+ was added to Saved\.$/)).toBeVisible();
  if (oneAtATime(page)) await page.getByRole("link", { name: "All jobs" }).click();
  await expect(jobs(page).filter({ hasText: "On your board" })).toHaveCount(1);
  await jobs(page).first().click();
  await page.getByRole("article").getByRole("link", { name: "On your board" }).click();
  await expect(page).toHaveURL(/\/applications\//);
  await expect(page.getByRole("heading", { name: "Platform Engineer", level: 1 })).toBeVisible();
  expect(app.mobile).toBe(width(page) < 768);
});

test("home shows new matches for the profile and saves one", async ({ app, page }) => {
  await page.goto("/home");
  await expect(page.getByRole("heading", { name: "Get started" })).toBeVisible();
  await expect(page.getByRole("region", { name: "New matches" })).toHaveCount(0);
  const profile = { target_roles: ["Data Engineer"], skills: ["Python", "SQL", "dbt", "Airflow"], target_locations: ["Mumbai"] };
  await app.request.patch("/api/profile", { data: profile, headers: { Origin: "http://localhost:3101" } });
  await page.reload();
  const matches = page.getByRole("region", { name: "New matches" });
  const best = matches.getByRole("listitem").first();
  await expect(best).toContainText("Data Engineer");
  await expect(best).toContainText(/\d+% match/);
  await best.getByRole("button", { name: "Save Data Engineer at Saffron Lathe" }).click();
  await expect(page.getByText("Data Engineer at Saffron Lathe was added to Saved.")).toBeVisible();
  await expect(matches.getByRole("link", { name: /^Data Engineer/ })).toHaveCount(0);
  await matches.getByRole("link").first().click();
  await expect(page.getByRole("heading", { name: "How it fits you" })).toBeVisible();
  await expect(page.getByText("Not in your profile")).toBeVisible();
  // The score can be worked out again from the numbers beside it.
  const numbers = (await page.getByRole("article").getByRole("row").filter({ hasText: "%" }).allInnerTexts()).map((row) => row.match(/\d+(?=%\s*(\t|$))/gm)!.map(Number));
  const worked = numbers.reduce((sum, row) => sum + (row.at(-2)! * row.at(-1)!) / 100, 0);
  const shown = Number((await page.getByRole("article").getByText(/^\d+% match$/).innerText()).replace(/\D.*/, ""));
  expect(Math.abs(worked - shown)).toBeLessThanOrEqual(1);
  await page.getByRole("button", { name: "Open", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Data Engineer", level: 1 })).toBeVisible();
});

test("the salary filter understands the way people write amounts", async ({ page }) => {
  await page.goto("/jobs");
  const filters = await openFilters(page);
  await filters.getByLabel("Yearly salary from").fill("30L");
  await expect(page).toHaveURL(/salary_min=3000000&salary_currency=INR/);
  await expect(filters.getByLabel("Yearly salary from")).toHaveValue("30L");
  await expect(filters.getByText("Only jobs that state ₹30L a year or more.")).toBeVisible();
  await filters.getByLabel("Yearly salary from").fill("a lot");
  await expect(page).toHaveURL(/\/jobs$/);
  await expect(filters.getByText("Type an amount, such as 20L, 1.2 cr or 150k.")).toBeVisible();
});

test("a saved search alerts on home, and opening it clears the alert", async ({ page, app }) => {
  await page.goto("/matches?q=python&location=India");
  await page.getByRole("button", { name: "Save this search" }).click();
  await page.getByRole("dialog").getByLabel("Name").fill("Python in India");
  await page.getByRole("dialog").getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Search saved.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Python in India" })).toHaveAttribute("aria-current", "true");

  // New listings arrive with the next collection, so the count is set here. The server's own count has API tests.
  let seen = false;
  await page.route("**/api/saved-searches", async (route) => {
    if (route.request().method() !== "GET") return route.continue();
    const answer = await route.fetch();
    const searches = (await answer.json()) as { new_jobs: number }[];
    await route.fulfill({ response: answer, json: searches.map((s) => ({ ...s, new_jobs: seen ? 0 : 3 })) });
  });
  await page.route("**/seen", (route) => {
    seen = true;
    return route.continue();
  });
  await page.goto("/home");
  await page.getByRole("region", { name: "New in your saved searches" }).getByRole("link", { name: "Python in India 3 new" }).click();
  await expect(page).toHaveURL(/q=python&location=India&search=/);
  await expect.poll(() => seen).toBe(true);
  await expect(page.getByRole("list", { name: "Saved searches" })).toHaveText("Python in India");

  await page.getByRole("button", { name: "Options for Python in India" }).click();
  await page.getByRole("menuitem", { name: "Delete search" }).click();
  await expect(page.getByRole("link", { name: "Python in India" })).toHaveCount(0);
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.getByRole("link", { name: "Python in India" })).toBeVisible();
  expect(app.mobile).toBeDefined();
});

test("sources that forbid it stay out of the signed-in feed", async ({ app, page }) => {
  await page.goto("/matches");
  const filters = await openFilters(page);
  await expect(filters.getByLabel("Greenhouse")).toBeVisible();
  await expect(filters.getByLabel("Remotive")).toHaveCount(0);
  await page.goto("/matches?q=django");
  await expect(page.getByText("No job fits all of this")).toBeVisible();
  const restricted = await findJob(page, "django");
  await page.goto(`/jobs/${restricted.id}`);
  await page.getByRole("button", { name: "Save job" }).click();
  await expect(page.getByText("Django Developer at Marrow Lane Health was added to Saved.")).toBeVisible();
  const { items } = await (await app.request.get("/api/applications")).json();
  const saved = await (await app.request.get(`/api/applications/${items[0].id}`)).json();
  expect([saved.title, saved.company, saved.location, saved.description]).toEqual(["Django Developer", "Marrow Lane Health", null, null]);
});
