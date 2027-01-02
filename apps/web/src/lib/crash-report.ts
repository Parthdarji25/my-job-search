import { ApiError } from "./api";
import type { components } from "./api-types";

type WebError = components["schemas"]["WebError"];

// region: describe
/** A place in our own code. Extensions and other scripts do not match. */
const PLACE = /(\/(?:_next\/static|\.next\/server)\/[^\s:?]+\.js)(?:\?[^\s:]*)?:(\d+):(\d+)\)?$/;
/** Chrome writes "at name (address)", Firefox and Safari write "name@address". */
const NAME = /^\s*(?:at (?:async |new )?)?([\w$.<>]+)(?= \(|@| \[)/;

/** "/applications/6b7f…" becomes "/applications/[id]". */
export const pagePattern = (path: string) =>
  `/${path
    .split("/")
    .filter(Boolean)
    .map((part) => (/^[a-z-]{1,40}$/.test(part) ? part : "[id]"))
    .join("/")}`;

/**
 * What may be told about a crash: the kind of error and the places in our code. Null when there is nothing to tell.
 * The message stays here, because it can quote what a person typed. The server refuses everything else too.
 */
export function describeCrash(error: unknown, page: string): WebError | null {
  // Failed requests are no crashes: the server has them in its own log.
  if (!(error instanceof Error) || error instanceof ApiError) return null;
  const frames = (error.stack ?? "").split("\n").flatMap((text) => {
    const [, file, line, column] = PLACE.exec(text.replaceAll("\\", "/")) ?? [];
    return file ? [{ file, line: Number(line), column: Number(column), function: NAME.exec(text)?.[1]?.slice(0, 100) ?? "" }] : [];
  });
  if (!frames.length) return null;
  const digest = "digest" in error && /^[\w@]{1,40}$/.test(String(error.digest)) ? String(error.digest) : "";
  return { type: /^[A-Za-z]{1,60}$/.test(error.name) ? error.name : "Error", page, frames: frames.slice(0, 30), digest };
}
// endregion: describe

const MOST = 5;
const sent = new Set<string>();

/** Tells our server where the page broke. Each place once and only a few, because a broken page can fail many times a second. */
export function reportCrash(error: unknown) {
  const report = describeCrash(error, pagePattern(location.pathname));
  const body = JSON.stringify(report);
  if (!report || sent.has(body) || sent.size >= MOST) return;
  sent.add(body);
  // Nothing to do when this fails: the page itself already says that it stopped working.
  fetch("/api/errors", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true }).catch(() => undefined);
}
