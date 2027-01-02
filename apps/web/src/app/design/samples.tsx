"use client";

import { Plus } from "lucide-react";
import dynamic from "next/dynamic";
import { useState } from "react";

import { FromAi, ProblemNote, Working } from "@/components/ai/ask";
import { LeftOut } from "@/components/ai/outcome";
import { Wording } from "@/components/ai/tailored";
import { Split, Swatch } from "@/components/insights/split";
import { Section } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { SelectField, TextArea, TextField } from "@/components/ui/field";
import { Menu, MenuCheck, MenuItem } from "@/components/ui/menu";
import { StageRail } from "@/components/ui/stage-rail";
import { EmptyState, ErrorState, Skeleton, WakingNotice } from "@/components/ui/states";
import { Wordmark } from "@/components/wordmark";
import { ApiError } from "@/lib/api";
import { STAGES } from "@/lib/stages";
import { toast } from "@/lib/toast";

const COLORS = ["canvas", "surface", "raised", "line", "field-line", "ink", "muted", "accent", "on-accent", "danger", "chart", "chart-okay", "chart-poor", "chart-rest"];
const StageBars = dynamic(() => import("@/components/insights/stage-bars"), { ssr: false });
const BARS = [
  { name: "Applied", value: 40, text: "40", details: "All of your applications" },
  { name: "Interview", value: 9, text: "9", details: "23% of your applications" },
  { name: "Offer", value: 0, text: "0", details: "0% of your applications" },
];
const ANSWERS = [
  { label: "Good", value: 5, color: "var(--chart)" },
  { label: "Okay", value: 2, color: "var(--chart-okay)" },
  { label: "Poor", value: 1, color: "var(--chart-poor)" },
];
const waking = new ApiError("waking", "");
const OLD = "Built an order service in Python";
const NEW = "Built an order API in Python";

export function Samples() {
  const [open, setOpen] = useState(false);
  const [checked, setChecked] = useState(true);
  return (
    <main className="mx-auto grid max-w-4xl gap-8 px-4 py-8">
      <Wordmark />
      <h1 className="text-title font-semibold">Design system</h1>
      <Section title="Color">
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          {COLORS.map((name) => (
            <li key={name} className="text-small">
              <span className="block h-12 rounded-control border border-line" style={{ background: `var(--${name})` }} />
              {name}
            </li>
          ))}
        </ul>
      </Section>
      <Section title="Type">
        <p className="text-title font-semibold">Title, 24 over 32</p>
        <p className="text-heading font-semibold">Heading, 18 over 26</p>
        <p className="text-body">Body, 16 over 24</p>
        <p className="text-small">Small, 14 over 20</p>
        <p className="text-tiny">Tiny, 12 over 16</p>
      </Section>
      <Section title="Stage rail">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {STAGES.map((s) => (
            <StageRail key={s.id} stage={s.id} />
          ))}
        </div>
      </Section>
      <Section title="Buttons and menus">
        <div className="flex flex-wrap gap-2">
          <Button look="main">Main action</Button>
          <Button>Plain</Button>
          <Button look="quiet">Quiet</Button>
          <Button look="danger">Danger</Button>
          <Button disabled>Disabled</Button>
          <Button shape="icon" aria-label="Icon button">
            <Plus aria-hidden />
          </Button>
          <Menu label="Menu" trigger={<Button>Open menu</Button>}>
            <MenuItem onSelect={() => toast("You chose the item.")}>Item</MenuItem>
            <MenuCheck checked={checked} onChange={setChecked}>
              Checked item
            </MenuCheck>
            <MenuItem danger onSelect={() => toast("Nothing was deleted.", { tone: "error" })}>
              Dangerous item
            </MenuItem>
          </Menu>
        </div>
      </Section>
      <Section title="Fields">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField label="Text" placeholder="Placeholder" hint="A hint helps before the mistake" />
          <TextField label="With an error" defaultValue="not-a-link" error="Enter a link that starts with https://" />
          <SelectField label="Choice">
            <option>First</option>
            <option>Second</option>
          </SelectField>
          <TextField label="Date" type="date" />
          <TextArea label="Long text" className="sm:col-span-2" />
        </div>
      </Section>
      <Section title="Feedback">
        <div className="flex flex-wrap gap-2">
          <Button onClick={() => toast("Backend Engineer moved to Offer.", { action: { label: "Undo", run: () => toast("Undone.") } })}>Show message</Button>
          <Button onClick={() => toast("The move was not saved.", { tone: "error" })}>Show error message</Button>
          <Button onClick={() => setOpen(true)}>Open dialog</Button>
        </div>
        <Dialog open={open} onOpenChange={setOpen} title="Dialog" description="Floats above the page with the only shadow.">
          <div className="px-4 pb-4 md:px-6 md:pb-6">
            <TextField data-first label="First field gets the focus" />
          </div>
        </Dialog>
      </Section>
      <Section title="AI help">
        <Working agent={{ run: null, cancel: () => undefined }} />
        <FromAi run={{ used_backup: false }}>
          <div className="grid gap-4 sm:grid-cols-2">
            <Wording before={OLD} after={NEW} side="before" />
            <Wording before={OLD} after={NEW} side="after" />
          </div>
          <LeftOut removed={[{ text: "I led a team of ten people.", reasons: ["ten"] }]} />
        </FromAi>
        <ProblemNote problem={{ message: "The free AI amount for today is used up." }} manual="You can still write the letter yourself." />
      </Section>
      <Section title="Charts">
        <StageBars bars={BARS} label="Applied: 40, Interview: 9, Offer: 0" />
        <Split parts={ANSWERS} />
        <ul className="flex flex-wrap gap-x-4 gap-y-1 text-small text-muted">
          {ANSWERS.map(({ label, value, color }) => (
            <li key={label} className="flex items-center gap-1.5">
              <Swatch color={color} />
              {label} {value}
            </li>
          ))}
        </ul>
      </Section>
      <Section title="States">
        <WakingNotice query={{ isError: false, isFetching: true, failureReason: waking }} />
        <Skeleton className="h-10" />
        <EmptyState title="Empty" text="Says why, and offers the next step." action={<Button>Next step</Button>} />
        <ErrorState error={new ApiError("offline", "Check your connection and try again.")} onRetry={() => toast("Trying again.")} />
      </Section>
    </main>
  );
}
