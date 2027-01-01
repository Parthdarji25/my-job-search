"use client";

import { KanbanSquare, LogOut, Plus } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useEffect, useState } from "react";

import { api } from "@/lib/api";
import { clearDrafts } from "@/lib/drafts";
import { toast } from "@/lib/toast";
import { useMe } from "@/lib/user";

import { AddApplication } from "./add-application";
import { Button } from "./ui/button";
import { ErrorState, WakingNotice } from "./ui/states";
import { Mark, Wordmark } from "./wordmark";

const PLACES = [{ href: "/board", label: "Board", icon: KanbanSquare }];

const typing = (target: EventTarget | null) =>
  target instanceof HTMLElement && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName));

async function signOut() {
  try {
    await api.POST("/api/auth/sign-out");
  } catch {
    toast("We could not sign you out. Check your connection and try again.", { tone: "error" });
    return;
  }
  clearDrafts();
  location.assign("/sign-in");
}

export function Shell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const me = useMe();
  const [adding, setAdding] = useState(false);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const plain = !event.ctrlKey && !event.metaKey && !event.altKey;
      if (event.key.toLowerCase() === "n" && plain && !typing(event.target) && !document.querySelector("[role=dialog]")) {
        event.preventDefault();
        setAdding(true);
      }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="flex min-h-dvh">
      <a href="#content" className="sr-only z-50 bg-raised p-3 focus:not-sr-only focus:fixed">
        Skip to content
      </a>
      <aside className="sticky top-0 hidden h-dvh w-16 shrink-0 flex-col gap-1 border-r border-line p-3 md:flex lg:w-52">
        <Link href="/board" aria-label="Board" className="mb-3 flex min-h-11 items-center px-2 lg:min-h-9">
          <span className="lg:hidden">
            <Mark />
          </span>
          <span className="hidden lg:block">
            <Wordmark />
          </span>
        </Link>
        <Button look="main" onClick={() => setAdding(true)} className="mb-3 px-0" aria-keyshortcuts="N">
          <Plus aria-hidden />
          <span className="sr-only lg:not-sr-only">Add</span>
        </Button>
        <nav aria-label="Main" className="grid gap-1">
          {PLACES.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={path === href ? "page" : undefined}
              className="flex min-h-11 items-center gap-3 rounded-control px-3 text-small text-muted hover:bg-line/60 hover:text-ink aria-[current]:bg-line/70 aria-[current]:font-medium aria-[current]:text-ink lg:min-h-9"
            >
              <Icon aria-hidden className="size-4 shrink-0" />
              <span className="sr-only lg:not-sr-only">{label}</span>
            </Link>
          ))}
        </nav>
        <Button look="quiet" className="mt-auto justify-start px-3 text-muted" onClick={() => void signOut()}>
          <LogOut aria-hidden />
          <span className="sr-only lg:not-sr-only">Sign out</span>
        </Button>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <WakingNotice failures={me.failureCount} error={me.failureReason} />
        <main id="content" tabIndex={-1} className="min-w-0 flex-1 pb-[calc(5rem+env(safe-area-inset-bottom))] outline-none md:pb-0">
          {me.isError ? (
            <div className="px-4 md:px-6">
              <ErrorState error={me.error} onRetry={() => void me.refetch()} />
            </div>
          ) : (
            children
          )}
        </main>
      </div>
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-30 flex justify-around border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        {PLACES.map(({ href, label, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            aria-current={path === href ? "page" : undefined}
            className="grid min-h-14 min-w-16 place-content-center justify-items-center gap-1 text-tiny text-muted aria-[current]:font-medium aria-[current]:text-accent"
          >
            <Icon aria-hidden className="size-5" />
            {label}
          </Link>
        ))}
        <button
          type="button"
          onClick={() => setAdding(true)}
          className="grid min-h-14 min-w-16 place-content-center justify-items-center gap-1 text-tiny text-muted"
        >
          <Plus aria-hidden className="size-5" />
          Add
        </button>
        <button
          type="button"
          onClick={() => void signOut()}
          className="grid min-h-14 min-w-16 place-content-center justify-items-center gap-1 text-tiny text-muted"
        >
          <LogOut aria-hidden className="size-5" />
          Sign out
        </button>
      </nav>
      {me.data && <AddApplication open={adding} onOpenChange={setAdding} userId={me.data.id} />}
    </div>
  );
}
