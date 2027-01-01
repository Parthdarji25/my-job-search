import type { Metadata } from "next";

import { Import } from "./import";

export const metadata: Metadata = { title: "Import" };

export default function Page() {
  return <Import />;
}
