# Runtime contract

How a runtime consumes this suite, and what every file in it means.

## Directory layout

    vectors/
      profiles/*.lml                  # label style profiles, LML realization (the SSOT)
      profiles/*.yaml                 # the same profiles, YAML realization (equivalent)
      profiles/modules/*.lml          # the LML module set (kaleidl/kaleidl-rs#87): child.lml imports base.lml and overrides its clause templates; child.flat.lml is the flattened twin
      documents/*.json                # content trees: { "root": { type, id, ... } }
      documents/conventions/*-tree.json     # the convention profile library trees (kaleidl/kaleidl-testsuite#121)
      documents/labels-fr.json        # the host i18n vocabulary for the French runs
      expected/*-labels.json          # expected labels maps (engine-generated)
      expected/conventions/*-labels.json    # the convention profile library expected maps
      expected/*-manifest.json        # expected label manifests (engine-generated, document order)
    real/                             # the real-standards corpus (kaleidl/kaleidl-testsuite#84): published documents as trees + labels + the numbering extracted from the published HTML
    data/
      builtins.json                   # the shared mn112-builtins/1 definitions (see below)
      conventions.json                # the convention profile catalogue (kaleidl-conventions/1; see "Convention profile library")
    schemas/
      profile.schema.json             # the mn112/1 profile shape (YAML realization)
      document.schema.json            # the content-tree document and vocabulary shapes
      expected.schema.json            # the expected labels map shape
      manifest.schema.json            # the expected label manifest shape
      conformance.schema.json         # the conformance kit result shape (kaleidl-conformance/1)
    tools/
      validate_schemas.rb             # the schema gate: validates every vector file
      contract_matrix.py              # the contract in one run (lint, realizations, coverage, vectors, manifest, ISA parity); the published status JSON
      build_conventions_json.py       # the convention catalogue generator (data/conventions.json; --check in CI)
      gen_vectors.rb                  # (legacy) regenerate an expected map from the reference
      check_realization.rb            # (legacy) LML/YAML instance-data equivalence check
      coverage.rb                     # (legacy) unused-labeller report over the vector documents
      parity.sh                       # the cross-runtime mutual-parity runner
      bench.sh                        # the cross-runtime benchmark over the 20 vector sets
      bench-external.sh               # kaleidl against Asciidoctor's :sectnums: (synthetic document)
      fuzz.sh                         # the seeded differential fuzzer (--manifest: the label manifests; --relabel: the incremental relabel)
      gen_fuzz_case.py                # one seeded fuzz case: profile.yaml + tree.json
      conformance.py                  # the conformance kit: one runtime against the whole vector suite
      badge.py                        # the conformance badge (deterministic flat SVG)
      tests/                          # the conformance kit's self-test (test_conformance.py) and schema fixture
      runners/                        # the per-runtime label-map runners the fuzzer drives (--manifest: the manifest; --relabel: the relabel of the fuzzer's edit; runner_wasm.mjs: the core's wasm package)
    docs/
      conventions.md                  # the convention profile library: basis, hierarchy, forms and element tables
      conformance-kit.md              # the conformance kit: runner interface, result JSON, badge, limitations
      directives-part2-validation.md  # the ISO/IEC Directives Part 2 validation record
    .github/workflows/ci.yml          # the schema gate (validate_schemas.rb) and the catalogue check
    .github/workflows/contract.yml    # server-side re-proof of the contract
    .github/workflows/conformance-kit.yml  # the conformance kit over the reference core, wasm, pure Ruby and TypeScript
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
reference or a list of them; a template `condition` is `element_count_gt`,
`element_count_eq` or `element_count_lt` over an integer `threshold`).

The schema is enforced over the corpus: `tools/validate_schemas.rb`
validates every profile, document and expected map under `vectors/`
against its schema (and the two structural rules JSON Schema cannot
express — unique instance names, unique element ids), and the CI
`schemas` job runs it. See the README's "Profile contract" for the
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
reproduces the map exactly. The twenty vector runs (eighteen trees;
`vocab-tree` and `mn112a-tree` each also run against `labels-fr.json`)
are enumerated in the README: `golden-tree`, `multi-annex-tree`,
`list-levels-tree`, `directives-rules-tree`, `vocab-tree`, `mn112a-tree`,
`sequences-tree`, `zoo-tree`, `gb-tree`, `gb-terms-tree`, `jis-tree`,
`explicit-number-tree`, `ledger-financial-tree`, `i18n-sota-tree`,
`cldr-plurals-tree`, `numerals-2-tree`, `mixed-join-tree` and
`parent-separator-tree`. Two further vector sets are contract checks of
their own — the collection cross-references (`collection-tree`, the
`collection` check) and the LML modules (`modules-tree`, the `modules`
check); see the sections above. The seven convention runs
(`conventions/<id>-tree`, see "Convention profile library" above) bring
the matrix's vector runs to 27 expected maps.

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
`golden-tree-manifest.json` is the vector, regenerated by the contract
workflow (`manifest <profile.lml> <document.json> [labels.json]`, stdout)
and compared field by field — the element order and the members above,
with an absent optional `anchor` equal to null and any other member
extra. The same entries, in the same order, are printed by the runtimes'
own surfaces: the Ruby CLI `kaleidl label --format manifest`, the Python
`Result.manifest()` / `manifest_json()`, the TypeScript
`Result.manifest()` / `manifestJson()`, the wasm
`manifest()`, and the runners' `--manifest` mode (`tools/fuzz.sh
--manifest` diffs them across the seven runtime rows (the wasm row runs
the same package the site playground loads), key order kept).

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
and the wasm `Session`. The pure-Ruby reference has no relabel: its row
labels the edited tree in full and is the oracle. The outputs are diffed
like a label run (and, with `--manifest`, the manifests of the edited
trees), so a relabel that drifts from a full walk is a divergence.

## Live conformance status (`conformance-contract` / `conformance-fuzz` branches)

The suite publishes what its workflows just proved (kaleidl/kaleidl-testsuite#96):
the contract job runs `tools/contract_matrix.py` (the profile lint, the
realization equivalence, the labeller coverage, the twenty golden and
seven convention vector runs, the manifest and the ISA parity — one
run, one result) and publishes its JSON to the
`conformance-contract` branch; the nightly fuzz workflow runs
`tools/fuzz.sh ... --report` and publishes the run's summary to the
`conformance-fuzz` branch. Each branch carries one commit, replaced by
the next run. The site's conformance page reads both files at build time
(`raw.githubusercontent.com/kaleidl/kaleidl-testsuite/conformance-contract/contract.json`
and `.../conformance-fuzz/fuzz.json`) — live data with no token anywhere.

`contract.json` (`kaleidl-conformance/1`): `generated_at`, `suite`
(version, commit), `core` (rev), `lint` (profiles, status),
`realizations` (per profile: `equivalent` | `differs`), `coverage`
(profiles, status), `vectors` (per expected map: profile, document,
catalog, `identical` | `differs`), `manifest`, `isa_parity`, `overall`
(`pass` | `fail`, with `failures` when it fails).

`fuzz.json` (`kaleidl-fuzz-status/1`): `generated_at`, `suite_commit`,
`cases`, `seed`, `identical`, `refused_by_all`, `divergent`,
`runtimes`, `modes` (explicit_numbers, amended_sequences,
catalog_messages, manifest, relabel), `overall`.

## Generation

Per the owner directive (2026-12-10), the conformance implementation
is kaleidl-rs: the expected maps are generated by running its
`gen_vectors` bin over the LML SSOT (`cargo run --bin gen_vectors --
<profile.lml|profile.yaml> <document.json> <out.json> [labels.json]`),
and the label manifest by its `manifest` bin (`cargo run --bin
manifest -- <profile.lml|profile.yaml> <document.json> [labels.json]`).
The committed maps must always equal the regeneration output of
kaleidl-rs — every vector set reproduces byte-identically, and the CI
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
element id, no missing or extra elements) and every expected label
manifest (the manifest members in document order; an absent optional
`anchor` equals null) exactly; the result names
each difference under `failures`. Exit 0 when conformant, 1 when not,
2 on a usage error or an unavailable runtime (`--allow-missing-runtime`
skips with exit 0). An independent implementation supplies its own
runner with `--runner-command` (the `tools/runners/` interface:
`<runner> [--manifest] <profile> <document> [catalog]`, JSON on
stdout). The runner interface, the result contract, the badge and the
limitations (vectors are the contract; this page is normative) are in
[`docs/conformance-kit.md`](docs/conformance-kit.md).

## Versioning

- `VERSION` — the current suite version (`0.1.10` at this snapshot).
- Tags — `v`-prefixed (`v0.1.10`), annotated, one per content tranche.
- Consumers pin a tag (`TESTSUITE_REF`) and bump it deliberately with
  each adopted tranche; a tag is immutable once published.
- Content flows from the kaleidl/kaleidl monorepo (the generating
  reference) into this consumable snapshot: the monorepo keeps its
  working fixtures and runs `tools/sync_testsuite.sh <checkout>` to
  copy the canonical fixture(s) into a checkout of this repository and
  regenerate the expected maps; the published snapshot is then tagged.
