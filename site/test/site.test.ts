import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { ScoreboardRow } from "../lib/contract.ts";
import { dayName, fixed, monthName, names, paperName, percent, years } from "../lib/format.ts";
import { parseMarkdown, type Block } from "../lib/markdown.ts";
import { DEMO_NOTICE, WRDS_LINE, demoNotice, wrdsLine } from "../lib/notices.ts";
import { runningTotal, ticks, yearEnds } from "../lib/series.ts";
import { NO_FILTERS, filterRows, sortRows } from "../lib/table.ts";
import { goodBoard } from "./fixtures.ts";

const row = (id: string, change: Partial<ScoreboardRow>): ScoreboardRow => ({ ...goodBoard().papers[0], id, title: id, ...change });
const ids = (rows: ScoreboardRow[]) => rows.map((r) => r.id).join("");

describe("the table", () => {
  const rows = [
    row("a", { outcome: "too_early", sharpe_post: 2, retained: null, kind: "market", evidence: "public_series" }),
    row("b", { outcome: "still_works", sharpe_post: 0.5, retained: 0.9 }),
    row("c", { outcome: "still_works", sharpe_post: 0.8, retained: 0.7 }),
    row("d", { outcome: "faded", sharpe_post: null, retained: -0.1 }),
    row("e", { outcome: "faded", sharpe_post: -0.2, retained: 0.1 }),
  ];

  it("starts by outcome, then by the Sharpe ratio, with missing values last", () => {
    expect(ids(sortRows(rows, null))).toBe("cbeda");
  });
  it("sorts by a column both ways and keeps missing values last", () => {
    expect(ids(sortRows(rows, { key: "retained", descending: true }))).toBe("bceda");
    expect(ids(sortRows(rows, { key: "retained", descending: false }))).toBe("decba");
  });
  it("breaks ties by the default order", () => {
    expect(ids(sortRows(rows, { key: "year", descending: true }))).toBe("cbeda");
  });
  it("sorts numbers inside titles as numbers", () => {
    const titled = [row("x", { title: "Demo 10" }), row("y", { title: "Demo 9" })];
    expect(ids(sortRows(titled, { key: "title", descending: false }))).toBe("yx");
  });
  it("filters by all three choices together", () => {
    expect(ids(filterRows(rows, NO_FILTERS))).toBe("abcde");
    expect(ids(filterRows(rows, { ...NO_FILTERS, outcome: "faded" }))).toBe("de");
    expect(ids(filterRows(rows, { outcome: "too_early", kind: "market", evidence: "public_series" }))).toBe("a");
    expect(ids(filterRows(rows, { ...NO_FILTERS, outcome: "faded", kind: "market" }))).toBe("");
  });
});

describe("numbers as text", () => {
  it("writes percentages with a real minus sign", () => {
    expect(percent(0.0052)).toBe("0.52%");
    expect(percent(-0.0031)).toBe("\u22120.31%");
    expect(percent(12.345, 0)).toBe("1,235%");
    expect(percent(null)).toBe("n/a");
  });
  it("never writes minus zero", () => {
    expect(fixed(-0.001)).toBe("0.00");
    expect(fixed(-0)).toBe("0.00");
  });
  it("writes years, months and names", () => {
    expect(years(1963, 1990)).toBe("1963 to 1990");
    expect(years(1991, 1991)).toBe("1991");
    expect(years(null, null)).toBe("none");
    expect(monthName(202512)).toBe("December 2025");
    expect(dayName("2027-02-03")).toBe("3 February 2027");
    const paper = { title: null, authors: ["A", "B"], year: 1999, journal: "J" };
    expect(paperName(paper)).toBe("A and B (1999), J");
    expect(paperName({ ...paper, title: "T" })).toBe("T, A and B (1999), J");
    expect(names(["A"])).toBe("A");
    expect(names(["A", "B", "C"])).toBe("A, B and C");
  });
});

describe("the running total", () => {
  it("adds the months up", () => {
    // By hand: 0.01; 0.01 - 0.03 = -0.02; -0.02 + 0.05 = 0.03; 0.03 + 0 = 0.03.
    expect(runningTotal([0.01, -0.03, 0.05, 0])).toEqual([0.01, -0.02, 0.03, 0.03]);
  });
  it("is read off at each year's end and at the last month", () => {
    // November 1999 to February 2000, before costs 0.01, 0.02, 0.03, 0.04 and after costs 0.01 less each month:
    // December 1999: 0.01 + 0.02 = 0.03 before, 0 + 0.01 = 0.01 after.
    // February 2000: 0.03 + 0.03 + 0.04 = 0.10 before, 0.01 + 0.02 + 0.03 = 0.06 after.
    expect(yearEnds(199911, [0.01, 0.02, 0.03, 0.04], [0, 0.01, 0.02, 0.03])).toEqual([
      { year: 1999, gross: 0.03, net: 0.01 },
      { year: 2000, gross: 0.1, net: 0.06 },
    ]);
    expect(yearEnds(199912, [0.01], null)).toEqual([{ year: 1999, gross: 0.01, net: null }]);
  });
  it("gets round ticks that include zero", () => {
    expect(ticks(0.2, 0.9)).toEqual([0, 0.2, 0.4, 0.6, 0.8, 1]);
    expect(ticks(-0.5, -0.1)).toEqual([-0.5, -0.4, -0.3, -0.2, -0.1, 0]);
    expect(ticks(0, 0)).toContain(0);
  });
});

describe("what the data decides", () => {
  it("shows the demo notice while any file is made up, and only then", () => {
    expect(demoNotice([{ fake: false }, { fake: true }])).toBe(DEMO_NOTICE);
    expect(demoNotice([{ fake: false }, { fake: false }])).toBeNull();
  });
  it("shows the WRDS line only when a file used WRDS", () => {
    expect(wrdsLine([{ uses_wrds: false }, { uses_wrds: true }])).toBe(WRDS_LINE);
    expect(wrdsLine([{ uses_wrds: false }])).toBeNull();
  });
});

it("reads the Markdown the guide uses", () => {
  expect(parseMarkdown("# A *title*\n\nOne\nline with **bold** and [a link](/method/).\n\n- x\n  y\n- `z`\n")).toEqual([
    { kind: "heading", level: 1, content: [{ kind: "text", text: "A *title*" }] },
    {
      kind: "paragraph",
      content: [
        { kind: "text", text: "One line with " },
        { kind: "bold", text: "bold" },
        { kind: "text", text: " and " },
        { kind: "link", text: "a link", href: "/method/" },
        { kind: "text", text: "." },
      ],
    },
    { kind: "list", ordered: false, items: [[{ kind: "text", text: "x y" }], [{ kind: "code", text: "z" }]] },
  ]);
});

it("shows the whole guide of the repository, with no mark left over that the parser does not know", () => {
  const blocks = parseMarkdown(readFileSync("../docs/how-it-works.md", "utf8"));
  const parts = (block: Block) => (block.kind === "list" ? block.items.flat() : block.content);
  const text = blocks.flatMap(parts).filter((part) => part.kind !== "code").map((part) => part.text);
  expect(blocks.filter((block) => block.kind === "heading").length).toBeGreaterThan(10);
  expect(text.filter((words) => /\*\*|`|\]\(|^[>|#]|\n/.test(words))).toEqual([]);
});
