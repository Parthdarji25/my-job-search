"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { Page } from "@/components/page";
import { Button, buttonStyles } from "@/components/ui/button";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/states";
import { api } from "@/lib/api";
import { formatTime, whenText } from "@/lib/dates";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

export function Practice() {
  const [shown, setShown] = useState(false);
  const next = useQuery({
    queryKey: ["questions", "practice"],
    staleTime: 0,
    queryFn: async () => (await api.GET("/api/questions/practice")).data!,
  });
  const answer = useAction(
    async ({ id, outcome }: { id: string; outcome: "good" | "okay" | "poor" }) =>
      (await api.POST("/api/questions/{question_id}/practice", { params: { path: { question_id: id } }, body: { outcome } })).data!,
    {
      refresh: [["questions"]],
      done: ({ due_at }) => {
        setShown(false);
        toast(`You will see it again ${whenText(due_at)}.`);
      },
    },
  );
  let content;
  if (next.isPending) content = <Skeleton className="h-60" />;
  else if (next.isError) content = <ErrorState error={next.error} onRetry={() => void next.refetch()} />;
  else if (!next.data.question) {
    content = (
      <EmptyState
        title="Nothing to practice right now"
        text={
          next.data.next_due_at
            ? `The next question is ready ${formatTime(next.data.next_due_at)}.`
            : "Add questions you were asked, or mark one with Practice this again."
        }
        action={
          <Link href="/questions" className={buttonStyles()}>
            Open question bank
          </Link>
        }
      />
    );
  } else {
    const q = next.data.question;
    content = (
      <section className="grid gap-5" aria-live="polite">
        <p className="text-small text-muted">
          {next.data.due_count} ready, from {q.company}
        </p>
        <h2 className="text-heading font-semibold whitespace-pre-wrap" dir="auto">
          {q.question}
        </h2>
        {shown ? (
          <>
            <Answer title="Your answer" text={q.my_answer} />
            <Answer title="A better answer" text={q.better_answer} />
            <div className="grid gap-2">
              <p className="font-medium">How did it go?</p>
              <div className="flex gap-2">
                {(["poor", "okay", "good"] as const).map((outcome) => (
                  <Button key={outcome} className="flex-1 capitalize md:flex-none" disabled={answer.isPending} onClick={() => answer.mutate({ id: q.id, outcome })}>
                    {outcome}
                  </Button>
                ))}
              </div>
            </div>
          </>
        ) : (
          <div className="grid justify-items-start gap-3">
            <p className="text-muted">Say your answer out loud first.</p>
            <Button look="main" onClick={() => setShown(true)}>
              Show answer
            </Button>
          </div>
        )}
      </section>
    );
  }
  return (
    <Page
      title="Practice"
      actions={
        <Link href="/questions" className={buttonStyles({ look: "quiet" })}>
          Question bank
        </Link>
      }
    >
      {content}
    </Page>
  );
}

function Answer({ title, text }: { title: string; text: string | null }) {
  return (
    <div className="border-t border-line pt-3">
      <h3 className="text-small text-muted">{title}</h3>
      <p className="whitespace-pre-wrap" dir="auto">
        {text ?? "Not written yet"}
      </p>
    </div>
  );
}
