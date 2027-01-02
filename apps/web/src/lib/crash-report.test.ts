import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "./api";
import { describeCrash, pagePattern, reportCrash } from "./crash-report";

const SITE = "https://jobpilot.example/_next/static/chunks";

function crash(stack: string, name = "TypeError") {
  const error = new Error("Nila's private note");
  return Object.assign(error, { name, stack });
}

describe("describeCrash", () => {
  it("reads the stack of Chrome, and leaves out the message and other scripts", () => {
    const stack = [
      "TypeError: Nila's private note",
      `    at Funnel (${SITE}/0a1b-2c.js:1:2345)`,
      `    at async ${SITE}/app/(app)/page-9f.js?dpl=7:2:10`,
      `    at Object.save [as onClick] (${SITE}/0a1b-2c.js:1:99)`,
      "    at helper (chrome-extension://abcdef/content.js:1:5)",
      "    at Array.map (<anonymous>)",
    ].join("\n");
    expect(describeCrash(crash(stack), "/insights")).toEqual({
      type: "TypeError",
      page: "/insights",
      digest: "",
      frames: [
        { file: "/_next/static/chunks/0a1b-2c.js", line: 1, column: 2345, function: "Funnel" },
        { file: "/_next/static/chunks/app/(app)/page-9f.js", line: 2, column: 10, function: "" },
        { file: "/_next/static/chunks/0a1b-2c.js", line: 1, column: 99, function: "Object.save" },
      ],
    });
  });

  it("reads the stack of Firefox and Safari", () => {
    const report = describeCrash(crash(`Funnel@${SITE}/0a1b.js:1:2345\n${SITE}/0a1b.js:1:7\n`), "/");
    expect(report?.frames).toEqual([
      { file: "/_next/static/chunks/0a1b.js", line: 1, column: 2345, function: "Funnel" },
      { file: "/_next/static/chunks/0a1b.js", line: 1, column: 7, function: "" },
    ]);
  });

  it("reads a stack of the web server and keeps the number that the person sees", () => {
    const error = Object.assign(crash("Error\n    at Job (/var/task/apps/web/.next/server/chunks/ssr/%5Broot%5D_1f._.js:3:14)", "Error"), { digest: "3141592653" });
    expect(describeCrash(error, "/jobs/[id]")).toEqual({
      type: "Error",
      page: "/jobs/[id]",
      digest: "3141592653",
      frames: [{ file: "/.next/server/chunks/ssr/%5Broot%5D_1f._.js", line: 3, column: 14, function: "Job" }],
    });
    const windows = describeCrash(crash("Error\n    at Job (C:\\work\\.next\\server\\app\\page.js:3:14)"), "/");
    expect(windows?.frames[0]?.file).toBe("/.next/server/app/page.js");
  });

  it("says nothing about failed requests, other people's code and things that are no errors", () => {
    expect(describeCrash(new ApiError("not_found", "Nila's private note"), "/")).toBeNull();
    expect(describeCrash(crash("TypeError: x\n    at chrome-extension://abcdef/content.js:1:5"), "/")).toBeNull();
    expect(describeCrash("Nila's private note", "/")).toBeNull();
    expect(describeCrash(null, "/")).toBeNull();
  });

  it("never passes on text in the name", () => {
    expect(describeCrash(crash(`x@${SITE}/a.js:1:1`, "Nila's note"), "/")?.type).toBe("Error");
  });
});

describe("pagePattern", () => {
  it.each([
    ["/", "/"],
    ["/insights", "/insights"],
    ["/applications/6b7f2c1e-0d4b-4a57-9f0e-1c2d3e4f5a6b/edit", "/applications/[id]/edit"],
    ["/jobs/Nila%20Marrow/", "/jobs/[id]"],
  ])("%s becomes %s", (path, pattern) => expect(pagePattern(path)).toBe(pattern));
});

describe("reportCrash", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("reports each place once and stops after five", () => {
    const send = vi.fn((_address: string, _options: RequestInit) => Promise.reject(new TypeError("offline")));
    vi.stubGlobal("fetch", send);
    vi.stubGlobal("location", { pathname: "/insights", search: "?topic=private" });
    for (const line of [1, 1, 2, 3, 4, 5, 6, 7]) reportCrash(crash(`x@${SITE}/a.js:${line}:1`));
    expect(send).toHaveBeenCalledTimes(5);
    const [address, options] = send.mock.calls[0]!;
    expect(address).toBe("/api/errors");
    expect(options.body).not.toContain("private");
  });
});
