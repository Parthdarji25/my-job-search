// Runs the API image the way any host does: some variables, a database, no files to keep and 512 MB of memory.
// Start it with: node scripts/task.mjs image
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { after, before, test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";
import { docker } from "./docker.mjs";
import { pdf } from "./pdf.mjs";

const IMAGE = "jobpilot-api";
const NAME = "jobpilot-image-test";
const COPY = "jobpilot_image_test";
const SERVER = "postgresql://jobpilot:local-only@127.0.0.1:55432/";
const DATABASE = SERVER + COPY;
const API = "http://127.0.0.1:8190";
const PRODUCTION = { WEB_ORIGIN: "https://jobs.example.com", TRUSTED_PROXY_HOPS: "1", DATABASE_URL: DATABASE, PORT: "8190" };

function call(...words) {
  const ran = spawnSync(docker[0], [...docker.slice(1), ...words], { encoding: "utf8" });
  return { code: ran.status, said: (ran.stdout + ran.stderr).trim() };
}

const ANYONE = { email: "image@example.com" };
const post = (path, body, headers) =>
  fetch(API + path, { method: "POST", headers: { ...headers, "Content-Type": "application/json" }, body: JSON.stringify(body) });

const run = (variables, ...words) => {
  const values = Object.entries(variables).flatMap(([name, value]) => ["-e", `${name}=${value}`]);
  // The network of this computer, because the database is there.
  return ["run", "--network", "host", "--memory", "512m", "--memory-swap", "512m", "--read-only", "--tmpfs", "/tmp", ...values, ...words];
};

function database(...statements) {
  const code = "import psycopg, sys\nc = psycopg.connect(sys.argv[1], autocommit=True)\nfor s in sys.argv[2:]: c.execute(s)";
  const ran = call("run", "--rm", "--network", "host", IMAGE, "python", "-c", code, `${SERVER}jobpilot`, ...statements);
  assert.equal(ran.code, 0, ran.said);
}

async function start(variables) {
  call("rm", "-f", NAME);
  const started = call(...run(variables, "-d", "--name", NAME, IMAGE));
  assert.equal(started.code, 0, started.said);
  for (let tries = 0; tries < 120; tries++) {
    if (await fetch(`${API}/api/health/live`).then((answer) => answer.ok, () => false)) return;
    await sleep(500);
  }
  assert.fail(call("logs", NAME).said);
}

const REMOVE = `DROP DATABASE IF EXISTS ${COPY} WITH (FORCE)`;
before(() => database(REMOVE, `CREATE DATABASE ${COPY}`));
after(() => {
  call("rm", "-f", NAME);
  database(REMOVE);
});

test("the image prepares an empty database", () => {
  const made = call(...run({ ...PRODUCTION, DATABASE_DIRECT_URL: DATABASE }, "--rm", IMAGE, "alembic", "upgrade", "head"));
  assert.equal(made.code, 0, made.said);
});

test("it needs nothing of its host but variables, and production has no test sign-in", async () => {
  await start(PRODUCTION);
  for (const path of ["/api/health/ready", "/api/jobs"]) assert.equal((await fetch(API + path)).status, 200, path);
  assert.equal((await post("/api/auth/test", ANYONE, { Origin: PRODUCTION.WEB_ORIGIN })).status, 404);
});

test("reading a resume and running an agent stay within 512 MB", async (t) => {
  const origin = "http://localhost:3101";
  await start({ ...PRODUCTION, ENV: "development", TEST_SIGN_IN_ENABLED: "true", WEB_ORIGIN: origin });
  const signedIn = await post("/api/auth/test", ANYONE, { Origin: origin });
  const headers = { Origin: origin, Cookie: signedIn.headers.getSetCookie().map((cookie) => cookie.split(";")[0]).join("; ") };

  const file = pdf(["Experience", "Built a payment service in Python and PostgreSQL.", "Skills", "Python, PostgreSQL, Docker"]);
  const form = new FormData();
  form.append("file", new Blob([file.buffer], { type: file.mimeType }), file.name);
  const uploaded = await fetch(`${API}/api/resumes/upload`, { method: "POST", headers, body: form });
  assert.equal(uploaded.status, 201, await uploaded.text());

  const text = "Hello, we would like to invite you to an interview on 12 May 2030 at 10:00. Kind regards, Acme";
  const started = await post("/api/agents/runs", { agent: "email", text }, headers);
  assert.equal(started.status, 202);
  let job = await started.json();
  while (["queued", "running"].includes(job.status)) {
    await sleep(300);
    job = await (await fetch(`${API}/api/agents/runs/${job.id}`, { headers })).json();
  }
  assert.ok(["waiting", "succeeded"].includes(job.status), JSON.stringify(job));

  assert.equal(call("inspect", "--format", "{{.State.Running}} {{.State.OOMKilled}}", NAME).said, "true false");
  t.diagnostic(`memory: ${call("stats", "--no-stream", "--format", "{{.MemUsage}}", NAME).said}`);
});
