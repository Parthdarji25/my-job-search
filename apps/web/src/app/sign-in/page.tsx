import type { Metadata } from "next";

import { Wordmark } from "@/components/wordmark";
import { safeNext } from "@/lib/next-page";

import { SignIn } from "./sign-in";

export const metadata: Metadata = { title: "Sign in" };

export default async function Page({ searchParams }: { searchParams: Promise<{ next?: string; error?: string }> }) {
  const { next, error } = await searchParams;
  return (
    <main className="mx-auto grid min-h-dvh max-w-sm content-center gap-6 px-4 py-12">
      <Wordmark />
      <SignIn next={safeNext(next)} error={typeof error === "string" ? error : ""} />
    </main>
  );
}
