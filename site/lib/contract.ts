/**
 * The data contract "pot.site/1": the only shapes the site reads, and the parser that
 * enforces them. The build parses every file, and a bad one stops it with the name of
 * the field. DATA.md says the same in words. The real files are written by
 * "python -m pot site-data", whose own list of fields is in pot/site_contract.py.
 *
 * Names follow the engine: "gross" is before costs, "net" is after costs; "own" is the
 * paper's own years, "gap" the years up to publication, "post" the years after it.
 * Returns are decimals per month: 0.0052 means 0.52%.
 */

export const SCHEMA = "pot.site/1";

export const OUTCOMES = ["still_works", "faded", "never_worked", "no_profit_after_costs", "too_early"] as const;
/** The outcomes of version 1: a whole-market strategy has no cost model, so it is never judged after costs. */
export const MARKET_OUTCOMES = OUTCOMES.filter((outcome) => outcome !== "no_profit_after_costs");
export const TAGS = ["weaker", "robust", "before_costs", "leaning_still_works", "leaning_faded"] as const;
export const EVIDENCE = ["stock_level", "public_series", "their_signal", "evaluated_only"] as const;
export const REPLICATION = ["matched", "approximately_matched", "not_matched", "not_comparable", "fallback"] as const;
export const KINDS = ["stock", "market"] as const;
export const WINDOWS = ["own", "gap", "post"] as const;
export const STOCK_BANDS = ["20-49", "50-99", "100-199", "200-499", "500-999", "1000+"] as const;
export const CHECKS = [
  "truncation",
  "poison",
  "availability",
  "null_world",
  "lint",
  "planted_bugs",
  "real_data_truncation",
  "real_data_poison",
  "real_data_later_years",
] as const;
export const CHECK_RESULTS = ["pass", "fail", "not_applicable"] as const;
/** How far a paper without an outcome has come. */
export const STATES = ["listed", "rules_written", "coded", "waiting_for_data", "frozen", "needs_outside_series", "not_tested"] as const;
/** The state of a paper that has an outcome, and so a card. */
export const FINISHED = "finished";
/** Fewer months than this in a window and the engine prints no mean and no t-statistic. */
export const MIN_MONTHS = 20;
/** The sums shown in place of the monthly returns of a market strategy never cover less than this. */
export const MIN_BLOCK_YEARS = 5;

export type Outcome = (typeof OUTCOMES)[number];
export type Tag = (typeof TAGS)[number];
export type Evidence = (typeof EVIDENCE)[number];
export type Replication = (typeof REPLICATION)[number];
export type Kind = (typeof KINDS)[number];
export type WindowName = (typeof WINDOWS)[number];
export type State = (typeof STATES)[number];
export type CheckName = (typeof CHECKS)[number];

export interface Header {
  schema: typeof SCHEMA;
  fake: boolean;
  provisional: boolean;
  uses_wrds: boolean;
  protocol_version: string;
  data_through: number;
}
export interface Interval {
  mean: number;
  low: number;
  high: number;
}
export type ByWindow<T> = Record<WindowName, T>;

export interface ScoreboardRow {
  id: string;
  title: string;
  authors: string[];
  year: number;
  kind: Kind;
  category: string | null;
  outcome: Outcome;
  tags: Tag[];
  evidence: Evidence;
  replication: Replication;
  /** Mean monthly return in the series the outcome was judged on: net, or gross if there is no net series. */
  mean: ByWindow<number | null>;
  retained: number | null;
  sharpe_post: number | null;
}
/** A paper without an outcome. It never carries a result. */
export interface UnfinishedRow {
  id: string;
  title: string | null;
  authors: string[];
  year: number;
  journal: string;
  kind: Kind;
  state: State;
}
/** One set of papers, before (gross) and after costs (net). null: no paper has a month in that window. */
export interface Pooled {
  level: number;
  papers: ByWindow<number>;
  gross: ByWindow<Interval | null>;
  net: ByWindow<Interval | null>;
}
/** The papers judged before costs, averaged once all of them have been judged together. */
export interface PooledMarket {
  level: number;
  papers: ByWindow<number>;
  gross: ByWindow<Interval | null>;
}
export interface Scoreboard extends Header {
  as_of: string | null;
  totals: {
    planned: number;
    finished: number;
    outcomes: Record<Outcome, number>;
    pooled: Pooled | null;
    pooled_market: PooledMarket | null;
  };
  papers: ScoreboardRow[];
  unfinished: UnfinishedRow[];
}

