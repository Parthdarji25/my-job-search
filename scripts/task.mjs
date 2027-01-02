// Runs project commands the same way with or without make: node scripts/task.mjs check
import { spawn } from "node:child_process";
import { existsSync, rmSync } from "node:fs";
import { delimiter, resolve } from "node:path";
import { docker, root } from "./docker.mjs";

const api = resolve(root, "apps/api");
const LOCAL_DB = "postgresql+psycopg://jobpilot:local-only@127.0.0.1:55432/jobpilot";

// Playwright stops its servers with taskkill. Without this folder in PATH it waits for them forever.
if (process.platform === "win32") process.env.PATH += `${delimiter}${process.env.SystemRoot}\\System32`;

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

// Made-up people in a database of their own, for browser tests and the demo. No key and no network are needed.
const madeUp = (name) => ({
  ENV: "development",
  DATABASE_URL: LOCAL_DB.replace(/jobpilot$/, name),
  TEST_SIGN_IN_ENABLED: "true",
  // The agents run for real, and these files stand in for the AI services. With E2E_NO_AI=1 nothing does.
  AI_FAKE_ANSWERS: process.env.E2E_NO_AI ? "" : resolve(root, "e2e/ai-answers"),
  NEXT_TELEMETRY_DISABLED: "1",
});

// Browser tests use their own ports, so they never touch a running "make dev".
const e2e = {
  ...madeUp("jobpilot_e2e"),
  WEB_ORIGIN: "http://localhost:3101",
  SITE_URL: "http://localhost:3101",
  API_ORIGIN: "http://127.0.0.1:8101",
  PORT: "8101",
};

const database = () => must("database", [...docker, "compose", "up", "-d", "--wait", "db"]);
const web = resolve(root, "apps/web");
// Calls a web tool directly, because starting pnpm costs more than most checks.
const webTool = (script, ...args) => [process.execPath, resolve(web, "node_modules", script), ...args];
const playwright = resolve(root, "node_modules/@playwright/test/cli.js");
const uv = (...args) => ["uv", "run", "-q", ...args];

// Makes the database of `env` new and fills it. What an earlier run left behind would change what you see.
async function makeData(env) {
  const create = [
    "import psycopg, sys",
    "c = psycopg.connect(sys.argv[1], autocommit=True)",
    "c.execute(f'drop database if exists {sys.argv[2]} with (force)')",
    "c.execute(f'create database {sys.argv[2]}')",
  ].join("\n");
  const name = new URL(env.DATABASE_URL).pathname.slice(1);
  await must("new database", uv("python", "-c", create, LOCAL_DB.replace("+psycopg", ""), name), { cwd: api });
  await must("migrations", uv("alembic", "upgrade", "head"), { cwd: api, env });
  await must("made-up data", uv("python", "-m", "app.jobs.seed"), { cwd: api, env });
}

// Pages that an earlier run kept would name listings that no longer exist.
const forgetPages = (folder) => rmSync(resolve(web, folder, "cache/fetch-cache"), { recursive: true, force: true });

const serve = (env) =>
  Promise.all([
    run("api", uv("python", "-m", "app"), { cwd: api, env }),
    run("web", ["pnpm", "--filter", "@jobpilot/web", "dev"], { env }),
  ]);

const tasks = {
  async db() {
    await database();
    await must("migrations", uv("alembic", "upgrade", "head"), { cwd: api });
  },
  async dev() {
    // Your own keys, for this command only: tests and browser runs must never use them.
    const keys = resolve(root, ".env");
    if (existsSync(keys)) process.loadEnvFile(keys);
    await tasks.db();
    await serve();
  },
  // The whole app with a made-up person, made-up jobs and stored AI answers. Every start begins with the same data.
  async demo() {
    const env = madeUp("jobpilot_demo");
    await database();
    await makeData(env);
    forgetPages(".next/dev");
    console.log("\nWhen both servers are ready, open http://localhost:3100/sign-in and sign in as demo@example.com\n");
    await serve(env);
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
  // Only some of the tests: node scripts/task.mjs test tests/integration/test_proposals.py, or src/lib/colors.test.ts
  async test() {
    const wanted = process.argv.slice(3);
    if (wanted.some((name) => name.endsWith(".test.ts"))) return must("tests", webTool("vitest/vitest.mjs", "run", ...wanted), { cwd: web });
    await database();
    const env = { TEST_DATABASE_URL: process.env.TEST_DATABASE_URL ?? LOCAL_DB };
    await must("tests", uv("pytest", "-p", "no:warnings", ...wanted), { cwd: api, env });
  },
  // Prepares a new test database and a production build. "make check" already checked the types.
  async "e2e-prepare"() {
    if (!process.env.CI) await database();
    forgetPages(".next");
    const build = ["web build", webTool("next/dist/bin/next", "build"), { cwd: web, env: { ...e2e, SKIP_BUILD_TYPES: "1" }, quiet: true }];
    await Promise.all([makeData(e2e), must(...build)]);
  },
  async e2e() {
    const some = process.argv.slice(3);
    await tasks["e2e-prepare"]();
    await must("browser tests", [process.execPath, playwright, "test", ...some]);
    if (!some.length) await tasks["backup-test"]();
  },
  // Takes the pictures of the start page and the user guide again. Look at them before you commit them.
  async pictures() {
    await tasks["e2e-prepare"]();
    await must("pictures", [process.execPath, playwright, "test", "--config", "pictures.config.ts", ...process.argv.slice(3)]);
  },
  // Saves the test database as an encrypted backup and brings it back.
  async "backup-test"() {
    await must("backup and restore", [process.execPath, "--test", "--test-reporter=spec", "scripts/backup.test.mjs"]);
  },
  // Builds the image of the API and runs it the way any host does.
  async image() {
    if (!process.env.CI) await database();
    await must("image", [...docker, "build", "--tag", "jobpilot-api", "apps/api"]);
    await must("image test", [process.execPath, "--test", "--test-reporter=spec", "scripts/image.test.mjs"]);
  },
  // The two servers the browser tests talk to. Playwright starts and stops this.
  async "e2e-serve"() {
    await Promise.all([
      run("api", uv("python", "-m", "app"), { cwd: api, env: e2e }),
      run("web", webTool("next/dist/bin/next", "start", "--port", "3101"), { cwd: web, env: { ...e2e, PORT: "3101" } }),
    ]);
  },
  // Plays stored AI answers through the real agents and writes the scores to tests/evals/report.md.
  // With --evals-record it asks the real models first, with the keys from your .env.
  async evals() {
    const keys = resolve(root, ".env");
    if (process.argv.includes("--evals-record") && existsSync(keys)) process.loadEnvFile(keys);
    await database();
    const env = { TEST_DATABASE_URL: process.env.TEST_DATABASE_URL ?? LOCAL_DB };
    await must("evals", uv("pytest", "tests/evals", "--evals-report", ...process.argv.slice(3)), { cwd: api, env });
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
