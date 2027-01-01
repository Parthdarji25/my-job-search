import type { Metadata } from "next";

import { Wordmark } from "@/components/wordmark";

import { SignIn } from "./sign-in";

export const metadata: Metadata = { title: "Sign in" };

/** Only paths inside this site are followed after signing in. */
const safeNext = (value: string | undefined) => (value && /^\/(?![/\\])/.test(value) ? value : "/board");

export default async function Page({ searchParams }: { searchParams: Promise<{ next?: string; error?: string }> }) {
  const { next, error } = await searchParams;
  return (
    <main className="mx-auto grid min-h-dvh max-w-sm content-center gap-6 px-4 py-12">
      <Wordmark />
      <SignIn next={safeNext(typeof next === "string" ? next : undefined)} error={typeof error === "string" ? error : ""} />
    </main>
  );
}
