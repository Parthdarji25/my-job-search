"use client";

import { useState } from "react";

import { useMove, useMoveMany } from "@/lib/applications";
import { today } from "@/lib/dates";
import { type Application, type Stage, stageLabel } from "@/lib/stages";

import { Button } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { TextField } from "./ui/field";

interface Asking {
  items: Application[];
  to: Stage;
}

const question = ({ items }: Asking) => {
  if (items.length === 1) return `${items[0]!.title} at ${items[0]!.company}`;
  const without = items.filter((a) => !a.applied_at).length;
  return without === items.length ? `This date is saved for all ${without} jobs.` : `This date is saved for the ${without} of ${items.length} jobs without one.`;
};

/** Moves one or several applications, and first asks for the applied date when one leaves Saved without it. */
export function useStageMove(onMove?: () => void) {
  const move = useMove();
  const moveMany = useMoveMany();
  const [asking, setAsking] = useState<Asking | null>(null);
  const run = ({ items, to }: Asking, appliedAt?: string) => {
    if (items.length === 1) move.mutate({ application: items[0]!, to, appliedAt });
    else moveMany.mutate({ items, to, appliedAt });
    onMove?.();
  };
  const start = (picked: Application | Application[], to: Stage) => {
    const items = [picked].flat().filter((a) => a.stage !== to);
    if (!items.length) return;
    if (to !== "saved" && items.some((a) => !a.applied_at)) setAsking({ items, to });
    else run({ items, to });
  };
  const dialog = (
    <Dialog
      open={Boolean(asking)}
      onOpenChange={(open) => !open && setAsking(null)}
      title="When did you apply?"
      description={asking ? question(asking) : ""}
    >
      {asking && (
        <form
          className="grid gap-4 px-4 pb-4 md:px-6 md:pb-6"
          onSubmit={(event) => {
            event.preventDefault();
            const appliedAt = String(new FormData(event.currentTarget).get("applied_at"));
            setAsking(null);
            run(asking, appliedAt);
          }}
        >
          <TextField data-first label="Applied on" name="applied_at" type="date" required max={today()} defaultValue={today()} />
          <Button type="submit" look="main">
            Move to {stageLabel(asking.to)}
          </Button>
        </form>
      )}
    </Dialog>
  );
  return { start, dialog };
}
