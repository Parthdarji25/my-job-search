"use client";

import {
  closestCorners,
  DndContext,
  type DragEndEvent,
  DragOverlay,
  type KeyboardCoordinateGetter,
  KeyboardSensor,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { GripVertical } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { TextField } from "@/components/ui/field";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/states";
import { type Move, useColumn, useCounts, useMove } from "@/lib/applications";
import { today } from "@/lib/dates";
import { type Application, type Stage, stageLabel, STAGES } from "@/lib/stages";

import { CardBody } from "./card";

const nameOf = (active: { data: { current?: { application?: Application } } }) =>
  active.data.current?.application?.title ?? "Application";
const stageOf = (id: string | number | undefined) => (id ? stageLabel(id as Stage) : "no column");

/** Left and right arrows jump one column at a time. */
const columnSteps: KeyboardCoordinateGetter = (event, { context, currentCoordinates }) => {
  const step = event.code === "ArrowRight" ? 1 : event.code === "ArrowLeft" ? -1 : 0;
  if (!step) return undefined;
  event.preventDefault();
  const current = STAGES.findIndex((s) => s.id === (context.over?.id ?? context.active?.data.current?.application?.stage));
  const target = STAGES[current + step];
  const box = target && context.droppableRects.get(target.id);
  return box ? { x: box.left + 8, y: box.top + 8 } : currentCoordinates;
};

function useWide() {
  const [wide, setWide] = useState<boolean | null>(null);
  useEffect(() => {
    const query = matchMedia("(min-width: 48rem)");
    const update = () => setWide(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return wide;
}

export function Board() {
  const wide = useWide();
  const counts = useCounts();
  const move = useMove();
  const [asking, setAsking] = useState<Move | null>(null);

  const start = (application: Application, to: Stage) => {
    if (application.stage === to) return;
    if (to !== "saved" && !application.applied_at) setAsking({ application, to, appliedAt: today() });
    else move.mutate({ application, to });
  };

  const total = Object.values(counts.data ?? {}).reduce((sum, n) => sum + n, 0);
  let content;
  if (counts.isError) content = <ErrorState error={counts.error} onRetry={() => void counts.refetch()} />;
  else if (counts.isPending || wide === null) content = <BoardSkeleton />;
  else if (total === 0) {
    content = (
      <EmptyState
        title="Your board is empty"
        text="Add a job you want to apply for, or one you already applied to. A title and a company are enough."
      />
    );
  } else if (wide) content = <Columns counts={counts.data} onMove={start} />;
  else content = <OneStage counts={counts.data} onMove={start} />;

  return (
    <div className="flex flex-col gap-4 px-4 pt-4 md:h-dvh md:px-6 md:pt-6">
      <h1 className="text-title font-semibold">Board</h1>
      {content}
      <AskDate
        move={asking}
        onCancel={() => setAsking(null)}
        onConfirm={(ready) => {
          setAsking(null);
          move.mutate(ready);
        }}
      />
    </div>
  );
}

function AskDate({ move, onCancel, onConfirm }: { move: Move | null; onCancel: () => void; onConfirm: (m: Move) => void }) {
  const [date, setDate] = useState(today());
  return (
    <Dialog
      open={Boolean(move)}
      onOpenChange={(open) => !open && onCancel()}
      title="When did you apply?"
      description={move ? `${move.application.title} at ${move.application.company}` : ""}
    >
      <form
        className="grid gap-4 px-4 pb-4 md:px-6 md:pb-6"
        onSubmit={(event) => {
          event.preventDefault();
          if (move) onConfirm({ ...move, appliedAt: date });
        }}
      >
        <TextField label="Applied on" type="date" required max={today()} value={date} onChange={(e) => setDate(e.target.value)} />
        <Button type="submit" look="main">
          Move to {move ? stageLabel(move.to) : ""}
        </Button>
      </form>
    </Dialog>
  );
}

interface ViewProps {
  counts: Record<string, number>;
  onMove: (application: Application, to: Stage) => void;
}

function Columns({ counts, onMove }: ViewProps) {
  const [active, setActive] = useState<Application | null>(null);
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: columnSteps }),
  );
  const onDragEnd = ({ active: dragged, over }: DragEndEvent) => {
    setActive(null);
    const application = dragged.data.current?.application as Application | undefined;
    if (application && over) onMove(application, over.id as Stage);
  };
  return (
    <DndContext
      id="board"
      sensors={sensors}
      collisionDetection={closestCorners}
      onDragStart={({ active: a }) => setActive((a.data.current?.application as Application | undefined) ?? null)}
      onDragCancel={() => setActive(null)}
      onDragEnd={onDragEnd}
      accessibility={{
        screenReaderInstructions: {
          draggable: "Press space to pick up. Use the left and right arrow keys to choose a stage, space to drop, escape to cancel.",
        },
        announcements: {
          onDragStart: ({ active: a }) => `Picked up ${nameOf(a)}.`,
          onDragOver: ({ active: a, over }) => `${nameOf(a)} is over ${stageOf(over?.id)}.`,
          onDragEnd: ({ active: a, over }) => `${nameOf(a)} was dropped on ${stageOf(over?.id)}.`,
          onDragCancel: ({ active: a }) => `${nameOf(a)} was not moved.`,
        },
      }}
    >
      <div tabIndex={0} role="region" aria-label="Stages" className="-mx-6 flex min-h-0 flex-1 overflow-x-auto px-6 pb-4">
        {STAGES.map((stage) => (
          <Column key={stage.id} stage={stage.id} count={counts[stage.id] ?? 0} onMove={onMove} />
        ))}
      </div>
      <DragOverlay>
        {active && (
          <div className="rounded-control border border-accent bg-raised p-2 shadow-float">
            <p className="line-clamp-2 text-small font-semibold">{active.title}</p>
            <p className="truncate text-small text-muted">{active.company}</p>
          </div>
        )}
      </DragOverlay>
    </DndContext>
  );
}

function Column({ stage, count, onMove }: { stage: Stage; count: number; onMove: ViewProps["onMove"] }) {
  const { setNodeRef, isOver } = useDroppable({ id: stage });
  return (
    <section
      ref={setNodeRef}
      aria-labelledby={`column-${stage}`}
      className={`flex w-60 shrink-0 flex-col border-r border-line last:border-r-0 ${isOver ? "bg-accent/10" : ""}`}
    >
      <ColumnHeading stage={stage} count={count} />
      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-4">
        <Cards stage={stage} onMove={onMove} draggable />
      </div>
    </section>
  );
}

function ColumnHeading({ stage, count }: { stage: Stage; count: number }) {
  return (
    <h2 id={`column-${stage}`} className="flex items-center gap-2 px-3 pb-2 text-small font-semibold">
      <span aria-hidden className="size-2 rounded-full" style={{ background: `var(--stage-${stage})` }} />
      {stageLabel(stage)}
      <span className="font-normal text-muted tabular-nums">{count}</span>
    </h2>
  );
}

function Cards({ stage, onMove, draggable = false }: { stage: Stage; onMove: ViewProps["onMove"]; draggable?: boolean }) {
  const column = useColumn(stage);
  const end = useRef<HTMLDivElement>(null);
  const { hasNextPage, isFetchingNextPage, fetchNextPage } = column;

  // Load the next 30 cards shortly before the end scrolls into view.
  useEffect(() => {
    const mark = end.current;
    if (!mark || !hasNextPage) return;
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry?.isIntersecting && !isFetchingNextPage) void fetchNextPage();
      },
      { rootMargin: "300px" },
    );
    observer.observe(mark);
    return () => observer.disconnect();
  }, [hasNextPage, isFetchingNextPage, fetchNextPage]);

  if (column.isPending) return <CardSkeletons />;
  if (column.isError) return <ErrorState error={column.error} onRetry={() => void column.refetch()} />;
  const items = column.data.pages.flatMap((p) => p.items);
  if (items.length === 0) return <p className="px-2 py-3 text-small text-muted">Nothing here yet.</p>;
  return (
    <>
      <ul className="grid gap-2">
        {items.map((item) => (
          <li key={item.id} className="rounded-control border border-line bg-surface p-1 pl-2 [contain-intrinsic-size:auto_6rem] [content-visibility:auto]">
            {draggable ? (
              <DraggableCard application={item} onMove={onMove} />
            ) : (
              <CardBody application={item} onMove={(to) => onMove(item, to)} />
            )}
          </li>
        ))}
      </ul>
      <div ref={end} />
      {isFetchingNextPage && <CardSkeletons count={1} />}
    </>
  );
}

