import { cpSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import {
  DataError, MARKET_OUTCOMES, TAGS, addMonths, checkAgreement, netReturns, parseCard, parsePaper, parseScoreboard, rowOf,
} from "../lib/contract.ts";
import { DEMO_FOLDER, REAL_FOLDER, loadFrom, loadSite } from "../lib/load.ts";
import { goodBoard, goodCard, goodMarketCard, unfinishedPaper } from "./fixtures.ts";

/** Change one value deep inside a copy; undefined removes the field. */
function broken(good: object, path: string, value: unknown): unknown {
  const copy = structuredClone(good) as Record<string, unknown>;
  const steps = path.split(".");
  const last = steps.pop()!;
  const parent = steps.reduce((at, step) => at[step] as Record<string, unknown>, copy);
  if (value === undefined) delete parent[last];
  else parent[last] = value;
  return copy;
}

function fieldOf(parse: () => unknown): string {
  try {
    parse();
  } catch (error) {
    if (error instanceof DataError) return error.field;
    throw error;
  }
  return "no error";
}

describe("a card", () => {
  it("is read unchanged when it is good", () => {
    expect(parseCard(goodCard())).toEqual(goodCard());
  });

  it("may leave out its series if it says why", () => {
    const card = { ...goodCard(), series: null, series_note: "The source's terms do not allow it." };
    expect(parseCard(card).series).toBeNull();
  });

  // The change, its new value, and the field the error must name.
  it.each<[string, unknown, string?]>([
    ["schema", "pot.site/2"],
    ["fake", undefined],
    ["fake", "false"],
    ["uses_wrds", 1],
    ["data_through", 200513],
    ["id", "Demo 1"],
    ["title", "  "],
    ["authors", []],
    ["authors", ["A. Example", 7], "authors[1]"],
    ["year", 2003.5],
    ["kind", "bond"],
    ["extra", 1],
    ["rules", []],
    ["rules.0.basis", "guessed", "rules[0].basis"],
    ["links.code", "https://example.com/x"],
    ["links.code", "../secret"],
    ["outcome", "not_tested"],
    ["state", "coded"],
    ["paper_ratio.mean", "close"],
    ["tags", ["robust", "robust"]],
    ["tags", ["weaker"]],
    ["tags", ["leaning_faded"]],
    ["evidence", "rebuilt"],
    ["replication", "close"],
    ["windows.own.months", -1],
    ["windows.own.gross.mean", "0.02"],
    ["windows.own.gross.mean", 0.021],
    ["windows.own.gross.mean", null],
    ["windows.gap.months", 12, "windows.gap.last_year"],
    ["windows.gap.net", null],
    ["windows.post.first_year", 2003, "windows.post"],
    ["windows.post.months", 25],
    ["retained.share", Number.NaN],
    ["series", null, "series_note"],
    ["series.first_month", 200000],
    ["series.cost_blocks", null],
    ["series.cost_blocks", [{ months: 71, cost: 0.1 }]],
    ["series.cost_blocks.0", { months: 12, cost: 0.05 }, "windows.own.net.mean"],
    ["series.gross.3", 11, "series.gross[3]"],
    ["costs", null],
    ["blocks", []],
    ["costs.kind", "market", "costs.position_changes"],
    ["costs.shares.estimated", 0.43, "costs.shares"],
    ["costs.windows.gap.turnover_long", -0.1],
    ["checks.thin_months", "1-12"],
    ["costs.double.changes", false],
    ["checks.lookahead.0.result", "maybe", "checks.lookahead[0].result"],
    ["checks.stocks_long", 150],
  ])("with %s set to %j is refused", (path, value, field = path) => {
    const named = fieldOf(() => parseCard(broken(goodCard(), path, value)));
    // A wrong kind of cost object is refused at its first field that does not belong.
    if (path === "costs.kind") expect(named).toMatch(/^costs\./);
    else expect(named).toBe(field);
  });

  it("takes the average cost of a block off each of its months", () => {
    // By hand: 0.06 over two months is 0.03 a month, then 0.01 over one month.
    const net = netReturns({ first_month: 200001, gross: [0.05, 0.02, 0.03], cost_blocks: [{ months: 2, cost: 0.06 }, { months: 1, cost: 0.01 }] })!;
    [0.02, -0.01, 0.02].forEach((value, i) => expect(net[i]).toBeCloseTo(value, 12));
    expect(netReturns({ first_month: 200001, gross: [0.05], cost_blocks: null })).toBeNull();
  });

  it("is refused when it is not an object", () => {
    expect(fieldOf(() => parseCard([]))).toBe("(file)");
  });
});

describe("the card of a whole-market paper", () => {
  it("is read unchanged when it is good", () => {
    expect(parseCard(goodMarketCard())).toEqual(goodMarketCard());
    expect(parseCard({ ...goodMarketCard(), blocks: [] }).blocks).toEqual([]);
  });

  it.each<[string, unknown, string?]>([
    ["series", goodCard().series, "series_note"],
    ["series_note", null],
    ["blocks", null],
    ["blocks.0.first_year", 2001, "blocks[0].months"],
    ["blocks.0", { first_year: 2002, last_year: 2005, months: 48, sum: 0.1 }, "blocks[0]"],
    ["blocks.1", { first_year: 2007, last_year: 2011, months: 60, sum: 0.1 }, "blocks[1].first_year"],
    ["blocks.0", { first_year: 1999, last_year: 2004, months: 72, sum: 0.1 }, "blocks"],
    ["evidence", "stock_level"],
    ["evidence_note", null],
    ["costs", null],
    ["tags", []],
    ["windows.own.gross.mean", null],
    ["outcome", "no_profit_after_costs", "tags"],
  ])("with %s set to %j is refused", (path, value, field = path) => {
    const named = fieldOf(() => parseCard(broken(goodMarketCard(), path, value)));
    if (path === "tags") expect(named).toMatch(/^windows|^tags/);
    else expect(named).toBe(field);
  });

  it("cannot show its months", () => {
    const { first_month, gross } = goodCard().series!;
    const card = { ...goodMarketCard(), series_note: null, series: { first_month, gross, cost_blocks: null } };
    expect(fieldOf(() => parseCard(card))).toBe("series");
  });
});

describe("a paper without an outcome", () => {
  it("says why exactly when it is not tested", () => {
    const closed = { ...unfinishedPaper(), state: "not_tested" };
    expect(fieldOf(() => parsePaper(closed))).toBe("not_tested_reason");
    expect(parsePaper({ ...closed, not_tested_reason: "No data." }).state).toBe("not_tested");
    expect(fieldOf(() => parsePaper({ ...unfinishedPaper(), not_tested_reason: "No data." }))).toBe("not_tested_reason");
  });

  it("is read unchanged, and may have no title", () => {
    expect(parsePaper(unfinishedPaper())).toEqual(unfinishedPaper());
  });
  it.each<[string, unknown]>([["sharpe_post", 0.3], ["outcome", "faded"], ["state", "nearly"], ["links", undefined]])(
    "with %s set to %j is refused",
    (path, value) => expect(fieldOf(() => parsePaper(broken(unfinishedPaper(), path, value)))).toBe(path),
  );
});

describe("the scoreboard", () => {
  it("is read unchanged when it is good", () => {
    expect(parseScoreboard(goodBoard())).toEqual(goodBoard());
  });

  it.each<[string, unknown, string?]>([
    ["totals.finished", 2],
    ["totals.planned", 1],
    ["totals.planned", 3],
    ["provisional", false],
    ["as_of", "2027-02-30 10:00"],
    ["totals.pooled", null],
    ["totals.pooled_market", undefined],
    ["totals.pooled.papers.own", 2, "totals.pooled.papers"],
    ["totals.pooled.papers.gap", 1, "totals.pooled.gross.gap"],
    ["totals.pooled.net.own", null],
    ["totals.outcomes.faded", 0],
    ["totals.pooled.gross.own.low", 0.02, "totals.pooled.gross.own"],
    ["unfinished.0.id", "demo_001", "papers"],
    ["unfinished.0.state", "", "unfinished[0].state"],
    ["unfinished.0.mean", 0.01, "unfinished[0].mean"],
    ["papers.0.mean.own", undefined, "papers[0].mean.own"],
  ])("with %s set to %j is refused", (path, value, field = path) => {
    expect(fieldOf(() => parseScoreboard(broken(goodBoard(), path, value)))).toBe(field);
  });

  it("is final once every paper has an outcome or is not tested", () => {
    const board = { ...goodBoard(), provisional: false };
    board.unfinished[0].state = "not_tested";
    expect(parseScoreboard(board).provisional).toBe(false);
  });

  it("shows whole-market papers in an average of their own", () => {
    const card = goodMarketCard();
    const board = goodBoard();
    const interval = { mean: 0.01, low: 0.005, high: 0.015 };
    const pooled_market = { level: 0.9, papers: { own: 1, gap: 0, post: 1 }, gross: { own: interval, gap: null, post: interval } };
    board.papers = [rowOf(card)];
    board.totals = { ...board.totals, pooled: null, pooled_market };
    expect(parseScoreboard(board).totals.pooled_market).toEqual(pooled_market);
    expect(fieldOf(() => parseScoreboard(broken(board, "totals.pooled_market.papers.own", 2)))).toBe("totals.pooled_market.papers");
    expect(fieldOf(() => parseScoreboard(broken(board, "totals.pooled_market.papers.gap", 1)))).toBe("totals.pooled_market.gross.gap");
    expect(fieldOf(() => parseScoreboard(broken(board, "totals.pooled", goodBoard().totals.pooled)))).toBe("totals.pooled");
  });

  it("may have no paper with an outcome yet", () => {
    const board = goodBoard();
    board.papers = [];
    board.totals = { planned: 1, finished: 0, outcomes: { ...board.totals.outcomes, faded: 0 }, pooled: null, pooled_market: null };
    expect(parseScoreboard(board).papers).toEqual([]);
  });

  it("must agree with the cards", () => {
    const card = parseCard(goodCard());
    const board = goodBoard();
    const other = new Map([["demo_002", unfinishedPaper()]]);
    checkAgreement(board, new Map([[card.id, card]]), other);
    expect(fieldOf(() => checkAgreement(board, new Map([[card.id, card]])))).toBe("unfinished[0].id");
    expect(fieldOf(() => checkAgreement(board, new Map([[card.id, { ...card, fake: false }]]), other))).toBe("fake");
    board.papers[0].retained = 0.5;
    expect(fieldOf(() => checkAgreement(board, new Map([[card.id, card]])))).toBe("papers[0].retained");
    expect(fieldOf(() => checkAgreement(board, new Map()))).toBe("papers[0].id");
  });
});

describe("loading a folder", () => {
  const folders: string[] = [];
  afterEach(() => folders.splice(0).forEach((folder) => rmSync(folder, { recursive: true })));

  it("names the file and the field of a bad value", () => {
    const folder = mkdtempSync(join(tmpdir(), "pot-site-"));
    folders.push(folder);
    cpSync(DEMO_FOLDER, folder, { recursive: true });
    const { cards } = loadFrom(folder);
    const id = [...cards.keys()][0];
    const path = join(folder, "papers", `${id}.json`);
    writeFileSync(path, JSON.stringify(broken(JSON.parse(readFileSync(path, "utf8")), "sharpe_post", "high")));
    expect(() => loadFrom(folder)).toThrow(`data/papers/${id}.json: field sharpe_post: must be a number`);
  });

  it("accepts the real data, which is the 15 papers of version 1, none of it made up", () => {
    const { board, cards, unfinished } = loadSite(".", undefined);
    expect(board.totals.planned).toBe(15);
    expect([...cards.values(), ...unfinished.values()].every((paper) => paper.kind === "market")).toBe(true);
    expect(cards.size + unfinished.size).toBe(board.totals.planned);
    expect([board, ...cards.values(), ...unfinished.values()].some((file) => file.fake)).toBe(false);
  });

  it("never takes made-up data for real data, or the other way round", () => {
    const root = mkdtempSync(join(tmpdir(), "pot-site-"));
    folders.push(root);
    cpSync(DEMO_FOLDER, join(root, REAL_FOLDER), { recursive: true });
    expect(() => loadSite(root, undefined)).toThrow("holds made-up data");
    cpSync(REAL_FOLDER, join(root, DEMO_FOLDER), { recursive: true });
    expect(() => loadSite(root, "demo")).toThrow("not marked as made up");
    expect(() => loadSite(root, "Demo")).toThrow("SITE_DATA");
  });

  it("accepts the demo data: 15 whole-market papers, with every outcome and tag such a paper can have", () => {
    const { board, cards, unfinished } = loadSite(".", "demo");
    expect(board.fake).toBe(true);
    expect([cards.size, unfinished.size]).toEqual([board.papers.length, board.unfinished.length]);
    expect([board.totals.planned, cards.size + unfinished.size]).toEqual([15, 15]);
    expect(new Set([...board.papers, ...board.unfinished].map((p) => p.kind))).toEqual(new Set(["market"]));
    const used = (key: "outcome" | "evidence" | "replication") => new Set(board.papers.map((p) => p[key]));
    expect(used("outcome")).toEqual(new Set(MARKET_OUTCOMES));
    expect(used("evidence")).toEqual(new Set(["public_series"]));
    expect(used("replication")).toEqual(new Set(["matched", "approximately_matched", "not_comparable"]));
    expect(new Set(board.papers.flatMap((p) => p.tags))).toEqual(new Set(TAGS));
  });
});

it("adds months across a year's end", () => {
  expect(addMonths(199911, 3)).toBe(200002);
  expect(addMonths(200001, 0)).toBe(200001);
});
