import "server-only";

import type { components } from "./api-types";

const ORIGIN = process.env.API_ORIGIN ?? "http://127.0.0.1:8100";
type Schemas = components["schemas"];

/** Public data for a page that the server renders. Null when the API does not answer in time, for example while it wakes. */
async function read<T>(path: string, seconds: number): Promise<T | "missing" | null> {
  try {
    const answer = await fetch(`${ORIGIN}/api${path}`, { next: { revalidate: seconds }, signal: AbortSignal.timeout(5000) });
    if (answer.status === 404 || answer.status === 422) return "missing";
    return answer.ok ? ((await answer.json()) as T) : null;
  } catch {
    return null;
  }
}

export const readJob = (id: string) => read<Schemas["JobDetail"]>(`/jobs/${encodeURIComponent(id)}`, 300);

export async function readSitemap(): Promise<Schemas["SitemapEntry"][]> {
  const found = await read<Schemas["SitemapEntry"][]>("/jobs/sitemap", 3600);
  return Array.isArray(found) ? found : [];
}
