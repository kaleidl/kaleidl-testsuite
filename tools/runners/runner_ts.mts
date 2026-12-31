/**
 * The fuzz and conformance runner of the TypeScript port
 * (kaleidl/kaleidl-ts).
 *
 *   node --experimental-strip-types --import tsx \
 *     tools/runners/runner_ts.mts [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]
 *   node --experimental-strip-types --import tsx \
 *     tools/runners/runner_ts.mts --manifest-jsonld <profile.yaml> <tree.json> [labels.json]
 *   node --experimental-strip-types --import tsx \
 *     tools/runners/runner_ts.mts --lint-document <tree.json>
 *   node --experimental-strip-types --import tsx \
 *     tools/runners/runner_ts.mts --label-report <profile.yaml> <tree.json> [labels.json]
 *
 * Loads the profile through kaleidl/node's `loadProfileFile` (the
 * file-system loader over the pure core) — or, for an `.lml` path, the
 * async `loadProfile` dispatcher (LML realization and modules) — labels
 * the document tree and
 * writes the labels map to stdout as JSON: element id ->
 * { assignment, reference }, the two forms of the suite's expected maps.
 * Elements the engine labeled not at all are absent, exactly as in the
 * expected maps.
 *
 * With --manifest it writes the label manifest instead
 * (kaleidl/kaleidl-rs#85): every labeled element's full record
 * (assignment, reference, hierarchical, sequence_value, position,
 * labeller_id, anchor) keyed by element id in document order —
 * `Result.manifestJson()`, the same text the core's `manifest` bin
 * prints.
 *
 * With --manifest-jsonld it writes the JSON-LD label manifest
 * (kaleidl-label-manifest-jsonld/1, docs/jsonld.md) instead:
 * `Result.manifestJsonLdJson()` — the `LabelManifest` envelope
 * (`@context`, `@type`, `schema`, `labels`) with one `ElementLabel` per
 * manifest entry, in document order, pretty-printed with a trailing
 * newline; the fixtures `vectors/expected/*-manifest-jsonld.json` are
 * the exact output the conformance kit compares.
 *
 * With --relabel the run is the incremental relabel (kaleidl/kaleidl-rs#91):
 * the tree is labeled, the fuzzer's deterministic edit is applied (the
 * root's first child, or the root, plus one appended copy of its first
 * child, its id suffixed `--added`) and only that subtree is re-labeled
 * through `Engine#relabel`; the output is the edited tree's labels. The
 * same edit on every runtime, so tools/fuzz.sh --relabel diffs the
 * relabels against each other and against the reference's full label.
 *
 * With --lint-document it writes the document-lint findings array
 * (kaleidl/kaleidl-rs#136) of the document — no profile is loaded:
 * `[ { code, severity, element, message } ]` in depth-first pre-order,
 * per element in the fixed rule order.
 *
 * With --label-report it writes the error-tolerant label report
 * (kaleidl/kaleidl-rs#136): `{ labels, anchors, errors }` —
 * `Engine#labelReport`'s partial result (`labels` and `anchors` keyed by
 * element id in document order) and its ordered per-element errors
 * (`{ element, code, message }`).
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
const args = process.argv.slice(2);
const manifest = args.includes("--manifest");
const manifestJsonld = args.includes("--manifest-jsonld");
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
const usage =
  "usage: runner_ts.mts [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]\n" +
  "       runner_ts.mts --manifest-jsonld <profile.yaml> <tree.json> [labels.json]\n" +
  "       runner_ts.mts --lint-document <tree.json>\n" +
  "       runner_ts.mts --label-report <profile.yaml> <tree.json> [labels.json]";
const positional = args.filter((a) => !FLAGS.includes(a));
if (lintDocumentMode) {
  if (positional.length !== 1) {
    console.error(usage);
    process.exit(2);
  }
} else if (positional.length < 2 || positional.length > 3) {
  console.error(usage);
  process.exit(2);
}

const source = (entry: string) =>
  pathToFileURL(path.join(tsDir, "src", entry)).href;
// The checkout's own entries, imported as source: kaleidl/node for the
// file-system loaders, the browser-pure core for the engine.
const { loadProfile, loadProfileFile } = await import(source("node.ts"));
const { Engine, Element, lintDocument } = await import(source("index.ts"));

function build(node: any): Element {
  return new Element({
    type: node.type,
    id: node.id ?? "",
    context: node.context ?? null,
    definition: node.definition ?? null,
    number: node.number ?? null,
    target: node.target ?? null,
    children: (node.children ?? []).map(build),
  });
}

if (lintDocumentMode) {
  const document = JSON.parse(fs.readFileSync(positional[0], "utf8"));
  process.stdout.write(JSON.stringify(lintDocument(build(document.root))));
} else {
  const [profilePath, treePath, labelsPath] = positional;

  // The fuzzer's deterministic edit (tools/fuzz.sh --relabel): the root's
  // first child (or the root when it has none) with one appended copy of
  // its first child, the copy's id suffixed `--added`.
  function fuzzEdit(root: any): { path: number[]; replacement: any } {
    const children: any[] = root.children ?? [];
    const hasChildren = children.length > 0;
    const node = hasChildren ? children[0] : root;
    const replacement = structuredClone(node);
    const nodeChildren: any[] = replacement.children ?? [];
    const template = nodeChildren.length
      ? nodeChildren[0]
      : { ...structuredClone(replacement), children: [] };
    const added = structuredClone(template);
    added.id = `${template.id ?? ""}--added`;
    added.children = [];
    replacement.children = [...nodeChildren, added];
    return { path: hasChildren ? [0] : [], replacement };
  }

  const profile = profilePath.toLowerCase().endsWith(".lml")
    ? await loadProfile(profilePath)
    : loadProfileFile(profilePath);
  const document = JSON.parse(fs.readFileSync(treePath, "utf8"));
  const catalog: Record<string, string> = labelsPath
    ? JSON.parse(fs.readFileSync(labelsPath, "utf8"))
    : {};
  const engine = new Engine(profile, catalog);

  if (labelReportMode) {
    const report = engine.labelReport(build(document.root));
    const labels: Record<string, { assignment: string; reference: string }> = {};
    for (const [id, label] of Object.entries(report.result.labelsByElementId())) {
      labels[id] = { assignment: label.value, reference: label.reference };
    }
    const out = {
      labels,
      anchors: report.result.anchorsByElementId(),
      errors: report.errors.map((error) => ({
        element: error.element,
        code: error.code,
        message: error.message,
      })),
    };
    process.stdout.write(JSON.stringify(out));
  } else {
    engine.label(build(document.root));
    if (relabel) {
      const { path, replacement } = fuzzEdit(document.root);
      engine.relabel(path, build(replacement));
    }

    if (manifestJsonld) {
      process.stdout.write(engine.result.manifestJsonLdJson());
    } else if (manifest) {
      process.stdout.write(engine.result.manifestJson());
    } else {
      const out: Record<string, { assignment: string; reference: string }> = {};
      for (const [id, label] of Object.entries(engine.result.labelsByElementId())) {
        out[id] = { assignment: label.value, reference: label.reference };
      }
      process.stdout.write(JSON.stringify(out));
    }
  }
}
