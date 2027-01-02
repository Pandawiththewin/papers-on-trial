/**
 * Writes 15 made-up whole-market papers into site/demo-data/, each file marked "fake": true. Real files are in
 * site/data/ and come from "python -m pot site-data"; this script never touches them. Nothing here comes from a real paper or a real
 * market: the returns are random numbers, shifted so that each of the four
 * outcomes a whole-market paper can get appears. The same seed always writes the same files.
 *
 *     node tools/make-demo-data.mjs
 */
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "demo-data");
const PLANNED = 15, FINISHED = 12; // as many papers as protocol/scope.yaml has; three of them show the other states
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

/** The outcome table of the design, section 12, for strategies judged before costs. */
function judge(papers) {
  const all = papers.map((p) => ({ id: p.id, own: stats(cut(p, "own")), post: stats(cut(p, "post")) }));
  const long = all.filter((s) => s.own.t >= GATE_T && s.post.n >= MIN_POST);
  const still = passing(long.map((s) => ({ id: s.id, p: upper(s.post.tRobust) })));
  const fell = passing(long.map((s) => ({ id: s.id, p: upper((s.own.mean - s.post.mean) / Math.hypot(s.own.se, s.post.se)) })));
  return new Map(all.map((s) => {
    const outcome =
      s.own.t < GATE_T ? "never_worked"
      : s.post.n < MIN_POST ? "too_early"
      : still.has(s.id) ? "still_works"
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
const FAMILIES = ["calendar", "announcement", "trend", "risk-managed", "predictor timing", "portfolio momentum"];
const PEOPLE = [["A. Example", "B. Sample"], ["C. Placeholder"], ["D. Madeup", "E. Invented", "F. Nobody"]];
const PLANS = ["still", "faded", "never", "noisy", "short", "weaker"];
const count = (p, name) => Math.max(0, (p.end[name] - p.start[name] + 1) * 12);
function cut(p, name) {
  const from = name === "own" ? 0 : name === "gap" ? count(p, "own") : count(p, "own") + count(p, "gap");
  return p.returns.slice(from, from + count(p, name));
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
  const plan = PLANS[number % PLANS.length];
  const family = FAMILIES[Math.floor(number * 1.7) % FAMILIES.length];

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
    id, number, family, year,
    start: { own: first, gap: end + 1, post: year + 1 },
    end: { own: end, gap: year, post: LAST_YEAR },
  };

  // Averages chosen so that the plan comes out, then random months around them.
  const sd = number === 8 ? 0.24 : between(0.025, 0.055); // number 8 is wildly volatile
  const n = { own: count(p, "own"), gap: count(p, "gap"), post: count(p, "post") };
  const unit = (name) => sd / Math.sqrt(n[name]);
  const own = unit("own") * ({ still: 4.5, faded: 7, never: between(-0.6, 1.6), noisy: 2.4, short: 4, weaker: 11 }[plan] + between(0, 0.3));
  const post = {
    still: Math.max(3.9 * unit("post"), own * 0.9), faded: own * between(-0.25, 0.05), never: unit("post") * between(-1, 1),
    noisy: own * (number === 9 ? 0.35 : 0.65), short: unit("post") * between(-1, 2), weaker: Math.max(3.9 * unit("post"), own * 0.35),
  }[plan];
  const gap = Math.abs(own) * between(1.2, 2.2); // on purpose unlike anything one would expect of a real paper
  p.returns = [...noise(n.own, own, sd), ...noise(n.gap, gap, sd), ...noise(n.post, post, sd)]
    .map((v) => round(Math.max(-2, Math.min(2, v)), 4));
  return p;
}

/** The words of pot/site_market.py (SERIES_NOTE). A test there compares them. */
const SERIES_NOTE = "The monthly returns are not shown. In the months in which the strategy holds the market, its return is the source's own figure, and the project has no permission to pass that on. The sums over several years are shown instead.";

/** Sums over five calendar years, the last block taking the years that are left over. */
function blocksOf(p) {
  const [first, total] = [p.start.own, p.returns.length / 12];
  const many = Math.max(1, Math.floor(total / 5));
  return Array.from({ length: many }, (_, i) => {
    const [from, to] = [i * 5, i === many - 1 ? total : i * 5 + 5];
    const sum = p.returns.slice(from * 12, to * 12).reduce((a, b) => a + b, 0);
    return { first_year: first + from, last_year: first + to - 1, months: (to - from) * 12, sum: round(sum, 4) };
  });
}

/** The fixed phrases of pot/site_data.py (REASONS). A test there compares them. */
function reasonFor(v) {
  if (v.weaker) return "The average return after publication is above zero by more than luck explains, but it is also lower than in the paper's own years by more than luck explains.";
  if (v.outcome === "still_works") return "The average return after publication is above zero by more than luck explains.";
  if (v.outcome === "faded") return "The average return after publication is lower than in the paper's own years by more than luck explains.";
  if (v.outcome === "never_worked") return "In the paper's own years, before costs, the average return is too close to zero to rule out luck.";
  if (v.post.n < MIN_POST) return "Too few months have passed since publication to test the strategy.";
  return "The return after publication is too uncertain: it is neither clearly above zero nor clearly lower than in the paper's own years.";
}

function makeCard(p, verdict) {
  const v = verdict.get(p.id);
  const kept = v.own.t >= GATE_T ? retained(v.own, v.post) : null;
  const tags = [];
  if (v.weaker) tags.push("weaker");
  if ((v.outcome === "still_works" || v.outcome === "faded") && p.number % 3 !== 0) tags.push("robust");
  if (v.outcome === "too_early" && v.post.n >= MIN_POST) tags.push(kept.share >= 0.5 ? "leaning_still_works" : "leaning_faded");
  tags.push("before_costs");

  const window = (name) => {
    const months = count(p, name);
    const s = stats(cut(p, name));
    return {
      first_year: months ? p.start[name] : null,
      last_year: months ? p.end[name] : null,
      months,
      gross: months < MIN_MONTHS ? { mean: null, t_stat: null } : { mean: round(s.mean, 4), t_stat: round(name === "own" ? s.t : s.tRobust, 2) },
      net: null,
    };
  };
  const replication = p.number % 5 === 1 ? "approximately_matched" : p.number % 5 === 3 ? "not_comparable" : "matched";

  return {
    ...HEADER,
    state: "finished",
    id: p.id,
    title: `Demo strategy ${p.number}: a made-up ${p.family} rule`,
    authors: PEOPLE[p.number % PEOPLE.length],
    year: p.year,
    journal: "Journal of Invented Examples",
    kind: "market",
    category: p.family,
    signal: `made-up ${p.family} sign`,
    rules: [
      { id: "R1", text: `At the end of each month, read a made-up ${p.family} sign: up or down.`, source: "invented for this demo, no page", basis: "stated" },
      { id: "R2", text: "Hold the market in the next month if the sign is up, and cash if it is down.", source: "invented for this demo, no page", basis: "stated" },
      { id: "R3", text: "Trade at the closing price of the last day of the month.", source: "invented for this demo, no page", basis: "translation" },
    ],
    ambiguities: p.number % 5 === 0 ? [] : [
      { question: "The made-up paper does not say what to do when the sign is missing.", choice: "Keep the position of the month before." },
    ],
    links: { spec: `cases/${p.id}/spec.yaml`, code: `cases/${p.id}/signal.py`, review: p.number === 11 ? null : `cases/${p.id}/review.md` },
    outcome: v.outcome,
    tags,
    reason: reasonFor(v),
    negative_since_publication: v.post.tRobust <= -1.645,
    evidence: "public_series",
    evidence_note: "Built on: a made-up market factor. This project did not compute those returns.",
    replication,
    replication_note: replication === "not_comparable" ? "Demo reason: the made-up paper's number rests on data that cannot be had for free." : null,
    paper_ratio: replication === "not_comparable" ? null : { mean: replication === "matched" ? 1.07 : 1.62, t_stat: 0.94 },
    windows: { own: window("own"), gap: window("gap"), post: window("post") },
    retained: kept,
    sharpe_post: round((v.post.mean / v.post.sd) * Math.sqrt(12), 2),
    series: null,
    series_note: SERIES_NOTE,
    blocks: blocksOf(p),
    costs: { kind: "market", position_changes: whole(25, 480), break_even_one_way: v.post.mean > 0 ? round(v.post.mean * between(1, 6), 4) : null },
    checks: {
      lookahead: ["lint", "real_data_truncation", "real_data_poison", "real_data_later_years"].map((name) => ({ name, result: "pass" })),
      thin_months: null,
      stocks_long: null,
      stocks_short: null,
    },
  };
}

/** One average over papers. The real engine reshuffles calendar months for its interval; the demo does not. */
function pooled(papers) {
  const window = (name) => {
    const means = papers.map((p) => cut(p, name)).filter((x) => x.length).map(average);
    const s = stats(means);
    const half = (Z90 * s.sd) / Math.sqrt(s.n);
    return { mean: round(s.mean, 4), low: round(s.mean - half, 4), high: round(s.mean + half, 4) };
  };
  return { own: window("own"), gap: window("gap"), post: window("post") };
}

const write = (name, value) => writeFileSync(join(OUT, name), `${JSON.stringify(value, null, 1)}\n`);

const papers = Array.from({ length: FINISHED }, (_, i) => makePaper(i + 1));
const verdict = judge(papers);
const cards = papers.map((p) => makeCard(p, verdict));
const row = ({ id, title, authors, year, kind, category, outcome, tags, evidence, replication, windows, retained: kept, sharpe_post }) => ({
  id, title, authors, year, kind, category, outcome, tags, evidence, replication,
  mean: Object.fromEntries(Object.entries(windows).map(([name, w]) => [name, w.gross.mean])),
  retained: kept ? kept.share : null,
  sharpe_post,
});
const tally = Object.fromEntries(
  ["still_works", "faded", "never_worked", "no_profit_after_costs", "too_early"].map((o) => [o, cards.filter((c) => c.outcome === o).length]),
);

const unfinished = [[13, "not_tested"], [14, "waiting_for_data"], [15, "listed"]].map(([n, state]) => ({
  id: `demo_${String(n).padStart(3, "0")}`,
  title: state === "listed" ? null : `Demo strategy ${n}: a made-up calendar rule`,
  authors: PEOPLE[n % PEOPLE.length],
  year: 1990 + (n % 10),
  journal: "Journal of Invented Examples",
  kind: "market",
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
    planned: PLANNED,
    finished: cards.length,
    outcomes: tally,
    pooled: null,
    pooled_market: {
      level: LEVEL,
      papers: Object.fromEntries(["own", "gap", "post"].map((name) => [name, papers.filter((p) => count(p, name) > 0).length])),
      gross: pooled(papers),
    },
  },
  papers: cards.map(row),
  unfinished,
});
console.log(`${cards.length} demo papers written`, tally);
