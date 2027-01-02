"use client";

import { keepPreviousData, useInfiniteQuery, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { OUTCOMES, ROUND_TYPES } from "@/components/application/data";
import { QuestionRow } from "@/components/application/questions";
import { Page } from "@/components/page";
import { Button, buttonStyles } from "@/components/ui/button";
import { SelectField, TextField } from "@/components/ui/field";
import { MoreButton } from "@/components/ui/more-button";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/ui/states";
import { api, byCursor } from "@/lib/api";
import type { components } from "@/lib/api-types";
import { useAddressState } from "@/lib/use-address-state";
import { useDelayed } from "@/lib/use-delayed";

type BankQuestion = components["schemas"]["BankQuestion"];

const none = { q: "", company: "", topic: "", kind: "", outcome: "" };
type Filters = typeof none;

const read = (params: URLSearchParams): Filters => ({
  q: params.get("q") ?? "",
  company: params.get("company") ?? "",
  topic: params.get("topic") ?? "",
  kind: known(params.get("kind"), ROUND_TYPES),
  outcome: known(params.get("outcome"), OUTCOMES),
});
const known = (value: string | null, names: object) => (value && value in names ? value : "");
const write = (filters: Filters) => new URLSearchParams(Object.entries(filters).filter(([, value]) => value)).toString();

export function Bank() {
  const [filters, change] = useAddressState("/questions", read, write);
  const q = useDelayed(filters.q, (value) => change({ q: value }));
  const company = useDelayed(filters.company, (value) => change({ company: value }));
  const topics = useQuery({
    queryKey: ["questions", "topics"],
    queryFn: async () => (await api.GET("/api/questions/topics")).data!,
  });
  const bank = useInfiniteQuery({
    queryKey: ["questions", "bank", filters],
    placeholderData: keepPreviousData,
    queryFn: async ({ pageParam }) => {
      const query = Object.fromEntries(Object.entries(filters).filter(([, v]) => v.trim()));
      return (await api.GET("/api/questions", { params: { query: { ...query, cursor: pageParam } } })).data!;
    },
    ...byCursor,
  });
  const items = bank.data?.pages.flatMap((p) => p.items) ?? [];
  const filtered = Object.values(filters).some(Boolean);
  const choice = (name: "topic" | "kind" | "outcome") => ({
    value: filters[name],
    onChange: (e: { target: { value: string } }) => change({ [name]: e.target.value }),
  });
  // A link can name a topic in another spelling than the list. The list shows the one that was asked for.
  const names = topics.data ?? [];
  const options = filters.topic && !names.includes(filters.topic) ? [filters.topic, ...names] : names;
  return (
    <Page
      title="Question bank"
      actions={
        <Link href="/questions/practice" className={buttonStyles({ look: "main" })}>
          Practice
        </Link>
      }
    >
      <form role="search" className="grid grid-cols-2 gap-3 lg:grid-cols-5" onSubmit={(e) => e.preventDefault()}>
        <TextField label="Search" type="search" className="col-span-2 lg:col-span-1" {...q} />
        <TextField label="Company" {...company} />
        <SelectField label="Topic" {...choice("topic")}>
          <option value="">Any topic</option>
          {options.map((t) => (
            <option key={t}>{t}</option>
          ))}
        </SelectField>
        <SelectField label="Round" {...choice("kind")}>
          <option value="">Any round</option>
          {Object.entries(ROUND_TYPES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
        <SelectField label="How it went" {...choice("outcome")}>
          <option value="">Any result</option>
          {Object.entries(OUTCOMES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
      </form>
      {bank.isPending && <ListSkeleton rows={6} heading={false} />}
      {bank.isError && <ErrorState error={bank.error} onRetry={() => void bank.refetch()} />}
      {bank.isSuccess && items.length === 0 && (
        <EmptyState
          title={filtered ? "No question matches" : "No questions yet"}
          text={filtered ? "Try fewer words or remove a filter." : "After an interview, open the application and add what you were asked. Every question shows up here."}
          action={filtered ? <Button onClick={() => change(none)}>Clear filters</Button> : undefined}
        />
      )}
      <ul>
        {items.map((q) => (
          <BankRow key={q.id} question={q} />
        ))}
      </ul>
      <MoreButton list={bank} />
    </Page>
  );
}

function BankRow({ question: q }: { question: BankQuestion }) {
  const [open, setOpen] = useState(false);
  return (
    <QuestionRow
      question={q}
      context={
        <>
          <Link href={`/applications/${q.application_id}?tab=questions`} className="underline underline-offset-2 hover:text-ink">
            {q.company}
          </Link>
          , {ROUND_TYPES[q.kind]} round
        </>
      }
      actions={
        <Button look="quiet" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? "Hide similar" : "Find similar"}
        </Button>
      }
      below={open && <Similar id={q.id} />}
    />
  );
}

/** Possible duplicates are only suggested. Nothing is merged automatically. */
function Similar({ id }: { id: string }) {
  const similar = useQuery({
    queryKey: ["questions", "similar", id],
    queryFn: async () =>
      (await api.GET("/api/questions/{question_id}/similar", { params: { path: { question_id: id } } })).data!,
  });
  return (
    <div role="status" className="mt-1 w-full border-l-2 border-line pl-3 text-small">
      {similar.isPending && "Looking"}
      {similar.isError && "This did not load."}
      {similar.data?.length === 0 && "No similar question."}
      {similar.data?.map((s) => (
        <p key={s.id}>
          {s.question} <span className="text-muted">({s.company})</span>
        </p>
      ))}
    </div>
  );
}
