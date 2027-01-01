import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { JobView } from "@/components/jobs/job-view";
import { jobPosting, scriptJson, summaryOf } from "@/lib/job-posting";
import { readJob } from "@/lib/server-api";

interface Props {
  params: Promise<{ id: string }>;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { id } = await params;
  const job = await readJob(id);
  if (!job || job === "missing") return { title: "Job" };
  const title = `${job.title} at ${job.company}`;
  const description = summaryOf(job.html) || `${title}. ${job.location ?? ""}`.trim();
  return {
    title,
    description,
    alternates: { canonical: `/jobs/${id}` },
    openGraph: { title, description, type: "website", images: [{ url: "/social.png", width: 1200, height: 630 }] },
    // Some sources forbid passing their jobs on, and a closed job helps nobody who searches.
    robots: { index: job.structured_data && !job.closed_at },
  };
}

export default async function Page({ params }: Props) {
  const { id } = await params;
  const job = await readJob(id);
  if (job === "missing") notFound();
  // Without an answer the browser asks again and shows that the server is waking up.
  const data = job && jobPosting(job);
  return (
    <>
      {data && <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: scriptJson(data) }} />}
      <JobView key={id} mode="public" base="/jobs" id={id} initial={job ?? undefined} />
    </>
  );
}
