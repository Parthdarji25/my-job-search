import type { components } from "./api-types";

export type Application = components["schemas"]["ApplicationSummary"];
export type Stage = Application["stage"];

export const STAGES: { id: Stage; label: string }[] = [
  { id: "saved", label: "Saved" },
  { id: "applied", label: "Applied" },
  { id: "screening", label: "Screening" },
  { id: "interview", label: "Interview" },
  { id: "offer", label: "Offer" },
  { id: "accepted", label: "Accepted" },
  { id: "rejected", label: "Rejected" },
  { id: "withdrawn", label: "Withdrawn" },
];

export const stageLabel = (stage: Stage) => STAGES.find((s) => s.id === stage)?.label ?? stage;

/** How many of the five forward steps are complete. Closed applications show none. */
export const RAIL: Stage[] = ["saved", "applied", "screening", "interview", "offer"];
export const railStep = (stage: Stage) => (stage === "accepted" ? RAIL.length : RAIL.indexOf(stage) + 1);
