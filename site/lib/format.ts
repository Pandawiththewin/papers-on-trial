const MINUS = "\u2212";
export const NONE = "n/a";

/** A number with fixed decimals, a real minus sign, thousands separators, and never "-0.00". */
export function fixed(value: number | null, decimals = 2): string {
  if (value === null) return NONE;
  const size = Math.abs(value).toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  return value < 0 && /[1-9]/.test(size) ? MINUS + size : size;
}

/** 0.0052 -> "0.52%" */
export const percent = (value: number | null, decimals = 2) => (value === null ? NONE : `${fixed(value * 100, decimals)}%`);

/** 197507 -> "July 1975" */
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
export const monthName = (month: number) => `${MONTHS[(month % 100) - 1]} ${Math.floor(month / 100)}`;

/** "2027-02-03" -> "3 February 2027" */
export function dayName(day: string): string {
  const [year, month, date] = day.split("-").map(Number);
  return `${date} ${MONTHS[month - 1]} ${year}`;
}

export function years(first: number | null, last: number | null): string {
  if (first === null || last === null) return "none";
  return first === last ? `${first}` : `${first} to ${last}`;
}

/** "A", "A and B", "A, B and C" */
export const names = (people: string[]) =>
  people.length < 2 ? (people[0] ?? "") : `${people.slice(0, -1).join(", ")} and ${people.at(-1)}`;

/** A paper's title may be missing until its rules are written down. */
export const paperName = (p: { title: string | null; authors: string[]; year: number; journal: string }) =>
  `${p.title ? `${p.title}, ` : ""}${names(p.authors)} (${p.year}), ${p.journal}`;
