"use client";

import { useRouter } from "next/navigation";

import { Page } from "@/components/page";
import { ResumeForm } from "@/components/resume/form";
import { api } from "@/lib/api";
import { EMPTY_RESUME, type ResumeData } from "@/lib/resumes";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

export function NewResume() {
  const router = useRouter();
  const save = useAction(async (body: { name: string; data: ResumeData }) => (await api.POST("/api/resumes", { body })).data!, {
    refresh: [["resumes"], ["home"]],
    quiet: true,
    done: ({ id, name }) => {
      toast(`“${name}” was saved.`);
      router.replace(`/resumes/${id}`);
    },
  });
  return (
    <Page title="Type in a resume">
      <p className="max-w-prose text-muted">Paste one section at a time. Each row becomes a line, and a dash at its start makes it a bullet.</p>
      <ResumeForm name="My resume" data={EMPTY_RESUME} label="Save resume" ready saving={save.isPending} error={save.error} onSave={save.mutate} />
    </Page>
  );
}
