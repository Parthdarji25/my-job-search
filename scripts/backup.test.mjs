// Proves that a backup comes back, with the commands a person would type: node --test scripts/backup.test.mjs
// It needs the demo data of the browser tests: node scripts/task.mjs e2e-prepare
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { after, before, test } from "node:test";
import { LEFT_OUT, query } from "./backup.mjs";
import { root } from "./docker.mjs";

const SERVER = "@127.0.0.1:55432/";
const ADMIN = `postgresql://jobpilot:local-only${SERVER}jobpilot`;
const SOURCE = `postgresql+psycopg://jobpilot:local-only${SERVER}jobpilot_e2e`;
// A user without special rights, as on a hosted database.
const COPY = "jobpilot_restore_test";
const TARGET = `postgresql://${COPY}:local-only${SERVER}${COPY}`;

const folder = mkdtempSync(join(tmpdir(), "jobpilot-backup-"));
const file = join(folder, "database.age");
const keyFile = join(folder, "jobpilot-backup.key");

function backup(words, env = {}) {
  const ran = spawnSync(process.execPath, [resolve(root, "scripts/backup.mjs"), ...words], { env: { ...process.env, ...env }, encoding: "utf8" });
  return { code: ran.status, said: ran.stdout + ran.stderr };
}

const REMOVE = [`DROP DATABASE IF EXISTS ${COPY} WITH (FORCE)`, `DROP ROLE IF EXISTS ${COPY}`];

/** Row count and checksum of every table, so that one changed letter anywhere shows. */
async function contents(address) {
  const tables = (await query(address, "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1")).split(/\s+/);
  const sums = tables.map((t) => `SELECT '${t}', count(*), md5(string_agg(md5(t::text), '' ORDER BY md5(t::text))) FROM ${t} t`);
  const lines = (await query(address, sums.join(" UNION ALL "))).split(/\r?\n/).map((line) => line.split("|"));
  return Object.fromEntries(lines.map(([table, count, sum]) => [table, { count: Number(count), sum }]));
}

before(async () => {
  assert.equal(backup(["keys", folder]).code, 0);
  const publicKey = readFileSync(keyFile, "utf8").match(/age1\w+/)[0];
  const made = backup(["make", file], { DATABASE_DIRECT_URL: SOURCE, BACKUP_PUBLIC_KEY: publicKey });
  assert.equal(made.code, 0, made.said);
  await query(ADMIN, ...REMOVE, `CREATE ROLE ${COPY} LOGIN PASSWORD 'local-only'`, `CREATE DATABASE ${COPY} OWNER ${COPY}`);
  // The one thing that plain Postgres forbids such a user and Neon allows.
  await query(ADMIN.replace(/jobpilot$/, COPY), "CREATE EXTENSION vector");
});

after(async () => {
  await query(ADMIN, ...REMOVE);
  rmSync(folder, { recursive: true });
});

test("the file shows nothing of the database", () => {
  const bytes = readFileSync(file);
  assert.ok(bytes.subarray(0, 21).equals(Buffer.from("age-encryption.org/v1")));
  // PGDMP is how every dump starts. The other two are in the demo data.
  for (const text of ["PGDMP", "demo@example.com", "applications"]) assert.ok(!bytes.includes(text), `${text} is readable`);
});

test("a wrong key or a damaged file restores nothing", async () => {
  const other = join(folder, "other");
  mkdirSync(other);
  backup(["keys", other]);
  const wrong = backup(["restore", file, join(other, "jobpilot-backup.key")], { RESTORE_DATABASE_URL: TARGET });
  assert.deepEqual([wrong.code, wrong.said.trim()], [1, "This key does not open this backup."]);

  const bytes = readFileSync(file);
  bytes[Math.floor(bytes.length / 2)] ^= 1;
  const damaged = join(folder, "damaged.age");
  writeFileSync(damaged, bytes);
  const broken = backup(["restore", damaged, keyFile], { RESTORE_DATABASE_URL: TARGET });
  assert.deepEqual([broken.code, broken.said.trim()], [1, "This backup is damaged. Nothing was restored. Use the one of another day."]);
  assert.equal(await query(TARGET, "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'"), "0");
});

test("everything comes back, except for what is left out on purpose", async () => {
  const restored = backup(["restore", file, keyFile], { RESTORE_DATABASE_URL: TARGET });
  assert.equal(restored.code, 0, restored.said);
  const [was, is] = [await contents(SOURCE), await contents(TARGET)];
  assert.ok(was.users.count > 0 && was.applications.count > 0 && was.sessions.count > 0 && was.job_descriptions.count > 0, "no demo data");
  for (const table of LEFT_OUT) was[table] = { count: 0, sum: "" };
  assert.deepEqual(is, was);

  const again = backup(["restore", file, keyFile], { RESTORE_DATABASE_URL: TARGET });
  assert.deepEqual([again.code, again.said.trim()], [1, "This database has tables already. A backup only goes into an empty one."]);
});

test("a failed dump leaves no file, and its error names neither server nor user", () => {
  const unfinished = join(folder, "unfinished.age");
  const publicKey = readFileSync(keyFile, "utf8").match(/age1\w+/)[0];
  const failed = backup(["make", unfinished], { DATABASE_DIRECT_URL: SOURCE.replace("local-only", "wrong-word"), BACKUP_PUBLIC_KEY: publicKey });
  assert.equal(failed.code, 1);
  assert.match(failed.said, /password authentication failed/);
  assert.doesNotMatch(failed.said, /127\.0\.0\.1|"jobpilot"|wrong-word/);
  assert.ok(!existsSync(unfinished));
});

test("the private key is refused where the public one belongs", () => {
  const secret = readFileSync(keyFile, "utf8").match(/AGE-SECRET\S+/)[0];
  const refused = backup(["make", join(folder, "x.age")], { DATABASE_DIRECT_URL: SOURCE, BACKUP_PUBLIC_KEY: secret });
  assert.equal(refused.code, 1);
  assert.match(refused.said, /must be the public key/);
  assert.ok(!refused.said.includes(secret));
});
