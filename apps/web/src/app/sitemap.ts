import type { MetadataRoute } from "next";
import { connection } from "next/server";

import { readSitemap } from "@/lib/server-api";

const SITE = process.env.SITE_URL ?? "http://localhost:3100";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  // Not made during the build, when the API may be asleep. The list itself is kept for an hour.
  await connection();
  const pages = ["", "/jobs", "/credits", "/privacy", "/terms"].map((path) => ({ url: `${SITE}${path}` }));
  const jobs = (await readSitemap()).map((job) => ({ url: `${SITE}/jobs/${job.id}`, lastModified: job.updated_at }));
  return [...pages, ...jobs];
}
