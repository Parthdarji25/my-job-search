"use client";

import { Bar, BarChart, LabelList, Tooltip, type TooltipContentProps, XAxis, YAxis } from "recharts";

export interface StageBar {
  name: string;
  value: number;
  /** Written at the end of the bar. */
  text: string;
  /** More about this stage, shown when a bar is pointed at. The table below the chart has the same facts. */
  details: string;
}

export const ROW = 34;
const NAMES = 84;

// region: bars
/**
 * One bar per stage. The names start at the edge of the page, like all other text.
 * It takes no keyboard focus: the table below it has the same facts, and the label reads every number.
 */
export default function StageBars({ bars, label }: { bars: StageBar[]; label: string }) {
  return (
    <BarChart
      responsive
      layout="vertical"
      data={bars}
      accessibilityLayer={false}
      role="img"
      aria-label={label}
      margin={{ top: 0, right: 72, bottom: 0, left: 0 }}
      style={{ width: "100%", height: bars.length * ROW }}
    >
      <XAxis type="number" hide domain={[0, "dataMax"]} />
      <YAxis type="category" dataKey="name" width={NAMES} axisLine={false} tickLine={false} interval={0} tick={Name} />
      <Tooltip content={Details} isAnimationActive={false} cursor={{ fill: "var(--line)", fillOpacity: 0.45, stroke: "none" }} />
      {/* One pixel for a zero, because a bar without a size would lose its text. */}
      <Bar dataKey="value" barSize={16} minPointSize={1} radius={[0, 4, 4, 0]} fill="var(--chart)" isAnimationActive={false}>
        <LabelList dataKey="text" position="right" offset={8} fill="var(--ink)" className="text-small tabular-nums" />
      </Bar>
    </BarChart>
  );
}
// endregion: bars

function Name({ y, payload }: { y: number | string; payload: { value: string } }) {
  return (
    <text x={0} y={y} dy="0.35em" className="fill-ink text-small">
      {payload.value}
    </text>
  );
}

function Details({ active, payload }: TooltipContentProps) {
  const bar = payload[0]?.payload as StageBar | undefined;
  if (!active || !bar) return null;
  return (
    <p className="grid max-w-56 rounded-control bg-raised px-3 py-2 text-small shadow-float">
      <span className="font-semibold">
        {bar.name}: {bar.text}
      </span>
      <span className="text-muted">{bar.details}</span>
    </p>
  );
}
