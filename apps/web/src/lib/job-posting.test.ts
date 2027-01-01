import { expect, test } from "vitest";

import { jobPosting, scriptJson, summaryOf } from "./job-posting";
import type { JobDetail } from "./jobs";

const job: JobDetail = {
  id: "1",
  title: "Backend Engineer",
  company: "Juniper Kettle",
  location: "Pune, India",
  remote: false,
  seniority: null,
  employment_type: "Full-time",
  salary_min: "3000000.00",
  salary_max: null,
  salary_currency: "INR",
  salary_period: "year",
  skills: [],
  posted_at: "2026-12-14T07:49:28Z",
  found_at: "2026-12-14T07:49:28Z",
  sources: [],
  html: "<p>Brew &amp; serve</p><p>Every day</p>",
  closed_at: null,
  structured_data: true,
};

test("search engines get only what the listing states", () => {
  expect(jobPosting(job)).toMatchObject({
    title: "Backend Engineer",
    employmentType: "FULL_TIME",
    baseSalary: { currency: "INR", value: { minValue: 3_000_000, unitText: "YEAR" } },
  });
  expect(jobPosting({ ...job, salary_min: null })).not.toHaveProperty("baseSalary");
  expect(jobPosting({ ...job, employment_type: "CDI" })).not.toHaveProperty("employmentType");
});

test("no data for restricted, closed or incomplete listings", () => {
  for (const change of [{ structured_data: false }, { closed_at: job.posted_at }, { posted_at: null }, { location: null }, { html: "" }]) {
    expect(jobPosting({ ...job, ...change })).toBeNull();
  }
});

test("a description cannot end the script tag", () => {
  expect(scriptJson({ a: "</script><script>alert(1)</script>" })).not.toContain("<");
});

test("the summary is plain text that ends at a word", () => {
  expect(summaryOf(job.html)).toBe("Brew & serve Every day");
  expect(summaryOf(`<p>${"word ".repeat(60)}</p>`)).toMatch(/word…$/);
});
