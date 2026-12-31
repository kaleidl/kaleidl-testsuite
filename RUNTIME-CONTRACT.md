# Runtime contract

How a runtime consumes this suite, and what every file in it means.

## Directory layout

    vectors/
      profiles/*.lml                  # label style profiles, LML realization (the SSOT)
      profiles/*.yaml                 # the same profiles, YAML realization (equivalent)
      profiles/modules/*.lml          # the LML module set (kaleidl/kaleidl-rs#87): child.lml imports base.lml and overrides its clause templates; child.flat.lml is the flattened twin
      documents/*.json                # content trees: { "root": { type, id, ... } }
      documents/conventions/*-tree.json     # the convention profile library trees (kaleidl/kaleidl-testsuite#121)
      documents/flavors/*-tree.json         # the Metanorma flavor profile corpus trees (docs/flavors.md)
      documents/labels-fr.json        # the host i18n vocabulary for the French runs
      expected/*-labels.json          # expected labels maps (engine-generated)
      expected/conventions/*-labels.json    # the convention profile library expected maps
      expected/flavors/*-labels.json        # the Metanorma flavor profile corpus expected maps
      expected/*-manifest.json        # expected label manifests (engine-generated, document order)
      expected/*-manifest-jsonld.json # JSON-LD projection of a label manifest (kaleidl-label-manifest-jsonld/1; docs/jsonld.md)
      expected/*-anchors.json         # expected anchors maps (kaleidl/kaleidl-rs#136; the manifest's non-null anchor projection)
      expected/document-lint.json     # expected document-lint findings (kaleidl/kaleidl-rs#136)
      expected/label-report.json      # expected error-tolerant label report (kaleidl/kaleidl-rs#136)
      expected/render-error-report.json # expected label report for render-time resolution errors (kaleidl/kaleidl-testsuite#155)
    real/                             # the real-standards corpus (kaleidl/kaleidl-testsuite#84): published documents as trees + labels + the numbering extracted from the published HTML
    data/
      builtins.json                   # the shared mn112-builtins/1 definitions (see below)
      conventions.json                # the convention profile catalogue (kaleidl-conventions/1; see "Convention profile library")
      flavors.json                    # the Metanorma flavor profile catalogue (kaleidl-flavors/1; see "Metanorma flavor profile corpus (docs/flavors.md)")
    schemas/
      profile.schema.json             # the mn112/1 profile shape (YAML realization; a labeller's optional anchor included)
      document.schema.json            # the content-tree document and vocabulary shapes (plus the relaxed lintDocument definition)
      expected.schema.json            # the expected labels map shape
      manifest.schema.json            # the expected label manifest shape (optional anchor member)
      label-manifest-jsonld.schema.json # the JSON-LD label manifest shape (kaleidl-label-manifest-jsonld/1)
      anchors.schema.json             # the expected anchors map shape
      document-lint.schema.json       # the expected document-lint findings shape
      label-report.schema.json        # the expected label report shape
      conformance.schema.json         # the conformance kit result shape (kaleidl-conformance/1)
    tools/
      validate_schemas.rb             # the schema gate: validates every vector file
      contract_matrix.py              # the contract in one run (lint, realizations, coverage, vectors, manifests, anchors, document lint, label report, ISA parity); the published status JSON
      core_probe.py / core_probe.rs   # the label-report probe compiled against the core checkout (a direct `Engine::label_report` call; the core also ships `kaleidl label-report`, kaleidl/kaleidl-rs#156)
      build_conventions_json.py       # the convention catalogue generator (data/conventions.json; --check in CI)
      build_flavors_json.py           # the Metanorma flavor catalogue generator (data/flavors.json; --check in CI)
      build_jsonld_manifest.py        # the JSON-LD label manifest fixture generator (vectors/expected/*-manifest-jsonld.json; --check in CI)
      gen_vectors.rb                  # (legacy) regenerate an expected map from the reference
      check_realization.rb            # (legacy) LML/YAML instance-data equivalence check
      coverage.rb                     # (legacy) unused-labeller report over the vector documents
      parity.sh                       # the cross-runtime mutual-parity runner
      bench.sh                        # the cross-runtime benchmark over the 21 vector sets
      bench-external.sh               # kaleidl against Asciidoctor's :sectnums: (synthetic document)
      fuzz.sh                         # the seeded differential fuzzer (--manifest: the label manifests; --relabel: the incremental relabel; --modules: the LML module case; --flavors: the Metanorma flavor corpus; --lint-document: the document lint over faulted trees; --label-report: the error-tolerant label report)
      gen_fuzz_case.py                # one seeded fuzz case: profile.yaml + tree.json
      gen_fuzz_module.py              # turns a fuzz case's profile into an LML module pair (base.lml + child.lml, --modules)
      gen_flavor_fuzz_case.py         # one seeded flavor-corpus fuzz case: the flavor's profile.yaml/profile.lml + flavor.txt + tree.json
      fuzz_faults.py                  # deterministic document faults (faulted-tree.json) and the %target label-report case (profile-target.yaml + tree-target.json)
      conformance.py                  # the conformance kit: one runtime against the whole vector suite
      badge.py                        # the conformance badge (deterministic flat SVG)
      tests/                          # the self-tests (test_conformance.py, test_flavor_fuzz.py, test_fuzz_faults.py) and schema fixture
      runners/                        # the per-runtime label-map runners the fuzzer drives (--manifest: the manifest; --relabel: the relabel of the fuzzer's edit; runner_wasm.mjs: the core's wasm package); README.md documents the runner protocol additions
    docs/
      conventions.md                  # the convention profile library: basis, hierarchy, forms and element tables
      flavors.md                      # the Metanorma flavor profile corpus: provenance, canonical-home rule, probe trees
      conformance-kit.md              # the conformance kit: runner interface, result JSON, badge, limitations
      directives-part2-validation.md  # the ISO/IEC Directives Part 2 validation record
    .github/workflows/ci.yml          # the schema gate (validate_schemas.rb) and the catalogue check
    .github/workflows/contract.yml    # server-side re-proof of the contract
    .github/workflows/conformance-kit.yml  # the conformance kit over all six runtimes (rs, wasm, pure, ts, py, ruby)
    README.md, RUNTIME-CONTRACT.md, CHANGELOG.md, VERSION

Runtime repos vendor the `vectors/` directory verbatim, as the
`vectors/` directory at the runtime repository root — tests read the
profiles, documents and expected maps through those paths (for example
`vectors/profiles/iso_iec_label_style.yaml`,
`vectors/expected/golden-tree-labels.json`).

## Profile schema (mn112/1)

A profile is a label style instance of the `mn112/1` schema: a
`LabelStyle` with its `LabelContext`, `Labeller`, `LabelTemplate` and
sequence instances, in one of the two equally valid realizations of
MN 112 "Label style realizations":

- **LML** (`.lml`) — the LutaML instance syntax. THE single source of
  truth: every profile is authored and synced as LML. The grammar
  accepts the `instance Name < Type` and `Type "Name"` headers and the
  lutaml-lml `isa Type;` body statement (quoted or bare instance
  names); a header `< Type` takes precedence and the last `isa` wins.
- **YAML** (`.yaml`) — exists for the runtimes' loaders; it is
  machine-verified equivalent to its LML counterpart (the conformance
  implementation, kaleidl-rs, must derive the identical instance data
  from both — its `check_realization` bin enforces this for every
  pair; the legacy `tools/check_realization.rb` does the same against
  the Ruby reference).

The engine consumes either realization through
`Kaleidl.load_profile(path)` (dispatching on the extension) and must
label identically under both — the `golden-tree` vector set exists to
pin that guarantee.

### LML modules (`kaleidl/kaleidl-rs#87`)

An LML profile may be a module: a top-level `import "path"` directive
(the path resolved relative to the importing file's directory) adopts
another LML file's instances, and an `override Type "Name" { ... }`
block replaces the same-named imported instance at its position (same
instance type required). Imported instances come first in import
order; the file's own instances follow in file order; a duplicate
name without `override` is an error; a cycle is an error; a diamond
import loads once. The composed profile must label identically to its
flattened form (`profile_to_lml` output): `vectors/profiles/modules/`
holds the two-file module (`child.lml` importing `base.lml`, with a
template override that changes the labels) and its flattened twin
`child.flat.lml`, and `contract_matrix.py` checks that the composed
profile and the twin derive equivalent instance data and label
`modules-tree.json` identically to `expected/modules-tree-labels.json`.
The YAML realization stays a single file (it is the flattened form).
The conformance kit checks the module vector on every built-in runtime:
the wasm runner compiles the module from the profile directory's
`.lml` files through the package's `compile_profile_with_imports`
(kaleidl/kaleidl-rs#154).

### Collection cross-references (`kaleidl/kaleidl-rs#103`)

A collection is one content tree — a `collection` root whose `part`
children declare a label context — and a cross-reference is a label
lookup by element id. An element may carry an optional `target` (the id
of another element of the same tree); its labeller's templates read the
target's forms through the `%target` placeholders: `%target` — the
target's reference form (`Clause 2.1`), `%target_assignment` — its
assignment form, `%target_h` — its hierarchical path, `%target_parent` —
the global label of the target's carrier (`Part 1`). The placeholders
resolve after the whole walk from the id-keyed label map, so forward
references (the target is labeled later in the walk) and references
across parts resolve identically; a chained reference resolves
recursively, and a cycle, an unknown target id, `%target` on an element
with no target, and `%target_h` on a sequence-less target are errors.
`vectors/profiles/collection_label_style.lml` (and its YAML twin)
carries a two-part collection profile; `vectors/documents/collection-tree.json`
cites a clause of the other part, a cross-part citation, and a citation
reading a part's assignment and hierarchical forms;
`vectors/expected/collection-tree-labels.json` is the map
`contract_matrix.py` regenerates and checks under `collection`.

### Convention profile library (`kaleidl/kaleidl-testsuite#121`)

Seven representative convention profiles sit flat alongside the core
profiles (`vectors/profiles/<name>_label_style.{lml,yaml}`): `ietf_rfc`,
`ieee_sa`, `legal`, `patents`, `academic`, `book` and `markdown_docs`.
They are starting points, not normative reproductions of any
organization's style manual; `docs/conventions.md` records each one's
real-world basis, hierarchy, assignment/reference forms and element
table. Each has its own tree under
`vectors/documents/conventions/<id>-tree.json` and expected labels map
under `vectors/expected/conventions/<id>-labels.json` (ids `ietf-rfc`,
`ieee-sa`, `legal`, `patents`, `academic`, `book`, `markdown-docs`),
generated by the core's `gen_vectors` bin. The trees use the optional
`target` element key where the convention has cross-references (the
section/appendix xref, the legal citation, the patent dependent-claim
references, the academic cross-reference and the Markdown heading xref).

Every convention profile passes the core's `lint` with zero findings and
its `coverage` run over its own tree with no unused labeller;
`tools/contract_matrix.py` re-proves the lint, the LML/YAML realization
equivalence, the coverage and the expected-map regeneration for all
seven, and `tools/validate_schemas.rb` validates the profiles, trees and
expected maps like every other vector file.

`data/conventions.json` (schema `kaleidl-conventions/1`) is the
machine-readable catalogue consumed by the `kaleidl init` CLIs and the
website: the seven conventions in stable order, each carrying `id`,
`title`, `description` and the full `lml` and `yaml` profile sources.
It is generated from the profile files by
`tools/build_conventions_json.py`; the CI `schemas` job runs
`python3 tools/build_conventions_json.py --check`, so an edited profile
without the regenerated catalogue fails the gate.

### Metanorma flavor profile corpus (`docs/flavors.md`)

The 36 real LADL label-style profiles the Metanorma flavors ship sit
flat alongside the other profiles as
`vectors/profiles/<flavor>_label_style.{lml,yaml}`: vendored from the
flavor gem's `lib/metanorma/<flavor>/label_style.lml`, the shared
metanorma-taste `data/<taste>/<taste>_label_style.lml`, or the
metanorma/ladl-profiles staging repository for the six flavors whose
gems have not migrated a profile yet (`bipm`, `ieee`, `iho`, `jis`,
`m3aawg`, `ribose`). Each has its own probe tree under
`vectors/documents/flavors/<id>-tree.json` and expected labels map under
`vectors/expected/flavors/<id>-labels.json` (ids hyphenate `_`:
`iala-guideline`, `iala-standard`, `oiml-cs`), generated by the core's
`gen_vectors` bin. The profiles resolve their `{key}` term words through
the built-in English label vocabulary; no host catalog is involved.

Every flavor profile lints without an error finding (four carry the
upstream single `context_without_labeller` warning on `SubclauseContext`),
its `coverage` run over its own tree reports no unused labeller, and its
LML/YAML pair is equivalent. `tools/contract_matrix.py` carries the
`FLAVORS` table and re-proves the lint, realization equivalence,
coverage isolation and expected-map regeneration for all 36.
[`docs/flavors.md`](docs/flavors.md) records the provenance table
(upstream repository, path, commit, date), the canonical-home rule and
the four probe-tree shapes (flavor, plateau, iala, ietf).

`data/flavors.json` (schema `kaleidl-flavors/1`) is the machine-readable
catalogue consumed by the `kaleidl` CLIs and the website: the 36 flavors
in stable id order (`<id>` hyphens `_`: `iala-guideline`,
`iala-standard`, `oiml-cs`), each carrying `id`, `title` (the
`LabelStyle` name), `description` (its definition), `upstream`
(`{ repo, path, commit, date }`), `home` (`flavor gem`,
`flavor gem data`, `taste data` or `staging repo`) and the full `lml`
and `yaml` sources. It is generated from the profile files and the
provenance table by `tools/build_flavors_json.py`; the CI `schemas` job
runs `python3 tools/build_flavors_json.py --check`, which validates the
schema, ids, files, byte-exact sources and provenance and fails on any
drift.

### The profile shape, as a schema

A profile is a compatibility surface, so the YAML realization's shape is
published as a versioned artifact:
[`schemas/profile.schema.json`](schemas/profile.schema.json) (JSON
Schema, draft 2020-12). It pins the document as a mapping with exactly
`schema` (`mn112/1`) and `instances`; each instance as exactly `name`,
`type` and `properties`, `type` being one of the shared
`data/builtins.json` `profile_instance_types` (`LabelStyle`,
`LabelContext`, `Labeller`, `LabelTemplate`, `NumericSequence`,
`CharacterSequence`, `ContentElement`, `Label`); and the per-type
property constraints — the
required keys and the value shapes (a reference is a `{ ref: Name }`
mapping and nothing else; a labeller's `template`/`global_template` is a
reference or a list of them; a labeller's optional `anchor` is a string
— the empty string is a valid pattern that renders empty; a template
`condition` is `element_count_gt`, `element_count_eq` or
`element_count_lt` over an integer `threshold`).

The schema is enforced over the corpus: `tools/validate_schemas.rb`
validates every profile, document and expected map under `vectors/`
against its schema (and the two structural rules JSON Schema cannot
express — unique instance names, unique element ids), and the CI
`schemas` job runs it. The document-lint tree
(`vectors/documents/document-lint-tree.json`) deliberately violates the
element-id constraints to make every lint rule fire, so it validates
against the relaxed `lintDocument` definition of the document schema
(ids optional, empty or repeated) rather than the strict `document`
shape. Expected anchors maps, document-lint findings and label reports
validate against `schemas/anchors.schema.json`,
`schemas/document-lint.schema.json` and `schemas/label-report.schema.json`.
See the README's "Profile contract" for the
versioning policy: additive changes land in any snapshot release, a
breaking profile-shape change requires a major snapshot version.

### Validation at load

MN 112 "Validation" is a runtime contract, not only a corpus gate: every
realization loader rejects a profile when

* the syntax is not valid for its form (a parse error);
* a YAML realization uses a custom tag or an alias, or repeats a mapping
  key;
* the `schema` value is not `mn112/1`, or a required key is missing (a
  YAML realization is exactly `schema` + `instances`, an instance
  exactly `name` + `type` + `properties`);
* two instances have the same name, or an instance's `type` is not a
  profile model (`LabelStyle`, `LabelContext`, `Labeller`,
  `LabelTemplate`, `NumericSequence`, `CharacterSequence`,
  `ContentElement` or `Label`);
* a `ref` mapping has any key other than `ref`, or its value is not a
  string;
* a reference does not resolve to a declared instance or a built-in
  sequence (a resolution error).

Both realizations enforce the same rules: the YAML realization at load,
and the LML realization for duplicate names, unknown model types and
unresolved references. A partial or invalid profile is never hydrated.

### Built-in definitions

The default sequences and the labeling formats they render are shared
configuration, not per-runtime code: `data/builtins.json` (schema
`mn112-builtins/1`) holds the 34 default sequences, the data-driven
format rules (additive tables, positional zeroes, enclosed ranges, CJK
compound tables, Ethiopic marks) and the default English label
vocabulary. Every runtime vendors this file byte-identical.

## Content tree documents (`vectors/documents/*.json`)

```json
{
  "root": {
    "type": "document",
    "id": "doc",
    "context": "DocumentContext",
    "children": [
      { "type": "clause", "id": "scope", "context": "ClauseContext",
        "children": [] }
    ]
  }
}
```

`type` and `id` are required; `context` names the element's declared
label context (optional); `number` is an explicit number the author sets
on the element (optional, always a string: `3bis`, `0`, `10` — the
engine uses it verbatim as the element's sequence value and chains it
into the descendants' hierarchical paths); `children` nests recursively.
The shape is published as
[`schemas/document.schema.json`](schemas/document.schema.json), which
also carries the host i18n vocabulary definition. The special document
`labels-fr.json` is not a tree but the host i18n vocabulary handed to
the engine for the `-fr` vector runs (language selection is catalog
selection).

## Expected labels maps (`vectors/expected/*-labels.json`)

Machine-readable golden vectors generated by the conformance
implementation, kaleidl-rs — its `gen_vectors` bin, never
hand-invented. (Maps up to `v0.1.1` were generated by the Ruby
reference and re-verified byte-identical by kaleidl-rs.) One file per
vector run, keyed by element id:

```json
{
  "scope":     { "assignment": "1",      "reference": "Clause 1" },
  "general":   { "assignment": "1.1",    "reference": "1.1" },
  "annex_a":   { "assignment": "Annex A", "reference": "Annex A" }
}
```

- `assignment` — the label as assigned on the element (`value` in the
  reference model): `1`, `1.1`, `Figure 1`, `NOTE`, `(1)`.
- `reference` — the reference form (`global_value` in the reference
  model), where the ISO rule puts the term word on first-level
  references only: `Clause 1` but bare `1.1`; `Clause A.1` but bare
  `A.1.1`; `Clause 2, NOTE` for a note referenced from its clause.

Those two forms are the whole entry — no vector set carries any other.
The shape is published as
[`schemas/expected.schema.json`](schemas/expected.schema.json).

A conforming runtime loads the profile, labels the document tree, and
reproduces the map exactly. The twenty-one vector runs (nineteen trees;
`vocab-tree` and `mn112a-tree` each also run against `labels-fr.json`)
are enumerated in the README: `golden-tree`, `multi-annex-tree`,
`list-levels-tree`, `directives-rules-tree`, `clause-prefixed-tree`,
`vocab-tree`, `mn112a-tree`,
`sequences-tree`, `zoo-tree`, `gb-tree`, `gb-terms-tree`, `jis-tree`,
`explicit-number-tree`, `ledger-financial-tree`, `i18n-sota-tree`,
`cldr-plurals-tree`, `numerals-2-tree`, `mixed-join-tree` and
`parent-separator-tree`. Two further vector sets are contract checks of
their own — the collection cross-references (`collection-tree`, the
`collection` check) and the LML modules (`modules-tree`, the `modules`
check); see the sections above. The anchors vector's labels map
(`anchors-tree-labels.json`, see "Anchors" below), the seven
convention runs (`conventions/<id>-tree`, see "Convention profile
library" above) and the 36 flavor runs (`flavors/<id>-tree`, see
"Metanorma flavor profile corpus" above) bring the matrix's vector runs
to 65 expected maps.

## Label manifests (`vectors/expected/*-manifest.json`)

The explainable-labels form (kaleidl/kaleidl-rs#85), generated by the
conformance implementation's `manifest` bin from the same profile LML
and document, keyed by element id **in document order** — the order of
the depth-first walk of the content tree:

```json
{
  "scope": {
    "assignment": "1",
    "reference": "Clause 1",
    "hierarchical": "1",
    "sequence_value": "1",
    "position": 1,
    "labeller_id": "clause_labeller",
    "anchor": null
  }
}
```

- `assignment` / `reference` — the two forms of the expected labels map
  of the same document (the gate checks both agree for every id).
- `hierarchical` — the ancestor-chain path the labeller chains through,
  joined with each ancestor labeller's `hierarchical_separator`
  (default `.`): `1.1`, `A.1.a`; null when the labeller carries no
  sequence.
- `sequence_value` — the raw sequence value at the element's position
  (`1`, `IV`, `a`); null when the labeller carries no sequence.
- `position` — the 1-based position among like-labeled siblings under
  the declaring carrier; null when the element takes no sequence
  position.
- `labeller_id` — the `id` property of the assigning labeller; null when
  it declares no id.
- `anchor` — the element's document-unique anchor when the assigning
  labeller declares an `anchor` pattern (kaleidl/kaleidl-rs#136); null
  when it declares none. Optional in the record: the reference core
  emits the member on every entry; a runtime that predates anchors
  omits it, which compares equal to null.

The six members are always present. Elements without an id are omitted
(a repeated id keeps its first position and takes the last label). The
shape is published as
[`schemas/manifest.schema.json`](schemas/manifest.schema.json);
two manifest vectors are checked by the contract workflow —
`golden-tree-manifest.json` (every `anchor` null) and
`anchors-tree-manifest.json` (the rendered anchors) — regenerated by the
`manifest` bin (`manifest <profile.lml> <document.json> [labels.json]`,
stdout) and compared field by field — the element order and the members
above, with an absent optional `anchor` equal to null and any other
member extra. The same entries, in the same order, are printed by the
runtimes' own surfaces: the Rust core's `Result::manifest()` /
`manifest_json()` and `manifest` bin, the Ruby lines' `Label#manifest` /
`Result#manifest` / `Engine#manifest` (`#manifest_json`) and `kaleidl
label --format manifest`, the Python `Result.manifest()` /
`manifest_json()`, the TypeScript `Result.manifest()` / `manifestJson()`,
the wasm `manifest()`, and the runners' `--manifest` mode
(`tools/fuzz.sh --manifest` diffs them across the seven runtime rows (the
wasm row runs the same package the site playground loads), key order
kept). An empty manifest renders as `"{}"` with a trailing newline on
every runtime (both Ruby lines normalize the Ruby < 3.4 pretty-generate
form; kaleidl/kaleidl-ruby#165, kaleidl/kaleidl#132).

### JSON-LD label manifest projection (`vectors/expected/*-manifest-jsonld.json`)

A derived, non-normative projection of a label manifest map into the
`kaleidl-label-manifest-jsonld/1` JSON-LD envelope
(kaleidl/kaleidl-testsuite#151; see
[`docs/jsonld.md`](docs/jsonld.md)): one `ElementLabel` per manifest
entry, in the manifest's order, with `element` (the map key), then the
manifest's own members (`assignment`, `reference`, `hierarchical`,
`sequence_value`, `position`, `labeller_id`, `anchor` — always present,
null when the manifest carries none), under the `@vocab`
`https://www.kaleidl.org/ns#` and `labels` as an ordered `@list`. It
adds no labeling semantics: the format is deterministic and derived
only, the fixtures (`golden-tree-manifest-jsonld.json`,
`anchors-tree-manifest-jsonld.json`) are generated from the manifest
maps by `tools/build_jsonld_manifest.py` (`--check` in CI), and the
shape is published as
[`schemas/label-manifest-jsonld.schema.json`](schemas/label-manifest-jsonld.schema.json).
It is **not a conformance-kit runner mode**: a runtime's JSON-LD export
is pinned by its own tests against these fixtures and cross-runtime by
the shared format.

## Anchors (`vectors/expected/*-anchors.json`, `kaleidl/kaleidl-rs#136`)

A `Labeller` may declare an optional `anchor` inline template pattern
(a single pattern string, not a `LabelTemplate` reference — e.g.
`clause-%h` in LML, `anchor: "note-%n"` in YAML). It uses the same
placeholder syntax and renderer as label templates: `%n`, `%pn`, `%h`,
`%parent`, `%self` (the element's rendered local/assignment label),
`%target*` and `{key}` term tokens. A labeller without `anchor` assigns
none; a pattern that renders the empty string assigns none (not an
error).

When an element is labeled, the anchor is rendered after its local
label. Anchors are unique per document, assigned in document order (the
plan order, the manifest order): the first occurrence of a rendered
anchor keeps the base string; each later occurrence of an already-used
string takes `base-2`, `base-3`, ... until unused. `anchors_by_element_id`
is keyed like `labels_by_element_id` (elements without a non-empty id
and elements without an anchor are omitted; a repeated id keeps its
first position and takes the last anchor). `Label` carries `anchor`
(`null` when absent), the manifest entry carries `"anchor"`, and
`relabel` recomputes anchors so the incremental result equals a fresh
label of the edited tree.

The anchors vector exercises all four behaviors on one profile:

- `vectors/profiles/anchors_label_style.{lml,yaml}` (equivalent per
  `check_realization`, schema-valid, lint-clean, coverage-clean):
  `clause_labeller` declares `anchor = "clause-%h"` (hierarchical
  anchors); `note_labeller` is bound to the clause context and declares
  `anchor = "note-%n"` (the sequence resets per clause, so the second
  clause renders the same base anchors again and they collide);
  `example_labeller` declares the empty pattern `anchor = ""` (no
  anchor, no error); `subclause_labeller` declares no `anchor`;
  `reference_labeller` declares `anchor = "ref-%target_h"` (a
  target-derived anchor).
- `vectors/documents/anchors-tree.json` — two clauses, each with notes
  (two per clause), a subclause, an example and a forward reference:
  `c1` → `clause-1`, `c2` → `clause-2`; `n1`/`n2` → `note-1`/`note-2`;
  `n3`/`n4` (second clause, base anchors reused) → `note-1-2`/`note-2-2`;
  `r1` → `ref-2`; `s1` and `e1` get no anchor.
- `vectors/expected/anchors-tree-labels.json`, `anchors-tree-manifest.json`
  and `anchors-tree-anchors.json` (`{ "<id>": "<anchor>" }`, in document
  order). The anchors map is **derived from the manifest**: it is the
  manifest's non-null `anchor` projection, so the reference core's
  `manifest` bin generates it (no bin of its own) and a runtime that
  reproduces the manifest reproduces the anchors map.
  `tools/contract_matrix.py` derives the map from the core's manifest
  output; the conformance kit derives it from the runtime's `--manifest`
  output.
- The shape is published as
  [`schemas/anchors.schema.json`](schemas/anchors.schema.json).

## Document lint (`vectors/expected/document-lint.json`, `kaleidl/kaleidl-rs#136`)

`lint_document(tree)` lints a content tree without a profile. Every
element is visited in depth-first pre-order; per element the findings
are emitted in this fixed order:

1. `missing_element_id` (severity `warning`): the id is absent or empty.
   `element` is `null`; message `Element of type '<type>' has no id.`
2. `duplicate_element_id` (severity `error`): the id is non-empty and an
   earlier element already carried it (the first occurrence reports
   nothing). `element` is the id; message
   `Element id '<id>' is used by more than one element.`
3. `self_target` (severity `error`): the target equals the element's own
   id (which is non-empty). `element` is the id; message
   `Element '<id>' targets itself.`
4. `dangling_target` (severity `error`): the element has a target and no
   element anywhere in the tree has that id. `element` is the id when
   non-empty, otherwise `null`; message
   `Element '<id>' targets unknown element id '<t>'.` or, for an
   element without an id, `Element without id targets unknown element id
   '<t>'.`

A target to an element that exists elsewhere in the tree (including a
later one) is not a finding. The Precono mapping uses the codes
`KALEIDL_MISSING_ELEMENT_ID`, `KALEIDL_DUPLICATE_ELEMENT_ID`,
`KALEIDL_SELF_TARGET` and `KALEIDL_DANGLING_TARGET`, with the
`kaleidl.element` extension attribute when an element is named.

The vector is `vectors/documents/document-lint-tree.json` (a relaxed
tree that violates the element-id rules so every finding fires, including
the per-element ordering and a forward target that resolves) and
`vectors/expected/document-lint.json`, the findings array in order.
The expected file is generated by the core CLI
(`kaleidl lint-document --format json <document>`) and checked by
`tools/contract_matrix.py`; the shape is published as
[`schemas/document-lint.schema.json`](schemas/document-lint.schema.json).

## Error-tolerant labeling (`vectors/expected/*-report.json`, `kaleidl/kaleidl-rs#136`)

`Engine::label_report(tree)` runs the same plan as `label` but does not
fail the whole run on a per-element error:

- A planning failure returns an empty result and the single error
  (`element: null`, the code from the `Error` mapping).
- Otherwise each element renders independently. An error while rendering
  an element — a `%target*` template on an element with no target, an
  unresolved target id, `%target_h` on a target without a hierarchical
  label, a cyclic target reference, a `%pn` template with no parent
  labeller bound for the element, a `{key}` token in neither the labels
  dictionary nor the default vocabulary, an unknown condition, an
  exhausted sequence — is recorded as a `LabelError` (`element` = the
  element id or `null` when it has none, `code` = `KALEIDL_RESOLUTION_ERROR` /
  `KALEIDL_SEQUENCE_EXHAUSTED` / `KALEIDL_ERROR`, `message` = the error
  message), the element is omitted from the result, and rendering
  continues for every other element. An element depending on a failed
  element's target fails the same way.
- `errors` are in document/plan order. With no errors the result is
  identical to `label()`; strict `label()` itself is unchanged.

The vector is `vectors/documents/label-report-tree.json` labelled under
`vectors/profiles/anchors_label_style.lml`: a note and a resolving
forward reference and two clauses succeed, one reference template uses
`%target` on an element with no target, and one reference names an
unknown target id.

A second vector, `vectors/documents/render-error-tree.json` labelled
under `vectors/profiles/render_error_label_style.lml`
(kaleidl/kaleidl-testsuite#155), pins the render-time resolution error
messages: an `orphan_subclause` whose `%pn.%n` labeller declares no
parent labeller, a `vocab_term` whose `{missing_term} %n` token is in
neither the labels dictionary nor the default vocabulary, a second
`orphan_subclause`, and a subclause under an annex whose parent labeller
`ClauseLabeller` is not in scope (the seed-14 shape: the labeller has a
parent declared, but no ancestor element binds it). Clauses, a
parent-bound subclause, a figure, notes (including one nested inside a
failing element) and an annex render with labels and anchors around
them. Each `vectors/expected/*-report.json` is:

```json
{
  "labels":  { "<id>": { "assignment": "...", "reference": "..." } },
  "anchors": { "<id>": "<anchor>" },
  "errors":  [ { "element": "<id>|null", "code": "KALEIDL_*", "message": "..." } ]
}
```

`labels` and `anchors` carry the elements that rendered, keyed by
element id in document order (the anchors map omits elements with no
anchor); `errors` is the ordered failure list. The expected file is
generated by the core's `label_report` API through `tools/core_probe.py`,
which compiles `tools/core_probe.rs` against the core checkout (a direct
`Engine::label_report` call over the core's library; the core also ships
the `kaleidl label-report` command, kaleidl/kaleidl-rs#156);
`tools/contract_matrix.py` and the conformance kit's `rs` adapter both
drive the probe, so the expected file and the reference check agree. The
shape is published as
[`schemas/label-report.schema.json`](schemas/label-report.schema.json).

Every runtime exposes the same report on its command line:
`kaleidl label-report [--catalog FILE] [--compiled] [--format json|text]
PROFILE DOCUMENT` (the Python command adds `--json`). The default JSON
output is exactly this vector's shape — labels and anchors in document
order, errors in document/plan order — and `--format text` prints one
line per labeled element then one per error; the command exits 0 even
when `errors` is non-empty, 1 on profile/document load failures and 2 on
usage errors (kaleidl/kaleidl-rs#156, kaleidl/kaleidl-py#125,
kaleidl/kaleidl-ts#147, kaleidl/kaleidl-ruby#164, kaleidl/kaleidl#131).

## Incremental relabel (`tools/fuzz.sh --relabel`)

The relabel of a replaced subtree is part of the runtime contract
(kaleidl/kaleidl-rs#91): after a `label`, a runtime's `relabel(path,
subtree)` produces the labels of the edited document — the same labels a
full `label` of it produces, forms and manifest alike. The fuzzer's
`--relabel` pass applies one deterministic edit to every case (the
root's first child, or the root when it has none, replaced by itself
plus one appended copy of its first child, the copy's id suffixed
`--added`) and runs it through every runtime's `relabel` — the core's
`relabel` bin (which also checks itself against a full label and exits 1
on drift), the native Ruby runtime's `Engine#relabel`, the Python port's
`Engine.relabel` (native and pure), the TypeScript port's `Engine#relabel`
and the wasm `Session`. The pure-Ruby reference carries
`Engine#relabel` too (kaleidl/kaleidl#128); the fuzzer's pure row still
labels the edited tree in full and is the oracle. The outputs are diffed
like a label run (and, with `--manifest`, the manifests of the edited
trees), so a relabel that drifts from a full walk is a divergence.

## Live conformance status (`conformance-contract` / `conformance-fuzz` branches)

The suite publishes what its workflows just proved (kaleidl/kaleidl-testsuite#96):
the contract job runs `tools/contract_matrix.py` (the profile lint, the
realization equivalence, the labeller coverage, the 65 vector runs (the
twenty-one golden, the anchors vector, seven convention and 36 flavor runs),
the manifest and the ISA parity — one run, one result) and publishes its
JSON to the `conformance-contract` branch; the nightly fuzz workflow runs
`tools/fuzz.sh ... --report` and publishes the run's summary to the
`conformance-fuzz` branch. Each branch carries one commit, replaced by
the next run. The site's conformance page reads both files at build time
(`raw.githubusercontent.com/kaleidl/kaleidl-testsuite/conformance-contract/contract.json`
and `.../conformance-fuzz/fuzz.json`) — live data with no token anywhere.

`contract.json` (`kaleidl-conformance/1`): `generated_at`, `suite`
(version, commit), `core` (rev), `lint` (profiles, status),
`realizations` (per profile: `equivalent` | `differs`), `coverage`
(profiles, status), `vectors` (per expected map: profile, document,
catalog, `identical` | `differs`), `manifest` (every manifest vector —
golden and anchors), `anchors` (the expected anchors map derived from
the manifest), `document_lint` (the expected findings from the core
CLI), `label_report` (the expected report from the core probe),
`isa_parity`, `overall` (`pass` | `fail`, with `failures` when it
fails).

`fuzz.json` (`kaleidl-fuzz-status/1`): `generated_at`, `suite_commit`,
`cases`, `seed`, `identical`, `refused_by_all`, `divergent`,
`runtimes`, `modes` (explicit_numbers, amended_sequences,
catalog_messages, manifest, relabel, modules, flavors, lint_document,
label_report), `overall`.

## Generation

Per the owner directive (2026-12-10), the conformance implementation
is kaleidl-rs: the expected maps are generated by running its
`gen_vectors` bin over the LML SSOT (`cargo run --bin gen_vectors --
<profile.lml|profile.yaml> <document.json> <out.json> [labels.json]`),
and the label manifest by its `manifest` bin (`cargo run --bin
manifest -- <profile.lml|profile.yaml> <document.json> [labels.json]`).
The anchors expected map is the non-null `anchor` projection of the
`manifest` output (in document order) — derived, not produced by a bin
of its own. The document-lint findings are the core CLI's output
(`kaleidl lint-document --format json <document>`), and the label
report is the core's `label_report` API through
`tools/core_probe.py`, which compiles `tools/core_probe.rs` against the
core checkout (the probe reuses the core's `target/` and `Cargo.lock`
offline; the core at the pinned revision also exposes the same report as
`kaleidl label-report`, kaleidl/kaleidl-rs#156, while the matrix and the
kit's `rs` adapter keep driving the probe). The committed maps must
always equal the regeneration output of
kaleidl-rs — every vector set reproduces byte-identically (the new
expected files compare parsed content, in order), and the CI
contract workflow regenerates the full set and diffs. (The manifest's
optional `anchor` member is the one exception: a core that predates
kaleidl/kaleidl-rs#136 omits it, and the matrix compares the manifest
field by field with an absent `anchor` equal to null.) The legacy Ruby
path (`tools/gen_vectors.rb` against the reference gem) documents the
historical provenance: the `v0.1.0` vectors were
engine-verified against kaleidl/kaleidl at commit
`a4a60d77445a5bc13e7552ff0123e3702c7354ad` (2026-11-29): all nine
expected maps reproduce byte-for-byte, and all four LML/YAML profile
pairs derive identical instance data.

## How a runtime consumes the suite

1. Vendor this repository's `vectors/` directory at the runtime
   repository root, pinned to a `v`-prefixed tag of this repository.
2. In CI, clone this repository at the pinned tag and verify the
   vendored copy:

       git clone https://github.com/kaleidl/kaleidl-testsuite.git ../kaleidl-testsuite
       git -C ../kaleidl-testsuite checkout --detach "$TESTSUITE_REF"
       diff -r vectors ../kaleidl-testsuite/vectors

3. Run the runtime's conformance suite against the vendored copy: for
   every vector run it must reproduce the expected labels map exactly.

The diff gate fails loudly on drift; refresh the vendored copy only by
re-syncing from a published tag of this repository.

## Conformance kit (`tools/conformance.py`)

The independent-implementer entry point (kaleidl/kaleidl-testsuite#122):
one command runs a runtime against the whole vector suite — every
expected labels map and every expected label manifest — and prints the
result JSON (`kaleidl-conformance/1`, published as
[`schemas/conformance.schema.json`](schemas/conformance.schema.json))
with an optional deterministic SVG badge:

    python3 tools/conformance.py --runtime <rs|py|ts|ruby|pure|wasm> \
        [--json-out result.json] [--badge-out kaleidl-conformant.svg] \
        [--suite-dir .] [--allow-missing-runtime]

The profile is handed over as its LML realization (the SSOT) with the
host label catalog where the run takes one. A conforming runtime
reproduces every expected labels map (`assignment` and `reference` per
element id, no missing or extra elements), every expected label
manifest (the manifest members in document order; an absent optional
`anchor` equals null), every expected anchors map (derived from its
`--manifest` output's non-null `anchor` members), the document-lint
findings (order included) and the label report (`labels`, `anchors`,
`errors`) exactly; the result names each difference under `failures`.
Exit 0 when conformant, 1 when not, 2 on a usage error or an
unavailable runtime (`--allow-missing-runtime` skips with exit 0). An
independent implementation supplies its own runner with
`--runner-command` (the `tools/runners/` interface:
`<runner> [--manifest] <profile> <document> [catalog]`,
`<runner> --lint-document <document>`, `<runner> --label-report
<profile> <document> [catalog]`, JSON on stdout; exit 3 declares a mode
unsupported and records the vector under `skipped`). All six built-in
runtimes — `rs`, `py`, `ts`, `ruby`, `pure` and `wasm` — check all of
them: their engines expose anchors, document lint and `label_report`,
and their runners implement `--lint-document` and `--label-report` (the
wasm runner through the package's `lint_document_json` and
`label_report_json` exports, kaleidl/kaleidl-rs#148). No built-in
runtime skips a vector: the wasm runner loads the LML-module vector
through the package's `compile_profile_with_imports` export
(kaleidl/kaleidl-rs#154), handing it the module directory's `.lml`
files as an in-memory map. The
runner interface, the result contract, the badge and the limitations
(vectors are the contract; this page is normative) are in
[`docs/conformance-kit.md`](docs/conformance-kit.md).

## Versioning

- `VERSION` — the current suite version (`0.1.13` at this snapshot).
- Tags — `v`-prefixed (`v0.1.13`), annotated, one per content tranche.
- Consumers pin a tag (`TESTSUITE_REF`) and bump it deliberately with
  each adopted tranche; a tag is immutable once published.
- Content flows from the kaleidl/kaleidl monorepo (the generating
  reference) into this consumable snapshot: the monorepo keeps its
  working fixtures and runs `tools/sync_testsuite.sh <checkout>` to
  copy the canonical fixture(s) into a checkout of this repository and
  regenerate the expected maps; the published snapshot is then tagged.