export interface Stat {
  mean: number | null;
  t_stat: number | null;
}
export interface CardWindow {
  first_year: number | null;
  last_year: number | null;
  months: number;
  gross: Stat;
  net: Stat | null;
}
export interface WindowCosts {
  turnover_long: number;
  turnover_short: number;
  spread_paid: number | null;
}
export interface StockCosts {
  kind: "stock";
  shares: { closing_quotes: number; estimated: number; similar_stock: number; rule_of_thumb: number } | null;
  windows: ByWindow<WindowCosts | null>;
  half: { outcome: Outcome; changes: boolean };
  double: { outcome: Outcome; changes: boolean };
}
export interface MarketCosts {
  kind: "market";
  position_changes: number;
  break_even_one_way: number | null;
}
type Links = { spec: string | null; code: string | null; review: string | null };
/** The file of a paper without an outcome. */
export interface UnfinishedPaper extends Header, UnfinishedRow {
  links: Links;
  /** Why the paper is not tested. null in every other state. */
  not_tested_reason: string | null;
}
/** The returns before costs, and what was paid in each block of months, one block after the other. */
export interface Series {
  first_month: number;
  gross: number[];
  cost_blocks: { months: number; cost: number }[] | null;
}
/** The strategy's returns less its benchmark's, before costs, added up over five calendar years or more. */
export interface Block {
  first_year: number;
  last_year: number;
  months: number;
  sum: number;
}
export interface Card extends Header {
  state: typeof FINISHED;
  id: string;
  title: string;
  authors: string[];
  year: number;
  journal: string;
  kind: Kind;
  category: string | null;
  signal: string;
  rules: { id: string; text: string; source: string; basis: "stated" | "translation" }[];
  ambiguities: { question: string; choice: string }[];
  links: Links;
  outcome: Outcome;
  tags: Tag[];
  reason: string;
  negative_since_publication: boolean;
  evidence: Evidence;
  evidence_note: string | null;
  replication: Replication;
  replication_note: string | null;
  /** Our number divided by the paper's, for the paper's own years. */
  paper_ratio: { mean: number | null; t_stat: number | null } | null;
  windows: ByWindow<CardWindow>;
  retained: { share: number; low: number | null; high: number | null; level: number } | null;
  sharpe_post: number | null;
  series: Series | null;
  series_note: string | null;
  blocks: Block[] | null;
  costs: StockCosts | MarketCosts | null;
  checks: {
    lookahead: { name: CheckName; result: (typeof CHECK_RESULTS)[number] }[];
    thin_months: number | null;
    stocks_long: (typeof STOCK_BANDS)[number] | null;
    stocks_short: (typeof STOCK_BANDS)[number] | null;
  };
}

/* ---- the parser ---- */

export class DataError extends Error {
  readonly field: string;
  constructor(field: string, problem: string) {
    super(`field ${field}: ${problem}`);
    this.field = field;
    this.name = "DataError";
  }
}

type Check<T> = (value: unknown, field: string) => T;

function need(ok: boolean, field: string, problem: string): asserts ok {
  if (!ok) throw new DataError(field, problem);
}

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

/** Every listed field must be there and no other may be. */
const object =
  <T extends object>(fields: { [K in keyof T]-?: Check<T[K]> }): Check<T> =>
  (value, field) => {
    need(isObject(value), field || "(file)", "must be an object");
    const at = (name: string) => (field ? `${field}.${name}` : name);
    for (const name of Object.keys(value)) need(Object.hasOwn(fields, name), at(name), "is not in the contract");
    const out: Partial<T> = {};
    for (const name of Object.keys(fields) as (keyof T & string)[]) {
      need(Object.hasOwn(value, name), at(name), "is missing");
      out[name] = fields[name](value[name], at(name));
    }
    return out as T;
  };

