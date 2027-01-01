import type { JobDetail } from "./jobs";

const TYPES: Record<string, string> = { "Full-time": "FULL_TIME", "Part-time": "PART_TIME", Contract: "CONTRACTOR", Internship: "INTERN" };
const UNITS: Record<string, string> = { year: "YEAR", month: "MONTH", day: "DAY", hour: "HOUR" };

/** Structured data for search engines, or null when the source forbids it or the listing lacks a required fact. */
export function jobPosting(job: JobDetail): object | null {
  if (!job.structured_data || job.closed_at || !job.posted_at || !job.html || !job.location) return null;
  const place = { "@type": "Place", address: job.location };
  return {
    "@context": "https://schema.org",
    "@type": "JobPosting",
    title: job.title,
    description: job.html,
    datePosted: job.posted_at,
    hiringOrganization: { "@type": "Organization", name: job.company },
    jobLocation: place,
    ...(job.remote && { jobLocationType: "TELECOMMUTE", applicantLocationRequirements: { "@type": "Country", name: job.location } }),
    ...(TYPES[job.employment_type ?? ""] && { employmentType: TYPES[job.employment_type!] }),
    ...((job.salary_min || job.salary_max) &&
      UNITS[job.salary_period ?? ""] && {
        baseSalary: {
          "@type": "MonetaryAmount",
          currency: job.salary_currency,
          value: {
            "@type": "QuantitativeValue",
            ...(job.salary_min && { minValue: Number(job.salary_min) }),
            ...(job.salary_max && { maxValue: Number(job.salary_max) }),
            unitText: UNITS[job.salary_period!],
          },
        },
      }),
    directApply: false,
  };
}

// region: script-json
/** JSON that is safe inside a script tag, because the description is text from another site. */
export const scriptJson = (value: object) => JSON.stringify(value).replace(/</g, "\\u003c");
// endregion: script-json

/** The first sentences of a description, without tags, for search results. */
export function summaryOf(html: string, length = 155): string {
  const text = html
    .replace(/<[^>]+>/g, " ")
    .replace(/&(amp|lt|gt|quot|#39|nbsp);/g, (_, name: string) => ({ amp: "&", lt: "<", gt: ">", quot: '"', "#39": "'", nbsp: " " })[name]!)
    .replace(/\s+/g, " ")
    .trim();
  return text.length > length ? `${text.slice(0, length).replace(/\s\S*$/, "")}…` : text;
}
