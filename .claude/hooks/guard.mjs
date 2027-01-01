// Runs before every shell command. Blocks force pushes, and blocks adding,
// committing or pushing .env files or text that looks like a real key.
// Exit code 2 blocks the command and shows the message to Claude.
import { execFileSync } from "node:child_process";
import { readFileSync, statSync } from "node:fs";

const block = (message) => {
  console.error(`Blocked by .claude/hooks/guard.mjs: ${message}`);
  process.exit(2);
};

let command = "";
try {
  command = JSON.parse(readFileSync(0, "utf8")).tool_input?.command ?? "";
} catch {
  process.exit(0);
}

const gitPart = (verb) => new RegExp(`\\bgit\\b[^|;&\\n]*\\s${verb}\\b[^|;&\\n]*`).exec(command)?.[0];
const add = gitPart("add");
const commit = gitPart("commit");
const push = gitPart("push");
if (!add && !commit && !push) process.exit(0);

if (push && /\s(--force\S*|-[a-zA-Z]*f[a-zA-Z]*|\+\S+)(\s|$)/.test(push)) {
  block("force push is not allowed. Add a new commit instead.");
}

const git = (...args) => {
  try {
    return execFileSync("git", args, { encoding: "utf8", maxBuffer: 1 << 28, stdio: ["ignore", "pipe", "ignore"] });
  } catch {
    return "";
  }
};
const lines = (text) => text.split("\n").filter(Boolean);
const added = (diff) => lines(diff).filter((l) => l.startsWith("+") && !l.startsWith("+++")).join("\n");

const files = new Set(lines(git("diff", "--cached", "--name-only", "--diff-filter=d")));
let text = added(git("diff", "--cached"));

if (add || /\s(-[a-zA-Z]*a[a-zA-Z]*|--all)(\s|$)/.test(commit ?? "")) {
  for (const f of lines(git("diff", "--name-only", "--diff-filter=d"))) files.add(f);
  text += "\n" + added(git("diff"));
}
if (add) {
  for (const f of lines(git("ls-files", "--others", "--exclude-standard", "--full-name", ":/"))) {
    files.add(f);
    try {
      const path = `${git("rev-parse", "--show-toplevel").trim()}/${f}`;
      if (statSync(path).size < 1_000_000) text += "\n" + readFileSync(path, "utf8");
    } catch {}
  }
}
if (push) {
  const range = ["HEAD", "--not", "--remotes"];
  for (const f of lines(git("log", "--name-only", "--diff-filter=d", "--format=", ...range))) files.add(f);
  text += "\n" + added(git("log", "-p", "--format=", ...range));
}

const env = [...files].find((f) => /(^|\/)\.env(\.[^/]+)?$/.test(f) && !/\.(example|sample|template)$/.test(f));
if (env) block(`${env} holds secrets. Add it to .gitignore and remove it from git.`);

const patterns = {
  "Groq key": /\bgsk_[A-Za-z0-9]{30,}/,
  "Google API key": /\bAIza[A-Za-z0-9_-]{35}/,
  "Anthropic or OpenAI key": /\bsk-[A-Za-z0-9_-]{32,}/,
  "GitHub token": /\b(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})/,
  "AWS key": /\bAKIA[A-Z0-9]{16}\b/,
  "private key": /-----BEGIN [A-Z ]*PRIVATE KEY-----/,
  "hosted database password": /postgres(ql)?(\+\w+)?:\/\/[^:\s]+:[^@\s]+@[^\s]*\.neon\.tech/,
};
for (const [name, pattern] of Object.entries(patterns)) {
  if (pattern.test(text)) block(`found what looks like a ${name}. Remove it, use an environment variable, and replace the key if it was ever pushed.`);
}
