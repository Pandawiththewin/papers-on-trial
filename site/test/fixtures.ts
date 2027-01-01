import type { Card, Scoreboard } from "../lib/contract.ts";
import { rowOf } from "../lib/contract.ts";

const HEADER = {
  schema: "pot.site/1" as const,
  fake: true,
  provisional: true,
  uses_wrds: false,
  protocol_version: "draft",
  data_through: 200512,
};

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
    windows: { own: window(2000, 0.02), gap: window(2002, 0.01), post: window(2004, 0.005) },
    retained: { share: 0.21, low: null, high: null, level: 0.9 },
    sharpe_post: 0.4,
    series: { first_month: 200001, gross, net: gross.map((g) => Number((g - 0.001).toFixed(4))) },
    series_note: null,
    costs: {
      kind: "stock",
      shares: { closing_quotes: 0.5, estimated: 0.4, similar_stock: 0.05, rule_of_thumb: 0.05 },
      turnover_per_side: 0.3,
      monthly_cost: 0.001,
      spread_paid: 0.0017,
      half: { outcome: "faded", changes: false },
      double: { outcome: "no_profit_after_costs", changes: true },
    },
    checks: {
      lookahead: [{ name: "truncation", result: "pass" }],
      thin_months: "0",
      stocks_long: "100-199",
      stocks_short: "50-99",
    },
  };
}

export function goodBoard(): Scoreboard {
  const interval = { mean: 0.01, low: 0.005, high: 0.015 };
  const pooled = { papers: 1, own: interval, gap: interval, post: interval };
  return {
    ...HEADER,
    totals: {
      planned: 2,
      finished: 1,
      outcomes: { still_works: 0, faded: 1, never_worked: 0, no_profit_after_costs: 0, too_early: 0 },
      pooled: { level: 0.9, gross: pooled, net: null },
    },
    papers: [rowOf(goodCard())],
    not_tested: [{ id: "demo_002", title: "Demo strategy 2", authors: ["A. Example"], year: 2001, kind: "market", reason: "No data." }],
  };
}
