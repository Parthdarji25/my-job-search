import { expect, it } from "vitest";

import { safeNext } from "./next-page";

it("keeps a page of this site with its filters", () => {
  expect(safeNext("/table?stage=applied#top")).toBe("/table?stage=applied#top");
});

it.each(["//evil.example", "/\\evil.example", "/\t/evil.example", "/\n/evil.example", "/.//evil.example", "https://evil.example", "javascript:alert(1)", "", undefined, ["/a", "/b"]])(
  "does not leave this site for %j",
  (value) => expect(safeNext(value)).toBe("/home"),
);
