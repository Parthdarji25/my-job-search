import type { Metadata } from "next";

import { Bank } from "./bank";

export const metadata: Metadata = { title: "Question bank" };

export default function Page() {
  return <Bank />;
}
