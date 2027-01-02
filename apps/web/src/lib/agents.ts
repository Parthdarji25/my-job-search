import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { api, ApiError, everyPage } from "./api";
import type { components } from "./api-types";
import { formatTime } from "./dates";
import { toast } from "./toast";

type Schemas = components["schemas"];
export type Run = Schemas["RunOut"];
export type Result = NonNullable<Run["result"]>;
export type Proposal = Schemas["ProposalOut"];
export type Suggestion = Proposal["suggestion"];
export type Ask = Schemas["MatchIn"] | Schemas["TailorIn"] | Schemas["EmailIn"] | Schemas["InterviewIn"] | Schemas["AssistantIn"];
export type Approval = Schemas["ApproveTrackerChange"] | Schemas["ApproveTailored"] | Schemas["ApproveAnswer"] | Schemas["ApproveTopic"];

/** What a run is about. The server finds the newest one by this, so it is still there after a reload. */
export interface Target {
  agent: Run["agent"];
  application_id?: string;
  job_id?: string;
  question_id?: string;
}

const EVERY = 1000;
export const isWorking = (run: Run | null | undefined) => run?.status === "queued" || run?.status === "running";

const runKey = (id: string) => ["run", "one", id] as const;
const readRun = async (id: string) => (await api.GET("/api/agents/runs/{run_id}", { params: { path: { run_id: id } } })).data!;

/** What is left of today's free AI amount, and whether this server has AI at all. */
export const useUsage = () =>
  useQuery({ queryKey: ["ai-usage"], queryFn: async () => (await api.GET("/api/agents/usage")).data!, staleTime: 60_000 });

export const useProposals = (applicationId?: string) =>
  useQuery({
    queryKey: ["proposals", applicationId ?? "all"],
    queryFn: () =>
      everyPage((cursor) =>
        api.GET("/api/proposals", { params: { query: { status: "pending", application_id: applicationId, cursor, limit: 50 } } }),
      ),
  });

/** One run by its ID, read again every second while it works. */
export const useRun = (id: string | null) =>
  useQuery({ queryKey: runKey(id ?? "none"), enabled: id !== null, queryFn: () => readRun(id!), refetchInterval: (query) => (isWorking(query.state.data) ? EVERY : false) });

const stop = async (id: string) => (await api.POST("/api/agents/runs/{run_id}/cancel", { params: { path: { run_id: id } } })).data!;
const sayProblem = (error: unknown) => toast(toProblem(error).message, { tone: "error" });

/** A run that can be stopped, for an answer in the chat. */
export function useFollow(id: string | null) {
  const queries = useQueryClient();
  const run = useRun(id);
  const cancel = useMutation({ mutationFn: stop, onSuccess: (ended) => queries.setQueryData(runKey(ended.id), ended), onError: sayProblem });
  useRefreshAtEnd(isWorking(run.data), run.data);
  return {
    ...run,
    cancel: () => {
      if (id) cancel.mutate(id);
    },
  };
}

/** When a run ends, its suggestion waits on Home and the day has one run less. A screen reader is told about the answer. */
function useRefreshAtEnd(working: boolean, run: Run | null | undefined) {
  const queries = useQueryClient();
  const before = useRef(working);
  const answered = run?.status === "succeeded" || run?.status === "waiting";
  useEffect(() => {
    if (before.current && !working) {
      for (const key of ["proposals", "ai-usage"]) void queries.invalidateQueries({ queryKey: [key] });
      if (answered) toast("The answer is ready.", { tone: "spoken" });
    }
    before.current = working;
  }, [queries, working, answered]);
}

export interface Problem {
  message: string;
  again_at?: string | null;
}

export function toProblem(error: unknown): Problem {
  if (error instanceof ApiError) return { message: error.message, again_at: error.fields.again_at };
  return { message: "That did not work. Please try again." };
}

/** Starting a run. The key stays the same until the server answered, so a repeated request never starts a second run. */
export function useStartRun(done: (run: Run) => void) {
  const attempt = useRef({ content: "", key: "" });
  return useMutation({
    mutationFn: async (ask: Ask) => {
      const content = JSON.stringify(ask);
      if (attempt.current.content !== content) attempt.current = { content, key: crypto.randomUUID() };
      return (await api.POST("/api/agents/runs", { body: ask, params: { header: { "Idempotency-Key": attempt.current.key } } })).data!;
    },
    onSuccess: (run) => {
      attempt.current = { content: "", key: "" };
      done(run);
    },
  });
}

