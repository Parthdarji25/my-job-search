import type { components } from "./api-types";
import { stageLabel } from "./stages";

export type Insights = components["schemas"]["Insights"];
type Results = components["schemas"]["Results"];
type StageTime = Insights["times"][number];

export const plural = (count: number, one: string, many = `${one}s`) => `${count.toLocaleString()} ${count === 1 ? one : many}`;
export const share = (part: number, whole: number) => `${whole ? Math.round((100 * part) / whole) : 0}%`;

/** "9 days", "1 day", "3.5 days", and for a move on the same day no number at all. */
export const daysText = (days: number) => (days === 0 ? "same day" : plural(days, "day"));

/** What came of it, in one sentence. Nothing yet is said calmly. */
export function outcomeText({ interviews, offers }: Results): string {
  if (!interviews) return "None has led to an interview yet.";
  const led = `${plural(interviews, "application")} led to an interview`;
  return offers ? `${led}, and ${offers.toLocaleString()} to an offer.` : `${led}. No offer yet.`;
}

/** Who is still in a stage, and since when. Nobody knows that for jobs that were added later. */
export function waitingText({ waiting, waiting_median_days: days }: StageTime): string {
  if (!waiting) return "None are there now";
  return days === null ? `${waiting.toLocaleString()} there now` : `${waiting.toLocaleString()} there now, for ${days === 0 ? "less than a day" : daysText(days)}`;
}

export const funnelBars = ({ funnel, total }: Insights) =>
  funnel.map(({ stage, count }) => ({
    name: stageLabel(stage),
    value: count,
    text: count.toLocaleString(),
    details: stage === "saved" ? "Every job you track" : `${share(count, total.applied)} of your applications`,
  }));

export const timeBars = ({ times }: Insights) =>
  times.map((time) => ({
    name: stageLabel(time.stage),
    value: time.median_days ?? 0,
    text: time.median_days === null ? "no case yet" : daysText(time.median_days),
    details: `${time.median_days === null ? "Nobody moved on yet" : `From ${plural(time.measured, "application")}`}. ${waitingText(time)}.`,
  }));

/** The bars in words, for people who do not see them. */
export const barsText = (bars: { name: string; text: string }[]) => bars.map((bar) => `${bar.name}: ${bar.text}`).join(", ");
