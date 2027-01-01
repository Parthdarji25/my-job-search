import Link from "next/link";

import { APP_NAME } from "@/lib/config";

const LINKS = [
  ["/jobs", "Jobs"],
  ["/credits", "Job sources"],
  ["/privacy", "Privacy"],
  ["/terms", "Terms"],
] as const;

export function Footer() {
  return (
    <footer className="flex flex-wrap items-center justify-between gap-x-6 border-t border-line px-4 py-4 text-small text-muted md:px-6">
      <p>{APP_NAME}, a non-commercial project</p>
      <nav aria-label="More pages" className="flex flex-wrap gap-x-5">
        {LINKS.map(([href, label]) => (
          <Link key={href} href={href} className="inline-flex min-h-11 items-center hover:text-ink hover:underline">
            {label}
          </Link>
        ))}
      </nav>
    </footer>
  );
}
