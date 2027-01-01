// Runs project commands the same way with or without make: node scripts/task.mjs check
import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const api = resolve(root, "apps/api");
const LOCAL_DB = "postgresql+psycopg://jobpilot:local-only@127.0.0.1:55432/jobpilot";

// Docker may exist only inside WSL on Windows.
const hasDocker = spawnSync("docker", ["--version"], { stdio: "ignore" }).status === 0;
const docker = hasDocker ? ["docker"] : ["wsl", "-d", "Ubuntu", "--cd", root, "--", "docker"];

function run(name, command, { cwd = root, env = {}, quiet = false } = {}) {
  return new Promise((done) => {
    const started = Date.now();
    const child = spawn(command[0], command.slice(1), {
      cwd,
      env: { ...process.env, ...env },
      stdio: quiet ? ["ignore", "pipe", "pipe"] : "inherit",
      shell: process.platform === "win32" && command[0] === "pnpm",
    });
    let output = "";
    child.stdout?.on("data", (d) => (output += d));
    child.stderr?.on("data", (d) => (output += d));
    child.on("error", (error) => done({ name, ok: false, output: String(error), seconds: 0 }));
    child.on("close", (code) => done({ name, ok: code === 0, output, seconds: (Date.now() - started) / 1000 }));
  });
}

// Independent checks run together, and each one's output is printed whole.
async function together(checks) {
  const results = await Promise.all(checks.map(([name, command, options]) => run(name, command, { ...options, quiet: true })));
  for (const r of results) {
    if (!r.ok || r.name.startsWith("test")) console.log(`\n--- ${r.name}\n${r.output.trimEnd()}`);
    console.log(`${r.ok ? "pass" : "FAIL"}  ${r.name}  ${r.seconds.toFixed(1)}s`);
  }
  if (results.some((r) => !r.ok)) process.exit(1);
}

async function must(name, command, options) {
  const result = await run(name, command, options);
  if (!result.ok) {
    console.error(`FAIL  ${name}${result.output ? `\n${result.output}` : ""}`);
    process.exit(1);
  }
}

const database = () => must("database", [...docker, "compose", "up", "-d", "--wait", "db"]);
const web = resolve(root, "apps/web");
// Calls a web tool directly, because starting pnpm costs more than most checks.
const webTool = (script, ...args) => [process.execPath, resolve(web, "node_modules", script), ...args];
const uv = (...args) => ["uv", "run", "-q", ...args];

const tasks = {
  async db() {
    await database();
    await must("migrations", uv("alembic", "upgrade", "head"), { cwd: api });
  },
  async dev() {
    await tasks.db();
    const servers = [run("api", uv("python", "-m", "app"), { cwd: api })];
    if (existsSync(resolve(root, "apps/web/package.json"))) servers.push(run("web", ["pnpm", "--filter", "@jobpilot/web", "dev"]));
    await Promise.all(servers);
  },
  async check() {
    const env = {};
    if (!process.env.TEST_DATABASE_URL && !process.env.CI) {
      await database();
      env.TEST_DATABASE_URL = LOCAL_DB;
    }
    await together([
      ["lint", uv("ruff", "check", "."), { cwd: api }],
      ["format", uv("ruff", "format", "--check", "."), { cwd: api }],
      ["types", uv("mypy"), { cwd: api }],
      ["types (web)", webTool("typescript/bin/tsc", "--noEmit", "--incremental"), { cwd: web }],
      ["tests (web)", webTool("vitest/vitest.mjs", "run"), { cwd: web }],
      ["tests (api)", uv("pytest", "-n", "3"), { cwd: api, env }],
    ]);
  },
  async learn() {
    await must("learning site", ["pnpm", "--filter", "@jobpilot/learn", "build"], { env: { ASTRO_TELEMETRY_DISABLED: "1" } });
    await must("learning site pages", ["node", "apps/learn/scripts/check-pages.mjs"]);
  },
};

const name = process.argv[2];
if (!tasks[name]) {
  console.error(`Usage: node scripts/task.mjs <${Object.keys(tasks).join("|")}>`);
  process.exit(2);
}
await tasks[name]();
