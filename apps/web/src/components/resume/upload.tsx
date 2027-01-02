import Link from "next/link";
import type { ReactNode } from "react";

import { api, ApiError } from "@/lib/api";
import type { Resume } from "@/lib/resumes";
import { messageOf, useAction } from "@/lib/use-action";

import { ProblemNote } from "../ai/ask";
import { buttonStyles } from "../ui/button";
import { FileInput } from "../ui/file-input";

const MOST = 2 * 1024 * 1024;

const send = async (file: File) => {
  // The server checks this too. Here it saves the upload of a file that is refused anyway.
  if (file.size > MOST) throw new ApiError("unreadable_file", "This file is larger than 2 MB. Save it again without pictures, or as a PDF. You can also type your resume in.");
  const answer = await api.POST("/api/resumes/upload", {
    body: { file: "" },
    bodySerializer: () => {
      const form = new FormData();
      form.append("file", file);
      return form;
    },
  });
  return answer.data as Resume;
};

interface Props {
  label: string;
  look?: "main" | "plain";
  onDone: (resume: Resume) => void;
  /** Another way on this screen, shown below an error. The error itself says that a resume can be typed in. */
  manual?: string;
  /** More buttons beside the upload. */
  children?: ReactNode;
}

/** Sends a PDF or Word file to be read. A file that cannot be read says why, and typing it in always works. */
export function ResumeUpload({ label, look = "plain", onDone, manual, children }: Props) {
  const upload = useAction(send, { refresh: [["resumes"], ["home"]], quiet: true, done: onDone });
  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap gap-2">
        <label className={`${buttonStyles({ look })} cursor-pointer has-disabled:cursor-progress has-disabled:opacity-55 has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent`}>
          <FileInput
            className="sr-only"
            accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            disabled={upload.isPending}
            onFile={(file, input) => {
              upload.mutate(file);
              // The same file can be chosen again after a correction.
              input.value = "";
            }}
          />
          {upload.isPending ? "Reading your file" : label}
        </label>
        {children}
      </div>
      <p role="status" className="sr-only">
        {upload.isPending ? "Reading your file" : ""}
      </p>
      {upload.isError && <ProblemNote problem={{ message: messageOf(upload.error) }} manual={manual} />}
    </div>
  );
}

export const TypeIt = () => (
  <Link href="/resumes/new" className={buttonStyles({ look: "quiet" })}>
    Type it in
  </Link>
);
