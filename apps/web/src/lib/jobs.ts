import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";

import { api, byCursor } from "./api";
import type { components } from "./api-types";
import { shortAmount } from "./salary";

type Schemas = components["schemas"];
export type JobMatch = Schemas["Match"];
/** Feed jobs add a score, when the profile has something to compare, and the user's own application. Public ones have neither. */
export type Job = Schemas["JobSummary"] & { match?: JobMatch | null; application_id?: string | null };
export type JobDetail = Schemas["JobDetail"] & { match?: JobMatch | null; application_id?: string | null };
export type JobMode = "public" | "feed";

export const LEVELS = [
  { id: "intern", label: "Internship" },
  { id: "junior", label: "Junior" },
  { id: "senior", label: "Senior" },
  { id: "lead", label: "Lead or staff" },
  { id: "manager", label: "Manager" },
  { id: "director", label: "Director and up" },
] as const;
export const POSTED = [
  { days: 1, label: "Past day" },
  { days: 3, label: "Past 3 days" },
  { days: 7, label: "Past week" },
  { days: 30, label: "Past month" },
];
export const SOURCES = ["greenhouse", "lever", "ashby", "arbeitnow", "adzuna", "remotive"] as const;
export const CURRENCIES = ["INR", "USD", "EUR", "GBP", "AED", "SGD", "AUD", "CAD"];

type Level = (typeof LEVELS)[number]["id"];
type Source = (typeof SOURCES)[number];

export interface JobFilters {
  q: string;
  location: string;
  remote: boolean;
  seniority: Level[];
  salary_min: string;
  salary_currency: string;
  posted_days: number | null;
  source: Source[];
}

export const NO_FILTERS: JobFilters = {
  q: "",
  location: "",
  remote: false,
  seniority: [],
  salary_min: "",
  salary_currency: "INR",
  posted_days: null,
  source: [],
};

/** Filters live in the address. Values we do not know are dropped, so an old link still opens. */
export function readJobFilters(params: URLSearchParams): JobFilters {
  const days = Number(params.get("posted_days"));
  const levels = new Set<string>(LEVELS.map((l) => l.id));
  const sources = new Set<string>(SOURCES);
  return {
    q: (params.get("q") ?? "").slice(0, 200),
    location: (params.get("location") ?? "").slice(0, 120),
    remote: params.get("remote") === "true",
    seniority: params.getAll("seniority").filter((l): l is Level => levels.has(l)),
    salary_min: /^\d{1,12}$/.test(params.get("salary_min") ?? "") ? params.get("salary_min")! : "",
    salary_currency: /^[A-Z]{3}$/.test(params.get("salary_currency") ?? "") ? params.get("salary_currency")! : "INR",
    posted_days: Number.isInteger(days) && days >= 1 && days <= 90 ? days : null,
    source: params.getAll("source").filter((s): s is Source => sources.has(s)),
  };
}

/** Only the filters that hide something, with the names the server uses. */
export function toQuery(f: JobFilters) {
  return {
    ...(f.q.trim() && { q: f.q.trim() }),
    ...(f.location.trim() && { location: f.location.trim() }),
    ...(f.remote && { remote: true }),
    ...(f.seniority.length && { seniority: f.seniority }),
    ...(f.salary_min && { salary_min: f.salary_min, salary_currency: f.salary_currency }),
    ...(f.posted_days && { posted_days: f.posted_days }),
    ...(f.source.length && { source: f.source }),
  };
}

export function writeJobFilters(f: JobFilters, search?: string | null): string {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(toQuery(f))) {
    for (const one of Array.isArray(value) ? value : [value]) params.append(name, String(one));
  }
  if (search) params.set("search", search);
  return params.toString();
}

export const activeFilters = (f: JobFilters) => Object.keys(toQuery(f)).filter((name) => name !== "salary_currency");

/** A short name for a search, such as "python, Pune, remote". */
export function describeFilters(f: JobFilters): string {
  const parts = [
    f.q.trim(),
    f.location.trim(),
    f.remote ? "remote" : "",
    ...f.seniority.map((l) => LEVELS.find((level) => level.id === l)!.label.toLowerCase()),
    f.salary_min ? `from ${shortAmount(f.salary_min, f.salary_currency)}` : "",
  ].filter(Boolean);
  return parts.join(", ").slice(0, 120) || "All jobs";
}

const FILTER_NAMES: Record<string, string> = {
  q: "the search words",
  location: "the place",
  remote: "remote only",
  seniority: "the level",
  salary_min: "the salary",
  posted_days: "the posting date",
  source: "the source",
};
export const filterName = (name: string) => FILTER_NAMES[name] ?? name;
export const clearFilter = (name: string): Partial<JobFilters> => ({ [name]: NO_FILTERS[name as keyof JobFilters] });

interface JobPage {
  items: Job[];
  next_cursor: string | null;
  total: number | null;
  suggestions: Schemas["JobSuggestion"][];
  profile_ready?: boolean;
}

export const useJobs = (mode: JobMode, filters: JobFilters) =>
  useInfiniteQuery({
    queryKey: ["jobs", mode, toQuery(filters)],
    queryFn: async ({ pageParam }): Promise<JobPage> => {
      const options = { params: { query: { ...toQuery(filters), cursor: pageParam } } };
      return (mode === "feed" ? await api.GET("/api/feed", options) : await api.GET("/api/jobs", options)).data!;
    },
    placeholderData: keepPreviousData,
    ...byCursor,
  });

export const useJob = (mode: JobMode, id: string, initial?: JobDetail) =>
  useQuery({
    queryKey: ["job", mode, id],
    queryFn: async (): Promise<JobDetail> => {
      const options = { params: { path: { job_id: id } } };
      return (mode === "feed" ? await api.GET("/api/feed/{job_id}", options) : await api.GET("/api/jobs/{job_id}", options)).data!;
    },
    initialData: initial,
  });

export const useSavedSearches = () =>
  useQuery({ queryKey: ["saved-searches"], queryFn: async () => (await api.GET("/api/saved-searches")).data! });

/** The filters of a saved search, as this screen uses them. */
export function fromSaved(saved: Schemas["SavedSearchOut"]["filters"]): JobFilters {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(saved)) {
    for (const one of Array.isArray(value) ? value : [value]) if (one !== null && one !== false) params.append(name, String(one).replace(/\.0+$/, ""));
  }
  return readJobFilters(params);
}
