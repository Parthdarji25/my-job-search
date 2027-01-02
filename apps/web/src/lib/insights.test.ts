import { describe, expect, it } from "vitest";

import { barsText, daysText, funnelBars, type Insights, outcomeText, share, timeBars, waitingText } from "./insights";

const results = (applied: number, interviews = 0, offers = 0) => ({ applied, answered: interviews, interviews, offers });

describe("insights in words", () => {
  it("says what came of the applications", () => {
    expect(outcomeText(results(5))).toBe("None has led to an interview yet.");
    expect(outcomeText(results(5, 1))).toBe("1 application led to an interview. No offer yet.");
    expect(outcomeText(results(54, 19, 5))).toBe("19 applications led to an interview, and 5 to an offer.");
  });

  it("writes days and shares", () => {
    expect([0, 1, 3.5, 12].map(daysText)).toEqual(["same day", "1 day", "3.5 days", "12 days"]);
    expect([share(0, 0), share(1, 3), share(3, 3)]).toEqual(["0%", "33%", "100%"]);
  });

  it("says who is still waiting, also when nobody knows since when", () => {
    const time = { stage: "applied", measured: 0, median_days: null, waiting: 0, waiting_median_days: null } as const;
    expect(waitingText(time)).toBe("None are there now");
    expect(waitingText({ ...time, waiting: 2 })).toBe("2 there now");
    expect(waitingText({ ...time, waiting: 1, waiting_median_days: 0 })).toBe("1 there now, for less than a day");
    expect(waitingText({ ...time, waiting: 1, waiting_median_days: 1 })).toBe("1 there now, for 1 day");
  });

  it("makes bars with every number in words", () => {
    const found = {
      total: results(4, 1),
      funnel: [{ stage: "saved", count: 1200 }, { stage: "applied", count: 4 }, { stage: "interview", count: 1 }],
      times: [
        { stage: "saved", measured: 1, median_days: 0, waiting: 0, waiting_median_days: null },
        { stage: "applied", measured: 0, median_days: null, waiting: 3, waiting_median_days: 8 },
      ],
    } as unknown as Insights;
    expect(funnelBars(found).map((bar) => bar.details)).toEqual(["Every job you track", "100% of your applications", "25% of your applications"]);
    expect(barsText(funnelBars(found))).toBe(`Saved: ${(1200).toLocaleString()}, Applied: 4, Interview: 1`);
    expect(timeBars(found)).toEqual([
      { name: "Saved", value: 0, text: "same day", details: "From 1 application. None are there now." },
      { name: "Applied", value: 0, text: "no case yet", details: "Nobody moved on yet. 3 there now, for 8 days." },
    ]);
  });
});
