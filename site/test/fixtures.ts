import type { Card, Scoreboard, UnfinishedPaper } from "../lib/contract.ts";
import { rowOf, unfinishedRowOf } from "../lib/contract.ts";

const HEADER = {
  schema: "pot.site/1" as const,
  fake: true,
  provisional: true,
  uses_wrds: false,
  protocol_version: "draft",
  data_through: 200512,
};

const trading = () => ({ turnover_long: 0.3, turnover_short: 0.28, spread_paid: 0.0017 });

/** Six years of a stock strategy: two own years, two in the gap, two after publication. */
export function goodCard(): Card {
  const level = (gross: number) => Array<number>(24).fill(gross);
  const gross = [...level(0.02), ...level(0.01), ...level(0.005)];
  const window = (first_year: number, mean: number) => ({
    first_year,
    last_year: first_year + 1,
    months: 24,
    gross: { mean, t_stat: 3 },
    net: { mean: Number((mean - 0.001).toFixed(4)), t_stat: 2.5 },
  });
  return {
    ...HEADER,
    state: "finished",
    id: "demo_001",
    title: "Demo strategy 1",
    authors: ["A. Example", "B. Sample"],
    year: 2003,
    journal: "Journal of Invented Examples",
    kind: "stock",
    category: "momentum",
    signal: "A made-up score.",
    rules: [{ id: "R1", text: "Buy high scores.", source: "no page", basis: "stated" }],
    ambiguities: [],
    links: { spec: "cases/demo_001/spec.yaml", code: null, review: null },
    outcome: "faded",
    tags: ["robust"],
    reason: "It fell.",
    negative_since_publication: false,
    evidence: "stock_level",
    evidence_note: null,
    replication: "matched",
    replication_note: null,
    paper_ratio: { mean: 1.1, t_stat: 0.9 },
    windows: { own: window(2000, 0.02), gap: window(2002, 0.01), post: window(2004, 0.005) },
    retained: { share: 0.21, low: null, high: null, level: 0.9 },
    sharpe_post: 0.4,
    series: { first_month: 200001, gross, cost_blocks: Array(6).fill({ months: 12, cost: 0.012 }) },
    series_note: null,
    blocks: null,
    costs: {
      kind: "stock",
      shares: { closing_quotes: 0.5, estimated: 0.4, similar_stock: 0.05, rule_of_thumb: 0.05 },
      windows: { own: trading(), gap: trading(), post: null },
      half: { outcome: "faded", changes: false },
      double: { outcome: "no_profit_after_costs", changes: true },
    },
    checks: {
      lookahead: [{ name: "truncation", result: "pass" }],
      thin_months: 0,
      stocks_long: "100-199",
      stocks_short: "50-99",
    },
  };
}

/** The same years for a whole-market strategy: sums over blocks of years in place of the months. */
export function goodMarketCard(): Card {
  const card = goodCard();
  for (const name of ["own", "gap", "post"] as const) card.windows[name].net = null;
  return {
    ...card,
    kind: "market",
    tags: ["robust", "before_costs"],
    evidence: "public_series",
    evidence_note: "Built on: a made-up market factor.",
    series: null,
    series_note: "The source does not allow it.",
    blocks: [{ first_year: 2000, last_year: 2005, months: 72, sum: 0.84 }],
    costs: { kind: "market", position_changes: 30, break_even_one_way: 0.004 },
  };
}

/** A paper whose rules are not written down yet, so that even its title is missing. */
export const unfinishedPaper = (): UnfinishedPaper => ({
  ...HEADER,
  id: "demo_002",
  title: null,
  authors: ["A. Example"],
  year: 2001,
  journal: "Journal of Invented Examples",
  kind: "market",
  state: "listed",
  links: { spec: null, code: null, review: null },
  not_tested_reason: null,
});

export function goodBoard(): Scoreboard {
  const interval = { mean: 0.01, low: 0.005, high: 0.015 };
  const pooled = () => ({ own: interval, gap: null, post: interval });
  return {
    ...HEADER,
    as_of: "2027-02-03",
    totals: {
      planned: 2,
      finished: 1,
      outcomes: { still_works: 0, faded: 1, never_worked: 0, no_profit_after_costs: 0, too_early: 0 },
      pooled: { level: 0.9, papers: { own: 1, gap: 0, post: 1 }, gross: pooled(), net: pooled() },
      pooled_market: null,
    },
    papers: [rowOf(goodCard())],
    unfinished: [unfinishedRowOf(unfinishedPaper())],
  };
}
