"use client";

import { Ellipsis, LogOut, PanelLeft, Plus, Search } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";

import { APP_NAME } from "@/lib/config";
import { BAR, isHere, PLACES } from "@/lib/places";
import { signOut } from "@/lib/session";
import { undoLatest } from "@/lib/toast";
import { useMe } from "@/lib/user";

import { AddApplication } from "./add-application";
import { AddJobContext } from "./add-context";
import { EmailDialog } from "./ai/email";
import { CommandMenu } from "./command-menu";
import { Button } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { ErrorState, WakingNotice } from "./ui/states";
import { Mark, Wordmark } from "./wordmark";

const SHORTCUTS = [
  ["N", "Add a job"],
  ["Ctrl or Cmd, then K", "Go to a page or find an application"],
  ["Ctrl or Cmd, then Enter", "Save the open form"],
  ["Ctrl or Cmd, then Z", "Undo the last move or delete while its message shows"],
  ["G, then H", "Home"],
  ["G, then J", "Jobs for you"],
  ["G, then B", "Board"],
  ["G, then A", "Applied jobs"],
  ["G, then Q", "Question bank"],
  ["G, then I", "Insights"],
  ["G, then S", "Assistant"],
  ["Space and arrows", "Move a card: focus its handle on the board first"],
  ["?", "Show this list"],
];
const JUMPS: Record<string, string> = { h: "/home", j: "/matches", b: "/board", a: "/applied", q: "/questions", i: "/insights", s: "/assistant" };

const typing = (target: EventTarget | null) =>
  target instanceof HTMLElement && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));

/** Lists and checkboxes have no undo of their own, unlike text. */
const typingText = (target: EventTarget | null) => typing(target) && !(target as HTMLElement).matches("select, [type=checkbox]");

const COLLAPSED = "jobpilot:sidebar";
type Open = "add" | "command" | "help" | "email" | null;

