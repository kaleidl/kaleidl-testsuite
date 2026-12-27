/**
 * The fuzz runner of the conformance core in the browser — the
 * kaleidl-wasm package of kaleidl-rs (wasm-bindgen `--target web`),
 * kaleidl/kaleidl.github.io#115.
 *
 *   KALEIDL_WASM_PKG=<dir with kaleidl_wasm.js + kaleidl_wasm_bg.wasm> \
 *     node tools/runners/runner_wasm.mjs [--manifest] [--relabel] \
 *     <profile.yaml> <tree.json> [labels.json]
 *
 * Loads the package, initializes it from the wasm bytes on disk and
 * writes the labels map to stdout as JSON (element id ->
 * { assignment, reference }), the two forms of the suite's expected
 * maps. With --manifest it writes the label manifest instead
 * (kaleidl/kaleidl-rs#85): the full record per element in document
 * order, the same text the core's `manifest` bin prints. The profile
 * source is read as text — the wasm bindings parse both the YAML and
 * the LML realization themselves.
 *
 * With --relabel the run is the incremental relabel (kaleidl/kaleidl-rs#91):
 * a `Session` labels the document once from the compiled profile, the
 * fuzzer's deterministic edit is applied (the root's first child, or the
 * root, plus one appended copy of its first child, its id suffixed
 * `--added`) and only that subtree is re-labeled through
 * `session.relabel`, which returns the edited document's manifest. The
 * same edit on every runtime, so tools/fuzz.sh --relabel diffs the
 * relabels against each other and against the reference's full label.
 *
 * The CLDR plural selectors: a browser-side core has no filesystem, so
 * the package is installed from memory (kaleidl/kaleidl-rs#102) — when
 * RHOELLA_CLDR_DATA names a rhoella-cldr data directory (tools/fuzz.sh's
 * discovery, the same directory the native runtimes read) and the package
 * carries the loader, the manifest and the plural rules are registered
 * before the run; otherwise a case whose catalog reaches a plural
 * category is refused by this row (the documented gap before the loader).
 *
 * The package is not built by this runner: tools/fuzz.sh builds it from
 * the kaleidl-rs checkout when the wasm-bindgen toolchain is there, and
 * skips the row otherwise.
 */

import * as fs from "node:fs";
import * as path from "node:path";
import { pathToFileURL } from "node:url";

const pkgDir = process.env.KALEIDL_WASM_PKG;
if (!pkgDir) {
  console.error("KALEIDL_WASM_PKG is not set: the kaleidl-wasm pkg directory");
  process.exit(2);
}
const args = process.argv.slice(2);
const manifest = args.includes("--manifest");
const relabel = args.includes("--relabel");
const [profilePath, treePath, labelsPath] = args.filter(
  (a) => a !== "--manifest" && a !== "--relabel",
);
if (!profilePath || !treePath) {
  console.error(
    "usage: runner_wasm.mjs [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]",
  );
  process.exit(2);
}

const pkgJs = path.join(pkgDir, "kaleidl_wasm.js");
const pkgWasm = path.join(pkgDir, "kaleidl_wasm_bg.wasm");
const pkg = await import(pathToFileURL(pkgJs).href);
const bytes = fs.readFileSync(pkgWasm);
// The web target's initializer takes a Response (or URL/module); the
// bytes on disk travel as an application/wasm Response.
await pkg.default(
  new Response(bytes, { headers: { "Content-Type": "application/wasm" } }),
);

const profileText = fs.readFileSync(profilePath, "utf8");
const documentText = fs.readFileSync(treePath, "utf8");
const labelsText = labelsPath ? fs.readFileSync(labelsPath, "utf8") : null;

// The CLDR package from memory (kaleidl/kaleidl-rs#102).
const cldrDir = process.env.RHOELLA_CLDR_DATA;
if (cldrDir && typeof pkg.load_cldr_data_text === "function") {
  const manifest = fs.readFileSync(path.join(cldrDir, "manifest.json"), "utf8");
  const pluralRules = fs.readFileSync(path.join(cldrDir, "plural-rules.json"), "utf8");
  pkg.load_cldr_data_text(manifest);
  pkg.set_cldr_artifact("plural-rules.json", pluralRules);
}

// The fuzzer's deterministic edit (tools/fuzz.sh --relabel): the root's
// first child (or the root when it has none) with one appended copy of
// its first child, the copy's id suffixed `--added`.
function fuzzEdit(root) {
  const children = root.children ?? [];
  const hasChildren = children.length > 0;
  const node = hasChildren ? children[0] : root;
  const replacement = structuredClone(node);
  const nodeChildren = replacement.children ?? [];
  const template = nodeChildren.length
    ? nodeChildren[0]
    : { ...structuredClone(replacement), children: [] };
  const added = structuredClone(template);
  added.id = `${template.id ?? ""}--added`;
  added.children = [];
  replacement.children = [...nodeChildren, added];
  return { path: hasChildren ? [0] : [], replacement };
}

let out;
if (relabel) {
  const session = new pkg.Session(pkg.compile_profile(profileText), documentText, labelsText);
  const { path, replacement } = fuzzEdit(JSON.parse(documentText).root);
  const manifestText = session.relabel(
    Uint32Array.from(path),
    JSON.stringify(replacement),
  );
  if (manifest) {
    out = manifestText;
  } else {
    const map = {};
    for (const [id, entry] of Object.entries(JSON.parse(manifestText))) {
      map[id] = { assignment: entry.assignment, reference: entry.reference };
    }
    out = JSON.stringify(map);
  }
} else {
  out = manifest
    ? pkg.manifest(profileText, documentText, labelsText)
    : pkg.label(profileText, documentText, labelsText);
}
process.stdout.write(out);
