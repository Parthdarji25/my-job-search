import type { Metadata } from "next";
import Link from "next/link";

import { Button, buttonStyles } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";

export const metadata: Metadata = { alternates: { canonical: "/" } };

/** A real screen of the app with the fictional demo data: the phone layout on phones, and dark when the reader prefers it. */
function Screen({ name, alt, first }: { name: string; alt: string; first?: boolean }) {
  const phone = "(width < 48rem)";
  const dark = "(prefers-color-scheme: dark)";
  return (
    <picture>
      <source media={`${phone} and ${dark}`} srcSet={`/product/${name}-phone-dark.webp`} width={375} height={812} />
      <source media={phone} srcSet={`/product/${name}-phone-light.webp`} width={375} height={812} />
      <source media={dark} srcSet={`/product/${name}-wide-dark.webp`} width={1440} height={900} />
      <img
        src={`/product/${name}-wide-light.webp`}
        width={1440}
        height={900}
        alt={alt}
        loading={first ? "eager" : "lazy"}
        fetchPriority={first ? "high" : undefined}
        className={`h-auto w-full rounded-dialog border border-line max-md:mx-auto max-md:max-w-72 ${first ? "md:max-lg:aspect-2/1 md:max-lg:object-cover md:max-lg:object-top" : ""}`}
      />
    </picture>
  );
}

const PARTS = [
  {
    name: "matches",
    title: "Find jobs that fit, and see why",
    text: "New jobs arrive every six hours from company career pages and open job boards. Each one shows which of its skills you have and which are missing. Save it with one click.",
    alt: "A list of jobs with match scores, and one job opened beside it",
  },
  {
    name: "tailored",
    title: "Fit your resume to the job",
    text: "AI suggests changes to your resume and a cover letter, from facts that you wrote. You see every change beside the old line and keep only what is true.",
    alt: "Suggested resume lines beside the old ones, each with a box to choose it",
  },
  {
    name: "interview",
    title: "Remember what they asked",
    text: "Write down the questions after each round. The next time you interview, practice the ones that went badly.",
    alt: "The questions asked in one interview, with topics and how each answer went",
  },
  {
    name: "home",
    title: "Know what to do today",
    text: "Follow-ups that are due, interviews this week and applications that went quiet, on one page. Add your reminders to any calendar with a private link.",
    alt: "The start page with reminders, upcoming interviews and quiet applications",
  },
];

export default function Page() {
  return (
    <div className="mx-auto grid max-w-6xl grid-cols-[minmax(0,1fr)] gap-12 px-4 py-10 md:px-6 lg:gap-16 lg:py-16">
      <section className="grid gap-8">
        <div className="grid max-w-2xl gap-4">
          <h1 className="text-title font-semibold text-balance">Your whole job search on one board</h1>
          <p>
            Find open jobs, track every application from saved to offer, and keep the questions you were asked. Add a job you already applied to in under 30 seconds.
          </p>
          <div className="flex flex-wrap gap-2">
            <Link href="/home" className={buttonStyles({ look: "main" })}>
              Start tracking
            </Link>
            <Link href="/jobs" className={buttonStyles({ look: "plain" })}>
              Browse jobs without an account
            </Link>
          </div>
        </div>
        <Screen first name="board" alt="The board with applications in columns from Saved to Offer" />
      </section>
      {PARTS.map((part) => (
        <section key={part.name} className="grid items-start gap-6 border-t border-line pt-8 lg:grid-cols-[18rem_minmax(0,1fr)] lg:gap-10">
          <div className="grid gap-2">
            <h2 className="text-heading font-semibold">{part.title}</h2>
            <p className="text-muted">{part.text}</p>
          </div>
          <Screen name={part.name} alt={part.alt} />
        </section>
      ))}
      <section className="grid gap-4 border-t border-line pt-8 lg:grid-cols-[18rem_minmax(0,1fr)] lg:gap-10">
        <h2 className="text-heading font-semibold">What it never does</h2>
        <ul className="grid max-w-prose gap-2">
          <li>It never applies for you or signs in to other sites.</li>
          <li>Its AI never changes anything without your approval.</li>
          <li>It never reads job sites that do not offer a public feed.</li>
          <li>It never shows your applications or notes to anyone else.</li>
          <li>It never holds on to your data: export or delete all of it in Settings.</li>
        </ul>
      </section>
      <section className="grid gap-4 border-t border-line pt-8 lg:grid-cols-[18rem_minmax(0,1fr)] lg:gap-10">
        <h2 className="text-heading font-semibold">Look for a job now</h2>
        <form action="/jobs" className="grid max-w-xl items-end gap-3 sm:grid-cols-[1fr_1fr_auto]">
          <TextField label="Job, skill or company" name="q" type="search" maxLength={200} />
          <TextField label="Place" name="location" type="search" maxLength={120} placeholder="City or country" />
          <Button type="submit">Search</Button>
        </form>
      </section>
    </div>
  );
}
