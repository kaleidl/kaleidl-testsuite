/**
 * The fuzz runner of the TypeScript port (kaleidl/kaleidl-ts).
 *
 *   node --experimental-strip-types --import tsx \
 *     tools/runners/runner_ts.mts <profile.yaml> <tree.json> [labels.json]
 *
 * Loads the profile through kaleidl/node's `loadProfileFile` (the
 * file-system loader over the pure core), labels the document tree and
 * writes the labels map to stdout as JSON: element id ->
 * { assignment, reference }, the two forms of the suite's expected maps.
 * Elements the engine labeled not at all are absent, exactly as in the
 * expected maps.
 *
 * The optional labels JSON is the host label catalog of MN 112 "Label
 * catalog messages": message id -> Fluent pattern, the language selection
 * of the suite's `-fr` vector runs.
 *
 * The port is imported from its checkout rather than through a package
 * name: this runner lives in the testsuite repository, which carries no
 * node_modules, so the fuzz target is named by KALEIDL_TS_DIR (set by
 * tools/fuzz.sh) and imported as source — the same entry its own test
 * suite drives, not a possibly stale dist/ build.
 */

import * as fs from "node:fs";
import { pathToFileURL } from "node:url";
import * as path from "node:path";

const tsDir = process.env.KALEIDL_TS_DIR;
if (!tsDir) {
  console.error("KALEIDL_TS_DIR is not set: the kaleidl-ts checkout to fuzz");
  process.exit(2);
}
const [, , profilePath, treePath, labelsPath] = process.argv;
if (!profilePath || !treePath) {
  console.error("usage: runner_ts.mts <profile.yaml> <tree.json> [labels.json]");
  process.exit(2);
}

const source = (entry: string) =>
  pathToFileURL(path.join(tsDir, "src", entry)).href;
// The checkout's own entries, imported as source: kaleidl/node for the
// file-system loaders, the browser-pure core for the engine.
const { loadProfileFile } = await import(source("node.ts"));
const { Engine, Element } = await import(source("index.ts"));

function build(node: any): Element {
  return new Element({
    type: node.type,
    id: node.id,
    context: node.context ?? null,
    definition: node.definition ?? null,
    number: node.number ?? null,
    children: (node.children ?? []).map(build),
  });
}

const profile = loadProfileFile(profilePath);
const document = JSON.parse(fs.readFileSync(treePath, "utf8"));
const catalog: Record<string, string> = labelsPath
  ? JSON.parse(fs.readFileSync(labelsPath, "utf8"))
  : {};
const engine = new Engine(profile, catalog);
engine.label(build(document.root));

const out: Record<string, { assignment: string; reference: string }> = {};
for (const [id, label] of Object.entries(engine.result.labelsByElementId())) {
  out[id] = { assignment: label.value, reference: label.reference };
}
process.stdout.write(JSON.stringify(out));
