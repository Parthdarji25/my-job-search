import { describe, expect, it } from "vitest";

import { readFilters, writeFilters } from "./table";

describe("filters in the address", () => {
  it("survive a round trip", () => {
    const query = "q=python+%26+ai&stage=applied&stage=offer&from=2026-01-02&no_reply=1&sort=company&dir=up";
    expect(writeFilters(readFilters(new URLSearchParams(query), "updated_at"), "updated_at")).toBe(query);
  });
  it("ignore stages that do not exist and leave defaults out", () => {
    const filters = readFilters(new URLSearchParams("stage=hacked"), "applied_at");
    expect(filters.stage).toEqual([]);
    expect(writeFilters(filters, "applied_at")).toBe("");
  });
});
