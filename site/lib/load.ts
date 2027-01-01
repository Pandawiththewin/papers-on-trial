import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { checkAgreement, parseCard, parseScoreboard, type Card, type Scoreboard } from "./contract.ts";

export interface SiteData {
  board: Scoreboard;
  cards: Map<string, Card>;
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
  for (const file of readdirSync(join(folder, "papers")).sort()) {
    const card = readWith(folder, `papers/${file}`, parseCard);
    if (file !== `${card.id}.json`) throw new Error(`data/papers/${file}: field id: must match the file name`);
    cards.set(card.id, card);
  }
  try {
    checkAgreement(board, cards);
  } catch (error) {
    throw new Error(`data/scoreboard.json: ${(error as Error).message}`);
  }
  return { board, cards };
}

let loaded: SiteData | undefined;

export function siteData(): SiteData {
  return (loaded ??= loadFrom(join(process.cwd(), "data")));
}
