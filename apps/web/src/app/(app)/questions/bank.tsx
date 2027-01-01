"use client";

import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useState } from "react";

import { OUTCOMES, type Question, ROUND_TYPES } from "@/components/application/data";
import { QuestionRow } from "@/components/application/questions";
import { Page } from "@/components/page";
import { Button, buttonStyles } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/states";
import { api } from "@/lib/api";

const none = { q: "", company: "", topic: "", kind: "", outcome: "" };

export function Bank() {
  const [typed, setTyped] = useState(none);
  const [filters, setFilters] = useState(none);
  useEffect(() => {
    const timer = setTimeout(() => setFilters(typed), 300);
    return () => clearTimeout(timer);
  }, [typed]);
  const topics = useQuery({
    queryKey: ["questions", "topics"],
    queryFn: async () => (await api.GET("/api/questions/topics")).data!,
  });
  const bank = useInfiniteQuery({
    queryKey: ["questions", "bank", filters],
    initialPageParam: undefined as string | undefined,
    placeholderData: keepPreviousData,
    queryFn: async ({ pageParam }) => {
      const query = Object.fromEntries(Object.entries(filters).filter(([, v]) => v.trim()));
      return (await api.GET("/api/questions", { params: { query: { ...query, cursor: pageParam } } })).data!;
    },
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  });
  const items = bank.data?.pages.flatMap((p) => p.items) ?? [];
  const filtered = Object.values(filters).some(Boolean);
  const field = (name: keyof typeof none) => ({
    value: typed[name],
    onChange: (e: { target: { value: string } }) => setTyped({ ...typed, [name]: e.target.value }),
  });
  return (
    <Page
      title="Question bank"
      wide
      actions={
        <Link href="/questions/practice" className={buttonStyles({ look: "main" })}>
          Practice
        </Link>
      }
    >
      <form role="search" className="grid grid-cols-2 gap-3 lg:grid-cols-5" onSubmit={(e) => e.preventDefault()}>
        <TextField label="Search" type="search" className="col-span-2 lg:col-span-1" {...field("q")} />
        <TextField label="Company" {...field("company")} />
        <SelectField label="Topic" {...field("topic")}>
          <option value="">Any topic</option>
          {topics.data?.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </SelectField>
        <SelectField label="Round" {...field("kind")}>
          <option value="">Any round</option>
          {Object.entries(ROUND_TYPES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <SelectField label="How it went" {...field("outcome")}>
          <option value="">Any result</option>
          {Object.entries(OUTCOMES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
      </form>
      {bank.isPending && <Skeleton className="h-60" />}
      {bank.isError && <ErrorState error={bank.error} onRetry={() => void bank.refetch()} />}
      {bank.isSuccess && items.length === 0 && (
        <EmptyState
          title={filtered ? "No question matches" : "No questions yet"}
          text={filtered ? "Try fewer words or remove a filter." : "After an interview, open the application and add what you were asked. Every question shows up here."}
          action={filtered ? <Button onClick={() => setTyped(none)}>Clear filters</Button> : undefined}
        />
      )}
      <ul className="max-w-4xl">
        {items.map((q) => (
          <QuestionRow
            key={q.id}
            question={q}
            context={
              <p className="text-small text-muted">
                <Link href={`/applications/${q.application_id}?tab=questions`} className="inline-flex min-h-11 items-center underline hover:text-ink lg:min-h-6">
                  {q.company}
                </Link>
                , {ROUND_TYPES[q.kind]} round
                <Similar question={q} />
              </p>
            }
          />
        ))}
      </ul>
      {bank.hasNextPage && (
        <Button className="justify-self-start" disabled={bank.isFetchingNextPage} onClick={() => void bank.fetchNextPage()}>
          Show more
        </Button>
      )}
    </Page>
  );
}

/** Possible duplicates are only suggested. Nothing is merged automatically. */
function Similar({ question }: { question: Question }) {
  const [open, setOpen] = useState(false);
  const similar = useQuery({
    queryKey: ["questions", "similar", question.id],
    enabled: open,
    queryFn: async () =>
      (await api.GET("/api/questions/{question_id}/similar", { params: { path: { question_id: question.id } } })).data!,
  });
  return (
    <>
      <button type="button" aria-expanded={open} className="ml-3 min-h-11 underline lg:min-h-6 hover:text-ink" onClick={() => setOpen(!open)}>
        {open ? "Hide similar" : "Find similar"}
      </button>
      {open && (
        <span role="status" className="mt-1 block border-l-2 border-line pl-3">
          {similar.isPending ? "Looking" : similar.isError ? "This did not load." : similar.data.length === 0 ? "No similar question." : null}
          {similar.data?.map((s) => (
            <span key={s.id} className="block text-ink">
              {s.question} <span className="text-muted">({s.company})</span>
            </span>
          ))}
        </span>
      )}
    </>
  );
}
