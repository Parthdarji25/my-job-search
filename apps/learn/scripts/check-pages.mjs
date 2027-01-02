// Opens built pages in Chrome: no sideways scroll, no page errors, nothing that axe finds, and every diagram is drawn,
// small enough to take in and colored by kind. Optional: folder for screenshots.
import { createReadStream, existsSync, mkdirSync, readFileSync, readdirSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, extname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";
import { ALL, CONTRAST, scan } from "../../../scripts/barriers.mjs";
import { KINDS } from "../src/lib/kinds.mjs";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const dist = join(root, "dist");
const shots = process.argv[2];
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".json": "application/json" };
const server = createServer((request, response) => {
  let file = join(dist, decodeURIComponent(new URL(request.url, "http://x").pathname));
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, "index.html");
  if (!file.startsWith(dist) || !existsSync(file)) return response.writeHead(404).end();
  response.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
  createReadStream(file).pipe(response);
});
await new Promise((ready) => server.listen(0, "127.0.0.1", ready));
const base = `http://127.0.0.1:${server.address().port}`;
const pages = readdirSync(dist, { recursive: true })
  .map(String).filter((f) => f.endsWith("index.html"))
  .map((f) => "/" + f.replaceAll("\\", "/").replace(/index\.html$/, ""));
const fills = Object.values(KINDS).map(([fill]) => `rgb(${[1, 3, 5].map((n) => parseInt(fill.slice(n, n + 2), 16)).join(", ")})`);
const withDiagram = (path) => readFileSync(join(dist, path, "index.html"), "utf8").includes("data-diagram");
if (shots) mkdirSync(shots, { recursive: true });

const browser = await chromium.launch(process.env.CI ? {} : { channel: "chrome" });
const problems = [];
const jobs = pages.flatMap((path) => [[path, 320, "light"], [path, 375, "light"], [path, 1440, "dark"]]);
async function worker() {
  const context = await browser.newContext();
  const page = await context.newPage();
  let current = "";
  page.on("pageerror", (error) => problems.push(`${current}: ${error.message}`));
  for (let job = jobs.shift(); job; job = jobs.shift()) {
    const [path, width, theme] = job;
    current = `${path} ${width}`;
    await page.setViewportSize({ width, height: 1400 }); // higher than any diagram, so a picture shows all of it
    await page.emulateMedia({ colorScheme: theme });
    await page.goto(base + path, { waitUntil: "load" });
    const diagrams = withDiagram(path);
    if (diagrams) {
      await page.waitForFunction(() => [...document.querySelectorAll("[data-diagram]")].every((d) => d.dataset.drawn), null, { timeout: 15000 })
        .catch(() => problems.push(`${path} ${width}: a diagram was not drawn`));
    }
    const small = await page.evaluate(() =>
      [...document.querySelectorAll("[data-diagram] svg")].filter((s) => s.getBoundingClientRect().width < s.viewBox.baseVal.width * 0.85).length,
    );
    if (small) problems.push(`${path} ${width}: diagram text is too small`);
    const cut = await page.evaluate(() => [...document.querySelectorAll("[data-diagram]")].map((d) => d.scrollWidth - d.clientWidth).filter((extra) => extra > 1));
    const boxes = await page.evaluate((fills) =>
      [...document.querySelectorAll("[data-diagram] svg")].map((drawing) => {
        const people = drawing.querySelectorAll(".actor-top rect.actor");
        const nodes = [...drawing.querySelectorAll("g.node")];
        return {
          count: people.length + nodes.length,
          plain: [...people, ...nodes.map((node) => node.querySelector("rect, path, polygon, circle"))]
            .filter((box) => !fills.includes(getComputedStyle(box).fill)).length,
        };
      }), fills,
    );
    const broken = await page.evaluate(() => {
      const words = (text) => text.match(/[\p{L}\p{N}_]+/gu) ?? [];
      return [...document.querySelectorAll("[data-diagram]")].flatMap((diagram) => {
        const written = new Set(words(diagram.dataset.diagram));
        const lines = [...diagram.querySelectorAll("text")].flatMap((text) => (text.querySelector("tspan") ? [...text.querySelectorAll("tspan")] : [text]));
        return lines.flatMap((line) => words(line.textContent)).filter((word) => !written.has(word));
      });
    });
    if (broken.length) problems.push(`${path} ${width}: a word is broken in the middle: ${[...new Set(broken)].join(", ")}`);
    if (boxes.some(({ count }) => count < 2 || count > 9)) problems.push(`${path} ${width}: a diagram has ${boxes.map(({ count }) => count)} boxes, not 2 to 9`);
    if (boxes.some(({ plain }) => plain)) problems.push(`${path} ${width}: a box in a diagram has no kind`);
    if (cut.length && width !== 320) problems.push(`${path} ${width}: a diagram is cut off at the side by ${cut}px`);
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (extra > 0) problems.push(`${path} ${width}: scrolls sideways by ${extra}px`);
    if (shots && diagrams && width !== 320) {
      for (const [number, figure] of (await page.locator("figure.diagram").all()).entries())
        await figure.screenshot({ path: join(shots, `${path.replaceAll("/", "_")}${number + 1}_${width}.png`) });
    }
    if (width === 375) continue;
    // The frame around the text is the same on every page, so its wide form is looked at once. The colors differ.
    const found = await scan(page, width === 320 || path === pages[0] ? ALL : CONTRAST);
    problems.push(...found.map(({ id, help, where }) => `${path} ${width}: ${help} (${id}): ${where}`));
  }
  await context.close();
}
await Promise.all([worker(), worker(), worker()]);
await browser.close();
server.close();
console.log(`${pages.length} pages at 3 sizes, ${problems.length} problems`);
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
