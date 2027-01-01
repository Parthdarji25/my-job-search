import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";

import { api } from "./api";
import { type Stage, STAGES } from "./stages";

export interface Filters {
  q: string;
  stage: Stage[];
  company: string;
  source: string;
  applied_from: string;
  applied_to: string;
  no_reply: boolean;
  sort: string;
  descending: boolean;
}

/** Filters live in the address, so a filtered list can be bookmarked and Back works. */
export function readFilters(params: URLSearchParams, sort: string): Filters {
  const known = new Set<string>(STAGES.map((s) => s.id));
  return {
    q: params.get("q") ?? "",
    stage: params.getAll("stage").filter((s): s is Stage => known.has(s)),
    company: params.get("company") ?? "",
    source: params.get("source") ?? "",
    applied_from: params.get("from") ?? "",
    applied_to: params.get("to") ?? "",
    no_reply: params.get("no_reply") === "1",
    sort: params.get("sort") ?? sort,
    descending: params.get("dir") !== "up",
  };
}

export function writeFilters(f: Filters, sort: string): string {
  const params = new URLSearchParams();
  const set = (name: string, value: string) => value && params.set(name, value);
  set("q", f.q);
  f.stage.forEach((s) => params.append("stage", s));
  set("company", f.company);
  set("source", f.source);
  set("from", f.applied_from);
  set("to", f.applied_to);
  set("no_reply", f.no_reply ? "1" : "");
  set("sort", f.sort === sort ? "" : f.sort);
  set("dir", f.descending ? "" : "up");
  return params.toString();
}

export const useTable = (f: Filters, appliedOnly: boolean) =>
  useInfiniteQuery({
    queryKey: ["applications", "table", appliedOnly, f],
    initialPageParam: undefined as string | undefined,
    placeholderData: keepPreviousData,
    queryFn: async ({ pageParam }) =>
      (
        await api.GET("/api/applications", {
          params: {
            query: {
              q: f.q || undefined,
              stage: f.stage,
              company: f.company || undefined,
              source: f.source || undefined,
              applied_from: f.applied_from || undefined,
              applied_to: f.applied_to || undefined,
              no_reply_days: f.no_reply ? 14 : undefined,
              applied_only: appliedOnly,
              sort: f.sort as "updated_at",
              descending: f.descending,
              cursor: pageParam,
            },
          },
        })
      ).data!,
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  });
