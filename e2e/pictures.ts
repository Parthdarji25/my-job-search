// Takes every picture of the app for the start page and the user guide, always with fictional demo data.
import { mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { join, resolve } from "node:path";

import { expect, type Locator, type Page, test as base } from "@playwright/test";

import { pdf } from "./helpers";

const root = resolve(__dirname, "..");
const sharp = createRequire(createRequire(join(root, "apps/web/package.json")).resolve("next"))("sharp");
const PRODUCT = join(root, "apps/web/public/product");
const GUIDE = join(root, "docs/images/guide");
const ORIGIN = "http://localhost:3101";
const WIDE = { width: 1440, height: 900 };
const PHONE = { width: 375, height: 812 };

const test = base.extend<{ demo: Page }>({
  demo: async ({ page, context }, use) => {
    const answer = await context.request.post("/api/auth/test", { data: { email: "demo@example.com", name: "Demo User" }, headers: { Origin: ORIGIN } });
    expect(answer.ok()).toBe(true);
    await use(page);
  },
});

const open = async (page: Page, path: string) => {
  await page.goto(path);
  await page.waitForLoadState("networkidle");
};
const read = async (page: Page, path: string) => (await (await page.request.get(path)).json()).items;
/** The demo person has one waiting suggestion of each kind, and one application with an interview pack. */
const suggestion = async (page: Page, kind: string) =>
  `/suggestions/${(await read(page, "/api/proposals?status=pending")).find((p: { suggestion: { kind: string } }) => p.suggestion.kind === kind).run_id}`;
const prepared = async (page: Page) =>
  `/applications/${(await read(page, "/api/agents/runs?agent=interview&limit=20")).find((r: { result: { kind: string } | null }) => r.result?.kind === "pack").application_id}`;
const interviewed = async (page: Page) => `/applications/${(await read(page, "/api/applications?stage=interview&sort=questions"))[0].id}`;

const webp = (picture: Buffer, file: string) => sharp(picture).webp({ quality: 82, effort: 6 }).toFile(file);

/** Puts numbers next to parts of the screen, so that the steps of the guide can point at them. */
async function mark(...parts: (Locator | { above: Locator })[]) {
  for (const [n, part] of parts.entries()) {
    const above = "above" in part;
    await (above ? part.above : part).evaluate((element, [number, top]) => {
      const box = element.getBoundingClientRect();
      // On the edge of a button or field, and in front of anything without room inside.
      const roomy = parseFloat(getComputedStyle(element).paddingLeft) > 10;
      const [x, y] = top ? [box.x + box.width / 2, box.y] : [box.x - (roomy ? 1 : 14), box.y + Math.min(box.height, 44) / 2];
      const dot = document.createElement("span");
      dot.dataset.mark = "";
      dot.textContent = String(number);
      dot.style.cssText = `position:fixed;z-index:999;left:${x - 10}px;top:${y - 10}px;display:grid;place-items:center;
        width:20px;height:20px;border-radius:50%;background:#111827;color:#fff;font:600 12px system-ui`;
      document.body.append(dot);
    }, [n + 1, above] as const);
  }
}

/**
 * Saves the page without its menu, down to a height or only as high as one part. Of a dialog it saves the dialog.
 * Without a part, it saves the whole window.
 */
async function guide(name: string, page: Page, part?: Locator | number) {
  const { x, width } = (await page.locator("#content").boundingBox())!;
  let clip = part === undefined ? undefined : { x, y: 0, width, height: Number(part) };
  if (part !== undefined && typeof part !== "number") {
    await part.evaluate((element) => element.scrollIntoView({ block: "center" }));
    const box = (await part.boundingBox())!;
    const sides = (await part.getAttribute("role")) === "dialog" ? { x: box.x - 16, width: box.width + 32 } : { x, width };
    clip = { ...sides, y: box.y - 16, height: box.height + 32 };
  }
  await webp(await page.screenshot({ animations: "disabled", clip }), join(GUIDE, `${name}.webp`));
  await page.evaluate(() => document.querySelectorAll("[data-mark]").forEach((dot) => dot.remove()));
}
const toTop = (part: Locator) => part.evaluate((element) => element.scrollIntoView({ block: "start" }));

test.beforeAll(() => {
  mkdirSync(PRODUCT, { recursive: true });
  mkdirSync(GUIDE, { recursive: true });
});

for (const colorScheme of ["light", "dark"] as const) {
  for (const [size, viewport] of Object.entries({ wide: WIDE, phone: PHONE })) {
    test.describe(() => {
      test.use({ colorScheme, viewport, hasTouch: size === "phone", deviceScaleFactor: 1 });
      test(`start page, ${size}, ${colorScheme}`, async ({ demo: page }) => {
        const pages = {
          board: "/board",
          matches: "/matches",
          tailored: await suggestion(page, "tailored_resume"),
          interview: `${await interviewed(page)}?tab=questions`,
          home: "/home",
        };
        for (const [name, path] of Object.entries(pages)) {
          await open(page, path);
          await webp(await page.screenshot({ animations: "disabled" }), join(PRODUCT, `${name}-${size}-${colorScheme}.webp`));
        }
      });
    });
  }
}

test("guide: home", async ({ demo: page }) => {
  await open(page, "/home");
  const heading = (name: string) => page.getByRole("heading", { name });
  await mark(page.getByRole("navigation", { name: "Applications by stage" }), heading("Waiting for your decision"), heading("Today"), heading("Upcoming interviews"));
  await guide("home", page);
});

test("guide: add a job", async ({ demo: page }) => {
  await open(page, "/board");
  await page.getByRole("button", { name: "Add", exact: true }).click();
  const form = page.getByRole("dialog", { name: "Add a job" });
  await form.getByText("I already applied").click();
  await form.getByLabel("Company").fill("Juniper Kettle");
  await form.getByLabel("Applied on").fill("2026-11-23");
  await form.getByLabel("Job title").fill("Backend Engineer");
  await mark(form.getByText("I already applied"), form.getByLabel("Job title"), form.getByLabel("Applied on"), form.getByRole("button", { name: "Save job" }));
  await guide("add", page, form);
});

test("guide: jobs", async ({ demo: page }) => {
  await open(page, "/matches");
  await mark(
    page.getByLabel("Job, skill or company"),
    page.getByRole("link", { name: /Python in India/ }),
    page.getByRole("heading", { name: "How it fits you" }),
    page.getByRole("button", { name: "Save job" }),
  );
  await guide("jobs", page, 640);
  await page.getByRole("button", { name: /^Explain / }).click();
  await expect(page.getByText("What is missing")).toBeVisible();
  await guide("match", page, page.locator("section", { has: page.getByRole("heading", { name: "How it fits you" }) }).last());
});

test("guide: board and application", async ({ demo: page }) => {
  await open(page, "/board");
  await mark(page.getByRole("region", { name: /^Applied/ }).getByRole("button", { name: "Drag Python Developer" }).first());
  await guide("board", page, 480);
  await open(page, await interviewed(page));
  await mark({ above: page.getByLabel("Stage") }, page.getByRole("tab", { name: "Overview" }), page.getByLabel("Remind me to"));
  await guide("application", page, 620);
});

test("guide: questions", async ({ demo: page }) => {
  await open(page, `${await interviewed(page)}?tab=questions`);
  const paste = page.getByLabel("Add questions from the Technical round").locator("visible=true");
  await paste.fill("1. What is an index, and when does it not help?\n2) How do you find a slow query?\n- Tell me about a mistake you made.");
  const check = page.getByRole("button", { name: "Check questions" }).locator("visible=true");
  await mark(page.getByRole("button", { name: /^Technical/ }), paste, check);
  await guide("questions", page, 750);
  await check.click();
  await guide("questions-check", page, page.getByRole("dialog"));
});

test("guide: question bank", async ({ demo: page }) => {
  await open(page, "/questions");
  await guide("question-bank", page, 420);
  await open(page, "/questions/practice");
  await page.getByRole("button", { name: "Show answer" }).click();
  await guide("practice", page, 420);
});

test("guide: suggestions", async ({ demo: page }) => {
  await open(page, await suggestion(page, "tailored_resume"));
  await mark(page.getByText("2 sentences were left out"), page.getByRole("checkbox").first(), page.getByText("Is this true?"));
  await guide("tailored", page, 600);
  await open(page, await suggestion(page, "update_application"));
  await mark(page.getByText("We liked your work"), page.getByRole("checkbox").first(), page.getByRole("button", { name: /^Save 3 changes/ }));
  await guide("email", page, 740);
  await open(page, `${await prepared(page)}?tab=interviews`);
  await toTop(page.getByRole("heading", { name: "Prepare for the next round" }));
  await guide("prepare", page, 560);
});

test("guide: assistant", async ({ demo: page }) => {
  await open(page, "/assistant");
  await page.getByRole("button", { name: "Which applications got no reply for 14 days?" }).click();
  await expect(page.getByText("These applications got no reply")).toBeVisible();
  await guide("assistant", page, 470);
});

test("guide: insights", async ({ demo: page }) => {
  await open(page, "/insights");
  await guide("insights", page, 560);
});

test("guide: resume and import", async ({ demo: page }) => {
  await open(page, "/settings");
  const lines = ["Nila Marrow", "nila@example.com", "SUMMARY", "Backend developer with 5 years of Python", "WORK EXPERIENCE", "Software Engineer, Lantern Works, Mar 2022 - Present", "- Built an order service in Python and FastAPI", "SKILLS", "Python, FastAPI, PostgreSQL"];
  await page.getByLabel("Upload a resume").setInputFiles(pdf(lines));
  await expect(page.getByRole("heading", { name: "Check your resume" })).toBeVisible();
  await guide("resume", page, 760);
  await open(page, "/import");
  await page.getByLabel("Or paste the rows").fill("Role,Company,Status,Date applied\nData Engineer,Copper Finch Labs,Interviewing,03/11/2026\nBackend Developer,Quiet Turbine,Rejected,21/10/2026\nCloud Engineer,Indigo Thimble,Applied,09/12/2026");
  await page.getByRole("button", { name: "Preview" }).click();
  await expect(page.getByRole("heading", { name: "Check your import" })).toBeVisible();
  await guide("import", page, 560);
});

test.describe(() => {
  test.use({ viewport: PHONE, hasTouch: true, isMobile: true });
  test("guide: phone", async ({ demo: page }) => {
    const screens: Buffer[] = [];
    const shoot = async () => screens.push(await page.screenshot({ animations: "disabled" }));
    await open(page, "/home");
    await shoot();
    await open(page, "/board");
    await shoot();
    await page.getByRole("button", { name: "Add", exact: true }).click();
    await shoot();
    // Three phones next to each other.
    const [gap, width, height] = [40, 2 * PHONE.width, 2 * PHONE.height];
    const canvas = { width: 3 * width + 4 * gap, height: height + 2 * gap, channels: 3, background: "#d6d3d1" };
    const side = screens.map((input, n) => ({ input, left: gap + n * (width + gap), top: gap }));
    const row = await sharp({ create: canvas }).composite(side).png().toBuffer();
    await webp(await sharp(row).resize({ width: 1440 }).png().toBuffer(), join(GUIDE, "phone.webp"));
  });
});
