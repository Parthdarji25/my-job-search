import { expect, test } from "vitest";

import { salaryText, shortSalary } from "./salary";

const pay = { salary_min: "2400000.00", salary_max: "3600000.00", salary_currency: "INR", salary_period: "year" };

test("short salaries use the units of their currency", () => {
  expect(shortSalary(pay)).toBe("₹24L to ₹36L a year");
  expect(shortSalary({ ...pay, salary_min: "150000", salary_max: "192500", salary_currency: "USD" })).toBe("$150K to $192.5K a year");
  expect(shortSalary({ ...pay, salary_min: null, salary_period: null })).toBe("Up to ₹36L");
  expect(shortSalary({ ...pay, salary_max: null, salary_min: "40", salary_currency: "USD", salary_period: "hour" })).toBe("From $40 an hour");
  expect(shortSalary({ ...pay, salary_max: pay.salary_min })).toBe("₹24L a year");
});

test("full salaries are written in the way of their currency, whatever the reader's locale is", () => {
  expect(salaryText(pay)).toBe("INR 24,00,000 to 36,00,000 per year");
  expect(salaryText({ ...pay, salary_max: null, salary_min: "150000", salary_currency: "USD" })).toBe("USD From 150,000 per year");
});

test("a salary that is not stated stays empty", () => {
  expect(shortSalary({ ...pay, salary_min: null, salary_max: null })).toBeNull();
  expect(shortSalary({ ...pay, salary_currency: null })).toBeNull();
  expect(salaryText({ ...pay, salary_min: null, salary_max: null })).toBeNull();
});
