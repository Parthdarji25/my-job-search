import { describe, expect, it } from "vitest";

import { ApiError, retryDelay, shouldRetry, toApiError } from "./api";

const answer = (status: number, body?: unknown) =>
  new Response(body === undefined ? "<html>" : JSON.stringify(body), { status });

describe("toApiError", () => {
  it("keeps the API's own code, message and fields", async () => {
    const error = await toApiError(answer(422, { error: { code: "invalid_input", message: "Check", fields: { url: "Bad" } } }));
    expect(error).toMatchObject({ code: "invalid_input", message: "Check", fields: { url: "Bad" } });
  });

  it("reads a gateway page or a sleeping database as waking", async () => {
    expect((await toApiError(answer(502))).code).toBe("waking");
    expect((await toApiError(answer(503, { error: { code: "unavailable", message: "x" } }))).code).toBe("waking");
  });

  it("does not show raw server pages", async () => {
    expect((await toApiError(answer(500))).message).not.toContain("<html>");
  });
});

describe("shouldRetry", () => {
  it("waits at least a minute for a waking server, then stops", () => {
    const waking = new ApiError("waking", "");
    let failures = 0;
    let waited = 0;
    while (shouldRetry(failures, waking)) waited += retryDelay(failures++);
    expect(waited).toBeGreaterThanOrEqual(60_000);
    expect(waited).toBeLessThan(120_000);
  });

  it("never repeats a real error", () => {
    expect(shouldRetry(0, new ApiError("not_found", ""))).toBe(false);
    expect(shouldRetry(0, new Error("bug"))).toBe(false);
  });
});
