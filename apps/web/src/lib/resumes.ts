import { useQuery } from "@tanstack/react-query";

import { api } from "./api";
import type { components } from "./api-types";

type Schemas = components["schemas"];
export type ResumeSummary = Schemas["ResumeSummary"];
// A request may leave fields out, but the server always sends all of them.
export type Line = Required<Schemas["ResumeLine"]>;
export type Section = Omit<Schemas["ResumeSection"], "lines"> & { lines: Line[] };
export interface ResumeData {
  contact: Required<Schemas["ResumeContact"]>;
  sections: Section[];
}
export type Resume = Schemas["ResumeOut"] & { data: ResumeData };

export const useResumes = () => useQuery({ queryKey: ["resumes"], queryFn: async () => (await api.GET("/api/resumes")).data! });

export const useResume = (id: string) =>
  useQuery({
    queryKey: ["resumes", id],
    queryFn: async () => (await api.GET("/api/resumes/{resume_id}", { params: { path: { resume_id: id } } })).data as Resume,
  });

export const SECTIONS: Record<Section["kind"], string> = {
  summary: "Summary",
  experience: "Experience",
  projects: "Projects",
  education: "Education",
  skills: "Skills",
  certificates: "Certificates",
  other: "Other",
};
export const LINES: Record<Line["kind"], string> = { entry: "Heading", bullet: "Bullet", text: "Text" };

/** What a person starts from who has no readable file. */
export const EMPTY_RESUME: ResumeData = {
  contact: { name: "", email: "", phone: "", location: "", links: [] },
  sections: (["experience", "skills", "education"] as const).map((kind) => ({ kind, title: SECTIONS[kind], lines: [] })),
};

/** Several pasted lines become several lines. Only the first keeps the ID, because the others are new. */
export function splitLines(line: Line, text: string): Line[] {
  const rows = text
    .split("\n")
    .map((row) => row.trim())
    .filter(Boolean);
  return rows.map((row, n) => {
    const bullet = /^[-*•·▪]\s+/;
    const kind = bullet.test(row) ? "bullet" : line.kind;
    return { id: n ? null : line.id, kind, text: row.replace(bullet, "").slice(0, 1000) };
  });
}

/** A resume without the lines and sections that were left empty. */
export function tidy(data: ResumeData): ResumeData {
  const sections = data.sections.map((s) => ({ ...s, title: s.title.trim() || SECTIONS[s.kind], lines: s.lines.filter((l) => l.text.trim()) }));
  return { contact: { ...data.contact, links: data.contact.links.map((l) => l.trim()).filter(Boolean) }, sections: sections.filter((s) => s.lines.length) };
}

/** The whole resume as plain text, for the text boxes of application forms. */
export function toText({ contact, sections }: ResumeData): string {
  const head = [contact.name, [contact.email, contact.phone, contact.location].filter(Boolean).join(" | "), ...contact.links];
  const body = sections.map((s) => [s.title.toUpperCase(), ...s.lines.map((l) => (l.kind === "bullet" ? `- ${l.text}` : l.text))].join("\n"));
  return [head.filter(Boolean).join("\n"), ...body].filter(Boolean).join("\n\n");
}

/** Where a resume comes from, in words. */
export function originText(resume: ResumeSummary, all: ResumeSummary[] = []): string {
  if (resume.origin === "typed") return "Typed in";
  if (resume.origin === "upload") return resume.file ? `From ${resume.file.filename}` : "From a file";
  const base = all.find((r) => r.id === resume.based_on_id);
  return base ? `Changed from ${base.name}` : "Changed for one job";
}
