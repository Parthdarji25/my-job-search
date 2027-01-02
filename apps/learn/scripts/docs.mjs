// Turns the project's docs folder into the Documentation section of this site. It runs before every build.
// It also checks what a reader needs: each page opens with one sentence and a picture, and every link leads somewhere.
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, posix, relative, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { classDefs } from "../src/lib/kinds.mjs";

const site = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const root = resolve(site, "../..");
const from = join(root, "docs");
const to = join(site, "src/content/docs/docs");
const REPOSITORY = "https://github.com/Parthdarji25/my-job-search/blob/main/";

// In reading order.
export const PAGES = [
  "README", "user-guide", "architecture", "agents", "ai-providers", "job-sources", "services", "api", "design",
  "edge-cases", "deployment", "runbook", "upgrade-path",
];
export const DECISIONS = ["0001-hosting", "0002-agents", "0003-llm-privacy", "0004-job-sources"];

/** docs/README is the first page of the section, and docs/adr is called "decisions" there. */
export const addressOf = (name) => `docs/${name.replace(/^README$/, "").replace(/^adr\//, "decisions/")}`.replace(/\/$/, "");

const escaped = (text) => text.replaceAll("&", "&amp;").replaceAll('"', "&quot;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
const plain = (text) => text.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1").replace(/[*`]/g, "").replace(/\s+/g, " ").trim();

function page(name) {
  const stop = (problem) => {
    throw new Error(`docs/${name}.md: ${problem}`);
  };
  const [, title, text] = readFileSync(join(from, `${name}.md`), "utf8").replaceAll("\r\n", "\n").match(/^# (.+)\n([\s\S]*)$/) ?? stop("has no title");
  const [opening, picture] = text.trim().split(/\n{2,}/);
  if (/^[#|`!-]/.test(opening)) stop("must open with a sentence that says what it covers");
  if (!/^(```mermaid|!\[)/.test(picture)) stop("needs a picture right after the first sentence");

  const body = text
    .replace(/^```mermaid\n([\s\S]*?)\n```\n+([^\n]+)/gm, (_, code, caption) => {
      const lines = code.split("\n");
      for (const line of lines) if (line.includes("classDef") && !classDefs.includes(line)) stop(`uses other colors: ${line.trim()}`);
      // The site adds the colors itself. The pages keep them too, because GitHub draws the same text.
      const shown = lines.filter((line) => !line.includes("classDef")).join("\n");
      const drawing = `<pre data-diagram="${escaped(shown).replaceAll("\n", "&#10;")}" tabindex="0" role="img" aria-label="${escaped(plain(caption))}">${escaped(shown)}</pre>`;
      return `<figure class="diagram">${drawing}</figure>\n\n${caption}`;
    })
    .replace(/(!?)\[([^\]]*)\]\((?!https?:|#|mailto:)([^)#\s]+)(#[^)\s]+)?\)/g, (_, image, label, target, anchor = "") => {
      const file = posix.normalize(posix.join("docs", posix.dirname(name), target));
      if (!existsSync(join(root, file))) stop(`links to ${target}, which does not exist`);
      if (image && !label) stop(`${target} needs a text for people who cannot see it`);
      if (image) return `![${label}](${relative(dirname(join(to, `${name}.md`)), join(root, file)).replaceAll("\\", "/")})`;
      const other = file.replace(/^docs\//, "").replace(/\.md$/, "");
      const published = PAGES.includes(other) || DECISIONS.includes(other.replace(/^adr\//, ""));
      return `[${label}](${published ? `/${addressOf(other)}/` : REPOSITORY + file}${anchor})`;
    });
  return { title, description: plain(opening), body };
}

function write() {
  rmSync(to, { recursive: true, force: true });
  for (const name of [...PAGES, ...DECISIONS.map((decision) => `adr/${decision}`)]) {
    const { title, description, body } = page(name);
    const file = join(site, "src/content/docs", name === "README" ? "docs/index.md" : `${addressOf(name)}.md`);
    mkdirSync(dirname(file), { recursive: true });
    writeFileSync(file, `---\ntitle: ${JSON.stringify(title)}\ndescription: ${JSON.stringify(description)}\n---\n\n${body.trim()}\n`);
  }
  console.log(`${PAGES.length + DECISIONS.length} documents`);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) write();
