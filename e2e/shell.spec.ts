import { expect, test } from "./helpers";

test("the installed app explains being offline and never stores personal data", async ({ app, page, context }) => {
  await app.add({ title: "Private job title" });
  await page.goto("/board");
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.reload();
  await expect(page.getByRole("link", { name: "Private job title" })).toBeVisible();

  const stored = await page.evaluate(async () => {
    const cache = await caches.open((await caches.keys())[0]!);
    return (await cache.keys()).map((r) => new URL(r.url).pathname);
  });
  expect(stored.length).toBeGreaterThan(3);
  expect(stored.filter((path) => !/^\/(_next\/static\/|offline\.html|favicon\.svg|icon-192\.png)/.test(path))).toEqual([]);

  await context.setOffline(true);
  // The worker does its own requests and learns about the lost connection a moment later than the page.
  const [worker] = context.serviceWorkers();
  const reach = () => worker!.evaluate(() => fetch("/favicon.svg", { cache: "no-store" }).then(() => "online", () => "offline"));
  await expect.poll(reach).toBe("offline");
  await page.goto("/applied");
  await expect(page.getByRole("heading", { name: "You are offline" })).toBeVisible();
  await context.setOffline(false);
  await page.getByRole("link", { name: "Try again" }).click();
  await expect(page.getByRole("heading", { name: "Applied jobs" })).toBeVisible();
});

test("the manifest and its icons load", async ({ app }) => {
  const manifest = await (await app.request.get("/manifest.webmanifest")).json();
  for (const { src } of [...manifest.icons, { src: "/apple-icon.png" }, { src: "/social.png" }]) {
    expect((await app.request.get(src)).headers()["content-type"]).toBe("image/png");
  }
});

test("unknown pages and records say so, and the design page is development only", async ({ app, page }) => {
  await page.goto("/no-such-page");
  await expect(page.getByText("This page does not exist")).toBeVisible();
  await page.goto(`/applications/${crypto.randomUUID()}`);
  await expect(page.getByText("This application does not exist")).toBeVisible();
  expect((await app.request.get("/design")).status()).toBe(404);
});

test("no screen scrolls sideways at 320px", async ({ app, page, isMobile }) => {
  test.skip(!isMobile, "Narrow screens only");
  const { application } = await app.add({ stage: "interview", title: "Senior Backend Engineer, Payments Platform and Reconciliation" });
  await app.post(`/api/applications/${application.id}/questions`, { questions: ["What is an index?"] });
  await page.setViewportSize({ width: 320, height: 640 });
  for (const path of ["/home", "/board", "/applied", "/table", "/questions", "/questions/practice", "/insights", "/settings", "/setup", "/import", "/more", `/applications/${application.id}`, "/matches", "/", "/jobs", "/credits", "/terms"]) {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(extra, path).toBeLessThanOrEqual(0);
  }
});
