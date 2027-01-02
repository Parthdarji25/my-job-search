import { afterEach, describe, expect, it, vi } from "vitest";

import { api, ApiError, retryDelay, shouldRetry, toApiError } from "./api";

const answer = (status: number, body?: unknown) =>
  new Response(body === undefined ? "<html>" : JSON.stringify(body), { status });

describe("toApiError", () => {
  it("keeps the API's own code, message and fields", async () => {
    const error = await toApiError(answer(422, { error: { code: "invalid_input", message: "Check", fields: { url: "Bad" } } }));
    expect(error).toMatchObject({ code: "invalid_input", message: "Check", fields: { url: "Bad" } });
  });

  it("reads a page of a host in between, or a sleeping database, as waking", async () => {
    for (const status of [500, 502, 504]) expect((await toApiError(answer(status))).code).toBe("waking");
    expect((await toApiError(answer(503, { error: { code: "unavailable", message: "x" } }))).code).toBe("waking");
  });

  it("keeps a crash of the API apart from that", async () => {
    expect((await toApiError(answer(500, { error: { code: "internal", message: "Something went wrong." } }))).code).toBe("internal");
  });

  it("does not show raw server pages", async () => {
    for (const status of [404, 500]) expect((await toApiError(answer(status))).message).not.toContain("<html>");
  });
});

describe("a request", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("takes a web page in place of data for a server that is waking up", async () => {
    vi.stubGlobal("fetch", async () => new Response("<html>Starting", { headers: { "Content-Type": "text/html; charset=utf-8" } }));
    await expect(api.GET("/api/auth/me", { baseUrl: "http://localhost" })).rejects.toMatchObject({ code: "waking" });
  });
});

// region: waits
describe("shouldRetry", () => {
  // The API needs a bit more than a minute on a tenth of a processor, and its host some time before that.
  it("waits about three minutes for a waking server, then stops", () => {
    const waking = new ApiError("waking", "");
    let failures = 0;
    let waited = 0;
    while (shouldRetry(failures, waking)) waited += retryDelay(failures++);
    expect(waited).toBeGreaterThanOrEqual(150_000);
    expect(waited).toBeLessThan(200_000);
  });
  // endregion: waits

  it("never repeats a real error", () => {
    expect(shouldRetry(0, new ApiError("not_found", ""))).toBe(false);
    expect(shouldRetry(0, new Error("bug"))).toBe(false);
  });
});
