interface Salary {
  salary_min: string | null;
  salary_max: string | null;
  salary_currency: string | null;
  salary_period: string | null;
}

/** Indian readers count in lakh and crore. The reader's own locale is not used: the server cannot know it, and its text must match the browser's. */
const localeOf = (currency: string | null) => (currency === "INR" ? "en-IN" : "en");

/** The stated salary in its own currency, or null. Nothing is converted or guessed. */
function write(pay: Salary, style: Intl.NumberFormatOptions): string | null {
  const { salary_min: low, salary_max: high, salary_currency: currency, salary_period: period } = pay;
  const format = new Intl.NumberFormat(localeOf(currency), { ...(currency && { style: "currency", currency }), minimumFractionDigits: 0, maximumFractionDigits: 2, ...style });
  const amount = (n: string) => format.format(Number(n));
  let text;
  if (low && high) text = low === high ? amount(low) : `${amount(low)} to ${amount(high)}`;
  else if (low) text = `From ${amount(low)}`;
  else if (high) text = `Up to ${amount(high)}`;
  else return null;
  return period ? `${text} ${period === "hour" ? "an" : "a"} ${period}` : text;
}

/** Every digit, for a job the user tracks: ₹24,00,000 to ₹36,00,000 a year. */
export const salaryText = (pay: Salary) => write(pay, {});

/** The short form for listings: ₹24L to ₹36L a year, or $150K to $192.5K a year. */
export const shortSalary = (pay: Salary) => (pay.salary_currency ? write(pay, { notation: "compact" }) : null);

/** One amount in the short form, such as ₹24L. */
export const shortAmount = (amount: string, currency: string) =>
  shortSalary({ salary_min: amount, salary_max: amount, salary_currency: currency, salary_period: null })!;

const LAKH = 100_000;
const CRORE = 100 * LAKH;
const UNITS: Record<string, number> = { "": 1, k: 1000, m: 1_000_000, l: LAKH, lac: LAKH, lakh: LAKH, lakhs: LAKH, lpa: LAKH, cr: CRORE, crore: CRORE, crores: CRORE };

/** Reads an amount the way people type it: 2000000, 20,00,000, 20L, 1.2 cr or $150k. Empty when it is none of these. */
export function readAmount(text: string): string {
  const [, number, unit] = text.trim().toLowerCase().match(/^(?:[₹$€£]|rs\.?|[a-z]{3})?\s*(\d[\d,\s]*(?:\.\d+)?)\s*([a-z]*)$/) ?? [];
  if (number === undefined || unit === undefined || !Object.hasOwn(UNITS, unit)) return "";
  const amount = Math.round(Number(number.replace(/[,\s]/g, "")) * UNITS[unit]!);
  return amount > 0 && amount < 1e12 ? String(amount) : "";
}
