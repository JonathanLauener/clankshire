// Entry point for `node --test tests/unit/`.
// Node 26 treats a directory argument of `--test` as a module path (it no longer searches the directory for
// test files); `node tests/unit` resolves to this index.js, which loads every *.test.mjs next to it.
// `node --test tests/unit/*.test.mjs` and a plain `node --test` run the same files directly.
import { readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const files = readdirSync(here).filter((n) => n.endsWith(".test.mjs")).sort();
for (const f of files) await import(pathToFileURL(join(here, f)).href);
