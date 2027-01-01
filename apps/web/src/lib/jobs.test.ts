import { expect, test } from "vitest";

import { activeFilters, describeFilters, fromSaved, NO_FILTERS, readJobFilters, writeJobFilters } from "./jobs";

test("filters survive a trip through the address", () => {
  const filters = {
    ...NO_FILTERS,
    q: "c++ & rust",
    location: "Pune",
    remote: true,
    seniority: ["senior" as const, "lead" as const],
    salary_min: "3000000",
    salary_currency: "INR",
    posted_days: 7,
    source: ["lever" as const],
  };
  expect(readJobFilters(new URLSearchParams(writeJobFilters(filters)))).toEqual(filters);
  expect(writeJobFilters(NO_FILTERS)).toBe("");
  expect(activeFilters(filters)).toEqual(["q", "location", "remote", "seniority", "salary_min", "posted_days", "source"]);
});

test("unknown or broken values in the address are ignored", () => {
  const params = new URLSearchParams("seniority=king&seniority=junior&salary_min=-5&salary_currency=rupees&posted_days=999&source=linkedin&remote=yes");
  expect(readJobFilters(params)).toEqual({ ...NO_FILTERS, seniority: ["junior"] });
});

test("a saved search opens with the same filters and has a readable name", () => {
  const saved = {
    q: "python",
    location: null,
    remote: true,
    seniority: ["lead" as const],
    salary_min: "3000000.00",
    salary_currency: "INR",
    posted_days: null,
    source: [],
  };
  const filters = fromSaved(saved);
  expect(filters).toMatchObject({ q: "python", remote: true, salary_min: "3000000", seniority: ["lead"] });
  expect(describeFilters(filters)).toBe(`python, remote, lead or staff, from INR ${(3_000_000).toLocaleString()}`);
  expect(describeFilters(NO_FILTERS)).toBe("All jobs");
});
