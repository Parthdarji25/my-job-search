import { expect, it } from "vitest";

import { ApiError } from "./api";
import { each } from "./use-action";

it("keeps what worked when one of several changes fails", async () => {
  const result = await each([1, 2, 3], async (n) => {
    if (n === 2) throw new ApiError("version_conflict", "It changed.");
    return n * 10;
  });
  expect(result).toEqual({ done: [10, 30], failed: 1, reason: "It changed." });
});
