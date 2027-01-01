import { expect, test } from "vitest";

import { readAmount, salaryText, shortAmount, shortSalary } from "./salary";

const pay = { salary_min: "2400000.00", salary_max: "3600000.00", salary_currency: "INR", salary_period: "year" };

test("short salaries use the units of their currency", () => {
  expect(shortSalary(pay)).toBe("₹24L to ₹36L a year");
  expect(shortSalary({ ...pay, salary_min: "150000", salary_max: "192500", salary_currency: "USD" })).toBe("$150K to $192.5K a year");
  expect(shortSalary({ ...pay, salary_min: null, salary_period: null })).toBe("Up to ₹36L");
  expect(shortSalary({ ...pay, salary_max: null, salary_min: "40", salary_currency: "USD", salary_period: "hour" })).toBe("From $40 an hour");
  expect(shortSalary({ ...pay, salary_max: pay.salary_min })).toBe("₹24L a year");
  expect(shortAmount("12500000", "INR")).toBe("₹1.25Cr");
});

test("full salaries are written in the way of their currency, whatever the reader's locale is", () => {
  expect(salaryText(pay)).toBe("₹24,00,000 to ₹36,00,000 a year");
  expect(salaryText({ ...pay, salary_max: null, salary_min: "150000", salary_currency: "USD" })).toBe("From $150,000 a year");
  expect(salaryText({ ...pay, salary_currency: null, salary_period: null })).toBe("2,400,000 to 3,600,000");
});

test("a salary that is not stated stays empty", () => {
  expect(shortSalary({ ...pay, salary_min: null, salary_max: null })).toBeNull();
  expect(shortSalary({ ...pay, salary_currency: null })).toBeNull();
  expect(salaryText({ ...pay, salary_min: null, salary_max: null })).toBeNull();
});

test.each([
  ["2000000", "2000000"],
  ["20,00,000", "2000000"],
  ["20L", "2000000"],
  ["₹ 20 lakh", "2000000"],
  ["Rs. 20 lakhs", "2000000"],
  ["12.5 LPA", "1250000"],
  ["1.2 cr", "12000000"],
  ["$150k", "150000"],
  ["150 000", "150000"],
  ["0.5m", "500000"],
])("the amount %s is read as %s", (typed, amount) => {
  expect(readAmount(typed)).toBe(amount);
});

test.each(["", "0", "a lot", "20 dollars", "-5", "1.2.3", "99999999999999"])("%j is not an amount", (typed) => {
  expect(readAmount(typed)).toBe("");
});
