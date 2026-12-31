/**
 * The fuzz and conformance runner of the conformance core in the browser
 * — the kaleidl-wasm package of kaleidl-rs (wasm-bindgen `--target web`),
 * kaleidl/kaleidl.github.io#115.
 *
 *   KALEIDL_WASM_PKG=<dir with kaleidl_wasm.js + kaleidl_wasm_bg.wasm> \
 *     node tools/runners/runner_wasm.mjs [--manifest] [--relabel] \
 *     <profile.yaml> <tree.json> [labels.json]
 *   KALEIDL_WASM_PKG=<dir> node tools/runners/runner_wasm.mjs \
 *     --manifest-jsonld <profile.yaml> <tree.json> [labels.json]
 *   KALEIDL_WASM_PKG=<dir> node tools/runners/runner_wasm.mjs \
 *     --lint-document <tree.json>
 *   KALEIDL_WASM_PKG=<dir> node tools/runners/runner_wasm.mjs \
 *     --label-report <profile.yaml> <tree.json> [labels.json]
 *
 * Loads the package, initializes it from the wasm bytes on disk and
 * writes the labels map to stdout as JSON (element id ->
 * { assignment, reference }), the two forms of the suite's expected
 * maps. With --manifest it writes the label manifest instead
 * (kaleidl/kaleidl-rs#85): the full record per element in document
 * order, the same text the core's `manifest` bin prints. With
 * --manifest-jsonld it writes the JSON-LD label manifest
 * (kaleidl-label-manifest-jsonld/1, docs/jsonld.md) instead: the
 * package's `manifest_jsonld` output — the `LabelManifest` envelope
 * (`@context`, `@type`, `schema`, `labels`) with one `ElementLabel` per
 * manifest entry, in document order, pretty-printed with a trailing
 * newline; the fixtures `vectors/expected/*-manifest-jsonld.json` are
 * the exact output the conformance kit compares. The profile source is
 * read as text — the wasm bindings parse both the YAML and the LML
 * realization themselves.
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
 * With --lint-document it writes the document-lint findings array
 * (kaleidl/kaleidl-rs#136, exported by the wasm crate in
 * kaleidl/kaleidl-rs#148): the package's `lint_document_json` output —
 * no profile is read. With --label-report it writes the error-tolerant
 * label report via the package's `label_report_json`
 * (`{ labels, anchors, errors }`). A package built before #148 exits 3
 * with the reason, the runner interface's unsupported-mode signal.
 *
 * LML modules (kaleidl/kaleidl-rs#87, #154): when the profile is a
 * module (a top-level `import "..."` directive), the runner reads the
 * `.lml` files under the profile's directory into an in-memory map —
 * POSIX paths relative to that directory — and compiles the entry with
 * the package's `compile_profile_with_imports(profileText, ".",
 * filesJson)`, so a host without a filesystem resolves the imports like
 * the native runtimes. The compiled envelope then drives every mode:
 * `label_compiled` / `manifest_compiled` for the label maps and
 * manifests, `label_report_json` (which accepts the compiled envelope)
 * for the report, and `Session` for the incremental relabel. A package
 * built before #154 exits 3 with the reason. Non-module profiles keep
 * the direct profile-text path.
 *
 * The JSON-LD label manifest (kaleidl/kaleidl-rs#161): the package's
 * `manifest_jsonld` export, or `manifest_jsonld_compiled` for a module
 * profile, with `Session#manifest_jsonld()` after a relabel. A package
 * built before #161 exits 3 with the reason, the runner interface's
 * unsupported-mode signal.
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
const manifestJsonldMode = args.includes("--manifest-jsonld");
const relabel = args.includes("--relabel");
const lintDocumentMode = args.includes("--lint-document");
const labelReportMode = args.includes("--label-report");
const FLAGS = [
  "--manifest",
  "--manifest-jsonld",
  "--relabel",
  "--lint-document",
  "--label-report",
];
const positional = args.filter((a) => !FLAGS.includes(a));
const usage =
  "usage: runner_wasm.mjs [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]\n" +
  "       runner_wasm.mjs --manifest-jsonld <profile.yaml> <tree.json> [labels.json]\n" +
  "       runner_wasm.mjs --lint-document <tree.json>\n" +
  "       runner_wasm.mjs --label-report <profile.yaml> <tree.json> [labels.json]";
if (lintDocumentMode) {
  if (positional.length !== 1) {
    console.error(usage);
    process.exit(2);
  }
} else if (positional.length < 2 || positional.length > 3) {
  console.error(usage);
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

const documentText = fs.readFileSync(positional[lintDocumentMode ? 0 : 1], "utf8");

// The CLDR package from memory (kaleidl/kaleidl-rs#102).
const cldrDir = process.env.RHOELLA_CLDR_DATA;
if (cldrDir && typeof pkg.load_cldr_data_text === "function") {
  const cldrManifest = fs.readFileSync(path.join(cldrDir, "manifest.json"), "utf8");
  const pluralRules = fs.readFileSync(path.join(cldrDir, "plural-rules.json"), "utf8");
  pkg.load_cldr_data_text(cldrManifest);
  pkg.set_cldr_artifact("plural-rules.json", pluralRules);
}

if (lintDocumentMode) {
  if (typeof pkg.lint_document_json !== "function") {
    console.error(
      "this wasm package does not export lint_document_json (kaleidl/kaleidl-rs#148)",
    );
    process.exit(3);
  }
  process.stdout.write(pkg.lint_document_json(documentText));
} else {
  const profilePath = positional[0];
  const labelsPath = positional[2];
  const profileText = fs.readFileSync(profilePath, "utf8");
  const labelsText = labelsPath ? fs.readFileSync(labelsPath, "utf8") : null;

  // LML modules (kaleidl/kaleidl-rs#87, #154): a top-level
  // `import "path"` directive makes the profile a module; the wasm
  // package resolves the imports from an in-memory files map keyed by
  // POSIX paths relative to the profile's directory. A package that
  // predates the export cannot compile a module at all (exit 3, the
  // runner interface's unsupported-mode signal).
  const MODULE_IMPORT_RE = /^[ \t]*import[ \t]+["']/m;

  function readLmlFiles(dir, prefix = "") {
    const files = {};
    const entries = fs
      .readdirSync(dir, { withFileTypes: true })
      .sort((a, b) => a.name.localeCompare(b.name));
    for (const entry of entries) {
      const rel = prefix ? `${prefix}/${entry.name}` : entry.name;
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        Object.assign(files, readLmlFiles(full, rel));
      } else if (entry.isFile() && entry.name.endsWith(".lml")) {
        files[rel] = fs.readFileSync(full, "utf8");
      }
    }
    return files;
  }

  let compiledText = null;
  if (MODULE_IMPORT_RE.test(profileText)) {
    if (typeof pkg.compile_profile_with_imports !== "function") {
      console.error(
        "this wasm package does not export compile_profile_with_imports " +
          "(kaleidl/kaleidl-rs#154): it cannot resolve LML module imports",
      );
      process.exit(3);
    }
    const profileDir = path.dirname(path.resolve(profilePath));
    compiledText = pkg.compile_profile_with_imports(
      profileText,
      ".",
      JSON.stringify(readLmlFiles(profileDir)),
    );
  }

  if (labelReportMode) {
    if (typeof pkg.label_report_json !== "function") {
      console.error(
        "this wasm package does not export label_report_json (kaleidl/kaleidl-rs#148)",
      );
      process.exit(3);
    }
    // label_report_json accepts the compiled envelope beside LML/YAML.
    const profileSource = compiledText ?? profileText;
    process.stdout.write(
      pkg.label_report_json(profileSource, documentText, labelsText),
    );
  } else {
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
      const compiled = compiledText ?? pkg.compile_profile(profileText);
      const session = new pkg.Session(compiled, documentText, labelsText);
      const { path, replacement } = fuzzEdit(JSON.parse(documentText).root);
      const manifestText = session.relabel(
        Uint32Array.from(path),
        JSON.stringify(replacement),
      );
      if (manifestJsonldMode) {
        if (typeof session.manifest_jsonld !== "function") {
          console.error(
            "this wasm package does not export Session#manifest_jsonld " +
              "(kaleidl/kaleidl-rs#161)",
          );
          process.exit(3);
        }
        out = session.manifest_jsonld();
      } else if (manifest) {
        out = manifestText;
      } else {
        const map = {};
        for (const [id, entry] of Object.entries(JSON.parse(manifestText))) {
          map[id] = { assignment: entry.assignment, reference: entry.reference };
        }
        out = JSON.stringify(map);
      }
    } else if (compiledText !== null) {
      if (manifestJsonldMode) {
        if (typeof pkg.manifest_jsonld_compiled !== "function") {
          console.error(
            "this wasm package does not export manifest_jsonld_compiled " +
              "(kaleidl/kaleidl-rs#161)",
          );
          process.exit(3);
        }
        out = pkg.manifest_jsonld_compiled(compiledText, documentText, labelsText);
      } else {
        out = manifest
          ? pkg.manifest_compiled(compiledText, documentText, labelsText)
          : pkg.label_compiled(compiledText, documentText, labelsText);
      }
    } else {
      if (manifestJsonldMode) {
        if (typeof pkg.manifest_jsonld !== "function") {
          console.error(
            "this wasm package does not export manifest_jsonld (kaleidl/kaleidl-rs#161)",
          );
          process.exit(3);
        }
        out = pkg.manifest_jsonld(profileText, documentText, labelsText);
      } else {
        out = manifest
          ? pkg.manifest(profileText, documentText, labelsText)
          : pkg.label(profileText, documentText, labelsText);
      }
    }
    process.stdout.write(out);
  }
}
