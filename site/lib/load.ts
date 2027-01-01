import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import {
  FINISHED, checkAgreement, parsePaper, parseScoreboard, type Card, type Scoreboard, type UnfinishedPaper,
} from "./contract.ts";

/** Real files, written by "python -m pot site-data", and made-up ones, written by "npm run demo-data". */
export const REAL_FOLDER = "data";
export const DEMO_FOLDER = "demo-data";

export interface SiteData {
  board: Scoreboard;
  cards: Map<string, Card>;
  unfinished: Map<string, UnfinishedPaper>;
}

function readWith<T>(folder: string, name: string, parse: (value: unknown) => T): T {
  try {
    return parse(JSON.parse(readFileSync(join(folder, name), "utf8")));
  } catch (error) {
    throw new Error(`data/${name}: ${error instanceof Error ? error.message : error}`);
  }
}

/** Read and check every file. Any problem throws, which stops the build. */
export function loadFrom(folder: string): SiteData {
  const board = readWith(folder, "scoreboard.json", parseScoreboard);
  const cards = new Map<string, Card>();
  const unfinished = new Map<string, UnfinishedPaper>();
  for (const file of readdirSync(join(folder, "papers")).sort()) {
    const paper = readWith(folder, `papers/${file}`, parsePaper);
    if (file !== `${paper.id}.json`) throw new Error(`data/papers/${file}: field id: must match the file name`);
    if (paper.state === FINISHED) cards.set(paper.id, paper);
    else unfinished.set(paper.id, paper);
  }
  try {
    checkAgreement(board, cards, unfinished);
  } catch (error) {
    throw new Error(`data/scoreboard.json: ${(error as Error).message}`);
  }
  return { board, cards, unfinished };
}

/** The made-up files only when asked for by name, and then only made-up ones. Otherwise real ones only. */
export function loadSite(root: string, wanted: string | undefined): SiteData {
  if (wanted && wanted !== "demo") throw new Error('SITE_DATA may only be "demo" or left out');
  const demo = wanted === "demo";
  const data = loadFrom(join(root, demo ? DEMO_FOLDER : REAL_FOLDER));
  if (data.board.fake !== demo)
    throw new Error(demo ? `${DEMO_FOLDER}/ holds data that is not marked as made up` : `${REAL_FOLDER}/ holds made-up data`);
  return data;
}

let loaded: SiteData | undefined;

export function siteData(): SiteData {
  return (loaded ??= loadSite(process.cwd(), process.env.SITE_DATA));
}
