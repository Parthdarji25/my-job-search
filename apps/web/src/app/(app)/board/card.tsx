import { ArrowRightLeft } from "lucide-react";
import { DropdownMenu } from "radix-ui";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { StageRail } from "@/components/ui/stage-rail";
import { agoText, daysSince } from "@/lib/dates";
import { type Application, type Stage, STAGES } from "@/lib/stages";

interface Props {
  application: Application;
  onMove: (to: Stage) => void;
  handle?: ReactNode;
}

export function CardBody({ application, onMove, handle }: Props) {
  const { title, company, location, stage, next_step, listing_closed, stage_changed_at } = application;
  return (
    <div className="flex gap-1">
      {handle}
      <div className="grid min-w-0 flex-1 gap-1 py-1">
        <h3 className="line-clamp-2 text-small font-semibold" title={title} dir="auto">
          {title}
        </h3>
        <p className="truncate text-small text-muted" dir="auto">
          {company}
          {location ? `, ${location}` : ""}
        </p>
        <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-tiny text-muted">
          <StageRail stage={stage} showLabel={false} />
          <span>{agoText(daysSince(stage_changed_at))}</span>
          {listing_closed && <span>Listing closed</span>}
        </p>
        {next_step && <p className="truncate text-tiny">Next: {next_step}</p>}
      </div>
      <DropdownMenu.Root>
        <DropdownMenu.Trigger asChild>
          <Button look="quiet" shape="icon" className="text-muted" aria-label={`Move ${title} to another stage`}>
            <ArrowRightLeft aria-hidden />
          </Button>
        </DropdownMenu.Trigger>
        <DropdownMenu.Portal>
          <DropdownMenu.Content
            align="end"
            className="z-50 min-w-44 rounded-dialog border border-line bg-raised p-1 shadow-float"
          >
            <DropdownMenu.Label className="px-3 py-2 text-tiny text-muted">Move to</DropdownMenu.Label>
            {STAGES.filter((s) => s.id !== stage).map((s) => (
              <DropdownMenu.Item
                key={s.id}
                onSelect={() => onMove(s.id)}
                className="flex min-h-11 cursor-pointer items-center rounded-control px-3 text-small outline-none data-highlighted:bg-line lg:min-h-8"
              >
                {s.label}
              </DropdownMenu.Item>
            ))}
          </DropdownMenu.Content>
        </DropdownMenu.Portal>
      </DropdownMenu.Root>
    </div>
  );
}
