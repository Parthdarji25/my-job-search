"use client";

import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { Dialog } from "radix-ui";
import { useEffect, useId, useState } from "react";

import { api } from "@/lib/api";
import { PLACES } from "@/lib/places";
import { stageLabel } from "@/lib/stages";

interface Option {
  id: string;
  label: string;
  detail?: string;
  run: () => void;
}

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onAdd: () => void;
  onEmail: () => void;
  onHelp: () => void;
}

export function CommandMenu({ open, onOpenChange, ...actions }: Props) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-scrim" />
        <Dialog.Content aria-describedby={undefined} className="fixed top-[12dvh] left-1/2 z-50 w-[36rem] max-w-[calc(100vw-2rem)] -translate-x-1/2 overflow-hidden rounded-dialog bg-raised shadow-float">
          <Dialog.Title className="sr-only">Go to or search</Dialog.Title>
          <Search {...actions} close={() => onOpenChange(false)} />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function Search({ onAdd, onEmail, onHelp, close }: Omit<Props, "open" | "onOpenChange"> & { close: () => void }) {
  const router = useRouter();
  const listId = useId();
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 200);
    return () => clearTimeout(timer);
  }, [text]);
  const found = useQuery({
    queryKey: ["applications", "find", query],
    enabled: query.length > 1,
    queryFn: async () => (await api.GET("/api/applications", { params: { query: { q: query, limit: 8 } } })).data!.items,
  });
  const word = text.trim().toLowerCase();
  const failed = word.length > 1 && found.isError;
  const options: Option[] = [
    { id: "add", label: "Add a job", detail: "N", run: onAdd },
    { id: "email", label: "Paste an email from a recruiter", run: onEmail },
    ...PLACES.map((p) => ({ id: p.href, label: p.label, run: () => router.push(p.href) })),
    { id: "practice", label: "Practice questions", run: () => router.push("/questions/practice") },
    { id: "import", label: "Import a spreadsheet", run: () => router.push("/import") },
    { id: "resumes", label: "Resumes", run: () => router.push("/settings#resumes") },
    { id: "help", label: "Keyboard shortcuts", detail: "?", run: onHelp },
  ]
    .filter((o) => o.label.toLowerCase().includes(word))
    .concat(
      word.length > 1
        ? (found.data ?? []).map((a) => ({
            id: a.id,
            label: `${a.title}, ${a.company}`,
            detail: stageLabel(a.stage),
            run: () => router.push(`/applications/${a.id}`),
          }))
        : [],
    );
  const index = Math.min(active, options.length - 1);
  const choose = (option: Option | undefined) => {
    if (!option) return;
    close();
    option.run();
  };
  return (
    <>
      <input
        role="combobox"
        aria-expanded
        aria-controls={listId}
        aria-activedescendant={options[index] ? `${listId}-${index}` : undefined}
        aria-label="Go to a page or find an application"
        placeholder="Go to a page or find an application"
        className="min-h-12 w-full border-b border-line bg-transparent px-4 text-body outline-none placeholder:text-muted"
        value={text}
        maxLength={200}
        onChange={(e) => {
          setText(e.target.value);
          setActive(0);
        }}
        onKeyDown={(event) => {
          const step = event.key === "ArrowDown" ? 1 : event.key === "ArrowUp" ? -1 : 0;
          if (step) {
            event.preventDefault();
            setActive((index + step + options.length) % options.length);
          } else if (event.key === "Enter") {
            event.preventDefault();
            choose(options[index]);
          }
        }}
      />
      <ul id={listId} role="listbox" aria-label="Results" className="max-h-[50dvh] overflow-y-auto p-1">
        {options.map((o, n) => (
          <li
            key={o.id}
            id={`${listId}-${n}`}
            role="option"
            aria-selected={n === index}
            ref={n === index ? (el) => el?.scrollIntoView({ block: "nearest" }) : undefined}
            onMouseMove={() => setActive(n)}
            onClick={() => choose(o)}
            className="flex min-h-11 cursor-pointer items-center justify-between gap-3 rounded-control px-3 text-small aria-selected:bg-line lg:min-h-9"
          >
            <span className="truncate">{o.label}</span>
            {o.detail && <span className="shrink-0 text-muted">{o.detail}</span>}
          </li>
        ))}
      </ul>
      <p role="status" className={options.length && !failed ? "sr-only" : "px-4 py-3 text-small text-muted"}>
        {failed ? "Your applications did not load. Please type again in a moment." : options.length ? `${options.length} results` : found.isFetching ? "Searching" : "Nothing found."}
      </p>
    </>
  );
}
