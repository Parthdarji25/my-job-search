"use client";

import { ArrowDown, ArrowUp, Columns3, MoreHorizontal, SlidersHorizontal } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";

import { Page } from "@/components/page";
import { useStageMove } from "@/components/stage-move";
import { api } from "@/lib/api";
import { daysSince, formatDay, today, whenText } from "@/lib/dates";
import { type Application, type Stage, stageLabel, STAGES } from "@/lib/stages";
import { type Filters, readFilters, useTable, writeFilters } from "@/lib/table";
import { toast } from "@/lib/toast";
import { useAction } from "@/lib/use-action";

import { Button, buttonStyles } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { SelectField, TextField } from "./ui/field";
import { Menu, MenuCheck, MenuItem } from "./ui/menu";
import { StageRail } from "./ui/stage-rail";
import { EmptyState, ErrorState, Skeleton } from "./ui/states";

interface Column {
  id: string;
  label: string;
  sort?: string;
  cell: (a: Application) => ReactNode;
  number?: boolean;
  /** Short values that must stay on one line. */
  short?: boolean;
}

const missing = <span className="text-muted">Not stated</span>;
const COLUMNS: Column[] = [
  { id: "company", label: "Company", sort: "company", cell: (a) => a.company },
  { id: "stage", label: "Stage", sort: "stage", short: true, cell: (a) => <StageRail stage={a.stage} /> },
  { id: "applied", label: "Applied", sort: "applied_at", short: true, cell: (a) => (a.applied_at ? formatDay(a.applied_at) : <span className="text-muted">Not yet</span>) },
  { id: "via", label: "Through", sort: "applied_via", cell: (a) => a.applied_via ?? missing },
  { id: "waiting", label: "Last update", sort: "updated_at", short: true, cell: (a) => whenText(a.updated_at) },
  { id: "next", label: "Next step", sort: "next_step", cell: (a) => <NextStep application={a} /> },
  { id: "rounds", label: "Rounds", sort: "rounds", number: true, cell: (a) => a.interview_count },
  { id: "questions", label: "Questions", sort: "questions", number: true, cell: (a) => a.question_count },
  { id: "location", label: "Location", sort: "location", cell: (a) => a.location ?? missing },
  { id: "source", label: "Found on", sort: "source", cell: (a) => a.source ?? missing },
];
/** Stages where the company owes the next answer. */
const WAITING = new Set<Stage>(["applied", "screening", "interview"]);
const HIDDEN_KEY = "jobpilot:columns";

function NextStep({ application: { next_step, next_step_at, next_follow_up_at } }: { application: Application }) {
  if (next_step) return `${next_step}${next_step_at ? ` ${whenText(next_step_at)}` : ""}`;
  if (next_follow_up_at) return `Follow up ${whenText(next_follow_up_at)}`;
  return <span className="text-muted">None</span>;
}

