import { useQuery } from "@tanstack/react-query";

import { api, everyPage } from "@/lib/api";
import type { components } from "@/lib/api-types";

export type Detail = components["schemas"]["ApplicationOut"];
export type Round = components["schemas"]["InterviewOut"];
export type Question = components["schemas"]["QuestionOut"];

/** What goes along with a deleted round or application. */
export const withQuestions = (n: number) => (n ? ` with ${n} ${n === 1 ? "question" : "questions"}` : "");

/** Everything about one application lives under this key, so one call refreshes it. */
export const appKey = (id: string) => ["application", id] as const;
export const LISTS = [["applications"], ["home"]];

export const useDetail = (id: string) =>
  useQuery({
    queryKey: [...appKey(id), "detail"],
    queryFn: async () =>
      (await api.GET("/api/applications/{application_id}", { params: { path: { application_id: id } } })).data!,
  });

export const useRounds = (id: string) =>
  useQuery({
    queryKey: [...appKey(id), "rounds"],
    queryFn: () =>
      everyPage((cursor) =>
        api.GET("/api/applications/{application_id}/interviews", {
          params: { path: { application_id: id }, query: { cursor, limit: 100 } },
        }),
      ),
  });

export const ROUND_TYPES = {
  hr: "HR",
  technical: "Technical",
  coding: "Coding",
  system_design: "System design",
  managerial: "Managerial",
  other: "Other",
} as const;
export const ROUND_MODES = { video: "Video", phone: "Phone", onsite: "On site", take_home: "Take-home" } as const;
export const ROUND_RESULTS = { pending: "Waiting", passed: "Passed", failed: "Not passed", cancelled: "Cancelled" } as const;
export const OUTCOMES = { good: "Good", okay: "Okay", poor: "Poor" } as const;
