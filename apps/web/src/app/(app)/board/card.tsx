import { ArrowRightLeft } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Menu, MenuItem } from "@/components/ui/menu";
import { daysSince, whenText } from "@/lib/dates";
import { type Application, type Stage, STAGES } from "@/lib/stages";

export function CardBody({ application, control }: { application: Application; control: ReactNode }) {
  const { id, title, company, location, next_step, next_step_at, listing_closed, stage_changed_at } = application;
  const days = daysSince(stage_changed_at);
  return (
    <div className="relative flex gap-1">
      <div className="grid min-w-0 flex-1 gap-0.5 py-1.5">
        <h3 className="line-clamp-2 text-small font-semibold" title={title} dir="auto">
          {/* The link covers the card, so the whole card opens it. */}
          <Link href={`/applications/${id}`} className="after:absolute after:inset-0" draggable={false}>
            {title}
          </Link>
        </h3>
        <p className="truncate text-small text-muted" dir="auto">
          {company}
        </p>
        <p className="flex justify-between gap-2 text-tiny text-muted">
          <span className="truncate">{location ?? "Location not stated"}</span>
          <span className="shrink-0 tabular-nums" title="Time in this stage">
            {days === 0 ? "New today" : `${days} d`}
          </span>
        </p>
        {next_step && (
          <p className="truncate pt-0.5 text-tiny font-medium">
            {next_step}
            {next_step_at ? ` ${whenText(next_step_at)}` : ""}
          </p>
        )}
        {listing_closed && <p className="text-tiny text-danger">Listing closed</p>}
      </div>
      <div className="relative z-10 shrink-0">{control}</div>
    </div>
  );
}

export function MoveMenu({ application, onMove }: { application: Application; onMove: (to: Stage) => void }) {
  return (
    <Menu
      label="Move to"
      trigger={
        <Button look="quiet" shape="icon" className="text-muted" aria-label={`Move ${application.title} to another stage`}>
          <ArrowRightLeft aria-hidden />
        </Button>
      }
    >
      {STAGES.filter((s) => s.id !== application.stage).map((s) => (
        <MenuItem key={s.id} onSelect={() => onMove(s.id)}>
          {s.label}
        </MenuItem>
      ))}
    </Menu>
  );
}
