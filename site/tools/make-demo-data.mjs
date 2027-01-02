/**
 * Writes made-up papers into site/demo-data/, each file marked "fake": true. Real files are in
 * site/data/ and come from "python -m pot site-data"; this script never touches them. Nothing here comes from a real paper or a real
 * market: the returns are random numbers, shifted so that every outcome appears about
 * equally often. The same seed always writes the same files.
 *
 *     node tools/make-demo-data.mjs
 */
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "demo-data");
const PAPERS = 97;
const LAST_YEAR = 2025;
const HEADER = {
  schema: "pot.site/1",
  fake: true,
  provisional: true,
  uses_wrds: false,
  protocol_version: "draft",
  data_through: 202512,
};
// The frozen numbers of protocol/verdict_rules.yaml that the demo needs.
const GATE_T = 1.96, FDR = 0.05, MIN_POST = 120, LAGS = 6, LEVEL = 0.9, Z90 = 1.6448536269514722, MIN_MONTHS = 20;

/* ---- random numbers and statistics ---- */
let state = 20261231;
function random() {
  state = (state + 0x6d2b79f5) | 0;
  let t = Math.imul(state ^ (state >>> 15), 1 | state);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
const between = (low, high) => low + (high - low) * random();
const whole = (low, high) => Math.floor(between(low, high + 1));
const normal = () => Math.sqrt(-2 * Math.log(1 - random())) * Math.cos(2 * Math.PI * random());
const round = (x, decimals) => (x === null ? null : Number(x.toFixed(decimals)) + 0);
const average = (x) => x.reduce((a, b) => a + b, 0) / x.length;

function stats(x) {
  const n = x.length;
  if (n < 2) return { n, mean: NaN, sd: NaN, t: NaN, se: NaN, tRobust: NaN };
  const mean = average(x);
  const d = x.map((v) => v - mean);
  const squares = d.reduce((a, v) => a + v * v, 0);
  const sd = Math.sqrt(squares / (n - 1));
  let variance = squares / n;
  for (let j = 1; j <= Math.min(LAGS, n - 1); j++) {
    let c = 0;
    for (let i = j; i < n; i++) c += d[i] * d[i - j];
    variance += (2 * (1 - j / (LAGS + 1)) * c) / n;
  }
  const se = Math.max(sd / Math.sqrt(n), Math.sqrt(Math.max(variance, 0) / n));
  return { n, mean, sd, t: mean / (sd / Math.sqrt(n)), se, tRobust: mean / se };
}

/** Chance of a standard normal above z. */
function upper(z) {
  const t = 1 / (1 + 0.2316419 * Math.abs(z));
  const tail =
    (Math.exp((-z * z) / 2) / Math.sqrt(2 * Math.PI)) *
    t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
  return z >= 0 ? tail : 1 - tail;
}

/** Benjamini-Hochberg: the set of ids that pass. */
function passing(tests) {
  const sorted = [...tests].sort((a, b) => a.p - b.p);
  let last = -1;
  sorted.forEach((test, i) => { if (test.p <= (FDR * (i + 1)) / sorted.length) last = i; });
  return new Set(sorted.slice(0, last + 1).map((test) => test.id));
}

/** The outcome table of the design, section 12, on made-up papers. */
function judge(papers, costScale = 1) {
  const all = papers.map((p) => {
    const judged = p.cost ? p.gross.map((g, i) => g - p.cost[i] * costScale) : p.gross;
    return {
      id: p.id, net: p.cost !== null,
      gate: stats(cut(p, p.gross, "own")).t, own: stats(cut(p, judged, "own")), post: stats(cut(p, judged, "post")),
    };
  });
  const long = all.filter((s) => s.gate >= GATE_T && s.post.n >= MIN_POST);
  const still = new Set(), fell = new Set();
  for (const net of [true, false]) {
    const family = long.filter((s) => s.net === net);
    for (const id of passing(family.map((s) => ({ id: s.id, p: upper(s.post.tRobust) })))) still.add(id);
    const priced = family.filter((s) => !net || s.own.t >= GATE_T);
    const z = (s) => (s.own.mean - s.post.mean) / Math.hypot(s.own.se, s.post.se);
    for (const id of passing(priced.map((s) => ({ id: s.id, p: upper(z(s)) })))) fell.add(id);
  }
  return new Map(all.map((s) => {
    const outcome =
      s.gate < GATE_T ? "never_worked"
      : s.post.n < MIN_POST ? "too_early"
      : still.has(s.id) ? "still_works"
      : s.net && s.own.t < GATE_T ? "no_profit_after_costs"
      : fell.has(s.id) ? "faded"
      : "too_early";
    return [s.id, { ...s, outcome, weaker: outcome === "still_works" && fell.has(s.id) }];
  }));
}

/** Fieller's interval for post / own. */
function retained(own, post) {
  const bottom = own.mean ** 2 - (Z90 * own.se) ** 2;
  const share = post.mean / own.mean;
  if (!(bottom > 0)) return { share: round(share, 2), low: null, high: null, level: LEVEL };
  const inside = (post.mean * own.se) ** 2 + (own.mean * post.se) ** 2 - (Z90 * post.se * own.se) ** 2;
  const half = (Z90 * Math.sqrt(Math.max(inside, 0))) / bottom;
  const centre = (post.mean * own.mean) / bottom;
  return { share: round(share, 2), low: round(centre - half, 2), high: round(centre + half, 2), level: LEVEL };
}

/* ---- made-up papers ---- */
const STOCK_WORDS = ["momentum", "reversal", "value", "size", "profitability", "investment", "accruals", "trading volume"];
const MARKET_WORDS = ["calendar", "announcement", "trend", "risk-managed", "predictor timing", "portfolio momentum"];
const PEOPLE = [["A. Example", "B. Sample"], ["C. Placeholder"], ["D. Madeup", "E. Invented", "F. Nobody"]];
const PLANS = ["still", "faded", "never", "costly", "noisy", "short", "weaker"];
const count = (p, name) => Math.max(0, (p.end[name] - p.start[name] + 1) * 12);
function cut(p, values, name) {
  const from = name === "own" ? 0 : name === "gap" ? count(p, "own") : count(p, "own") + count(p, "gap");
  return values.slice(from, from + count(p, name));
}

/** Random monthly numbers with exactly this average and spread. */
function noise(n, mean, sd) {
  if (n <= 0) return [];
  const raw = Array.from({ length: n }, normal);
  const s = stats(raw);
  return raw.map((v) => mean + (sd * (v - s.mean)) / s.sd);
}

function makePaper(number) {
  const id = `demo_${String(number).padStart(3, "0")}`;
  const kind = number % 7 === 3 ? "market" : "stock";
  const evidence =
    kind === "market" ? "public_series"
    : number % 9 === 4 ? "evaluated_only"
    : number % 4 === 2 ? "their_signal"
    : "stock_level";
  const priced = kind === "stock" && evidence !== "evaluated_only";
  let plan = PLANS[Math.floor(number * 2.3) % PLANS.length];
  if (!priced && plan === "costly") plan = "never";
  const word = kind === "market" ? MARKET_WORDS[number % MARKET_WORDS.length] : STOCK_WORDS[number % STOCK_WORDS.length];

  // The three windows.
  let first = whole(1930, 1972);
  let end = first + whole(14, 30);
  let year = end + whole(1, 6);
  if (plan === "short") [first, end, year] = [whole(1975, 1985), 2012, whole(2016, 2022)];
  if (plan === "noisy") [first, end, year] = [whole(1955, 1965), whole(1990, 1994), whole(1996, 2011)];
  if (number === 1) [first, end, year] = [1926, 1989, 1993]; // a very long record
  if (number === 2) [first, end, year] = [1988, 1997, 1997]; // no gap at all
  if (number === 5) [first, end, year] = [1963, 1990, 1991]; // a gap too short for statistics
  const p = {
    id, number, kind, evidence, plan, word, year,
    start: { own: first, gap: end + 1, post: year + 1 },
    end: { own: end, gap: year, post: LAST_YEAR },
  };

  // Averages chosen so that the plan comes out, then random months around them.
  const sd = number === 8 ? 0.24 : between(0.025, 0.055); // number 8 is wildly volatile
  const n = { own: count(p, "own"), gap: count(p, "gap"), post: count(p, "post") };
  const unit = (name) => sd / Math.sqrt(n[name]);
  const tOwn = { still: 4.5, faded: 7, never: between(-0.6, 1.6), costly: 3, noisy: 2.4, short: 4, weaker: 11 }[plan] + between(0, 0.3);
  const cost = priced ? (plan === "costly" ? unit("own") * between(1.8, 3.2) : between(0.0008, 0.003)) : 0;
  const netOwn = plan === "costly" || plan === "never" ? tOwn * unit("own") - cost : tOwn * unit("own");
  const netPost = {
    still: Math.max(3.9 * unit("post"), netOwn * 0.9), faded: netOwn * between(-0.25, 0.05), never: unit("post") * between(-1, 1),
    costly: unit("post") * between(-2, 0.5), noisy: netOwn * between(0.3, 0.75), short: unit("post") * between(-1, 2),
    weaker: Math.max(3.9 * unit("post"), netOwn * 0.35),
  }[plan];
  const netGap = Math.abs(netOwn) * between(1.2, 2.2); // on purpose unlike anything one would expect of a real paper
  // One total per calendar year, as a real release has it; each month of a year pays the same.
  p.blocks = priced ? Array.from({ length: (n.own + n.gap + n.post) / 12 }, () => ({ months: 12, cost: round(12 * cost * between(0.6, 1.4), 4) })) : null;
  p.cost = p.blocks && p.blocks.flatMap((block) => Array(12).fill(block.cost / 12));
  p.gross = [
    ...noise(n.own, netOwn + cost, sd), ...noise(n.gap, netGap + cost, sd), ...noise(n.post, netPost + cost, sd),
  ].map((v) => round(Math.max(-2, Math.min(2, v)), 4));
  if (p.cost) p.net = p.gross.map((g, i) => g - p.cost[i]);
  return p;
}

/** The words of pot/site_market.py (SERIES_NOTE). A test there compares them. */
const SERIES_NOTE = "The monthly returns are not shown. In the months in which the strategy holds the market, its return is the source's own figure, and the project has no permission to pass that on. The sums over several years are shown instead.";

/** Sums over five calendar years, the last block taking the years that are left over. */
function blocksOf(p) {
  const [first, total] = [p.start.own, p.gross.length / 12];
  const many = Math.max(1, Math.floor(total / 5));
  return Array.from({ length: many }, (_, i) => {
    const [from, to] = [i * 5, i === many - 1 ? total : i * 5 + 5];
    const sum = p.gross.slice(from * 12, to * 12).reduce((a, b) => a + b, 0);
    return { first_year: first + from, last_year: first + to - 1, months: (to - from) * 12, sum: round(sum, 4) };
  });
}

/** The fixed phrases of pot/site_data.py (REASONS). A test there compares them. */
function reasonFor(v, kind) {
  if (v.weaker) return "The average return after publication is above zero by more than luck explains, but it is also lower than in the paper's own years by more than luck explains.";
  if (v.outcome === "still_works") return "The average return after publication is above zero by more than luck explains.";
  if (v.outcome === "faded") return "The average return after publication is lower than in the paper's own years by more than luck explains.";
  if (v.outcome === "never_worked" && kind === "market") return "In the paper's own years, before costs, the average return is too close to zero to rule out luck.";
  if (v.outcome === "never_worked") return "In the paper's own years, before costs, the average return is too close to zero to rule out luck, in our rebuild and in the outside check.";
  if (v.outcome === "no_profit_after_costs") return "Once trading costs are taken off, the average return in the paper's own years is too close to zero to rule out luck.";
  if (v.post.n < MIN_POST) return "Too few months have passed since publication to test the strategy.";
  return "The return after publication is too uncertain: it is neither clearly above zero nor clearly lower than in the paper's own years.";
}

function makeCard(p, verdict, half, double) {
  const v = verdict.get(p.id);
  const judged = p.net ?? p.gross;
  const gatesPassed = v.gate >= GATE_T && (!v.net || v.own.t >= GATE_T);
  const kept = gatesPassed ? retained(v.own, v.post) : null;
  const tags = [];
  if (v.weaker) tags.push("weaker");
  if ((v.outcome === "still_works" || v.outcome === "faded") && p.number % 3 !== 0) tags.push("robust");
  if (!p.net) tags.push("before_costs");
  if (v.outcome === "too_early" && v.post.n >= MIN_POST && kept) tags.push(kept.share >= 0.5 ? "leaning_still_works" : "leaning_faded");

  const window = (name) => {
    const months = count(p, name);
    const stat = (values) => {
      const s = stats(cut(p, values, name));
      if (months < MIN_MONTHS) return { mean: null, t_stat: null };
      return { mean: round(s.mean, 4), t_stat: round(name === "own" ? s.t : s.tRobust, 2) };
    };
    return {
      first_year: months ? p.start[name] : null,
      last_year: months ? p.end[name] : null,
      months,
      gross: stat(p.gross),
      net: p.net ? stat(p.net) : null,
    };
  };

  const quotes = p.net ? round(Math.min(1, (LAST_YEAR - 2001) / (LAST_YEAR - p.start.own)) * between(0.7, 0.95), 2) : 0;
  const rough = round(between(0.01, 0.06), 2), similar = round(between(0.01, 0.08), 2);
  const turnover = between(0.05, 0.9);
  const trading = () => ({ turnover_long: round(turnover * 0.9, 4), turnover_short: round(turnover * 1.1, 4), spread_paid: round(Math.min(0.2, average(p.cost) / (2 * turnover)), 4) });
  const fallback = p.evidence === "their_signal" || p.evidence === "evaluated_only";
  const withheld = p.number === 17;
  const stock = p.kind === "stock";

  return {
    ...HEADER,
    state: "finished",
    id: p.id,
    title: `Demo strategy ${p.number}: a made-up ${p.word} rule`,
    authors: PEOPLE[p.number % PEOPLE.length],
    year: p.year,
    journal: "Journal of Invented Examples",
    kind: p.kind,
    category: p.word,
    signal: stock
      ? `made-up ${p.word} score`
      : `made-up ${p.word} sign`,
    rules: [
      {
        id: "R1",
        text: stock ? `At the end of each month, give every stock a made-up ${p.word} score.` : `At the end of each month, read a made-up ${p.word} sign: up or down.`,
        source: "invented for this demo, no page",
        basis: "stated",
      },
      {
        id: "R2",
        text: stock ? "Buy the tenth of stocks with the highest score and sell short the tenth with the lowest." : "Hold the market in the next month if the sign is up, and cash if it is down.",
        source: "invented for this demo, no page",
        basis: "stated",
      },
      {
        id: "R3",
        text: stock ? "Give every stock on a side the same weight and repeat every month." : "Trade at the closing price of the last day of the month.",
        source: "invented for this demo, no page",
        basis: "translation",
      },
    ],
    ambiguities: p.number % 5 === 0 ? [] : [
      {
        question: "The made-up paper does not say what to do when two scores are equal.",
        choice: "Equal scores go to the same group.",
      },
    ],
    links: { spec: `cases/${p.id}/spec.yaml`, code: `cases/${p.id}/signal.py`, review: p.number % 11 === 0 ? null : `cases/${p.id}/review.md` },
    outcome: v.outcome,
    tags,
    reason: reasonFor(v, p.kind),
    negative_since_publication: v.post.tRobust <= -1.645,
    evidence: p.evidence,
    evidence_note: p.kind === "market" ? "Built on: a made-up market factor. This project did not compute those returns." : null,
    replication: fallback ? "fallback" : p.number % 5 === 1 ? "approximately_matched" : p.number % 13 === 0 ? "not_matched" : p.number % 13 === 7 ? "not_comparable" : "matched",
    replication_note: p.evidence === "evaluated_only" ? "Demo reason: the made-up release was refused because of thin months." : null,
    paper_ratio: fallback || p.number % 13 === 7 ? null : { mean: p.number % 5 === 1 ? 1.62 : p.number % 13 === 0 ? 2.4 : 1.07, t_stat: 0.94 },
    windows: { own: window("own"), gap: window("gap"), post: window("post") },
    retained: kept,
    sharpe_post: round((v.post.mean / v.post.sd) * Math.sqrt(12), 2),
    series: withheld || p.kind === "market" ? null : { first_month: p.start.own * 100 + 1, gross: p.gross, cost_blocks: p.blocks },
    series_note: p.kind === "market" ? SERIES_NOTE : withheld ? "Demo of a card whose monthly series may not be republished under its source's terms. The statistics are still shown." : null,
    blocks: p.kind === "market" ? blocksOf(p) : null,
    costs: p.net
      ? {
          kind: "stock",
          shares: { closing_quotes: quotes, estimated: round(1 - quotes - rough - similar, 2), similar_stock: similar, rule_of_thumb: rough },
          windows: Object.fromEntries(["own", "gap", "post"].map((name) => [name, count(p, name) < MIN_MONTHS ? null : trading()])),
          half: { outcome: half.get(p.id).outcome, changes: half.get(p.id).outcome !== v.outcome },
          double: { outcome: double.get(p.id).outcome, changes: double.get(p.id).outcome !== v.outcome },
        }
      : p.kind === "market"
        ? { kind: "market", position_changes: whole(25, 480), break_even_one_way: p.number === 24 ? null : round(v.post.mean * between(1, 6), 4) }
        : null,
    checks: {
      lookahead: p.evidence === "evaluated_only" ? [] : [
        "truncation", "poison", "availability", "null_world", "lint", "planted_bugs", "real_data_truncation",
      ].map((name) => ({
        name,
        result: name === "null_world" && p.number === 30 ? "fail" : !stock && (name === "availability" || name === "real_data_truncation") ? "not_applicable" : "pass",
      })),
      thin_months: stock && p.evidence !== "evaluated_only" ? [0, 0, 0, 7, 18, 40, 75][p.number % 7] : null,
      stocks_long: stock && p.evidence !== "evaluated_only" ? ["20-49", "50-99", "100-199", "200-499", "500-999", "1000+"][p.number % 6] : null,
      stocks_short: stock && p.evidence !== "evaluated_only" ? ["20-49", "50-99", "100-199", "200-499", "500-999", "1000+"][(p.number + (p.number % 2)) % 6] : null,
    },
  };
}

/** One average over papers. The real engine reshuffles calendar months for its interval; the demo does not. */
function pooled(papers, pick) {
  const window = (name) => {
    const means = papers.map((p) => cut(p, pick(p), name)).filter((x) => x.length).map(average);
    const s = stats(means);
    const half = (Z90 * s.sd) / Math.sqrt(s.n);
    return { mean: round(s.mean, 4), low: round(s.mean - half, 4), high: round(s.mean + half, 4) };
  };
  return { own: window("own"), gap: window("gap"), post: window("post") };
}

/** Indented JSON, with a series written as one line per year. */
function write(name, value) {
  const text = JSON.stringify(value, (key, v) => (
    Array.isArray(v) && v.length > 20 && typeof v[0] === "number" ? `@@${v.reduce((t, x, i) => t + (i ? (i % 12 ? ", " : ",\n   ") : "") + x, "")}@@` : v
  ), 1).replace(/"@@(.*?)@@"/g, (_, body) => `[\n   ${body.replaceAll("\\n", "\n")}\n  ]`);
  JSON.parse(text);
  writeFileSync(join(OUT, name), `${text}\n`);
}

const papers = Array.from({ length: PAPERS }, (_, i) => makePaper(i + 1));
const verdict = judge(papers), half = judge(papers, 0.5), double = judge(papers, 2);
const cards = papers.map((p) => makeCard(p, verdict, half, double));
const row = ({ id, title, authors, year, kind, category, outcome, tags, evidence, replication, windows, retained: kept, sharpe_post }) => ({
  id, title, authors, year, kind, category, outcome, tags, evidence, replication,
  mean: Object.fromEntries(Object.entries(windows).map(([name, w]) => [name, (w.net ?? w.gross).mean])),
  retained: kept ? kept.share : null,
  sharpe_post,
});
const tally = Object.fromEntries(
  ["still_works", "faded", "never_worked", "no_profit_after_costs", "too_early"].map((o) => [o, cards.filter((c) => c.outcome === o).length]),
);

const priced = papers.filter((p) => p.net);
const marketPapers = papers.filter((p) => p.kind === "market");
const unfinished = [[98, "not_tested"], [99, "waiting_for_data"], [100, "listed"]].map(([n, state]) => ({
  id: `demo_${String(n).padStart(3, "0")}`,
  title: state === "listed" ? null : `Demo strategy ${n}: a made-up value rule`,
  authors: PEOPLE[n % PEOPLE.length],
  year: 1990 + (n % 10),
  journal: "Journal of Invented Examples",
  kind: "stock",
  state,
}));

const existing = join(OUT, "scoreboard.json");
if (existsSync(existing) && JSON.parse(readFileSync(existing, "utf8")).fake !== true) {
  console.error("demo-data/ holds files that are not marked as made up. Nothing was changed.");
  process.exit(1);
}
rmSync(OUT, { recursive: true, force: true });
mkdirSync(join(OUT, "papers"), { recursive: true });
for (const card of cards) write(`papers/${card.id}.json`, card);
for (const paper of unfinished) {
  const links = paper.state === "listed" ? { spec: null, code: null } : { spec: `cases/${paper.id}/spec.yaml`, code: `cases/${paper.id}/signal.py` };
  const reason = paper.state === "not_tested" ? "Demo reason: a made-up series the paper needs cannot be had for free." : null;
  write(`papers/${paper.id}.json`, { ...HEADER, ...paper, links: { ...links, review: null }, not_tested_reason: reason });
}
write("scoreboard.json", {
  ...HEADER,
  as_of: null,
  totals: {
    planned: 100,
    finished: cards.length,
    outcomes: tally,
    pooled: {
      level: LEVEL,
      papers: Object.fromEntries(["own", "gap", "post"].map((name) => [name, priced.filter((p) => count(p, name) > 0).length])),
      gross: pooled(priced, (p) => p.gross),
      net: pooled(priced, (p) => p.net),
    },
    pooled_market: {
      level: LEVEL,
      papers: Object.fromEntries(["own", "gap", "post"].map((name) => [name, marketPapers.filter((p) => count(p, name) > 0).length])),
      gross: pooled(marketPapers, (p) => p.gross),
    },
  },
  papers: cards.map(row),
  unfinished,
});
console.log(`${cards.length} demo papers written`, tally);
