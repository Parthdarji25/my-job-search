import { describe, expect, it } from "vitest";

import { daysSince, fromLocalInput, today, toLocalInput, whenText } from "./dates";

const now = new Date(2026, 10, 3, 23, 30);

describe("dates", () => {
  it("uses the reader's calendar day, not UTC", () => {
    expect(today(new Date(2026, 0, 5, 0, 10))).toBe("2026-01-05");
    expect(whenText(new Date(2026, 10, 4, 0, 30).toISOString(), now)).toBe("tomorrow");
    expect(whenText(new Date(2026, 10, 3, 1).toISOString(), now)).toBe("today");
    expect(whenText(new Date(2026, 10, 1, 1).toISOString(), now)).toBe("2 days ago");
  });
  it("never counts below zero days", () => {
    expect(daysSince(new Date(2026, 10, 4).toISOString(), now.getTime())).toBe(0);
  });
  it("keeps the same instant through a date and time field", () => {
    const instant = new Date(2026, 2, 8, 14, 5).toISOString();
    expect(fromLocalInput(toLocalInput(instant))).toBe(instant);
    expect(fromLocalInput("")).toBeNull();
  });
});
