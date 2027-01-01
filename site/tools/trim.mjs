/** Removes the page-data files (.txt) Next writes for its own links. This site uses plain links, so nothing asks for them. */
import { readdirSync, rmdirSync, rmSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "out");

function trim(folder) {
  for (const name of readdirSync(folder)) {
    const path = join(folder, name);
    if (statSync(path).isDirectory()) trim(path);
    else if (name.endsWith(".txt")) rmSync(path);
  }
  if (readdirSync(folder).length === 0) rmdirSync(folder);
}

trim(OUT);
