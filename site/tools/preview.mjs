/** Serves the built site from site/out on this computer only: npm run preview, then stop it with Ctrl+C. */
import { createReadStream, statSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, extname, join, normalize, sep } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "out");
const BASE = process.env.SITE_BASE_PATH ?? "";
const PORT = Number(process.env.PORT ?? 4173);
const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml",
  ".txt": "text/plain; charset=utf-8", ".json": "application/json", ".ico": "image/x-icon", ".png": "image/png",
};
const isFile = (path) => statSync(path, { throwIfNoEntry: false })?.isFile() ?? false;

createServer((request, response) => {
  let path = "";
  try {
    path = decodeURIComponent(new URL(request.url, "http://localhost").pathname);
  } catch { /* a broken address gets the 404 page */ }
  let file = path.startsWith(BASE) ? normalize(join(ROOT, path.slice(BASE.length))) : "";
  if (file.endsWith(sep) || file === ROOT) file = join(file, "index.html");
  const found = file.startsWith(ROOT + sep) && isFile(file);
  if (!found) file = join(ROOT, "404.html");
  response.writeHead(found ? 200 : 404, { "content-type": TYPES[extname(file)] ?? "application/octet-stream" });
  createReadStream(file).on("error", () => response.end()).pipe(response);
}).listen(PORT, "127.0.0.1", () => console.log(`http://localhost:${PORT}${BASE}/ (process ${process.pid})`));
