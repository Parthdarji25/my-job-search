import type { Page, Route } from "@playwright/test";

import { expect, test } from "./helpers";

// Runs on the phone only, because the messages are the same at every width.

/** Pages with records of their own. */
const WITH_DATA = [
  "/home",
  "/board",
  "/table",
  "/applied",
  "/questions",
  "/questions/practice",
  "/insights",
  "/matches",
  "/matches/{job}",
  "/settings",
  "/setup",
  "/resumes/{resume}",
  "/suggestions/{run}",
  "/applications/{app}",
  "/jobs",
  "/credits",
  "/sign-in",
];
/** Pages that show everything at once. They only need to know who is signed in. */
const WITHOUT_DATA = ["/assistant", "/import", "/more", "/resumes/new"];
const SECTIONS = ["timeline", "interviews", "questions", "documents", "notes"];

type Now = "silent" | "waking" | "broken" | "offline" | "fine";

/** Stands between the page and its server and plays what can happen there. `spared` requests are answered even when the rest breaks. */
async function between(page: Page, spared: RegExp) {
  let now: Now = "silent";
  const held: Route[] = [];
  const answer = async (route: Route) => {
    if (now === "silent") held.push(route);
    else if (now === "fine" || (now !== "waking" && spared.test(route.request().url()))) await route.continue();
    else if (now === "waking") await route.fulfill({ status: 503, body: "" });
    else if (now === "offline") await route.abort("internetdisconnected");
    else await route.fulfill({ status: 500, json: { error: { code: "internal", message: "Something went wrong on our side. Please try again." } } });
  };
  await page.clock.install();
  await page.route("**/api/**", answer);
  return async (next: Now) => {
    now = next;
    await page.context().setOffline(next === "offline");
    await Promise.all(held.splice(0).map(answer));
  };
}

/** The page waits between its tries. This passes the time. */
const wait = (page: Page) => page.clock.fastForward(6000);
// A large screen shows a list beside the record. On a phone that list is there, but hidden.
const seen = (page: Page, text: string) => page.getByText(text).filter({ visible: true });
const again = (page: Page) => page.getByRole("main").getByRole("button", { name: "Try again" }).filter({ visible: true });

async function everyState(page: Page, path: string, { spared, loading = true }: { spared: RegExp; loading?: boolean }) {
  const play = await between(page, spared);
  await page.goto(path);
  if (loading) await expect(page.getByRole("status").filter({ hasText: "Loading" }).first()).toBeVisible();

  await play("waking");
  await expect(seen(page, "Waking the server.")).toHaveCount(1);

  await play("broken");
  await expect(async () => {
    await wait(page);
    await expect(seen(page, "This did not load").first()).toBeVisible({ timeout: 500 });
  }).toPass();
  await expect(seen(page, "Waking the server.")).toHaveCount(0);
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);

  await play("offline");
  await again(page).first().click();
  await expect(async () => {
    await wait(page);
    await expect(seen(page, "You are offline").first()).toBeVisible({ timeout: 500 });
  }).toPass();

  await play("fine");
  // With the connection back, some parts load again by themselves. Then a button can be gone before it is pressed.
  await expect(async () => {
    while (await again(page).count()) await again(page).first().click({ timeout: 500 });
  }).toPass();
  await expect(page.getByRole("status").filter({ hasText: "Loading" })).toHaveCount(0);
  await expect(again(page)).toHaveCount(0);
}

const PERSON = /\/api\/auth\/me$/;

test("nothing moves for somebody who asked for less motion", async ({ demo, page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await between(page, PERSON);
  await page.goto(await demo.address("/home"));
  await expect(page.getByRole("status").filter({ hasText: "Loading" }).first()).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.getAnimations().map((animation) => (animation as CSSAnimation).animationName))).toEqual([]);
});

for (const path of WITH_DATA) {
  test(`${path} says that it loads, that the server wakes up, that something failed and that you are offline`, async ({ demo, page }) => {
    await everyState(page, await demo.address(path), { spared: PERSON });
  });
}

for (const path of WITHOUT_DATA) {
  test(`${path} says that the server wakes up, that something failed and that you are offline`, async ({ demo, page }) => {
    await everyState(page, await demo.address(path), { spared: /^$/, loading: false });
  });
}

for (const section of SECTIONS) {
  test(`the ${section} of an application have every state`, async ({ demo, page }) => {
    await everyState(page, await demo.address(`/applications/{app}?tab=${section}`), { spared: /\/api\/(auth\/me|applications\/[^/]+)$/ });
  });
}

const FIRST_STEPS: [path: string, says: string, next: string | null][] = [
  ["/home", "Nothing needs you today", "Find jobs"],
  ["/board", "Your board is empty", "Add a job"],
  ["/table", "Nothing tracked yet", "Add a job"],
  ["/applied", "No applications yet", "Add a job"],
  ["/questions", "No questions yet", null],
  ["/questions/practice", "Nothing to practice right now", "Open question bank"],
  ["/insights", "No numbers yet", "Add a job"],
  ["/assistant", "Ask about your applications", "Find remote Python jobs"],
  ["/matches", "to see how well each job fits", "Add your skills and target role"],
  ["/matches?q=xylophone", "No job fits all of this", "Clear everything"],
  ["/jobs?q=xylophone", "No job fits all of this", "Clear everything"],
  ["/settings", "PDF or Word, up to 2 MB", "Upload a resume"],
];

const nextStep = (page: Page, name: string) => {
  const main = page.getByRole("main");
  return main.getByRole("button", { name }).or(main.getByRole("link", { name })).first();
};

test("a page without records says what comes here and offers the next step", async ({ app, page }) => {
  for (const [path, says, next] of FIRST_STEPS) {
    await test.step(path, async () => {
      await page.goto(path);
      await expect(page.getByRole("main").getByText(says).first()).toBeVisible();
      if (next) await expect(nextStep(page, next)).toBeEnabled();
    });
  }
  const { application } = await app.add();
  for (const [section, says, next] of [
    ["interviews", "No rounds yet", "Add round"],
    ["questions", "We create a round for them", "Check questions"],
    ["documents", "No letter yet", "Add your resume"],
  ] as const) {
    await test.step(section, async () => {
      await page.goto(`/applications/${application.id}?tab=${section}`);
      await expect(page.getByText(says)).toBeVisible();
      await expect(nextStep(page, next)).toBeVisible();
    });
  }
});
