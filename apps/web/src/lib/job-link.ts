import type { components } from "./api-types";

export type LinkFields = components["schemas"]["LinkFields"];
export type JobFields = components["schemas"]["JobFields"];

const TEXT = ["title", "company", "location", "work_mode", "employment_type", "description", "source"] as const;
const SALARY = ["salary_min", "salary_max", "salary_currency", "salary_period"] as const;
type Name = (typeof TEXT)[number] | (typeof SALARY)[number];
type Values = Record<Name, string>;

const LABELS: Partial<Record<Name, string>> = {
  title: "job title",
  company: "company",
  location: "location",
  work_mode: "work mode",
  employment_type: "job type",
  description: "job description",
  salary_min: "salary",
  salary_max: "salary",
};

/** What a link or a job text says about the fields that are still empty. Typed text always stays. */
export function fillEmpty(form: Values, found: JobFields): { values: Partial<Values>; names: string[] } {
  const values: Partial<Values> = {};
  // A salary is one fact in four fields, so it is never mixed with a typed one.
  for (const group of [...TEXT.map((name) => [name]), SALARY]) {
    if (group.some((name) => form[name].trim())) continue;
    for (const name of group) {
      const value = found[name];
      if (value) values[name] = /^salary_m/.test(name) ? String(Number(value)) : value;
    }
  }
  const names = new Set((Object.keys(values) as Name[]).flatMap((name) => LABELS[name] ?? []));
  return { values, names: [...names] };
}

export const isLink = (text: string) => /^https?:\/\/\S+\.\S+$/i.test(text.trim());
