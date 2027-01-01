// Checks the built site: internal links, anchors, images, and the sections every lesson must have.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const dist = join(root, "dist");
const SECTIONS = [
  "What it is", "Why this project uses it", "How it works", "In our code", "Try it yourself",
  "Common mistakes", "When not to use it", "Interview questions", "Official docs",
];
const files = (folder) => readdirSync(folder, { recursive: true }).map((f) => join(folder, String(f)));
const pages = new Map(
  files(dist).filter((f) => f.endsWith(".html")).map((f) => {
    const path = "/" + f.slice(dist.length + 1).replaceAll("\\", "/").replace(/index\.html$/, "");
    return [path, readFileSync(f, "utf8")];
  }),
);
const problems = [];
const idsOf = (html) => new Set([...html.matchAll(/\sid="([^"]+)"/g)].map((m) => m[1]));

for (const [path, html] of pages) {
  // Only real tags: a code sample can show a link as text.
  for (const [, target] of html.matchAll(/<[a-z][^<>]*?\s(?:href|src)="([^"]+)"/gi)) {
    if (/^(https?:|mailto:|data:)/.test(target)) continue;
    const url = new URL(target.replaceAll("&amp;", "&"), `http://site${path}`);
    const place = decodeURIComponent(url.pathname);
    const page = pages.get(place) ?? pages.get(`${place}/`);
    const file = join(dist, place);
    if (!page && !(existsSync(file) && statSync(file).isFile())) problems.push(`${path}: dead link ${target}`);
    else if (page && url.hash && !idsOf(page).has(decodeURIComponent(url.hash.slice(1)))) problems.push(`${path}: no anchor ${target}`);
  }
}

const docs = join(root, "src/content/docs");
let lessons = 0;
for (const file of files(docs).filter((f) => f.endsWith(".mdx"))) {
  const text = readFileSync(file, "utf8");
  if (!text.includes("<LessonDone")) continue;
  lessons += 1;
  const found = [...text.matchAll(/^## (.+)$/gm)].map((m) => m[1].trim());
  const missing = SECTIONS.filter((s) => !found.includes(s));
  if (missing.length) problems.push(`${file.slice(docs.length + 1)}: missing ${missing.join(", ")}`);
}

console.log(`${pages.size} pages, ${lessons} lessons, ${problems.length} problems`);
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
