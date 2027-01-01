import { describe, expect, it } from "vitest";

import { fillEmpty, isLink, type LinkFields } from "./job-link";

const empty = { title: "", company: "", location: "", work_mode: "", employment_type: "", description: "", source: "", salary_min: "", salary_max: "", salary_currency: "", salary_period: "" };
const found: LinkFields = {
  supported: true,
  url: "https://jobs.lever.co/kettle/1",
  title: "Backend Engineer",
  company: "Juniper Kettle",
  location: null,
  work_mode: "remote",
  employment_type: null,
  salary_min: "2400000.00",
  salary_max: "3600000.50",
  salary_currency: "INR",
  salary_period: "year",
  source: "Lever",
  description: "Build APIs",
};

describe("fillEmpty", () => {
  it("fills what is empty and names it once", () => {
    const { values, names } = fillEmpty(empty, found);
    expect(values).toEqual({
      title: "Backend Engineer",
      company: "Juniper Kettle",
      work_mode: "remote",
      description: "Build APIs",
      source: "Lever",
      salary_min: "2400000",
      salary_max: "3600000.5",
      salary_currency: "INR",
      salary_period: "year",
    });
    expect(names).toEqual(["job title", "company", "work mode", "job description", "salary"]);
  });

  it("keeps typed text and never mixes two salaries", () => {
    const { values } = fillEmpty({ ...empty, title: "My title", salary_min: "20" }, found);
    expect(values).not.toHaveProperty("title");
    expect(Object.keys(values).filter((name) => name.startsWith("salary"))).toEqual([]);
  });
});

it("knows a link from other text", () => {
  expect(["https://jobs.lever.co/a/1", " http://example.com "].every(isLink)).toBe(true);
  expect(["jobs.lever.co/a/1", "https://", "https://two words.example", "javascript:alert(1)"].some(isLink)).toBe(false);
});