const list =
  <T>(item: Check<T>, min = 0): Check<T[]> =>
  (value, field) => {
    need(Array.isArray(value), field, "must be a list");
    need(value.length >= min, field, `must have at least ${min} item(s)`);
    return value.map((v, i) => item(v, `${field}[${i}]`));
  };

const word =
  <const W extends string>(allowed: readonly W[]): Check<W> =>
  (value, field) => {
    need(typeof value === "string" && (allowed as readonly string[]).includes(value), field, `must be one of ${allowed.join(", ")}`);
    return value as W;
  };

const text: Check<string> = (value, field) => {
  need(typeof value === "string" && value.trim() !== "", field, "must be text that is not empty");
  return value;
};

const pattern =
  (shape: RegExp, words: string): Check<string> =>
  (value, field) => {
    need(typeof value === "string" && shape.test(value), field, `must be ${words}`);
    return value;
  };

const yesNo: Check<boolean> = (value, field) => {
  need(typeof value === "boolean", field, "must be true or false");
  return value;
};

const number =
  (low: number, high: number): Check<number> =>
  (value, field) => {
    need(typeof value === "number" && Number.isFinite(value), field, "must be a number");
    need(value >= low && value <= high, field, `must be between ${low} and ${high}`);
    return value;
  };

const whole =
  (low: number, high: number): Check<number> =>
  (value, field) => {
    need(Number.isInteger(number(low, high)(value, field)), field, "must be a whole number");
    return value as number;
  };

const orNull =
  <T>(check: Check<T>): Check<T | null> =>
  (value, field) =>
    value === null ? null : check(value, field);

const RETURN = number(-10, 10);
const YEAR = whole(1900, 2099);
const MONTH: Check<number> = (value, field) => {
  const month = whole(190001, 209912)(value, field);
  need(month % 100 >= 1 && month % 100 <= 12, field, "must be a month written yyyymm");
  return month;
};
const ID = pattern(/^[a-z][a-z0-9_]{2,39}$/, "3 to 40 small letters, digits or underscores, starting with a letter");
const REPO_PATH = pattern(/^[A-Za-z0-9_][A-Za-z0-9_.-]*(\/[A-Za-z0-9_][A-Za-z0-9_.-]*)*$/, "a path inside the repository");
const SHARE = number(0, 1);

const HEADER: { [K in keyof Header]: Check<Header[K]> } = {
  schema: word([SCHEMA]),
  fake: yesNo,
  provisional: yesNo,
  uses_wrds: yesNo,
  protocol_version: text,
  data_through: MONTH,
};
const DAY = pattern(/^20[0-9]{2}-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$/, "a day written yyyy-mm-dd");
const IDENTITY = { id: ID, title: text, authors: list(text, 1), year: YEAR, kind: word(KINDS) };
const UNFINISHED = { ...IDENTITY, title: orNull(text), journal: text, state: word(STATES) };
const LINKS = object<Links>({ spec: orNull(REPO_PATH), code: orNull(REPO_PATH), review: orNull(REPO_PATH) });
const byWindow = <T>(check: Check<T>) => ({ own: check, gap: check, post: check });

const interval: Check<Interval> = (value, field) => {
  const v = object<Interval>({ mean: RETURN, low: RETURN, high: RETURN })(value, field);
  need(v.low <= v.mean && v.mean <= v.high, field, "must have low <= mean <= high");
  return v;
};
const pooledRow = object<ByWindow<Interval | null>>(byWindow(orNull(interval)));
const pooled: Check<Pooled> = (value, field) => {
  const p = object<Pooled>({
    level: SHARE,
    papers: object<ByWindow<number>>(byWindow(whole(0, 10000))),
    gross: pooledRow,
    net: pooledRow,
  })(value, field);
  for (const name of WINDOWS)
    for (const basis of ["gross", "net"] as const)
      need((p[basis][name] === null) === (p.papers[name] === 0), `${field}.${basis}.${name}`, "must be null exactly when no paper is in it");
  return p;
};

