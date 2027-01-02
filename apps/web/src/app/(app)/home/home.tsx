"use client";

import { useQuery } from "@tanstack/react-query";
import { Check } from "lucide-react";
import Link from "next/link";
import { type ReactNode, useState } from "react";

import { EmailDialog } from "@/components/ai/email";
import { WaitingSuggestions } from "@/components/ai/waiting";
import { Page } from "@/components/page";
import { Button, buttonStyles } from "@/components/ui/button";
import { ErrorState, ListSkeleton, Skeleton } from "@/components/ui/states";
import { api } from "@/lib/api";
import type { components } from "@/lib/api-types";
import { daysSince, formatTime, whenText } from "@/lib/dates";
import { RAIL, stageLabel, STAGES } from "@/lib/stages";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

import { NewMatches, SearchAlerts } from "./new-jobs";

type Item = components["schemas"]["HomeItem"];

export function Home() {
  const home = useQuery({ queryKey: ["home"], queryFn: async () => (await api.GET("/api/home")).data! });
  const [email, setEmail] = useState(false);
  const refresh = [["home"], ["applications"], ["application"]];
  const setDone = async (item: Item, done: boolean) => {
    if (item.kind === "task") {
      await api.PATCH("/api/tasks/{task_id}", { params: { path: { task_id: item.id } }, body: { done } });
      return;
    }
    const path = { params: { path: { application_id: item.id } } };
    const { version } = (await api.GET("/api/applications/{application_id}", path)).data!;
    await api.PATCH("/api/applications/{application_id}", { ...path, body: { version, next_follow_up_at: done ? null : item.at } });
  };
  const reopen = useAction((item: Item) => setDone(item, false), { refresh });
  const finish = useAction((item: Item) => setDone(item, true), {
    refresh,
    done: (_, item) => toast(`Done: ${item.title}.`, { action: { label: "Undo", run: () => reopen.mutate(item) } }),
  });

  if (home.isPending) {
    return (
      <Page title="Home" size="wide">
        <Skeleton className="h-16" />
        <div className="grid gap-x-12 gap-y-6 xl:grid-cols-2">
          <ListSkeleton />
          <ListSkeleton rows={4} />
        </div>
      </Page>
    );
  }
  if (home.isError) {
    return (
      <Page title="Home">
        <ErrorState error={home.error} onRetry={() => void home.refetch()} />
      </Page>
    );
  }
  const { due, interviews, add_questions, stale, counts, checklist } = home.data;
  const steps = [
    { done: checklist.target_role, label: "Choose the role you want", href: "/setup" },
    { done: checklist.resume, label: "Add your resume (optional)", href: "/settings#resumes" },
    { done: checklist.first_application, label: "Add your first job", href: "/board" },
  ];
  const ready = checklist.target_role && checklist.first_application;
  const nothing = !due.length && !interviews.length && !add_questions.length && !stale.length;
  return (
    <Page title="Home" size="wide" actions={checklist.first_application && <Button onClick={() => setEmail(true)}>Paste an email</Button>}>
      <EmailDialog open={email} onOpenChange={setEmail} />
      {!ready && (
        <section aria-labelledby="start" className="grid gap-1">
          <h2 id="start" className="text-heading font-semibold">
            Get started
          </h2>
          <ul>
            {steps.map((s) => (
              <li key={s.href} className="border-b border-line">
                <Link href={s.href} className={`flex min-h-11 items-center gap-3 ${s.done ? "text-muted" : "font-medium"}`}>
                  <span className={`grid size-5 place-content-center rounded-full border ${s.done ? "border-transparent bg-line" : "border-field-line"}`}>
                    {s.done && <Check aria-label="Done" className="size-3.5" />}
                  </span>
                  {s.label}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
      <nav aria-label="Applications by stage">
        {/* The stage rail again, here large and with the number of applications in each step. */}
        <ul className="flex gap-1.5">
          {RAIL.map((stage) => (
            <li key={stage} className="flex-auto md:flex-1">
              <Link href={`/table?stage=${stage}`} className="grid gap-0.5 border-t-4 py-2 hover:bg-surface" style={{ borderColor: `var(--stage-${stage})` }}>
                <span className="text-heading font-semibold tabular-nums">{counts[stage] ?? 0}</span>
                <span className="text-tiny text-muted">{stageLabel(stage)}</span>
              </Link>
            </li>
          ))}
        </ul>
        <ul className="flex flex-wrap gap-x-5 text-small text-muted">
          {STAGES.filter((s) => !RAIL.includes(s.id) && counts[s.id]).map((s) => (
            <li key={s.id}>
              <Link href={`/table?stage=${s.id}`} className="inline-flex min-h-11 items-center hover:underline lg:min-h-8">
                {s.label} {counts[s.id]}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      {nothing && (
        <div className="grid justify-items-start gap-3">
          <p className="text-muted">Nothing needs you today. Reminders and interviews will show up here.</p>
          <Link href="/matches" className={buttonStyles()}>
            Find jobs
          </Link>
        </div>
      )}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-x-12 gap-y-6 xl:grid-cols-[repeat(2,minmax(0,1fr))]">
      <div className="grid content-start gap-6">
      <WaitingSuggestions title="Waiting for your decision" />
      <List title="Today" items={due}>
        {(item) => (
          <>
            <Entry item={item} when={item.overdue && item.at ? `Was due ${whenText(item.at)}` : item.at ? formatTime(item.at) : ""} late={item.overdue} prefix={item.kind === "follow_up" ? "Follow up: " : ""} />
            <Button disabled={finish.isPending} onClick={() => finish.mutate(item)} aria-label={`Mark done: ${item.title}`}>
              Done
            </Button>
          </>
        )}
      </List>
      <List title="Upcoming interviews" items={interviews}>
        {(item) => <Entry item={item} tab="interviews" when={item.at ? `${formatTime(item.at)}, ${whenText(item.at)}` : ""} />}
      </List>
      <SearchAlerts />
      <NewMatches />
      </div>
      <div className="grid content-start gap-6">
      <List title="Add the questions you were asked" items={add_questions}>
        {(item) => (
          <>
            <Entry item={item} when={item.at ? whenText(item.at) : ""} />
            <Link href={`/applications/${item.application_id}?tab=questions`} className={buttonStyles()}>
              Add questions
            </Link>
          </>
        )}
      </List>
      <List title="Waiting a long time" items={stale}>
        {(item) => <Entry item={item} when={item.at ? `No change for ${daysSince(item.at)} days` : ""} />}
      </List>
      </div>
      </div>
    </Page>
  );
}

/** Long lists start short, so every section of the page is visible. */
const FIRST = 4;

function List({ title, items, children }: { title: string; items: Item[]; children: (item: Item) => ReactNode }) {
  const [all, setAll] = useState(false);
  if (!items.length) return null;
  const shown = all ? items : items.slice(0, FIRST);
  return (
    <section className="grid" aria-label={title}>
      <h2 className="text-heading font-semibold">{title}</h2>
      <ul>
        {shown.map((item) => (
          <li key={`${item.kind}-${item.id}`} className="flex items-center gap-3 border-b border-line">
            {children(item)}
          </li>
        ))}
      </ul>
      {items.length > FIRST && (
        <Button look="quiet" className="-ml-4 justify-self-start" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? "Show fewer" : `Show all ${items.length}`}
        </Button>
      )}
    </section>
  );
}

function Entry({ item, when, late, tab, prefix = "" }: { item: Item; when: string; late?: boolean; tab?: string; prefix?: string }) {
  const content = (
    <>
      <span className="font-medium" dir="auto">
        {prefix}
        {item.title}
      </span>
      <span className="text-small text-muted">
        {item.company && <span dir="auto">{item.company}, </span>}
        <span className={late ? "text-danger" : ""}>{when}</span>
      </span>
    </>
  );
  const style = "grid min-h-11 min-w-0 flex-1 content-center py-2.5";
  return item.application_id ? (
    <Link href={`/applications/${item.application_id}${tab ? `?tab=${tab}` : ""}`} className={`${style} hover:underline`}>
      {content}
    </Link>
  ) : (
    <div className={style}>{content}</div>
  );
}
