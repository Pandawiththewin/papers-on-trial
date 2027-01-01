import { addMonths } from "./contract.ts";

/**
 * The running total of monthly returns: each month is added, nothing is compounded.
 * A constant average return draws a straight line, so a fading effect shows as a bend,
 * and a month worse than -100% cannot break the scale.
 */
export function runningTotal(returns: number[]): number[] {
  let total = 0;
  return returns.map((r) => (total = Math.round((total + r) * 1e6) / 1e6));
}

export interface YearEnd {
  year: number;
  gross: number;
  net: number | null;
}

/** The running totals at the end of each calendar year. */
export function yearEnds(firstMonth: number, gross: number[], net: number[] | null): YearEnd[] {
  const before = runningTotal(gross);
  const after = net && runningTotal(net);
  const out: YearEnd[] = [];
  before.forEach((total, i) => {
    const month = addMonths(firstMonth, i);
    if (month % 100 === 12 || i === before.length - 1)
      out.push({ year: Math.floor(month / 100), gross: total, net: after && after[i] });
  });
  return out;
}

/** Round tick values from low to high, always including zero. */
export function ticks(low: number, high: number, about = 5): number[] {
  const from = Math.min(low, 0);
  const to = Math.max(high, 0);
  const rough = (to - from || 1) / about;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= rough * 0.999)!;
  const out: number[] = [];
  for (let i = Math.floor(from / step + 1e-9); i <= Math.ceil(to / step - 1e-9); i++) out.push(Number((i * step).toPrecision(12)));
  return out;
}
