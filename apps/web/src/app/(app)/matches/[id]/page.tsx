import { JobView } from "@/components/jobs/job-view";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <JobView key={id} mode="feed" base="/matches" id={id} />;
}