const pooledMarket: Check<PooledMarket> = (value, field) => {
  const p = object<PooledMarket>({ level: SHARE, papers: object<ByWindow<number>>(byWindow(whole(0, 10000))), gross: pooledRow })(value, field);
  for (const name of WINDOWS)
    need((p.gross[name] === null) === (p.papers[name] === 0), `${field}.gross.${name}`, "must be null exactly when no paper is in it");
  return p;
};

/** Tags that contradict the outcome are refused, so a card can never say two things at once. */
function checkTags(outcome: Outcome, tags: Tag[], where: string) {
  const has = (tag: Tag) => tags.includes(tag);
  const leaning = has("leaning_still_works") || has("leaning_faded");
  need(new Set(tags).size === tags.length, where, "has a tag twice");
  need(!has("weaker") || outcome === "still_works", where, '"weaker" belongs to still_works only');
  need(!has("robust") || outcome === "still_works" || outcome === "faded", where, '"robust" belongs to still_works or faded');
  need(!leaning || outcome === "too_early", where, "a leaning belongs to too_early only");
  need(!(has("leaning_still_works") && has("leaning_faded")), where, "has both leanings");
  need(!has("before_costs") || outcome !== "no_profit_after_costs", where, "before_costs cannot go with no_profit_after_costs");
}

export function parseScoreboard(value: unknown): Scoreboard {
  const board = object<Scoreboard>({
    ...HEADER,
    as_of: orNull(DAY),
    totals: object<Scoreboard["totals"]>({
      planned: whole(0, 10000),
      finished: whole(0, 10000),
      outcomes: object<Record<Outcome, number>>({
        still_works: whole(0, 10000),
        faded: whole(0, 10000),
        never_worked: whole(0, 10000),
        no_profit_after_costs: whole(0, 10000),
        too_early: whole(0, 10000),
      }),
      pooled: orNull(pooled),
      pooled_market: orNull(pooledMarket),
    }),
    papers: list(
      object<ScoreboardRow>({
        ...IDENTITY,
        category: orNull(text),
        outcome: word(OUTCOMES),
        tags: list(word(TAGS)),
        evidence: word(EVIDENCE),
        replication: word(REPLICATION),
        mean: object<ByWindow<number | null>>(byWindow(orNull(RETURN))),
        retained: orNull(number(-1000, 1000)),
        sharpe_post: orNull(number(-100, 100)),
      }),
    ),
    unfinished: list(object<UnfinishedRow>(UNFINISHED)),
  })(value, "");

  const ids = [...board.papers, ...board.unfinished].map((p) => p.id);
  ids.forEach((id, i) => need(ids.indexOf(id) === i, "papers", `has the id ${id} twice`));
  board.papers.forEach((p, i) => checkTags(p.outcome, p.tags, `papers[${i}].tags`));
  need(board.totals.finished === board.papers.length, "totals.finished", "must equal the number of papers");
  need(board.totals.planned === ids.length, "totals.planned", "must equal the number of papers listed");
  need(board.provisional || board.unfinished.every((p) => p.state === "not_tested"), "provisional", "must be true while a paper has no outcome");
  const inPool = Object.values(board.totals.pooled?.papers ?? {});
  const priced = board.papers.filter((p) => !p.tags.includes("before_costs"));
  need((board.totals.pooled === null) === (priced.length === 0), "totals.pooled", "must be null exactly when no paper is judged after costs");
  const market = board.papers.filter((p) => p.kind === "market").length;
  need(Object.values(board.totals.pooled_market?.papers ?? {}).every((n) => n <= market), "totals.pooled_market.papers", "is more than the market papers with an outcome");
  need(inPool.every((n) => n <= board.papers.length), "totals.pooled.papers", "is more than the papers with an outcome");
  for (const outcome of OUTCOMES) {
    const count = board.papers.filter((p) => p.outcome === outcome).length;
    need(board.totals.outcomes[outcome] === count, `totals.outcomes.${outcome}`, `is not the number of such papers (${count})`);
  }
  return board;
}

