import { SourceMap, type SourceMapPayload } from "node:module";

import { barriers, expect, type Page, test as base } from "./helpers";

// The crashes here are made on purpose.
const test = base.extend({ noCrash: [({}, use) => use(), { auto: true }] });

/** What the web app sends about a crash, kept from the real server so that its limits play no part here. */
async function catchReports(page: Page) {
  const reports: string[] = [];
  await page.route("**/api/errors", (route) => {
    reports.push(route.request().postData() ?? "");
    return route.fulfill({ status: 204 });
  });
  return reports;
}

test("a page that breaks says so, and tells us only where", async ({ app, page }) => {
  await app.add({ company: "Private Company", stage: "applied" });
  const reports = await catchReports(page);
  // An answer that no version of our server gives: the page cannot draw it.
  await page.route("**/api/insights", (route) => route.fulfill({ json: { tracked: 3, total: { applied: 2, note: "Private Company" } } }));
  await page.goto("/insights");
  await expect(page.getByRole("heading", { name: "This page stopped working" })).toBeVisible();
  expect(await barriers(page)).toEqual([]);
  await expect.poll(() => reports.length).toBe(1);
  const report = JSON.parse(reports[0]!) as { type: string; page: string; frames: { file: string; line: number; column: number }[] };
  expect(report).toMatchObject({ type: "TypeError", page: "/insights" });
  // With the source map the place leads to a line of our own code, which is how Sentry shows it.
  const { file, line, column } = report.frames[0]!;
  const map = /sourceMappingURL=(\S+)/.exec(await (await page.request.get(file)).text())![1]!;
  const payload = (await (await page.request.get(new URL(map, `http://localhost:3101${file}`).href)).json()) as SourceMapPayload;
  expect(new SourceMap(payload).findEntry(line - 1, column - 1)).toMatchObject({ originalSource: expect.stringContaining("insights") as string });
  expect(reports[0]).not.toContain("Private");

  await page.unroute("**/api/insights");
  // The rest of the app still works.
  await page.goto("/board");
  await expect(page.getByText("Private Company").locator("visible=true").first()).toBeVisible();
});

test("the server accepts a report of the real web app", async ({ app, page }) => {
  expect(app.mobile).toBeDefined();
  await page.route("**/api/insights", (route) => route.fulfill({ json: { tracked: 3 } }));
  const answer = page.waitForResponse("**/api/errors");
  await page.goto("/insights");
  expect((await answer).status()).toBe(204);
});

test("a crash outside of every page still shows a readable message", async ({ page }) => {
  const reports = await catchReports(page);
  await page.addInitScript(() => {
    ServiceWorkerContainer.prototype.register = () => {
      throw new TypeError("private words");
    };
  });
  await page.goto("/jobs");
  await expect(page.getByRole("heading", { name: "This page stopped working" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();
  expect(await barriers(page)).toEqual([]);
  await expect.poll(() => reports.length).toBeGreaterThan(0);
  expect(reports.join()).not.toContain("private words");
});

test("a broken browser extension is none of our business", async ({ page }) => {
  const reports = await catchReports(page);
  await page.goto("/jobs");
  const seen = page.waitForEvent("pageerror");
  await page.evaluate(() => void setTimeout(() => Promise.reject(new TypeError("not ours"))));
  await seen;
  expect(reports).toEqual([]);
});
