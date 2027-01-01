import { EVIDENCE, KINDS, OUTCOMES, type Evidence, type Kind, type Outcome, type ScoreboardRow } from "./contract.ts";

export const SORT_KEYS = ["title", "outcome", "own", "post", "retained", "sharpe", "year", "kind", "evidence"] as const;
export type SortKey = (typeof SORT_KEYS)[number];
export interface Sort {
  key: SortKey;
  descending: boolean;
}
export interface Filters {
  outcome: Outcome | "";
  kind: Kind | "";
  evidence: Evidence | "";
}
export const NO_FILTERS: Filters = { outcome: "", kind: "", evidence: "" };

const VALUE: Record<SortKey, (row: ScoreboardRow) => string | number | null> = {
  title: (r) => r.title,
  outcome: (r) => OUTCOMES.indexOf(r.outcome),
  own: (r) => r.mean.own,
  post: (r) => r.mean.post,
  retained: (r) => r.retained,
  sharpe: (r) => r.sharpe_post,
  year: (r) => r.year,
  kind: (r) => KINDS.indexOf(r.kind),
  evidence: (r) => EVIDENCE.indexOf(r.evidence),
};

/** Missing values go last in both directions. */
function compare(a: string | number | null, b: string | number | null, descending: boolean): number {
  if (a === null || b === null) return a === b ? 0 : a === null ? 1 : -1;
  const order = typeof a === "string" ? a.localeCompare(String(b), "en", { numeric: true }) : a - Number(b);
  return descending ? -order : order;
}

/** By one column; ties keep the default order. */
export function sortRows(rows: ScoreboardRow[], sort: Sort | null): ScoreboardRow[] {
  return [...rows].sort(
    (a, b) =>
      (sort ? compare(VALUE[sort.key](a), VALUE[sort.key](b), sort.descending) : 0) ||
      compare(VALUE.outcome(a), VALUE.outcome(b), false) ||
      compare(a.sharpe_post, b.sharpe_post, true) ||
      compare(a.id, b.id, false),
  );
}

export const filterRows = (rows: ScoreboardRow[], f: Filters) =>
  rows.filter(
    (r) => (!f.outcome || r.outcome === f.outcome) && (!f.kind || r.kind === f.kind) && (!f.evidence || r.evidence === f.evidence),
  );
