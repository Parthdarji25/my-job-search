import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { formatDay } from "@/lib/dates";
import { originText, useResumes } from "@/lib/resumes";

import { Section } from "../page";
import { ErrorState, ListSkeleton } from "../ui/states";
import { ResumeUpload, TypeIt } from "./upload";

/** All resumes and their versions, with the way to add one. */
export function Resumes() {
  const router = useRouter();
  const resumes = useResumes();
  return (
    <div id="resumes" className="scroll-mt-4">
      <Section title="Resumes" text="PDF or Word, up to 2 MB. AI uses only what you confirm, and never sees your name, email, phone number or address.">
        {resumes.isPending && <ListSkeleton rows={2} heading={false} />}
        {resumes.isError && <ErrorState error={resumes.error} onRetry={() => void resumes.refetch()} />}
        {resumes.data && resumes.data.length > 0 && (
          <ul>
            {resumes.data.map((resume) => (
              <li key={resume.id} className="border-b border-line">
                <Link href={`/resumes/${resume.id}`} className="flex min-h-11 items-center gap-3 py-2.5 hover:underline">
                  <span className="grid min-w-0 flex-1">
                    <span className="font-medium" dir="auto">
                      {resume.name}
                    </span>
                    <span className="text-small text-muted">
                      {[
                        originText(resume, resumes.data),
                        formatDay(resume.created_at.slice(0, 10)),
                        resume.applications > 0 && `used for ${resume.applications} ${resume.applications === 1 ? "application" : "applications"}`,
                      ]
                        .filter(Boolean)
                        .join(", ")}
                    </span>
                  </span>
                  {!resume.confirmed_at && <span className="shrink-0 text-small font-medium">Check it</span>}
                  <ChevronRight aria-hidden className="size-4 shrink-0 text-muted" />
                </Link>
              </li>
            ))}
          </ul>
        )}
        <ResumeUpload label="Upload a resume" onDone={(resume) => router.push(`/resumes/${resume.id}`)}>
          <TypeIt />
        </ResumeUpload>
      </Section>
    </div>
  );
}
