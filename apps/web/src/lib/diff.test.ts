import { describe, expect, it } from "vitest";

import { diffWords } from "./diff";

const side = (before: string, after: string, kind: "removed" | "added") =>
  diffWords(before, after)
    .filter((p) => p.kind === kind)
    .map((p) => p.text.trim());

describe("diffWords", () => {
  it("marks only the words that changed", () => {
    const before = "Built a payment API in Python";
    const after = "Built and ran a payment API in Python and FastAPI";
    expect(side(before, after, "removed")).toEqual([]);
    expect(side(before, after, "added")).toEqual(["and ran", "and FastAPI"]);
  });

  it("gives back both wordings", () => {
    const before = "Led  a team of 3, built reports";
    const after = "Built reports for a team of 3";
    const pieces = diffWords(before, after);
    const text = (kind: string) => pieces.filter((p) => p.kind === "same" || p.kind === kind).map((p) => p.text.trim()).join(" ");
    expect(text("added")).toBe(after);
    expect(text("removed").replace(/\s+/g, " ")).toBe("Led a team of 3, built reports");
  });

  it("handles empty and equal lines", () => {
    expect(diffWords("", "New line")).toEqual([{ kind: "added", text: "New line" }]);
    expect(diffWords("Same line", "Same line")).toEqual([{ kind: "same", text: "Same line" }]);
    expect(diffWords("", "")).toEqual([]);
  });
});
