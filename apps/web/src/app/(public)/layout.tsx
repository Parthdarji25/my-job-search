import Link from "next/link";
import type { ReactNode } from "react";

import { Wordmark } from "@/components/wordmark";
import { APP_NAME } from "@/lib/config";

import { AccountLink } from "./account-link";

const link = "inline-flex min-h-11 items-center px-2 text-small font-medium hover:underline";

/** Pages that need no login. Each group below adds its own main part, so a footer can stand outside it. */
export default function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <a href="#content" className="sr-only z-50 bg-raised p-3 focus:not-sr-only focus:fixed">
        Skip to content
      </a>
      <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-line bg-canvas px-4 md:px-6">
        <Link href="/" aria-label={`${APP_NAME} start page`} className="flex min-h-11 items-center">
          <Wordmark />
        </Link>
        <nav aria-label="Main" className="flex items-center gap-2">
          <Link href="/jobs" className={link}>
            Jobs
          </Link>
          <AccountLink />
        </nav>
      </header>
      {children}
    </div>
  );
}