/**
 * The newest run for one thing, such as the letter for an application: start it, follow it, stop it.
 * With `fresh`, an earlier run is not looked up, for a form that starts empty.
 */
export function useAgent(target: Target, fresh = false) {
  const queries = useQueryClient();
  const key = ["run", fresh ? "fresh" : "latest", target];
  const keep = (run: Run) => queries.setQueryData(key, run);
  const latest = useQuery({
    queryKey: key,
    queryFn: async () => {
      const known = queries.getQueryData<Run | null>(key);
      if (known && (fresh || isWorking(known))) return readRun(known.id);
      return (await api.GET("/api/agents/runs", { params: { query: { ...target, limit: 1 } } })).data!.items[0] ?? null;
    },
    enabled: (query) => !fresh || Boolean(query.state.data),
    refetchInterval: (query) => (isWorking(query.state.data) ? EVERY : false),
  });
  const start = useStartRun(keep);
  const cancel = useMutation({ mutationFn: stop, onSuccess: keep, onError: sayProblem });
  const run = latest.data ?? null;
  const working = start.isPending || isWorking(run);
  useRefreshAtEnd(working, start.isError ? null : run);
  const problem: Problem | null = start.isError ? toProblem(start.error) : run?.status === "failed" ? run.error : null;
  return {
    run,
    working,
    problem: working ? null : problem,
    start: (ask: Ask) => start.mutate(ask),
    cancel: () => {
      if (run) cancel.mutate(run.id);
    },
    /** Hides an old outcome or problem, for a form that starts again. */
    clear: () => {
      start.reset();
      queries.setQueryData(key, null);
    },
  };
}
export type Agent = ReturnType<typeof useAgent>;

export const againText = (at: string | null | undefined) => (at ? `AI is available again on ${formatTime(at)}.` : "");

/** Everything that an approval can change. */
const TOUCHED = ["application", "applications", "home", "proposals", "questions", "resumes", "run"];

/** Approves or turns down a suggestion. `then` runs before the lists are read again, because the form is gone after that. */
export function useDecision(proposal: Proposal, onDone?: () => void) {
  const queries = useQueryClient();
  const refresh = () => Promise.all(TOUCHED.map((key) => queries.invalidateQueries({ queryKey: [key] })));
  const path = { params: { path: { proposal_id: proposal.id } } };
  const decide = useMutation({
    mutationFn: async ({ body }: { body?: Approval; then?: () => void }) => {
      if (body) await api.POST("/api/proposals/{proposal_id}/approve", { ...path, body });
      else await api.POST("/api/proposals/{proposal_id}/reject", path);
    },
    onSuccess: async (_, { then }) => {
      then?.();
      onDone?.();
      await refresh();
    },
    // The suggestion may be closed by now, or its application may have changed.
    onError: refresh,
  });
  return {
    approve: (body: Approval, then?: () => void) => decide.mutate({ body, then }),
    reject: () => decide.mutate({ then: () => toast("Nothing was changed.") }),
    busy: decide.isPending,
    problem: decide.isError ? toProblem(decide.error) : null,
  };
}

const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

/** One line for a list: what is suggested. */
export function suggestionTitle(s: Suggestion): string {
  if (s.kind === "tailored_resume") {
    const parts = [s.changes.length && count(s.changes.length, "resume change"), s.letter && "a cover letter"];
    return parts.filter(Boolean).join(" and ").replace(/^a /, "A ");
  }
  if (s.kind === "better_answer") return "A better answer";
  if (s.kind === "question_topic") return `Topic: ${s.topic}`;
  return s.meaning;
}

/** What it is about: the job, or the question. */
export function suggestionAbout({ suggestion: s, application }: Proposal): string {
  if ("question" in s) return s.question;
  const about = application ?? (s.kind === "update_application" && s.matches.length === 1 ? s.matches[0] : null);
  return about ? `${about.title}, ${about.company}` : "Choose the application";
}
