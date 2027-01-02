import type { ComponentProps } from "react";

import { useResumes } from "@/lib/resumes";

import { SelectField } from "../ui/field";

/** Which version was sent. Shows nothing before there is one, so the form stays short. */
export function ResumeSelect(props: Omit<ComponentProps<typeof SelectField>, "label" | "children">) {
  const resumes = useResumes().data ?? [];
  if (!resumes.length) return null;
  return (
    <SelectField label="Resume used" {...props}>
      <option value="">Not set</option>
      {resumes.map((resume) => (
        <option key={resume.id} value={resume.id}>
          {resume.name}
        </option>
      ))}
    </SelectField>
  );
}