export function Shell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const me = useMe();
  const [open, setOpen] = useState<Open>(null);
  const [collapsed, setCollapsed] = useState(false);
  useEffect(() => setCollapsed(localStorage.getItem(COLLAPSED) === "1"), []);

  useEffect(() => {
    let jump = 0;
    const onKey = (event: KeyboardEvent) => {
      const key = event.key.toLowerCase();
      if (key === "k" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        setOpen("command");
        return;
      }
      if (key === "z" && (event.ctrlKey || event.metaKey) && !event.shiftKey && !typingText(event.target)) {
        if (undoLatest()) event.preventDefault();
        return;
      }
      if (event.ctrlKey || event.metaKey || event.altKey || typing(event.target)) return;
      if (document.querySelector("[role=dialog],[role=menu]")) return;
      const place = JUMPS[key];
      if (place && Date.now() - jump < 1000) {
        jump = 0;
        router.push(place);
      } else if (key === "g") jump = Date.now();
      else if (key === "n" || key === "?") {
        event.preventDefault();
        setOpen(key === "n" ? "add" : "help");
      }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [router]);

  const close = (is: boolean) => !is && setOpen(null);
  // Below 1024px the sidebar always shows icons only.
  const words = collapsed ? "sr-only" : "sr-only lg:not-sr-only";
  const item = `flex min-h-11 items-center gap-3 rounded-control px-3 text-small text-muted hover:bg-line/60 hover:text-ink aria-[current]:bg-line/70 aria-[current]:font-medium aria-[current]:text-ink lg:min-h-9`;
  const tab = "grid min-h-14 flex-1 place-content-center justify-items-center gap-1 text-tiny text-muted aria-[current]:font-medium aria-[current]:text-accent";
  const [home, jobs, board] = BAR.map((href) => PLACES.find((p) => p.href === href)!);
  // A single application or job has its own action bar in this place on phones.
  const ownBar = /^\/(applications|matches)\/./.test(path);

  return (
    <AddJobContext value={() => setOpen("add")}>
      <div className="flex min-h-dvh">
        <a href="#content" className="sr-only z-50 bg-raised p-3 focus:not-sr-only focus:fixed">
          Skip to content
        </a>
        <aside className={`sticky top-0 hidden h-dvh w-16 shrink-0 flex-col gap-1 border-r border-line p-3 md:flex print:hidden ${collapsed ? "" : "lg:w-52"}`}>
          <Link href="/home" aria-label={`${APP_NAME} home`} className="mb-3 flex min-h-11 items-center px-2 lg:min-h-9">
            <span className={collapsed ? "" : "lg:hidden"}>
              <Mark />
            </span>
            {!collapsed && (
              <span className="hidden lg:block">
                <Wordmark />
              </span>
            )}
          </Link>
          <Button look="main" disabled={!me.data} onClick={() => setOpen("add")} className="px-0 disabled:cursor-progress disabled:opacity-100" aria-keyshortcuts="N" title="Add a job (N)">
            <Plus aria-hidden />
            <span className={words}>Add</span>
          </Button>
          <button type="button" className={`${item} mb-2`} onClick={() => setOpen("command")} aria-keyshortcuts="Control+K Meta+K" title="Search (Ctrl K)">
            <Search aria-hidden className="size-4 shrink-0" />
            <span className={words}>Search</span>
          </button>
          <nav aria-label="Main" className="grid gap-1">
            {PLACES.map(({ href, label, icon: Icon }) => (
              <Link key={href} href={href} title={label} aria-current={isHere(path, href) ? "page" : undefined} className={item}>
                <Icon aria-hidden className="size-4 shrink-0" />
                <span className={words}>{label}</span>
              </Link>
            ))}
          </nav>
          <button
            type="button"
            className={`${item} mt-auto max-lg:hidden`}
            title={collapsed ? "Show menu names" : "Hide menu names"}
            onClick={() => {
              setCollapsed(!collapsed);
              localStorage.setItem(COLLAPSED, collapsed ? "" : "1");
            }}
          >
            <PanelLeft aria-hidden className="size-4 shrink-0" />
            <span className={collapsed ? "sr-only" : ""}>{collapsed ? "Expand menu" : "Collapse menu"}</span>
          </button>
          <button type="button" className={`${item} max-lg:mt-auto`} title="Sign out" onClick={() => void signOut()}>
            <LogOut aria-hidden className="size-4 shrink-0" />
            <span className={words}>Sign out</span>
          </button>
        </aside>
        <div className="flex min-w-0 flex-1 flex-col">
          <WakingNotice query={me} />
          <main id="content" tabIndex={-1} className="min-w-0 flex-1 pb-[calc(5rem+env(safe-area-inset-bottom))] outline-none md:pb-0">
            {me.isError ? (
              <div className="px-4 md:px-6">
                <ErrorState heading="h1" error={me.error} onRetry={() => void me.refetch()} />
              </div>
            ) : (
              children
            )}
          </main>
        </div>
        {/* region: bottom-bar */}
        <nav
          aria-label="Main"
          className={`fixed inset-x-0 bottom-0 z-30 flex border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:hidden print:hidden ${ownBar ? "hidden" : ""}`}
        >
          <Tab place={home!} path={path} className={tab} />
          <Tab place={jobs!} path={path} className={tab} />
          <button type="button" disabled={!me.data} onClick={() => setOpen("add")} className={tab}>
            <Plus aria-hidden className="size-5" />
            Add
          </button>
          <Tab place={board!} path={path} className={tab} />
          <Link href="/more" aria-current={!BAR.some((href) => isHere(path, href)) ? "page" : undefined} className={tab}>
            <Ellipsis aria-hidden className="size-5" />
            More
          </Link>
        </nav>
        {/* endregion: bottom-bar */}
        {me.data && <AddApplication open={open === "add"} onOpenChange={close} userId={me.data.id} />}
        <CommandMenu open={open === "command"} onOpenChange={close} onAdd={() => setOpen("add")} onEmail={() => setOpen("email")} onHelp={() => setOpen("help")} />
        <EmailDialog open={open === "email"} onOpenChange={close} />
        <Dialog open={open === "help"} onOpenChange={close} title="Keyboard shortcuts">
          <dl className="grid px-4 pb-4 md:px-6 md:pb-6">
            {SHORTCUTS.map(([keys, what]) => (
              <div key={keys} className="flex justify-between gap-4 border-b border-line py-2 text-small last:border-0">
                <dt className="font-medium">{keys}</dt>
                <dd className="text-right text-muted">{what}</dd>
              </div>
            ))}
          </dl>
        </Dialog>
      </div>
    </AddJobContext>
  );
}

function Tab({ place: { href, label, icon: Icon }, path, className }: { place: (typeof PLACES)[number]; path: string; className: string }) {
  return (
    <Link href={href} aria-current={isHere(path, href) ? "page" : undefined} className={className}>
      <Icon aria-hidden className="size-5" />
      {label}
    </Link>
  );
}
