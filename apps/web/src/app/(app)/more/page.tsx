"use client";

import { LogOut } from "lucide-react";
import Link from "next/link";

import { Page } from "@/components/page";
import { PLACES } from "@/lib/places";
import { signOut } from "@/lib/session";

const row = "flex min-h-12 w-full items-center gap-3 border-b border-line text-left";

export default function More() {
  return (
    <Page title="More">
      <nav aria-label="More places">
        {PLACES.filter((p) => !["/home", "/board"].includes(p.href)).map(({ href, label, icon: Icon }) => (
          <Link key={href} href={href} className={row}>
            <Icon aria-hidden className="size-5 text-muted" />
            {label}
          </Link>
        ))}
        <button type="button" className={row} onClick={() => void signOut()}>
          <LogOut aria-hidden className="size-5 text-muted" />
          Sign out
        </button>
      </nav>
    </Page>
  );
}
