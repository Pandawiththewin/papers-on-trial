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
export const monthName = (month: number) =>
  `${["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][(month % 100) - 1]} ${Math.floor(month / 100)}`;

export function years(first: number | null, last: number | null): string {
  if (first === null || last === null) return "none";
  return first === last ? `${first}` : `${first} to ${last}`;
}

/** "A", "A and B", "A, B and C" */
export const names = (people: string[]) =>
  people.length < 2 ? (people[0] ?? "") : `${people.slice(0, -1).join(", ")} and ${people.at(-1)}`;
