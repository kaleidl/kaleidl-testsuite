# Runner interface

The scripts in this directory are the per-runtime runners that
`tools/fuzz.sh`, `tools/parity.sh`, `tools/bench.sh` and
`tools/conformance.py` drive. Every runner is invoked from its runtime
checkout (the directory named by the environment variable) and prints
JSON to stdout, exiting 0 on success.

## Modes

    <runner> [--manifest] <profile> <document> [catalog]
    <runner> --manifest-jsonld <profile> <document> [catalog]
    <runner> --relabel <profile> <document> [catalog]
    <runner> --lint-document <document>
    <runner> --label-report <profile> <document> [catalog]

| Mode | Arguments | Output |
| --- | --- | --- |
| labels (default) | `<profile> <document> [catalog]` | `{ "<id>": { "assignment": ..., "reference": ... } }` — the labels map of the elements that were labeled, in document order |
| `--manifest` | `<profile> <document> [catalog]` | `{ "<id>": { "assignment", "reference", "hierarchical", "sequence_value", "position", "labeller_id", "anchor"? } }` in document order — the label manifest the core's `manifest` bin prints; `anchor` is optional (absent compares equal to null, kaleidl/kaleidl-rs#136) |
| `--manifest-jsonld` | `<profile> <document> [catalog]` | the JSON-LD label manifest (`kaleidl-label-manifest-jsonld/1`, `docs/jsonld.md`): the `LabelManifest` envelope (`@context`, `@type`, `schema`, `labels`) with one `ElementLabel` per manifest entry, in document order, pretty-printed with a trailing newline — the runtime's own JSON-LD export (kaleidl/kaleidl-rs#161 and the parallel runtime issues; kaleidl/kaleidl-testsuite#163) |
| `--relabel` | `<profile> <document> [catalog]` | the labels map of the fuzzer's deterministic edit after an incremental `relabel` (`tools/fuzz.sh --relabel`; not a conformance-kit mode) |
| `--lint-document` | `<document>` | the document-lint findings array `[ { "code", "severity", "element", "message" } ]` in depth-first pre-order, per element in the fixed rule order — no profile is loaded (kaleidl/kaleidl-rs#136) |
| `--label-report` | `<profile> <document> [catalog]` | `{ "labels": { "<id>": { "assignment", "reference" } }, "anchors": { "<id>": "<anchor>" }, "errors": [ { "element": null\|"<id>", "code": "KALEIDL_*", "message": "..." } ] }` — the error-tolerant `label_report` result (kaleidl/kaleidl-rs#136) |

`<profile>` is the LML realization of the profile (the SSOT; for an LML
module, the importing file), `<document>` a content-tree document
(`{ "root": { "type", "id", ... } }`), and `<catalog>` the optional host
label vocabulary JSON.

### Anchors

The anchors map (`vectors/expected/*-anchors.json`) has no runner mode
of its own: the conformance kit derives it from the `--manifest`
output's non-null `anchor` members. A runtime that reproduces the
manifest reproduces the anchors map.

### Unsupported modes

A runner that does not implement a mode exits **3** with a short reason
on stderr (one line). `tools/conformance.py` records that vector under
`skipped` with the reason instead of failing the run. Any other nonzero
exit is a runner failure.

The bundled runners (`runner_gem.rb`, `runner_ruby.rb`, `runner_py.py`,
`runner_ts.mts`, `runner_wasm.mjs`) implement the labels, `--manifest`,
`--manifest-jsonld`, `--relabel`, `--lint-document` and `--label-report`
modes. The four port engines expose the kaleidl/kaleidl-rs#136 surfaces
(`lint_document` / `Engine.label_report`; `lintDocument` /
`Engine#labelReport`; `Kaleidl.lint_document` /
`Engine#label_report`), and their runners emit the
`vectors/expected/document-lint.json` findings array and the
`vectors/expected/label-report.json` report shapes. `--manifest-jsonld`
prints the runtime's own JSON-LD label manifest export
(kaleidl/kaleidl-rs#161 and the parallel runtime issues):
`Kaleidl::Runtime::Engine#manifest_jsonld_json` (pure gem),
`Kaleidl::Engine#manifest_jsonld_json` (native Ruby),
`Result.manifest_jsonld_json()` (Python), `Result#manifestJsonLdJson()`
(TypeScript) and `kaleidl manifest --format jsonld` (the reference
core, driven by the `rs` adapter in `tools/conformance.py`).
`runner_wasm.mjs` calls the wasm package's `lint_document_json` and
`label_report_json` exports (kaleidl/kaleidl-rs#148) and its
`manifest_jsonld` / `manifest_jsonld_compiled` exports
(kaleidl/kaleidl-rs#161), and exits 3 when a package predates them; the
pinned core revision exports all four, so the kit checks the
anchors-tree manifest and anchors map, the document-lint findings, the
label report and the JSON-LD label manifests on wasm too. For an LML
module profile, `runner_wasm.mjs`
reads the profile directory's `.lml` files into an in-memory files map
(POSIX paths relative to that directory) and compiles the importing file
with the package's `compile_profile_with_imports` (kaleidl/kaleidl-rs#154),
then runs the mode from the compiled envelope (`label_compiled`,
`manifest_compiled`, `manifest_jsonld_compiled`, `label_report_json`,
`Session`); a package that
predates the export exits 3 with the reason. No bundled runner skips a
vector. The reference `rs` adapter
lives in `tools/conformance.py` (core bins, the `kaleidl` CLI
`lint-document` and `manifest --format jsonld`, and the
`tools/core_probe.py` probe for `label_report`).

The new modes and their vectors are specified in
[`../../RUNTIME-CONTRACT.md`](../../RUNTIME-CONTRACT.md) and
[`../../docs/conformance-kit.md`](../../docs/conformance-kit.md).
