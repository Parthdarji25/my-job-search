"use client";

import Link from "next/link";

import { buttonStyles } from "@/components/ui/button";
import { useSignedIn } from "@/lib/user";

/** Says "Sign in" until we know that somebody is. */
export function AccountLink() {
  const signedIn = useSignedIn();
  return (
    <Link href={signedIn ? "/home" : "/sign-in"} className={buttonStyles({ look: "plain" })}>
      {signedIn ? "Open tracker" : "Sign in"}
    </Link>
  );
}
