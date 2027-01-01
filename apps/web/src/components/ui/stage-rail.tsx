import { RAIL, railStep, type Stage, stageLabel } from "@/lib/stages";

/** The recurring mark: five short steps and the stage's name. */
export function StageRail({ stage, showLabel = true }: { stage: Stage; showLabel?: boolean }) {
  const done = railStep(stage);
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap text-tiny font-medium" style={{ color: `var(--stage-${stage})` }}>
      <span aria-hidden className="flex gap-0.5">
        {RAIL.map((step, index) => (
          <span key={step} className={`h-1 w-3 rounded-full ${index < done ? "bg-current" : "bg-line"}`} />
        ))}
      </span>
      <span className={showLabel ? "" : "sr-only"}>{stageLabel(stage)}</span>
    </span>
  );
}