function DraggableCard({ application, onMove }: { application: Application; onMove: ViewProps["onMove"] }) {
  const { attributes, listeners, setNodeRef, setActivatorNodeRef, isDragging } = useDraggable({
    id: application.id,
    data: { application },
  });
  return (
    <div ref={setNodeRef} className={isDragging ? "opacity-40" : ""}>
      <CardBody
        application={application}
        onMove={(to) => onMove(application, to)}
        handle={
          <button
            type="button"
            ref={setActivatorNodeRef}
            {...attributes}
            {...listeners}
            aria-label={`Drag ${application.title}`}
            className="-ml-2 grid min-h-11 w-6 shrink-0 cursor-grab touch-none place-content-center rounded-control text-muted hover:text-ink"
          >
            <GripVertical aria-hidden className="size-4" />
          </button>
        }
      />
    </div>
  );
}

function OneStage({ counts, onMove }: ViewProps) {
  const [stage, setStage] = useState<Stage>(() => STAGES.find((s) => counts[s.id])?.id ?? "saved");
  return (
    <>
      <div role="group" aria-label="Stage" className="-mx-4 flex overflow-x-auto border-b border-line px-4">
        {STAGES.map((s) => (
          <button
            key={s.id}
            type="button"
            aria-pressed={s.id === stage}
            onClick={() => setStage(s.id)}
            className="min-h-11 shrink-0 border-b-2 border-transparent px-3 text-small text-muted aria-pressed:border-accent aria-pressed:font-medium aria-pressed:text-ink"
          >
            {s.label} <span className="tabular-nums">{counts[s.id] ?? 0}</span>
          </button>
        ))}
      </div>
      <Cards key={stage} stage={stage} onMove={onMove} />
    </>
  );
}

function CardSkeletons({ count = 3 }: { count?: number }) {
  return (
    <div className="grid gap-2" role="status">
      <span className="sr-only">Loading</span>
      {Array.from({ length: count }, (_, n) => (
        <Skeleton key={n} className="h-24" />
      ))}
    </div>
  );
}

function BoardSkeleton() {
  return (
    <div className="flex gap-4 overflow-hidden">
      {STAGES.slice(0, 5).map((s) => (
        <div key={s.id} className="w-full shrink-0 md:w-56">
          <Skeleton className="mb-3 h-5 w-24" />
          <CardSkeletons />
        </div>
      ))}
    </div>
  );
}
