interface Salary {
  salary_min: string | null;
  salary_max: string | null;
  salary_currency: string | null;
  salary_period: string | null;
}

/** Indian readers count in lakh and crore. The reader's own locale is not used: the server cannot know it, and its text must match the browser's. */
const localeOf = (currency: string | null) => (currency === "INR" ? "en-IN" : "en");

/** The stated salary in its own currency, or null. Nothing is converted or guessed. */
export function salaryText({ salary_min: low, salary_max: high, salary_currency: currency, salary_period: period }: Salary): string | null {
  const amount = (n: string | null) => (n ? Number(n).toLocaleString(localeOf(currency), { maximumFractionDigits: 2 }) : null);
  const range = low && high ? `${amount(low)} to ${amount(high)}` : low ? `From ${amount(low)}` : high ? `Up to ${amount(high)}` : null;
  return range === null ? null : `${currency ?? ""} ${range}${period ? ` per ${period}` : ""}`.trim();
}

/** A short form for lists: ₹24L to ₹36L a year, or $150K to $190K a year. */
export function shortSalary({ salary_min: low, salary_max: high, salary_currency: currency, salary_period: period }: Salary): string | null {
  if (!currency || (!low && !high)) return null;
  const format = new Intl.NumberFormat(localeOf(currency), { style: "currency", currency, notation: "compact", minimumFractionDigits: 0, maximumFractionDigits: 1 });
  const amount = (n: string) => format.format(Number(n));
  const range = low && high && low !== high ? `${amount(low)} to ${amount(high)}` : high && !low ? `Up to ${amount(high)}` : `${low === high ? "" : "From "}${amount(low!)}`;
  return period ? `${range} ${period === "hour" ? "an" : "a"} ${period}` : range;
}