const stat = object<Stat>({ mean: orNull(RETURN), t_stat: orNull(number(-1000, 1000)) });
const scaled = object<{ outcome: Outcome; changes: boolean }>({ outcome: word(OUTCOMES), changes: yesNo });
const stockCosts = object<StockCosts>({
  kind: word(["stock"]),
  shares: orNull(
    object<NonNullable<StockCosts["shares"]>>({ closing_quotes: SHARE, estimated: SHARE, similar_stock: SHARE, rule_of_thumb: SHARE }),
  ),
  windows: object<StockCosts["windows"]>(
    byWindow(orNull(object<WindowCosts>({ turnover_long: number(0, 10), turnover_short: number(0, 10), spread_paid: orNull(SHARE) }))),
  ),
  half: scaled,
  double: scaled,
});
const marketCosts = object<MarketCosts>({
  kind: word(["market"]),
  position_changes: whole(0, 100000),
  break_even_one_way: orNull(number(-10, 10)),
});
const costs: Check<StockCosts | MarketCosts> = (value, field) => {
  need(isObject(value), field, "must be an object");
  return word(KINDS)(value.kind, `${field}.kind`) === "stock" ? stockCosts(value, field) : marketCosts(value, field);
};

/** The month n months after a yyyymm month. */
export function addMonths(month: number, n: number): number {
  const count = Math.floor(month / 100) * 12 + (month % 100) - 1 + n;
  return Math.floor(count / 12) * 100 + (count % 12) + 1;
}

/** The return of each month after costs: a month pays the average of its block. */
export function netReturns(series: Series): number[] | null {
  if (series.cost_blocks === null) return null;
  const paid = series.cost_blocks.flatMap((block) => Array<number>(block.months).fill(block.cost / block.months));
  return series.gross.map((g, i) => g - paid[i]);
}

/** The file of a paper: a card, or the little there is to say before it has an outcome. */
export function parsePaper(value: unknown): Card | UnfinishedPaper {
  const finished = isObject(value) && value.state === FINISHED;
  return finished ? parseCard(value) : parseUnfinished(value);
}

function parseUnfinished(value: unknown): UnfinishedPaper {
  const paper = object<UnfinishedPaper>({ ...HEADER, ...UNFINISHED, links: LINKS, not_tested_reason: orNull(text) })(value, "");
  need((paper.not_tested_reason !== null) === (paper.state === "not_tested"), "not_tested_reason", "must be given exactly when the paper is not tested");
  return paper;
}

export function parseCard(value: unknown): Card {
  const card = object<Card>({
    ...HEADER,
    state: word([FINISHED]),
    ...IDENTITY,
    journal: text,
    category: orNull(text),
    signal: text,
    rules: list(
      object<Card["rules"][number]>({ id: text, text, source: text, basis: word(["stated", "translation"]) }),
      1,
    ),
    ambiguities: list(object<Card["ambiguities"][number]>({ question: text, choice: text })),
    links: LINKS,
    outcome: word(OUTCOMES),
    tags: list(word(TAGS)),
    reason: text,
    negative_since_publication: yesNo,
    evidence: word(EVIDENCE),
    evidence_note: orNull(text),
    replication: word(REPLICATION),
    replication_note: orNull(text),
    paper_ratio: orNull(
      object<NonNullable<Card["paper_ratio"]>>({ mean: orNull(number(-1e6, 1e6)), t_stat: orNull(number(-1e6, 1e6)) }),
    ),
    windows: object<ByWindow<CardWindow>>(
      byWindow(
        object<CardWindow>({
          first_year: orNull(YEAR),
          last_year: orNull(YEAR),
          months: whole(0, 2400),
          gross: stat,
          net: orNull(stat),
        }),
      ),
    ),
    retained: orNull(
      object<NonNullable<Card["retained"]>>({
        share: number(-1000, 1000),
        low: orNull(number(-1000, 1000)),
        high: orNull(number(-1000, 1000)),
        level: SHARE,
      }),
    ),
    sharpe_post: orNull(number(-100, 100)),
    series: orNull(
      object<Series>({
        first_month: MONTH,
        gross: list(RETURN, 1),
        cost_blocks: orNull(list(object<NonNullable<Series["cost_blocks"]>[number]>({ months: whole(1, 2400), cost: number(0, 1000) }), 1)),
      }),
    ),
    series_note: orNull(text),
    blocks: orNull(list(object<Block>({ first_year: YEAR, last_year: YEAR, months: whole(1, 2400), sum: number(-1000, 1000) }))),
    costs: orNull(costs),
    checks: object<Card["checks"]>({
      lookahead: list(object<Card["checks"]["lookahead"][number]>({ name: word(CHECKS), result: word(CHECK_RESULTS) })),
      thin_months: orNull(whole(0, 2400)),
      stocks_long: orNull(word(STOCK_BANDS)),
      stocks_short: orNull(word(STOCK_BANDS)),
    }),
  })(value, "");

  checkTags(card.outcome, card.tags, "tags");
  checkWindows(card);
  checkCosts(card);
  checkSeries(card);
  checkBlocks(card);
  return card;
}

