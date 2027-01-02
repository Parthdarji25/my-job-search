import { readFileSync } from "node:fs";
import { resolve, sep } from "node:path";

// The site builds from apps/learn, so the repository root is two folders up.
const root = resolve(process.cwd(), "../..");

function sourceOf(file: string): string {
  const path = resolve(root, file);
  if (!path.startsWith(root + sep)) throw new Error(`${file} is outside the repository`);
  return readFileSync(path, "utf8");
}

// region: read
/** Returns the lines between `region: name` and `endregion: name` comments, without common indentation. */
export function regionOf(file: string, region: string): string {
  const lines = sourceOf(file).split(/\r?\n/);
  const marker = (word: string) => new RegExp(`(^|\\s)${word}: ${region}(\\s|$)`);
  const start = lines.findIndex((line) => marker("region").test(line));
  const end = lines.findIndex((line, index) => index > start && marker("endregion").test(line));
  if (start < 0 || end < 0) throw new Error(`Region "${region}" not found in ${file}`);
  const body = lines.slice(start + 1, end).filter((line) => !/(^|\s)(end)?region: /.test(line));
  const indent = Math.min(...body.filter((l) => l.trim()).map((l) => l.length - l.trimStart().length));
  return body.map((line) => line.slice(indent)).join("\n").trim();
}
// endregion: read

/** A whole file, for texts that would change if they held a marker, such as a prompt. */
export const wholeFile = (file: string) => sourceOf(file).trim();
