"use client";

import { useState } from "react";

import { type Move, useMove } from "@/lib/applications";
import { today } from "@/lib/dates";
import { type Application, type Stage, stageLabel } from "@/lib/stages";

import { Button } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { TextField } from "./ui/field";

/** Moves an application, and first asks for the applied date when it leaves Saved without one. */
export function useStageMove() {
  const move = useMove();
  const [asking, setAsking] = useState<Move | null>(null);
  const start = (application: Application, to: Stage) => {
    if (application.stage === to) return;
    if (to !== "saved" && !application.applied_at) setAsking({ application, to });
    else move.mutate({ application, to });
  };
  const dialog = (
    <Dialog
      open={Boolean(asking)}
      onOpenChange={(open) => !open && setAsking(null)}
      title="When did you apply?"
      description={asking ? `${asking.application.title} at ${asking.application.company}` : ""}
    >
      {asking && (
        <form
          className="grid gap-4 px-4 pb-4 md:px-6 md:pb-6"
          onSubmit={(event) => {
            event.preventDefault();
            const appliedAt = String(new FormData(event.currentTarget).get("applied_at"));
            setAsking(null);
            move.mutate({ ...asking, appliedAt });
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