/** A market strategy holds the source's own returns in many months, and the source forbids passing them on. */
function checkBlocks({ kind, blocks, series, evidence, evidence_note, windows }: Card) {
  need((blocks === null) === (kind !== "market"), "blocks", "must be given exactly for a market strategy");
  if (blocks === null) return;
  need(series === null, "series", "a market strategy shows no monthly returns");
  need(evidence === "public_series", "evidence", "a market strategy is a rule applied to a public series");
  need(evidence_note !== null, "evidence_note", "must say whose returns the strategy is built on");
  blocks.forEach((block, i) => {
    const length = block.last_year - block.first_year + 1;
    need(length >= MIN_BLOCK_YEARS, `blocks[${i}]`, `must cover at least ${MIN_BLOCK_YEARS} calendar years`);
    need(block.months <= length * 12 && block.months > (length - 1) * 12, `blocks[${i}].months`, "does not fit the years");
    need(i === 0 || block.first_year === blocks[i - 1].last_year + 1, `blocks[${i}].first_year`, "must follow the block before");
  });
  for (const name of WINDOWS)
    need((windows[name].gross.mean === null) === windows[name].months < MIN_MONTHS, `windows.${name}.gross.mean`, `must be null exactly when there are fewer than ${MIN_MONTHS} months`);
  const last = windows.post.last_year;
  need(blocks.length === 0 || last === null || blocks[blocks.length - 1].last_year === last, "blocks", "must end with the last window");
}

function checkWindows(card: Card) {
  const grossOnly = card.tags.includes("before_costs");
  for (const name of WINDOWS) {
    const w = card.windows[name];
    const at = `windows.${name}`;
    need((w.first_year === null) === (w.months === 0), `${at}.first_year`, "must be null exactly when the window has no months");
    need((w.last_year === null) === (w.months === 0), `${at}.last_year`, "must be null exactly when the window has no months");
    need((w.net === null) === grossOnly, `${at}.net`, 'must be null exactly when the tag "before_costs" is set');
    if (w.first_year === null || w.last_year === null) continue;
    need(w.first_year <= w.last_year, `${at}.last_year`, "is before first_year");
    need(name === "post" ? w.first_year > card.year : w.last_year <= card.year, at, "is on the wrong side of the publication year");
  }
}

function checkCosts(card: Card) {
  const { costs, kind, outcome } = card;
  need(costs === null || costs.kind === kind, "costs.kind", "must be the paper's kind");
  need(kind !== "market" || costs !== null, "costs", "is needed for a market strategy");
  need(kind !== "market" || card.tags.includes("before_costs"), "tags", "a market strategy is judged before costs");
  if (kind === "market") return;
  need((costs === null) === card.tags.includes("before_costs"), "costs", "must be given exactly when there is a net series");
  if (costs?.kind !== "stock") return;
  const sum = Object.values(costs.shares ?? { all: 1 }).reduce((a, b) => a + b, 0);
  need(Math.abs(sum - 1) < 0.0201, "costs.shares", "must add up to 1"); // four shares, each rounded to two decimals
  for (const size of ["half", "double"] as const)
    need(costs[size].changes === (costs[size].outcome !== outcome), `costs.${size}.changes`, "does not match the outcomes");
}

