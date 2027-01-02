import { readdirSync } from "node:fs";
import { resolve } from "node:path";

import { barriers, expect, type Page, test } from "./helpers";

const APP = resolve(__dirname, "../apps/web/src/app");
/** The pages in a folder of the app, as addresses: (app)/applications/[id]/page.tsx is /applications/[id]. */
const pagesIn = (folder: string) =>
  readdirSync(resolve(APP, folder), { recursive: true, encoding: "utf8" })
    .map((file) => file.split(/[\\/]/))
    .filter((parts) => parts.at(-1) === "page.tsx" && !parts.includes("@panel"))
    .map((parts) => `/${parts.slice(0, -1).filter((part) => !part.startsWith("(")).join("/").replace(/\[\w+\]/, "[id]")}`);

const ID = /[0-9a-f]{8}-[0-9a-f-]{27}/;
/** Where the API keeps the record that a page shows. */
const RECORDS: Record<string, string> = {
  "/applications/[id]": "/api/applications/",
  "/jobs/[id]": "/api/jobs/",
  "/matches/[id]": "/api/feed/",
  "/resumes/[id]": "/api/resumes/",
  "/suggestions/[id]": "/api/agents/runs/",
};
const UNFINISHED = /lorem ipsum|coming soon|\bTODO\b|\bTBD\b|undefined|\bNaN\b|\[object |Invalid Date/i;
const BROKEN = /This (page|application|resume|job) (does not exist|is gone|stopped working)|nothing to decide here|did not load|You are offline|did not wake up/;

/** Runs in the page: where its links and pictures lead, and what does nothing when it is pressed. */
function look() {
  const name = (element: HTMLElement) => (element.ariaLabel || element.innerText || element.outerHTML).trim().slice(0, 60);
  // region: idle
  // React keeps what an element does in a field of its own. A button inside a form sends the form.
  const acts = (button: HTMLButtonElement) => {
    const does = Object.entries(button).find(([key]) => key.startsWith("__reactProps"))?.[1] as object | undefined;
    return (button.type === "submit" && button.form) || Object.keys(does ?? {}).some((key) => /^on(Click|PointerDown|KeyDown)$/.test(key));
  };
  // endregion: idle
  const links = [...document.querySelectorAll("a")];
  return {
    text: document.body.innerText,
    ids: [...document.querySelectorAll("[id]")].map((element) => `#${element.id}`),
    links: [
      ...links.filter((a) => a.getAttribute("href")).map((a) => a.href),
      ...[...document.querySelectorAll("img, source")].map((picture) => new URL((picture.getAttribute("srcset") ?? picture.getAttribute("src"))!, location.href).href),
    ],
    idle: [
      ...[...document.querySelectorAll("button")].filter((button) => !acts(button)).map((button) => `a button without an action: ${name(button)}`),
      ...links.filter((a) => !a.getAttribute("href") || a.getAttribute("href") === "#").map((a) => `a link without an address: ${name(a)}`),
    ],
  };
}

/** Follows every link, opens one page of each kind, and returns the pages it saw and everything that is wrong with them. */
async function crawl(page: Page, start: string[], widths: number[]) {
  const opened = new Map<string, string[]>();
  const checked = new Set<string>();
  const parts: [address: string, part: string, from: string][] = [];
  const problems: string[] = [];
  const size = page.viewportSize()!;
  const waiting = start.map((address) => ({ address, from: "the start" }));
  for (const { address, from } of waiting) {
    const url = new URL(address, "http://localhost:3101");
    const at = url.pathname + url.search;
    const route = url.pathname.replace(ID, "[id]");
    // Each suggestion looks different. Otherwise only the address, the open section and the kinds of filters matter.
    const kind = [route.startsWith("/suggestions/") ? at : route, url.searchParams.get("tab"), ...[...url.searchParams.keys()].sort()].join(" ");
    if (url.hash) parts.push([kind, url.hash, from]);
    if (opened.has(kind) || /^\/(api|product)\//.test(at)) {
      const file = RECORDS[route] ? RECORDS[route] + ID.exec(at)![0] : at;
      if (checked.has(file) || (opened.has(kind) && !RECORDS[route])) continue;
      checked.add(file);
      const status = (await page.request.get(file)).status();
      if (status !== 200) problems.push(`${from}: links to ${at}, but ${file} answers ${status}`);
      continue;
    }
    const answer = await page.goto(at);
    await page.waitForLoadState("networkidle");
    const { text, ids, links, idle } = await page.evaluate(look);
    opened.set(kind, ids);
    const wrong = [...idle, ...(await barriers(page))];
    if (answer!.status() !== 200) wrong.push(`answers ${answer!.status()}, linked from ${from}`);
    for (const words of [UNFINISHED, BROKEN]) if (words.test(text)) wrong.push(`says "${words.exec(text)![0]}", linked from ${from}`);
    for (const width of widths) {
      await page.setViewportSize({ width, height: size.height });
      const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      if (extra > 0) wrong.push(`scrolls sideways by ${extra} px at ${width} px`);
    }
    await page.setViewportSize(size);
    problems.push(...wrong.map((what) => `${at}: ${what}`));
    waiting.push(...links.filter((link) => new URL(link).origin === url.origin).map((link) => ({ address: link, from: at })));
  }
  problems.push(...parts.filter(([kind, part]) => !opened.get(kind)?.includes(part)).map(([kind, part, from]) => `${from}: links to ${part} on ${kind}, which has no such part`));
  return { routes: [...new Set([...opened.keys()].map((kind) => kind.split(" ")[0]!.replace(ID, "[id]")))], problems };
}

// A phone at 320 px, and a large screen as a tablet and at 200% zoom.
const widths = (isMobile: boolean) => (isMobile ? [320] : [768, 640]);

test.describe("following every link", () => {
  test.setTimeout(240_000);

  test("a visitor finds no dead end", async ({ page, isMobile }) => {
    const { routes, problems } = await crawl(page, ["/"], widths(isMobile));
    expect(problems).toEqual([]);
    expect(routes).toEqual(expect.arrayContaining([...pagesIn("(public)"), "/sign-in"]));
  });

  test("somebody with 60 applications finds no dead end", async ({ demo, page, isMobile }) => {
    const application = await demo.address("/applications/{app}");
    const sections = ["timeline", "interviews", "questions", "documents", "notes"].map((name) => `${application}?tab=${name}`);
    const { routes, problems } = await crawl(page, ["/home", ...sections], widths(isMobile));
    expect(problems).toEqual([]);
    // The first steps are linked for new people only, and large screens need no page with the rest of the menu.
    const elsewhere = isMobile ? ["/setup"] : ["/setup", "/more"];
    expect(routes).toEqual(expect.arrayContaining(pagesIn("(app)").filter((route) => !elsewhere.includes(route))));
  });

  test("a new person finds no dead end", async ({ app, isMobile }) => {
    test.skip(!isMobile, "Large screens show the same first steps");
    const { routes, problems } = await crawl(app.page, ["/home"], widths(isMobile));
    expect(problems).toEqual([]);
    expect(routes).toContain("/setup");
  });
});

test("a wrong address says so and shows a way on", async ({ demo, page }) => {
  expect(demo).toBeDefined();
  for (const path of ["/no-such-page", "/applications/", "/jobs/", "/matches/", "/resumes/", "/suggestions/"]) {
    await page.goto(path.endsWith("/") ? path + crypto.randomUUID() : path);
    await expect(page.getByText(BROKEN)).toBeVisible();
    expect(await barriers(page), path).toEqual([]);
    await expect(page.getByRole("main").getByRole("link").filter({ visible: true }).first(), path).toBeVisible();
  }
});

type Open = (page: Page) => Promise<unknown>;
const press = (name: string | RegExp): Open => (page) => page.getByRole("button", { name }).filter({ visible: true }).first().click();
const choose = (button: string | RegExp, item: string | RegExp): Open => async (page) => {
  await press(button)(page);
  await page.getByRole("menuitem", { name: item }).click();
};

/** Everything that opens on top of a page: where, how, and its name. */
const LAYERS: { on: string; open: Open; name: string | RegExp; only?: "phone" | "desktop" }[] = [
  { on: "/board", name: "Add a job", open: press("Add") },
  { on: "/board", name: "Go to or search", open: (page) => page.keyboard.press("Control+k"), only: "desktop" },
  { on: "/board", name: "Keyboard shortcuts", open: (page) => page.keyboard.press("?"), only: "desktop" },
  { on: "/board", name: "Application", open: (page) => page.getByRole("main").getByRole("link").first().click(), only: "desktop" },
  { on: "/home", name: "Paste an email", open: press("Paste an email") },
  { on: "/matches", name: "Filters", open: press(/^Filters/), only: "phone" },
  { on: "/matches?q=python", name: "Save this search", open: press("Save this search") },
  { on: "/table", name: "Filter", open: press(/^Filter/) },
  { on: "/applications/{saved}", name: "When did you apply?", open: (page) => page.getByLabel("Stage").selectOption("applied") },
  { on: "/applications/{app}", name: "Edit details", open: press("Edit details") },
  { on: "/applications/{app}", name: "Add contact", open: press("Add contact") },
  { on: "/applications/{app}?tab=interviews", name: "Add round", open: press("Add round") },
  { on: "/applications/{app}?tab=interviews", name: "Edit round", open: press("Edit") },
  { on: "/applications/{app}?tab=questions", name: "Question", open: press(/^Edit question/) },
  { on: "/applications/{app}?tab=questions", name: "Help with this question", open: press(/^AI help with/) },
  {
    on: "/applications/{app}?tab=questions",
    name: "Save 2 questions?",
    open: async (page) => {
      await page.getByLabel(/^Add questions from/).filter({ visible: true }).fill("What is an index?\nWhy this company?");
      await press("Check questions")(page);
    },
  },
  { on: "/resumes/{resume}", name: /^Delete “/, open: choose("More actions", /^Delete/) },
  { on: "/settings", name: "Delete your account?", open: press("Delete account") },
];
const MENUS: typeof LAYERS = [
  { on: "/board", name: "", open: press(/^Move .* to another stage/), only: "phone" },
  { on: "/table", name: "Sort", open: press("Sort"), only: "phone" },
  { on: "/table", name: "Columns", open: press("Columns"), only: "desktop" },
  { on: "/applications/{app}", name: "", open: press("More actions") },
];

test("everything that opens on top of a page works for everybody, and Escape closes it", async ({ demo, page, isMobile }) => {
  test.setTimeout(180_000);
  const problems: string[] = [];
  const here = ({ only }: { only?: string }) => only !== (isMobile ? "desktop" : "phone");
  let now = "";
  for (const { role, on, open, name } of [...LAYERS.map((layer) => ({ role: "dialog" as const, ...layer })), ...MENUS.map((menu) => ({ role: "menu" as const, ...menu }))].filter(here)) {
    const layer = page.getByRole(role, name ? { name } : {});
    await test.step(`${on}: ${name || role}`, async () => {
      if (now !== on) await page.goto(await demo.address(on));
      now = on;
      await page.waitForLoadState("networkidle");
      await open(page);
      await expect(layer).toBeVisible();
      const { idle } = await page.evaluate(look);
      // An open menu hides the page below it, so only the menu counts.
      problems.push(...[...idle, ...(await barriers(page, role === "menu" ? "[role=menu]" : undefined))].map((what) => `${on}, ${name || role}: ${what}`));
      await page.keyboard.press("Escape");
      await expect(layer).toHaveCount(0);
    });
  }
  expect(problems).toEqual([]);
});