/** The full list and the applied list are the same table with different starting filters. */
export function ApplicationTable({ title, appliedOnly, hide }: { title: string; appliedOnly: boolean; hide: string[] }) {
  const router = useRouter();
  const params = useSearchParams();
  const defaultSort = appliedOnly ? "applied_at" : "updated_at";
  const filters = readFilters(params, defaultSort);
  const list = useTable(filters, appliedOnly);
  const { start, dialog } = useStageMove();
  const [hidden, setHidden] = useState<string[]>(hide);
  const [selected, setSelected] = useState<Map<string, Application>>(new Map());
  const [search, setSearch] = useState(filters.q);
  const [filtering, setFiltering] = useState(false);

  const key = `${HIDDEN_KEY}:${appliedOnly ? "applied" : "all"}`;
  useEffect(() => {
    try {
      const saved: unknown = JSON.parse(localStorage.getItem(key) ?? "null");
      if (Array.isArray(saved)) setHidden(saved.filter((c): c is string => typeof c === "string"));
    } catch {
      // Keep the default columns.
    }
  }, [key]);

  const change = (values: Partial<Filters>) => {
    setSelected(new Map());
    router.replace(`?${writeFilters({ ...filters, ...values }, defaultSort)}`, { scroll: false });
  };
  // Search runs shortly after typing stops.
  useEffect(() => {
    if (search === filters.q) return;
    const timer = setTimeout(() => change({ q: search }), 300);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [search]);

  const remove = useAction(
    (items: Application[]) =>
      Promise.all(items.map((a) => api.DELETE("/api/applications/{application_id}", { params: { path: { application_id: a.id } } }))),
    {
      refresh: [["applications"], ["home"], ["questions"]],
      done: (_, items) => {
        setSelected(new Map());
        toast(`${items.length} ${items.length === 1 ? "application was" : "applications were"} deleted.`, {
          action: { label: "Undo", run: () => restore.mutate(items) },
        });
      },
    },
  );
  const restore = useAction(
    (items: Application[]) =>
      Promise.all(
        items.map((a) => api.POST("/api/applications/{application_id}/restore", { params: { path: { application_id: a.id } } })),
      ),
    { refresh: [["applications"], ["home"], ["questions"]] },
  );
  const moveMany = useAction(
    ({ items, to }: { items: Application[]; to: Stage }) =>
      Promise.all(
        items.map((a) =>
          api.POST("/api/applications/{application_id}/stage", {
            params: { path: { application_id: a.id } },
            body: { version: a.version, stage: to, applied_at: to !== "saved" && !a.applied_at ? today() : null },
          }),
        ),
      ),
    {
      refresh: [["applications"], ["home"]],
      done: (_, { items, to }) => {
        setSelected(new Map());
        toast(`${items.length} moved to ${stageLabel(to)}.`);
      },
    },
  );

  const columns = COLUMNS.filter((c) => !hidden.includes(c.id));
  const items = list.data?.pages.flatMap((p) => p.items) ?? [];
  const active =
    filters.stage.length +
    [filters.company, filters.source, filters.applied_from, filters.applied_to].filter(Boolean).length +
    (filters.no_reply ? 1 : 0);
  const toggle = (a: Application) => {
    const next = new Map(selected);
    if (!next.delete(a.id)) next.set(a.id, a);
    setSelected(next);
  };
  const chosen = [...selected.values()];

  let content;
  if (list.isPending) content = <Rows />;
  else if (list.isError) content = <ErrorState error={list.error} onRetry={() => void list.refetch()} />;
  else if (items.length === 0) {
    content =
      active || filters.q ? (
        <EmptyState
          title="Nothing matches these filters"
          text={filters.q ? `Nothing was found for "${filters.q}". Try fewer words or clear the filters.` : "Try removing a filter."}
          action={
            <Button
              onClick={() => {
                setSearch("");
                router.replace("?", { scroll: false });
              }}
            >
              Clear filters
            </Button>
          }
        />
      ) : (
        <EmptyState
          title={appliedOnly ? "No applications yet" : "Nothing tracked yet"}
          text="Use Add to record a job. Choose I already applied for one you have sent."
        />
      );
  } else {
    content = (
      <>
        <div className="relative -mx-6 hidden overflow-x-auto px-6 md:block" role="region" aria-label={title} tabIndex={0}>
          <table className="w-full text-left text-small [overflow-wrap:break-word]">
            <thead className="border-b border-field-line">
              <tr>
                <th className="w-9 py-2">
                  <span className="sr-only">Select</span>
                </th>
                <Heading column={{ id: "title", label: "Job", sort: "title", cell: () => null }} filters={filters} onChange={change} />
                {columns.map((c) => (
                  <Heading key={c.id} column={c} filters={filters} onChange={change} />
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((a) => (
                <tr key={a.id} className="border-b border-line hover:bg-surface">
                  <td>
                    <label className="grid size-9 cursor-pointer place-content-center">
                      <input type="checkbox" className="size-4 accent-accent" checked={selected.has(a.id)} onChange={() => toggle(a)} aria-label={`Select ${a.title} at ${a.company}`} />
                    </label>
                  </td>
                  <td className="max-w-72 min-w-44 py-2.5 pr-4">
                    <Link href={`/applications/${a.id}`} className="line-clamp-2 font-medium hover:underline" dir="auto">
                      {a.title}
                    </Link>
                  </td>
                  {columns.map((c) => (
                    <td key={c.id} className={`max-w-56 py-2.5 pr-4 ${c.number ? "text-right" : c.short ? "" : "min-w-32"}`} dir="auto">
                      <span className={c.short ? "whitespace-nowrap" : "line-clamp-2"}>{c.cell(a)}</span>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <ul className="md:hidden">
          {items.map((a) => (
            <li key={a.id} className="relative border-b border-line py-3">
              <Link href={`/applications/${a.id}`} className="line-clamp-2 font-medium after:absolute after:inset-0" dir="auto">
                {a.title}
              </Link>
              <p className="truncate text-small text-muted" dir="auto">
                {a.company}
              </p>
              <p className="flex items-center justify-between gap-3 pt-1 text-small">
                <StageRail stage={a.stage} />
                <span className="text-muted">{WAITING.has(a.stage) ? `Waiting ${daysSince(a.updated_at)} d` : `Updated ${whenText(a.updated_at)}`}</span>
              </p>
              <p className="text-small text-muted">
                Next: <NextStep application={a} />
              </p>
            </li>
          ))}
        </ul>
        {list.hasNextPage && (
          <Button className="justify-self-center" disabled={list.isFetchingNextPage} onClick={() => void list.fetchNextPage()}>
            {list.isFetchingNextPage ? "Loading" : "Show more"}
          </Button>
        )}
      </>
    );
  }

  return (
    <Page
      title={title}
      wide
      actions={
        <>
          <Link href="/import" className={`${buttonStyles({ look: "quiet" })} max-md:hidden`}>
            Import CSV
          </Link>
          <a href="/api/export.csv" download className={`${buttonStyles({ look: "quiet" })} max-md:hidden`}>
            Export CSV
          </a>
          <div className="md:hidden">
            <Menu
              trigger={
                <Button look="quiet" shape="icon" aria-label="Import and export">
                  <MoreHorizontal aria-hidden />
                </Button>
              }
            >
              <MenuItem onSelect={() => router.push("/import")}>Import CSV</MenuItem>
              <MenuItem onSelect={() => location.assign("/api/export.csv")}>Export CSV</MenuItem>
            </Menu>
          </div>
        </>
      }
    >
      {chosen.length > 0 ? (
        <div className="flex min-h-11 flex-wrap items-center gap-2" role="group" aria-label="Selected applications">
          <span className="text-small font-medium">{chosen.length} selected</span>
          <Menu label="Move to" trigger={<Button>Move to</Button>}>
            {STAGES.map((s) => (
              <MenuItem key={s.id} onSelect={() => (chosen.length === 1 ? start(chosen[0]!, s.id) : moveMany.mutate({ items: chosen, to: s.id }))}>
                {s.label}
              </MenuItem>
            ))}
          </Menu>
          <Button look="danger" onClick={() => remove.mutate(chosen)}>
            Delete
          </Button>
          <Button look="quiet" onClick={() => setSelected(new Map())}>
            Clear
          </Button>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="search"
            aria-label="Search title or company"
            placeholder="Search title or company"
            value={search}
            maxLength={200}
            onChange={(e) => setSearch(e.target.value)}
            className="min-h-11 w-full min-w-0 flex-1 basis-full rounded-control border border-field-line bg-surface px-3 text-body placeholder:text-muted md:max-w-xs md:basis-56 lg:min-h-9 lg:text-small"
          />
          <Button onClick={() => setFiltering(true)}>
            <SlidersHorizontal aria-hidden />
            Filter{active ? ` (${active})` : ""}
          </Button>
          <div className="md:hidden">
            <Menu label="Sort by" trigger={<Button>Sort</Button>}>
              {[{ id: "title", label: "Job", sort: "title" }, ...COLUMNS].filter((c) => c.sort).map((c) => (
                <MenuCheck key={c.id} checked={filters.sort === c.sort} onChange={() => change(nextSort(filters, c.sort!))}>
                  {c.label}
                  {filters.sort === c.sort && (filters.descending ? ", descending" : ", ascending")}
                </MenuCheck>
              ))}
            </Menu>
          </div>
          <div className="hidden md:block">
            <Menu
              label="Columns"
              trigger={
                <Button>
                  <Columns3 aria-hidden />
                  Columns
                </Button>
              }
            >
              {COLUMNS.map((c) => (
                <MenuCheck
                  key={c.id}
                  checked={!hidden.includes(c.id)}
                  onChange={(on) => {
                    const next = on ? hidden.filter((h) => h !== c.id) : [...hidden, c.id];
                    setHidden(next);
                    localStorage.setItem(key, JSON.stringify(next));
                  }}
                >
                  {c.label}
                </MenuCheck>
              ))}
            </Menu>
          </div>
        </div>
      )}
      {content}
      {dialog}
      <Dialog open={filtering} onOpenChange={setFiltering} title="Filter">
        {filtering && (
          <FilterForm
            filters={filters}
            appliedOnly={appliedOnly}
            onApply={(values) => {
              setFiltering(false);
              change(values);
            }}
          />
        )}
      </Dialog>
    </Page>
  );
}

const nextSort = (f: Filters, sort: string) => ({ sort, descending: f.sort === sort ? !f.descending : !["title", "company", "source", "applied_via", "location", "next_step"].includes(sort) });

function Heading({ column, filters, onChange }: { column: Column; filters: Filters; onChange: (f: Partial<Filters>) => void }) {
  const on = column.sort !== undefined && filters.sort === column.sort;
  const Arrow = filters.descending ? ArrowDown : ArrowUp;
  return (
    <th
      scope="col"
      aria-sort={on ? (filters.descending ? "descending" : "ascending") : undefined}
      className={`py-1 pr-4 font-medium whitespace-nowrap text-muted ${column.number ? "text-right" : ""}`}
    >
      {column.sort ? (
        <button type="button" className={`inline-flex min-h-9 items-center gap-1 hover:text-ink ${on ? "text-ink" : ""}`} onClick={() => onChange(nextSort(filters, column.sort!))}>
          {column.label}
          {on && <Arrow aria-hidden className="size-3.5" />}
        </button>
      ) : (
        column.label
      )}
    </th>
  );
}

function FilterForm({ filters, appliedOnly, onApply }: { filters: Filters; appliedOnly: boolean; onApply: (f: Partial<Filters>) => void }) {
  return (
    <form
      className="grid max-h-[80dvh] gap-4 overflow-y-auto px-4 pb-4 md:px-6 md:pb-6"
      onSubmit={(event) => {
        event.preventDefault();
        const data = new FormData(event.currentTarget);
        const text = (name: string) => String(data.get(name)).trim();
        const stage = text("stage");
        onApply({
          stage: stage ? [stage as Stage] : [],
          company: text("company"),
          source: text("source"),
          applied_from: text("from"),
          applied_to: text("to"),
          no_reply: data.get("no_reply") === "on",
        });
      }}
    >
      <SelectField data-first label="Stage" name="stage" defaultValue={filters.stage[0] ?? ""}>
        <option value="">Any stage</option>
        {STAGES.filter((s) => !appliedOnly || s.id !== "saved").map((s) => (
          <option key={s.id} value={s.id}>
            {s.label}
          </option>
        ))}
      </SelectField>
      <TextField label="Company" name="company" defaultValue={filters.company} />
      <TextField label="Found on" name="source" defaultValue={filters.source} />
      <div className="grid grid-cols-2 gap-3">
        <TextField label="Applied from" name="from" type="date" defaultValue={filters.applied_from} />
        <TextField label="Applied until" name="to" type="date" defaultValue={filters.applied_to} />
      </div>
      <label className="flex min-h-11 items-center gap-3">
        <input type="checkbox" name="no_reply" className="size-5 accent-accent" defaultChecked={filters.no_reply} />
        No reply for 14 days
      </label>
      <div className="flex justify-end gap-2">
        <Button look="quiet" onClick={() => onApply({ stage: [], company: "", source: "", applied_from: "", applied_to: "", no_reply: false })}>
          Clear
        </Button>
        <Button type="submit" look="main">
          Show results
        </Button>
      </div>
    </form>
  );
}

function Rows() {
  return (
    <div role="status" className="grid gap-3">
      <span className="sr-only">Loading</span>
      {Array.from({ length: 8 }, (_, n) => (
        <Skeleton key={n} className="h-10" />
      ))}
    </div>
  );
}