/** The series must be the one the window table was computed from: same months, same means. */
function checkSeries(card: Card) {
  const { series, windows } = card;
  need((series === null) === (card.series_note !== null), "series_note", "must be given exactly when the series is null");
  if (series === null) return;
  const grossOnly = card.tags.includes("before_costs");
  need((series.cost_blocks === null) === grossOnly, "series.cost_blocks", 'must be null exactly when the tag "before_costs" is set');
  const covered = series.cost_blocks?.reduce((total, block) => total + block.months, 0) ?? series.gross.length;
  need(covered === series.gross.length, "series.cost_blocks", "must cover the months of series.gross");
  const returns = { gross: series.gross, net: netReturns(series) };
  need(
    addMonths(series.first_month, series.gross.length - 1) <= card.data_through,
    "series.gross",
    "runs past data_through",
  );
  let start = 0;
  for (const name of WINDOWS) {
    const w = windows[name];
    const end = start + w.months;
    need(end <= series.gross.length, `windows.${name}.months`, "does not match the length of the series");
    if (w.months > 0) {
      const first = Math.floor(addMonths(series.first_month, start) / 100);
      const last = Math.floor(addMonths(series.first_month, end - 1) / 100);
      need(w.first_year === first, `windows.${name}.first_year`, `does not match the series (${first})`);
      need(w.last_year === last, `windows.${name}.last_year`, `does not match the series (${last})`);
    }
    for (const basis of ["gross", "net"] as const) {
      const values = returns[basis];
      const given = w[basis]?.mean ?? null;
      if (values === null) continue;
      need((given === null) === w.months < MIN_MONTHS, `windows.${name}.${basis}.mean`, `must be null exactly when there are fewer than ${MIN_MONTHS} months`);
      if (given === null) continue;
      const mean = values.slice(start, end).reduce((a, b) => a + b, 0) / w.months;
      need(Math.abs(mean - given) <= 0.000051, `windows.${name}.${basis}.mean`, "does not match the mean of the series");
    }
    start = end;
  }
  need(start === series.gross.length, "series.gross", "has months outside the three windows");
}

/** The scoreboard row a card stands for. The build refuses a scoreboard that says something else. */
export function rowOf(card: Card): ScoreboardRow {
  const mean = (name: WindowName) => (card.windows[name].net ?? card.windows[name].gross).mean;
  return {
    id: card.id,
    title: card.title,
    authors: card.authors,
    year: card.year,
    kind: card.kind,
    category: card.category,
    outcome: card.outcome,
    tags: card.tags,
    evidence: card.evidence,
    replication: card.replication,
    mean: { own: mean("own"), gap: mean("gap"), post: mean("post") },
    retained: card.retained?.share ?? null,
    sharpe_post: card.sharpe_post,
  };
}

export const unfinishedRowOf = ({ id, title, authors, year, journal, kind, state }: UnfinishedPaper): UnfinishedRow => ({
  id, title, authors, year, journal, kind, state,
});

/** Scoreboard and files must be the same set of papers and agree on every shared field. */
export function checkAgreement(board: Scoreboard, cards: Map<string, Card>, unfinished: Map<string, UnfinishedPaper> = new Map()) {
  const agree = <P extends Header, R extends { id: string }>(name: string, rows: R[], files: Map<string, P>, expect: (file: P) => R) => {
    const listed = new Set(rows.map((row) => row.id));
    for (const id of files.keys()) need(listed.has(id), name, `has no row for papers/${id}.json`);
    rows.forEach((row, i) => {
      const file = files.get(row.id);
      need(file !== undefined, `${name}[${i}].id`, `has no file papers/${row.id}.json`);
      const expected = expect(file);
      for (const key of Object.keys(expected) as (keyof R & string)[])
        need(JSON.stringify(row[key]) === JSON.stringify(expected[key]), `${name}[${i}].${key}`, `does not match papers/${row.id}.json`);
      for (const key of ["fake", "provisional", "protocol_version", "data_through"] as const)
        need(file[key] === board[key], key, `does not match papers/${row.id}.json`);
    });
  };
  agree("papers", board.papers, cards, rowOf);
  agree("unfinished", board.unfinished, unfinished, unfinishedRowOf);
}
