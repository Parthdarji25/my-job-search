// Encrypted backups of the database.
//   node scripts/backup.mjs keys <folder>                         makes the two keys, once
//   node scripts/backup.mjs make <file.age>                       saves the database at DATABASE_DIRECT_URL
//   node scripts/backup.mjs restore <file.age> <key file> [name]  fills a new local database from a backup
// The files have the standard age format, so the "age" program opens them too.
import { Decrypter, Encrypter, generateIdentity, identityToRecipient } from "age-encryption";
import { spawn } from "node:child_process";
import { createReadStream, existsSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { open } from "node:fs/promises";
import { relative, resolve } from "node:path";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { fileURLToPath } from "node:url";
import { docker, root } from "./docker.mjs";

const LOCAL = "postgresql://jobpilot:local-only@127.0.0.1:55432/";
// The same version as the server. An older pg_dump refuses to read a newer database.
const IMAGE = "pgvector/pgvector:pg17";

// Tables whose rows stay out. Job texts and their vectors are public and large, and the next collection brings them
// back. Saved AI answers can be asked again. Old sessions would sign people in who have signed out since.
export const LEFT_OUT = ["job_descriptions", "job_embeddings", "ai_cache", "sessions"];

class Stop extends Error {}

/** Starts a Postgres program in a container. The address travels as a variable, because everyone on a computer can read
 * the arguments of a running program. */
function postgres(address, program, ...options) {
  const DB = address.replace("+psycopg", "");
  const inside = ["run", "--rm", "-i", "--network", "host", "-e", "DB", IMAGE, "sh", "-c", `exec ${program} --dbname="$DB" "$@"`, program];
  const env = { ...process.env, DB, WSLENV: `${process.env.WSLENV ?? ""}:DB` };
  const child = spawn(docker[0], [...docker.slice(1), ...inside, ...options], { env });
  let complaint = "";
  child.stderr.on("data", (text) => (complaint += text));
  child.ended = new Promise((done, failed) => {
    child.on("error", failed);
    child.on("close", (code) => (code === 0 ? done() : failed(new Stop(`${program} failed.\n${withoutAddress(complaint, DB)}`))));
  });
  child.ended.catch(() => {});
  return child;
}

/** The log of a public repository is public, and Postgres repeats the server and the user in its errors. */
function withoutAddress(text, address) {
  const { hostname, username, password } = new URL(address);
  const parts = [hostname, username, password, decodeURIComponent(password)].filter(Boolean);
  return parts.reduce((left, part) => left.replaceAll(part, "***"), text.replace(/\(\d+\.[\d.]+\)|\([\da-f:]+\)/gi, "(***)")).trim();
}

/** Runs statements one after the other and returns what they print. */
export async function query(address, ...statements) {
  const quiet = ["--no-psqlrc", "--quiet", "--tuples-only", "--no-align", "--set=ON_ERROR_STOP=1"];
  const child = postgres(address, "psql", ...quiet, ...statements.map((sql) => `--command=${sql}`));
  child.stdin.end();
  let answer = "";
  child.stdout.on("data", (text) => (answer += text));
  await child.ended;
  return answer.trim();
}

/** Makes the two keys. The private one is written outside the repository and never shown. */
export async function keys(folder) {
  const file = resolve(folder, "jobpilot-backup.key");
  if (!relative(root, file).startsWith("..") && !/^[a-z]:/i.test(relative(root, file)))
    throw new Stop("Choose a folder outside this repository, so that the private key can never be committed.");
  if (existsSync(file)) throw new Stop(`${file} exists already. Without it, older backups cannot be opened, so it stays as it is.`);
  const secret = await generateIdentity();
  const shared = await identityToRecipient(secret);
  writeFileSync(file, `# public key: ${shared}\n${secret}\n`, { flag: "wx", mode: 0o600 });
  return { file, shared };
}

// region: make
/** Dumps the database straight into the encryption, so that a readable copy never touches a disk. */
export async function make(file, address, publicKey) {
  if (!publicKey.startsWith("age1")) throw new Stop("BACKUP_PUBLIC_KEY must be the public key. It starts with age1.");
  const encrypter = new Encrypter();
  encrypter.addRecipient(publicKey);
  const output = await open(file, "wx");
  try {
    const dump = postgres(
      address,
      "pg_dump",
      ...["--format=custom", "--compress=zstd", "--no-owner", "--no-privileges", "--no-comments"],
      ...LEFT_OUT.map((table) => `--exclude-table-data=public.${table}`),
    );
    const encrypted = await encrypter.encrypt(Readable.toWeb(dump.stdout));
    await pipeline(Readable.fromWeb(encrypted), output.createWriteStream());
    await dump.ended;
  } catch (error) {
    // Half a backup looks like a whole one until the day you need it.
    await output.close();
    rmSync(file);
    throw error;
  }
}
// endregion: make

// region: restore
/** Fills an empty database from a backup, completely or not at all. */
export async function restore(file, keyFile, address) {
  const decrypter = new Decrypter();
  for (const line of readFileSync(keyFile, "utf8").split(/\r?\n/)) if (line && !line.startsWith("#")) decrypter.addIdentity(line);
  // A wrong key fails here, before anything is touched.
  const readable = await decrypter.decrypt(Readable.toWeb(createReadStream(file))).catch((error) => {
    throw error.message.startsWith("no identity") ? new Stop("This key does not open this backup.") : error;
  });
  if ((await query(address, "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")) !== "0")
    throw new Stop("This database has tables already. A backup only goes into an empty one.");
  const filling = postgres(address, "pg_restore", "--single-transaction", "--no-owner", "--no-privileges");
  try {
    await pipeline(Readable.fromWeb(readable), filling.stdin);
  } catch (error) {
    if (error.message === "invalid tag") throw new Stop("This backup is damaged. Nothing was restored. Use the one of another day.");
    // Otherwise pg_restore stopped reading, and it says why.
    await filling.ended;
    throw error;
  }
  await filling.ended;
}
// endregion: restore

/** The address of a database on this computer, which is made when it does not exist yet. */
export async function local(name) {
  if (!/^[a-z][a-z0-9_]*$/.test(name)) throw new Stop("Use small letters, digits and _ for the name of the database.");
  const known = await query(`${LOCAL}jobpilot`, `SELECT 1 FROM pg_database WHERE datname = '${name}'`);
  if (!known) await query(`${LOCAL}jobpilot`, `CREATE DATABASE ${name}`);
  return LOCAL + name;
}

const needed = (name) => {
  if (!process.env[name]) throw new Stop(`${name} is not set.`);
  return process.env[name];
};

const commands = {
  async keys(folder) {
    const { file, shared } = await keys(folder);
    console.log(`The private key is in ${file}. Keep a copy in your password manager. Nobody can open a backup without it.\n`);
    console.log(`The public key, for the repository variable BACKUP_PUBLIC_KEY:\n\n${shared}`);
  },
  async make(file) {
    await make(file, needed("DATABASE_DIRECT_URL"), needed("BACKUP_PUBLIC_KEY"));
    console.log(`Saved and encrypted: ${file}`);
  },
  async restore(file, keyFile, name = "jobpilot_restored") {
    // Another server only when you ask for it: a new, empty database that replaces a lost one.
    const address = process.env.RESTORE_DATABASE_URL || (await local(name));
    await restore(file, keyFile, address);
    const count = "SELECT (SELECT count(*) FROM users) || ' people, ' || (SELECT count(*) FROM applications) || ' applications and ' || (SELECT count(*) FROM jobs) || ' jobs'";
    console.log(`Restored ${await query(address, count)} into ${new URL(address).pathname.slice(1)}.`);
  },
};

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [name, ...rest] = process.argv.slice(2);
  const least = { keys: 1, make: 1, restore: 2 }[name];
  if (!least || rest.length < least) {
    console.error("Usage: node scripts/backup.mjs keys <folder> | make <file.age> | restore <file.age> <key file> [database name]");
    process.exit(2);
  }
  const settings = resolve(root, ".env");
  if (existsSync(settings)) process.loadEnvFile(settings);
  try {
    await commands[name](...rest);
  } catch (error) {
    console.error(error instanceof Stop ? error.message : `Failed: ${error.message}`);
    process.exit(1);
  }
}
