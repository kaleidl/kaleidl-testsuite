# kaleidl-testsuite

Cross-runtime conformance vectors for MN 112 labeling engines.

Implementations: [kaleidl-rs](https://github.com/kaleidl/kaleidl-rs)
(Rust — the conformance reference), [kaleidl-ruby](https://github.com/kaleidl/kaleidl-ruby)
(Ruby), [kaleidl-py](https://github.com/kaleidl/kaleidl-py) (Python),
[kaleidl-ts](https://github.com/kaleidl/kaleidl-ts) (TypeScript), and
[kaleidl](https://github.com/kaleidl/kaleidl) (the original pure-Ruby
implementation).

The fleet's cross-repo guide — repos, commands, the vector sync flow, the
architecture and the binding conventions — lives in [FLEET.md](FLEET.md).
The conformance matrix across the runtimes and the way to verify a
release are published at
[kaleidl.org/conformance](https://www.kaleidl.org/conformance).

## Verifying releases

Every snapshot Release (`v*` tag) carries four assets, attached by
`.github/workflows/sign-release.yml`:

- `kaleidl-testsuite-<version>.tar.gz` — the tagged source tree;
- `kaleidl-testsuite-<version>.intoto.jsonl` — the build provenance
  attestation bundle for the archive, produced by `actions/attest` and
  downloaded from GitHub's attestation store (`gh attestation download`);
- `SHA256SUMS` — the archive's SHA-256 checksum;
- `SHA256SUMS.sigstore.json` — a keyless Sigstore bundle over
  `SHA256SUMS`, signed with the workflow's OIDC identity.

Download the four assets, verify the build attestation, verify the
signature against the repository's workflow identity, then check the
archive's checksum:

```sh
gh release download v0.1.18 --repo kaleidl/kaleidl-testsuite \
  --pattern 'kaleidl-testsuite-0.1.18.tar.gz' \
  --pattern 'kaleidl-testsuite-0.1.18.intoto.jsonl' \
  --pattern SHA256SUMS --pattern SHA256SUMS.sigstore.json
gh attestation verify kaleidl-testsuite-0.1.18.tar.gz \
  --repo kaleidl/kaleidl-testsuite \
  --bundle kaleidl-testsuite-0.1.18.intoto.jsonl
cosign verify-blob \
  --bundle SHA256SUMS.sigstore.json \
  --certificate-identity-regexp '^https://github.com/kaleidl/kaleidl-testsuite/' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  SHA256SUMS
sha256sum -c SHA256SUMS
```

`gh attestation verify` confirms the archive's build provenance
attestation was produced by a workflow of this repository
(`https://github.com/kaleidl/kaleidl-testsuite/`) for this exact
archive; omitting `--bundle` fetches the attestation from GitHub
instead of using the downloaded `.intoto.jsonl`. `cosign verify-blob`
confirms `SHA256SUMS` was signed by a workflow of this repository
(`https://github.com/kaleidl/kaleidl-testsuite/`) through the GitHub
Actions OIDC issuer; `sha256sum -c` (on macOS,
`shasum -a 256 -c SHA256SUMS`) confirms the archive matches it.

## Contract

Every implementation, given the same inputs, must produce the same
outputs:

- **LML is the single source of truth.** Every profile ships as an LML
  realization (`vectors/profiles/*.lml`); the YAML realizations
  (`*.yaml`) exist for the runtimes' loaders and are machine-verified
  equivalent to their LML counterpart — the Rust core derives the
  identical instance data from both. Run the guarantee over all pairs
  with the conformance reference:
  `cargo run --bin check_realization -- <profile.lml> <profile.yaml>`
  (the Ruby `tools/check_realization.rb` remains as a legacy cross-check).
- **The `isa` body-statement spelling is pinned.**
  `vectors/profiles/isa_syntax_label_style.lml` writes the ISO/IEC style
  with `instance "Name" { isa Type; ... }` bodies (its YAML realization is
  the same instance data); the contract checks the pair is equivalent and
  that its labels on `golden-tree.json` equal
  `vectors/expected/golden-tree-labels.json`.
- **Convention profile library** (kaleidl/kaleidl-testsuite#121): seven
  representative convention profiles — `ietf_rfc_label_style`,
  `ieee_sa_label_style`, `legal_label_style`, `patents_label_style`,
  `academic_label_style`, `book_label_style` and
  `markdown_docs_label_style` — each with a tree under
  `vectors/documents/conventions/<id>-tree.json` and an expected map
  under `vectors/expected/conventions/<id>-labels.json`. They are
  starting points, not normative reproductions of any organization's
  style manual; see [docs/conventions.md](docs/conventions.md). The
  machine-readable catalogue `data/conventions.json` (schema
  `kaleidl-conventions/1`, generated from the profiles by
  `tools/build_conventions_json.py`, checked in CI) carries each
  convention's full LML and YAML source for the `kaleidl init` CLIs and
  the website.
- **Metanorma flavor profile corpus**: the 36 LADL label-style
  profiles the Metanorma flavors actually ship — from the flavor gems
  (`lib/metanorma/<flavor>/label_style.lml`), the metanorma-taste data
  directory and the metanorma/ladl-profiles staging repository —
  vendored as `vectors/profiles/<flavor>_label_style.{lml,yaml}`, each
  with its own probe tree `vectors/documents/flavors/<id>-tree.json`
  and expected map `vectors/expected/flavors/<id>-labels.json`.
  Provenance (upstream repository, path, commit), the canonical-home
  resolution rule and the probe-tree shapes are in
  [docs/flavors.md](docs/flavors.md). The machine-readable catalogue
  `data/flavors.json` (schema `kaleidl-flavors/1`, generated from the
  profiles and the provenance table by `tools/build_flavors_json.py`,
  checked in CI) carries each flavor's `id`, `title`, `description`,
  `upstream`, `home` and full `lml` and `yaml` sources for the CLIs and
  the website.
- **Engine features — anchors, document lint, error-tolerant labeling**
  (kaleidl/kaleidl-rs#136, kaleidl/kaleidl-testsuite#123):
  - `vectors/profiles/anchors_label_style.{lml,yaml}` declares labeller
    `anchor` templates — a hierarchical anchor (`clause-%h`), a
    per-clause resetting note sequence whose second clause re-renders
    the same base anchors and takes collision suffixes (`note-1-2`,
    `note-2-2`), an empty anchor pattern (`""`, no anchor and no error),
    a labeller without `anchor`, and a target-derived anchor
    (`ref-%target_h`). `vectors/documents/anchors-tree.json` pins them in
    `vectors/expected/anchors-tree-labels.json`,
    `anchors-tree-manifest.json` and `anchors-tree-anchors.json`
    (`{ "<id>": "<anchor>" }`, derived from the manifest's non-null
    `anchor` members).
  - `vectors/documents/document-lint-tree.json` +
    `vectors/expected/document-lint.json`: the `lint_document` findings
    array over a tree exercising all four rules (missing/duplicate id,
    self and dangling target) with the exact codes, severities,
    elements, messages and per-element order.
  - `vectors/documents/label-report-tree.json` +
    `vectors/expected/label-report.json`: the `label_report` result
    (`labels`, `anchors`, ordered `errors`) on a tree with a template
    `%target` on an element with no target, a dangling target, a
    resolving forward reference and elements that label successfully.
  - `vectors/documents/render-error-tree.json` +
    `vectors/expected/render-error-report.json`: the `label_report`
    result on render-time resolution errors — a `%pn.%n` template whose
    labeller declares no parent labeller, a `%pn.%n` template whose
    parent labeller is out of scope (a subclause under an annex, the
    seed-14 shape), and a `{missing_term} %n` token in neither the
    labels dictionary nor the default vocabulary — pinning the exact
    `KALEIDL_RESOLUTION_ERROR` messages in document order around
    clauses, a parent-bound subclause, a figure, notes and an annex that
    render with labels and anchors.
  - Schemas `anchors.schema.json`, `document-lint.schema.json` and
    `label-report.schema.json` (and the optional `anchor` labeller
    property in `profile.schema.json`); the conformance kit and
    `tools/contract_matrix.py` check all of them for the reference
    core, and the conformance kit checks them on all six built-in
    runtimes (a runner that cannot produce a mode exits 3 and is
    recorded under `skipped`). See "Anchors", "Document lint" and
    "Error-tolerant labeling" in [RUNTIME-CONTRACT.md](RUNTIME-CONTRACT.md).
- `vectors/documents/golden-tree.json` — the MN 112 worked golden
  document: an element tree with `type`, `id`, optional `context`
  (label-context name) and `children`.
- `vectors/expected/golden-tree-labels.json` — the expected labels keyed
  by element id: `assignment` (the location number as assigned on the
  element, e.g. `1`, `1.1`, `Annex A`) and `reference` (the reference
  form, where the ISO rule puts the term word on first-level references
  only: `Clause 1`, but bare `1.1`; `Clause A.1`, but bare `A.1.1`).
- `vectors/expected/golden-tree-manifest.json` — the label manifest of
  the same document (kaleidl/kaleidl-rs#85): every labeled element's full
  record — `assignment`, `reference`, `hierarchical` (the ancestor-chain
  path), `sequence_value`, `position`, `labeller_id` and the optional
  `anchor` (kaleidl/kaleidl-rs#136, null when the labeller declares no
  anchor pattern) — keyed by element
  id in document order. Generated by the core's `manifest` bin; the Rust
  `Result::manifest()` / `manifest_json()`, both Ruby lines'
  `Label#manifest` / `Result#manifest` / `Engine#manifest` /
  `manifest_json` and the Ruby CLI's `--format manifest`, the Python and
  TypeScript `Result.manifest()` and the wasm `manifest()` print the same
  entries in the same order (an empty manifest is `"{}"` with a trailing
  newline on every runtime).
- `vectors/expected/golden-tree-manifest-jsonld.json` and
  `vectors/expected/anchors-tree-manifest-jsonld.json` — the JSON-LD
  projection of the two manifest maps (`kaleidl-label-manifest-jsonld/1`,
  kaleidl/kaleidl-testsuite#151): the same entries in the same order in
  a JSON-LD envelope (`@vocab` `https://www.kaleidl.org/ns#`, `labels`
  as an ordered `@list`, `anchor` always present), generated from the
  manifest maps by `tools/build_jsonld_manifest.py` (`--check` in CI) and
  validated against `schemas/label-manifest-jsonld.schema.json`. See
  [docs/jsonld.md](docs/jsonld.md); it is a derived view with no new
  labeling semantics. The
  [SMART Information Model 2.1 crosswalk](docs/smart-information-model.md)
  maps the manifest's members to the IEC & ISO Information Model for
  SMART content 2.1 terminology (`smart:Provision`, `smart:Clause`,
  `oa:SpecificResource`, ...), with a worked example. The conformance kit
  checks it on all six built-in
  runtimes through the runner mode `--manifest-jsonld` (exact JSON
  equality, key order included, kaleidl/kaleidl-testsuite#163).

A conforming engine loads the profile, labels the document tree, and
reproduces the expected map exactly.

## Conformance kit

An independent implementer checks a runtime against the whole vector
suite with one command:

    python3 tools/conformance.py --runtime rs \
        --json-out result.json --badge-out kaleidl-conformant.svg

It prints the machine-readable result (`kaleidl-conformance/1`,
[`schemas/conformance.schema.json`](schemas/conformance.schema.json)),
writes the deterministic flat SVG badge (`kaleidl | conformant` in green
or `kaleidl | non-conformant` in red), and exits 0 when conformant, 1
when not, 2 when the runtime is unavailable or the invocation is invalid
(`--allow-missing-runtime` skips an unavailable runtime with exit 0).
`--runtime` selects a built-in runtime (`rs`, `py`, `ts`, `ruby`, `pure`,
`wasm`); an independent implementation supplies its own runner with
`--runner-command`. See [`docs/conformance-kit.md`](docs/conformance-kit.md)
for the runner interface, the result and badge contracts, and the
limitations; the self-test is
`python3 -m unittest discover -s tools/tests -v`. CI runs it in
`.github/workflows/conformance-kit.yml`.

## Built-in definitions (shared SSOT)

[`data/builtins.json`](data/builtins.json) is the runtime-independent
`mn112-builtins/1` definition shared by every implementation: the 34
default sequences, the data-driven labeling format rules they render
(additive tables, positional zeroes, enclosed ranges, CJK compound
tables, Ethiopic marks), and the default English label vocabulary.
Each runtime vendors this file byte-identical and loads it; no runtime
hardcodes its own sequence or format tables. The core reads
`src/builtins.json`; the TypeScript port builds `src/builtins-data.ts`
from `src/builtins.json` with `scripts/sync-builtins.mjs` (and its build
checks the sync); the Python and pure-Ruby ports carry it as
`python/kaleidl/builtins.json` and `lib/kaleidl/builtins.json`. The
suite's schema gate validates `data/builtins.json` as well.

## Profile contract

A profile is a compatibility surface: every runtime's loader, resolver
and template renderer depends on its shape. That shape is published as
versioned JSON Schema (draft 2020-12) artifacts, with a validation gate
over the whole vector tree:

| Schema | The format it pins |
| --- | --- |
| [`schemas/profile.schema.json`](schemas/profile.schema.json) | the `mn112/1` profile, YAML realization — `schema` + `instances`, each instance exactly `{ name, type, properties }`; the `type` and numbering `format` enums mirror `data/builtins.json` (`profile_instance_types`, `formats`), with per-type property constraints for `LabelStyle`, `LabelContext`, `Labeller`, `LabelTemplate`, `NumericSequence` and `CharacterSequence` |
| [`schemas/compiled-profile.schema.json`](schemas/compiled-profile.schema.json) | the `kaleidl-profile-compiled/1` compiled-profile cache envelope — `schema` + `instances`, the same instance shape and per-type constraints as `profile.schema.json` (its `$defs` are shared verbatim); the CLI `compile` / `--compiled`, wasm `compile_profile*` and Worker `/compile` wire format ([docs/compiled-profiles.md](docs/compiled-profiles.md)) |
| [`schemas/document.schema.json`](schemas/document.schema.json) | the content-tree document — `{ name, description, root, labels? }`, an element being `{ type, id, context?, number?, definition?, children? }`; also carries the host i18n vocabulary definition (`documents/labels-*.json`) and the relaxed `lintDocument` definition for the document-lint tree (`document-lint-tree.json`: ids optional, empty or repeated) |
| [`schemas/expected.schema.json`](schemas/expected.schema.json) | the expected labels map — `{ "<element-id>": { assignment, reference } }`: the two label forms, and no others |
| [`schemas/manifest.schema.json`](schemas/manifest.schema.json) | the label manifest — `{ "<element-id>": { assignment, reference, hierarchical, sequence_value, position, labeller_id, anchor? } }`: the full record, the nilable members null when absent, `anchor` optional (a runtime that predates anchors omits it); the gate also checks every manifest against its expected labels map (same ids, same two forms) |
| [`schemas/anchors.schema.json`](schemas/anchors.schema.json) | the expected anchors map — `{ "<element-id>": "<anchor>" }`: the rendered non-empty anchors in document order (the manifest's non-null `anchor` projection) |
| [`schemas/document-lint.schema.json`](schemas/document-lint.schema.json) | the expected document-lint findings — an array of `{ code, severity, element, message }` with the four rule codes, the two severities, the element id or null, and the exact message; order is significant |
| [`schemas/label-report.schema.json`](schemas/label-report.schema.json) | the expected label report — `{ labels, anchors, errors }`: the rendered labels (two forms), their anchors, and the ordered `{ element, code, message }` errors |

Every schema carries a canonical `$id` of
`https://www.kaleidl.org/schemas/<file>` — the URL the site serves it at
— and the directory is catalogued by the generated
[`schemas/index.json`](schemas/index.json) (`kaleidl-schemas/1`,
generated by `tools/build_schemas_index.py`, `--check` in the `schemas`
job). [docs/schemas.md](docs/schemas.md) lists all ten schemas — these
eight plus `label-manifest-jsonld.schema.json` and
`conformance.schema.json` — with their `$id`s, what each validates and
the `applies_to` patterns.

The constraints are derived from the vector corpus, so every existing
profile, document and expected map validates: required keys and value
shapes per instance type (a reference is a `{ ref: Name }` mapping and
nothing else; a labeller's `template`/`global_template` is a reference
or a list of them; a template `condition` is `element_count_gt`,
`element_count_eq` or `element_count_lt` over an integer `threshold`;
`expansion_rule` and the numbering `format` are the engine's closed
sets). The schemas also refuse what the loaders refuse — an instance
mapping with a fourth key, an unknown instance type, an explicit
`number` that is not a string — plus, where JSON Schema cannot express
it, duplicate profile instance names and duplicate element ids.

Validate:

    bundle install                              # json_schemer, from the Gemfile
    bundle exec ruby tools/validate_schemas.rb  # every file: per-file PASS/FAIL
    ruby tools/validate_schemas.rb vectors/profiles/mn112-sequences.yaml   # one file
    python3 tools/build_schemas_index.py --check  # schemas/index.json is up to date

The gate runs in CI as the `schemas` job (`.github/workflows/ci.yml`).
The contract re-proof — realization equivalence, expected-map
regeneration, labeller coverage — stays in `contract.yml`.

### Schema versioning

The schemas version with the snapshot: they carry no independent version
number and are published as part of the `v`-prefixed tag. An additive
change (a new optional property, a wider enum, a new instance type)
lands in any snapshot release; a breaking one (a new required property,
a removed or renamed property, a narrowed enum) requires a major
snapshot version, because every published profile and every runtime
loader depends on the shape.

## Consumers

Every runtime vendors the vectors at a pinned tag of this repository
and its CI clones the tag and diffs the vendored copy against it.

| Runtime | Repository | Consumption |
| --- | --- | --- |
| Rust (conformance reference) | [kaleidl/kaleidl-rs](https://github.com/kaleidl/kaleidl-rs) | generates and verifies the expected maps via its `gen_vectors` / `check_realization` / `coverage` bins; vendored at `vectors/`, CI diffs against this repo at the pinned tag |
| Ruby | [kaleidl/kaleidl-ruby](https://github.com/kaleidl/kaleidl-ruby) | vendored at `vectors/`, CI diffs against this repo at the pinned tag |
| Python | [kaleidl/kaleidl-py](https://github.com/kaleidl/kaleidl-py) | vendored at `vectors/`, CI diffs against this repo at the pinned tag |
| TypeScript | [kaleidl/kaleidl-ts](https://github.com/kaleidl/kaleidl-ts) | vendored at `vectors/`, CI diffs against this repo at the pinned tag |
| Original implementation | [kaleidl/kaleidl](https://github.com/kaleidl/kaleidl) | the pure-Ruby engine; the `.lml` fixture home — syncs its fixtures into this repo via `tools/sync_testsuite.sh` |

## Vector sets

All document vectors run against the named profile; the expected maps
are generated from the Rust core over the LML source. Expected maps
key by element id with `assignment` and `reference` forms.

- `golden-tree` (`iso_iec_label_style`) — the MN 112 worked golden
  document: clauses with subclauses, figures, tables, formulas, list
  items, notes, examples, annexes with children; ISO reference rule
  (term word on first-level references only).
- `multi-annex-tree` (`iso_iec_label_style`) — per-carrier counter
  restart across annexes (A.1, B.1); conditional plural templates for
  two notes / two examples under one clause (`NOTE 1`, `NOTE 2`); a
  note inside an annex clause binds the annex note labeller and
  restarts per annex clause; annex subfigures resolve `%pn`
  through the element-type fallback.
- `list-levels-tree` (`iso_iec_label_style`) — four ordered list item
  levels (`a)`, `1)`, `i)`, `a)`), restart per parent item and per
  list; em-dash bullets for unordered items.
- `directives-rules-tree` (`iso_iec_label_style`) — the ISO/IEC
  Directives, Part 2 labeling categories on the aligned style: notes
  restart per subclause (24.3); notes and examples inside annex
  clauses restart per annex clause; notes to figures and tables
  number independently and restart per figure and table (28.5.4,
  29.5.1); notes to terminological entries are always numbered, even
  a single one, and restart per entry (16.5.9); footnotes run
  sequentially through the document (26.3); bibliography entries are
  numbered `[n]` (21.4); the unnumbered Introduction numbers its
  subclauses `0.1`, `0.2` (13.4).
- `clause-prefixed-tree` (`iso_iec_clause_prefixed_label_style`) — the
  ISO/IEC Directives, Part 2:2021 alternative clause-prefixed numbering
  for figures, tables and formulae (27.3, 28.3.1, 29.3): body-clause
  figures, tables and formulae carry the clause number as a prefix, a
  hyphen separator and the sequence within the clause (`Figure 1-1`,
  `Table 1-1`, `(1-1)` / `Formula (1-1)`), restarting per clause
  (`Figure 2-1` in a single-figure clause); a figure in a subclause
  takes the enclosing clause's prefix and sequence (`Figure 3-1`), and
  its note and subfigure follow the clause-prefixed figure
  (`Figure 3-1, NOTE`, `Figure 3-1 a)`); annex figures, tables and
  formulae keep the annex-letter numbering (`Figure A.1`, `Table A.1`,
  `Formula (A.1)`). The variant differs from `iso_iec_label_style`
  only in the three body-clause asset labellers; see
  `docs/directives-part2-validation.md` (rule 16).
- `vocab-tree` (`vocab-label-style`) — term words are `{key}` tokens
  resolved through the host labels dictionary with the English default
  vocabulary fallback. Two runs: `vocab-tree-labels.json` (no labels)
  and `vocab-tree-labels-fr.json` (labels from
  `documents/labels-fr.json`: the ISO/IEC Directives, Part 2 Table 1
  French division terms — Article, Paragraphe, Annexe — plus the
  French publishing terms Figure, Tableau, Formule, EXEMPLE).
- **Label catalogs are Fluent messages.** Catalog values are Fluent
  patterns resolved by the rhoella semantics: `{ $n }`, `{ $pn }`,
  `{ $parent }` and `{ $self }` placeables bind from the labeller
  bindings, `{ message }` references resolve within the catalog,
  depth is bounded, missing variables render as their own literal.
  Language selection is catalog selection — the French run passes
  `labels-fr.json` carrying the French messages.
- `mn112a-tree` (`mn112a-label-style`, the MN 112-A worked profile —
  ISA-syntax LML fixture) — vocabulary term words throughout; notes
  inside subclauses bind the subclause note labeller and restart per
  subclause; annex subclauses label A.1.1 through the annex subclause
  labeller; notes and examples inside annex clauses bind the annex
  labellers and restart per annex clause; two annexes restart
  independently; notes to figures and tables restart per figure and
  table; notes to terminological entries are always numbered; notes to
  entry notes render through the `note_to_entry` catalog message
  (`Note { $n } to entry` in the English default catalog, `Note
  { $n } à l'article` in French, the reference form embedding the
  parent); footnotes run sequentially; bibliography entries are
  numbered;
  Introduction subclauses number `0.1`, `0.2`. Two runs (defaults +
  `labels-fr.json`).
- `sequences-tree` (`mn112-sequences`) — profile-declared
  NumericSequence instances (`initial_value`/`increment` three-count
  notes, `cycle_length` bijective two-digit tables) and builtin
  registry sequences: arabic-indic clause digits, Japanese numeral
  subclauses over the arabic-indic hierarchical path, Cyrillic upper
  character sequence list items; and the four profile-declared
  CharacterSequence expansion rules past their two-character base
  lists — `repeat_label` (F, E, F, E), `double_character` (A, B, AA,
  BB, AAA), `prepend_prefix` with prefix cycle (C, D, XC, XD, YC,
  YD) and `append_suffix` with suffix cycle (G, H, GP, HP, GQ).
- `zoo-tree` (`sequence_zoo_label_style`) — the sequence-zoo coverage
  set: the eight builtin registry sequences no other vector exercises —
  Roman upper annexes (I, II), LTR arabic-indic figures (١, ٢),
  Chinese tables (一, 二), Korean formulas (일, 이), lower Cyrillic
  notes (а, б), upper Greek examples (Α, Β), lower Greek footnotes
  (α, β), Hebrew bibliography entries (א, ב) — plus the
  `base_sequence` knob (a profile-declared NumericSequence built on
  the decimal base: clauses number 2, 4). One document context, bare
  `%n` templates, positions 1 and 2 asserted per labeller.
- `gb-tree` + `gb-terms-tree` (`gb_2020_label_style`) — the GB/T
  1.1—2020 walks: examples and notes continue across subclauses within
  one clause and restart in the next (9.10.2, 9.11.2); figures and
  tables run continuously across the body and re-prefix with the annex
  letter (图A.1, 表A.1); subfigures and figure/table footnotes restart
  per figure and table (9.7.6.2, 9.12.2); formulas (1), (2), (A.1)
  (9.9.2); footnotes run continuously from the foreword (9.12.1); and
  the terms walk numbers terminological entries along the clause
  hierarchy, restarting per clause (3.1, 3.1.1 — 8.7.3.1:
  条目编号不是条编号).
- `jis-tree` (`jis_2019_label_style`) — the JIS Z 8301:2019 walk: two
  body clauses with 図 and 表 continuous across the body, 注記
  restarting per clause, footnotes continuous from the first clause,
  and 附属書A with its clause and figure (A.1, 図A.1); mirrors the
  gem's spec walk byte-exactly and adds a body subclause and example
  plus an annex-clause subclause, table and formula (A.1.1, 表A.1,
  (A.1)) so every declared labeller is exercised.

- `explicit-number-tree` (`iso_iec_label_style`) — an element's explicit
  number: a clause numbered `3bis` labels `3bis` with its subclause
  `3bis.1` (the explicit value chains into the descendants' hierarchical
  paths); all-digit numbers move the element's own counter, so `0` is
  followed by `1` and `10` by `11`; `Label.position` is unset for
  explicit-numbered elements.
- `ledger-financial-tree` (`chinese_ledger_financial_label_style`) — the
  financial-instrument form of the Chinese ledger numerals (MN 112
  "Ledger numerals"): the built-in counted through its first twenty
  positions, so the unit the counter form drops before the tens marker is
  asserted on both sides of it (9 玖, 10 壹拾, 11 壹拾壹, 20 贰拾), plus
  three `base_sequence` labellers over the composed values — the 零 that
  marks an empty position (105 壹佰零伍, 1001 壹仟零壹), the in-group
  markers past the tens (110 壹佰壹拾, 1010 壹仟零壹拾) and the 10^4
  group marker (10000 壹万). Bare `%n` templates, 35 positions asserted.
- `i18n-sota-tree` (`i18n_sota_label_style`) — the i18n/l10n
  state-of-the-art set: the four national-tradition character sequences
  of the sequences amendment counted through their whole base lists —
  the 47 Katakana iroha positions (イ…ス), the 46 Katakana gojuon
  positions (ア…ン), the 14 Korean Hangul jamo (가…하) and the 28 Arabic
  abjad positions (أ…غ, a right-to-left sequence), each also run in a
  term-word slot (iroha annexes, gojuon examples, Hangul figures, abjad
  tables) — and the Fluent **selector expressions** of the host catalog
  (`documents/i18n-sota-labels.json`): the French ordinal
  `{ $n -> [1] 1er *[other] { $n }e }` gives clause 1 the `1er` variant
  and every later clause the default `{ $n }e` one, reached inline in
  the assignment pattern (`{clause} {ordinal}`) and through the
  `article_designation` message reference in the reference pattern, so
  both paths are asserted to agree. `%parent` carries the selector's
  output into the descendants' reference forms (`Article 2e, Exemple ア`).
- `cldr-plurals-tree` (`cldr_plurals_label_style`) — the **CLDR cardinal
  plural categories** of a label catalog: the catalog's reserved
  `_locale: ru` entry selects the Russian rule table, and the clause
  noun `{ $n -> [one] … пункт [few] … пункта *[many] … пунктов }`
  resolves 22 clause positions through the one (…1)/few (…2-4)/many
  (the rest) split — met again at 21 and 22. Generation and the
  reference bins read the sealed `rhoella-cldr` data package
  (`RHOELLA_CLDR_DATA`).
- `mixed-join-tree` (`mixed_join_label_style`) — the **mixed ancestor
  join** (MN 112 "Hierarchical paths"): a lettered part whose clause
  chain follows a space, the chain itself dotted — `A`, `A 1`, `A 1.1`,
  `A 1.2`, `A 2`, `B`, `B 1`, `B 2`. `PartLabeller` declares
  `hierarchical_separator = " "`; the clause template is the `%h`
  hierarchical-path placeholder; the clause labeller keeps the default
  `.` separator.
- `parent-separator-tree` (`parent_separator_label_style`) —
  `Labeller.parent_separator`: figures and subfigures join their
  parent's path with a hyphen (`1-1`, `1-1-1`, `2-2-1`; `A-1`, `A-1-1`
  in an annex, `A-2` inside an annex clause) while subclauses and annex
  clauses stay `1.1` and `A.1`. The table pair declares nothing and
  keeps the default join (`1.1-1`). The reference form of the assets is
  the `%h` path, pinning the hierarchical label.
- `collection-tree` (`collection_label_style`) — the **collection
  cross-references** set (kaleidl/kaleidl-rs#103): a collection is one
  content tree — two parts, each numbering its clauses through the
  part-scoped clause labeller, and three citations whose `target` names
  another element of the tree: a forward reference to a clause of the
  other part (`%target` → `see Clause 2.1`), a cross-part citation
  adding the target carrier's global label (`%target_parent` → `see
  Clause 1.2 of Part 1`), and a citation reading the target's own
  forms (`%target_assignment`, `%target_h`). The document schema's
  element carries the optional `target` id.
- `modules-tree` (`profiles/modules/child.lml`, importing `base.lml`) —
  the **LML module** set (kaleidl/kaleidl-rs#87): the child module
  overrides two clause templates (so the clauses read `§1` /
  `Clause §1` instead of the base's) and appends one template; the
  composed profile labels `modules-tree.json` identically to its
  flattened twin `profiles/modules/child.flat.lml`.
- `conventions/<id>-tree` (the seven convention profiles) — the
  **convention profile library** (kaleidl/kaleidl-testsuite#121):
  `ietf-rfc-tree`, `ieee-sa-tree`, `legal-tree`, `patents-tree`,
  `academic-tree`, `book-tree` and `markdown-docs-tree`. Each tree
  exercises every labeller of its profile — sections, clauses, claims,
  theorems, chapters, headings, figures, tables, equations, listings,
  footnotes, appendices and enumerators — and a `target` reference where
  the convention has one (section/appendix xref, legal citation, patent
  dependent claim and claim citation, theorem cross-reference, heading
  xref). The real-world basis, hierarchy and assignment/reference forms
  of each convention are documented in
  [docs/conventions.md](docs/conventions.md); `data/conventions.json` is
  their catalogue.
- `flavors/<id>-tree` (the 36 Metanorma flavor profiles) — the
  **Metanorma flavor profile corpus**: one tree per flavor (`bipm`,
  `bsh`, `bsi`, ... `wmo`; ids hyphenate `_`), each exercising every
  labeller of its profile on the flavor's probe-tree shape — clauses,
  subclauses, annexes with annex clauses and subclauses, single and
  repeated notes/examples, figures with subfigures, tables, formulas
  and lists. See [docs/flavors.md](docs/flavors.md) for the provenance
  table and the four tree shapes.
- `anchors-tree` (`anchors_label_style`) — the **anchors** set
  (kaleidl/kaleidl-rs#136): two clauses (`clause-1`, `clause-2`), notes
  whose sequence resets per clause so the second clause's base anchors
  collide and take the suffixes `note-1-2` / `note-2-2`, an example
  with an empty anchor pattern (no anchor, no error), an anchor-less
  subclause, and a forward reference anchored from its target's
  hierarchical path (`ref-2`). The expected anchors map is the manifest's
  non-null `anchor` projection; `anchors-tree-manifest.json` pins the
  entries.
- `document-lint-tree` — the **document-lint** set
  (kaleidl/kaleidl-rs#136): a tree with missing and duplicate ids, a
  self target, dangling targets (with and without an element id), a
  forward target that resolves and a clean element, pinning the
  `lint_document` rule order and exact messages in
  `vectors/expected/document-lint.json`.
- `label-report-tree` (`anchors_label_style`) — the **error-tolerant
  labeling** set (kaleidl/kaleidl-rs#136): a `%target` template on an
  element with no target, a dangling target, a resolving forward
  reference, a note and two clauses; `vectors/expected/label-report.json`
  pins the labels and anchors of the elements that rendered and the
  ordered errors for the two that failed.
- `render-error-tree` (`render_error_label_style`) — the **render-time
  resolution errors** set (kaleidl/kaleidl-testsuite#155): an
  `orphan_subclause` whose `%pn.%n` labeller declares no parent labeller,
  a `vocab_term` whose `{missing_term} %n` token is in neither the
  labels dictionary nor the default vocabulary, a second
  `orphan_subclause` and a subclause under an annex whose parent
  labeller `ClauseLabeller` is not in scope (the seed-14 shape);
  `vectors/expected/render-error-report.json` pins the labels and
  anchors of the clauses, the parent-bound subclause, the figure, the
  notes (including one nested in a failing element) and the annex, and
  the exact `KALEIDL_RESOLUTION_ERROR` messages in document order.

## Tools

The conformance implementation is
[kaleidl/kaleidl-rs](https://github.com/kaleidl/kaleidl-rs): its bins
are the generation authority for the expected maps — `gen_vectors`
regenerates a map from the core engine, `check_realization` enforces
the LML/YAML equivalence guarantee, `coverage` reports declared
labellers never exercised (owner directive, 2026-12-10; CLI examples
in the kaleidl-rs README). `tools/*.rb` here are legacy, kept for the
pure-Ruby implementation (run under its bundle, `bundle exec ruby`):

- `tools/gen_vectors.rb <profile.lml> <document.json> <out.json>
  [labels.json]` — regenerates an expected map over the LML source
  (the original flow; the Rust `gen_vectors` bin reproduces it
  byte-identically).
- `tools/check_realization.rb <profile.lml> <profile.yaml>` — the
  realization-equivalence guarantee (identical instance data from both
  forms).
- `tools/coverage.rb <profile.yaml> <documents-dir>` — reports declared
  labellers never exercised by the vector documents.

Python tooling (standard library only):

- `tools/contract_matrix.py --core <kaleidl-rs checkout>` — the
  contract in one run: the profile lint, the LML/YAML realization
  equivalence, the labeller coverage, the 65 vector runs (21 golden +
  anchors + 7 convention + 36 flavor), the label manifests, the JSON-LD
  label manifests (the core CLI's `manifest --format jsonld` against the
  fixtures, key order included), the anchors
  map derived from the manifest, the document-lint findings from the
  core CLI, the label report through `tools/core_probe.py`, and the ISA
  parity; `--json` writes the published status (`kaleidl-conformance/1`).
- `tools/core_probe.py` — compiles `tools/core_probe.rs` against the
  core checkout (offline, reusing the core's `target/` and `Cargo.lock`)
  to emit the `label_report` JSON the core exposes as a library API
  only; driven by `contract_matrix.py` and the conformance kit's `rs`
  adapter.
- `tools/build_conventions_json.py` — regenerates the convention
  catalogue `data/conventions.json` from `vectors/profiles/`;
  `--check` is the CI up-to-date gate.
- `tools/build_flavors_json.py` — regenerates the Metanorma flavor
  catalogue `data/flavors.json` from the 36 profiles in
  `vectors/profiles/` and the provenance table in `docs/flavors.md`;
  `--check` validates the catalogue and is the CI up-to-date gate.

`tools/validate_schemas.rb` covers every profile, tree and expected map
under `vectors/` (including `documents/conventions/`,
`expected/conventions/`, `documents/flavors/`, `expected/flavors/`, the
JSON-LD label manifests, the anchors maps, document-lint findings and
label reports).

## Cross-runtime benchmark

`tools/bench.sh` times the 21 vector sets end to end on every runtime
the checkouts provide — the runtime's own runner in `tools/runners/`
(process start-up + profile load + label), wall-clock milliseconds,
the mean over `--rounds` (default 3):

    tools/bench.sh [--rounds N] ../kaleidl ../kaleidl-py ../kaleidl-rs ../kaleidl-ts ../kaleidl-ruby

Missing toolchains are SKIP with the reason (the fuzzer's discovery
posture). For in-process engine numbers without process start-up —
YAML load, LML load, `Engine::new` + `label` — use the core:
`cargo run --release --bin bench` in kaleidl-rs. The published table
lives on the site (kaleidl.github.io, Performance page).

### Compared with the alternatives

`tools/bench-external.sh` (kaleidl/kaleidl-testsuite#84) puts the same
synthetic standard — 200 clauses, each a figure, a table, a note, an
ordered list and a subclause, plus an annex (1,803 labels) — through
Asciidoctor's own `:sectnums:` numbering and through a kaleidl profile:

    tools/bench-external.sh [--clauses N] [--rounds R] [--iterations I] \
      ../kaleidl-ruby [<kaleidl-rs> [<kaleidl-py>]]

Three kinds of rows, and the differences between them are the point:

- **In-process, same work.** One Ruby process parses the AsciiDoc and
  converts it to HTML5 — once with Asciidoctor's built-in `:sectnums:`,
  once numbered by the ISO/IEC profile through the Asciidoctor adapter
  (kaleidl-ruby `examples/asciidoctor_numbering.rb`). Parse and render
  are common; only the numbering engine differs.
- **Labeling alone.** The native Ruby runtime's and the Python port's
  walk over the already-loaded tree: kaleidl's own cost, nothing else.
- **One command per run.** Process start-up plus everything — NOT the
  same work (Asciidoctor renders a document, the kaleidl rows label a
  pre-parsed tree); they show what an invocation costs, nothing more.

The kaleidl rows print their label count, so a row that labelled nothing
cannot pass for a fast one. The document generator is part of the
script (stdlib only): the AsciiDoc and the content tree describe the
same document, the tree mirroring what the adapter derives from the
AsciiDoc. The published numbers and the caveat live on the site
(Performance page, "Compared with the alternatives"); the real-standards
corpus the issue also asks for is not built yet.

## Real-standards corpus

`real/` carries published documents converted to the content-tree JSON
and checked against the numbering the published document carries
(kaleidl/kaleidl-testsuite#84): the IEC 17301-1 rice sample in English
and French from [metanorma/mn-samples-iec](https://github.com/metanorma/mn-samples-iec),
their labels from the core, and the numbering extracted from the
published HTML (`*-published.json`). Both reproduce **all 62 published
numbered headings** (clauses 1–9, every subclause, annexes A–E and their
clauses) and both tables — see [`real/README.md`](real/README.md) for
the provenance, the two documented divergences and how to regenerate
them:

    ruby tools/check_real_corpus.rb

The importer `tools/import_asciidoc.rb` runs under the kaleidl-ruby
bundle (asciidoctor); the corpus is not part of the conformance matrix.

## Differential fuzzing

The vector corpus pins the contract on hand-written documents; the
fuzzer hunts for disagreements everywhere else. `tools/fuzz.sh`
generates seeded cases and labels each one with every runtime it can
find in the five checkouts, then diffs the label maps pairwise — five
implementations of one language across seven runtime rows (the pure-Ruby
reference, the Rust core native and as the `kaleidl-wasm` package in
node, the Python port native and pure, the TypeScript port and the
native Ruby runtime), differentially tested on
generated inputs. The Python port is run
twice, once on its PyO3 extension and once on `KALEIDL_PURE=1`: that
row re-tests the core through its binding, which is how a binding that
drops a field would surface. The `wasm` row runs the core's browser
package (`tools/runners/runner_wasm.mjs`): it needs the built
`kaleidl-wasm` pkg — the `KALEIDL_WASM_PKG` directory, default
`<kaleidl-rs>/wasm/pkg` — and reports SKIP when it is not there.

    tools/fuzz.sh [--cases N] [--seed N] [--explicit-numbers] \
      [--amended-sequences] [--catalog-messages] [--manifest] \
      [--relabel] [--modules] [--flavors] [--lint-document] \
      [--label-report] \
      ../kaleidl ../kaleidl-py ../kaleidl-rs ../kaleidl-ts ../kaleidl-ruby

`--cases` and `--seed` take positive integers: any other value
(including a flag-looking one such as the `--cases --manifest` a
truncated argument list produces) is a usage error (exit 2), and a run
that checks no case fails instead of reporting `overall: OK`
(kaleidl/kaleidl-testsuite#149).

`--manifest` diffs the label manifests (kaleidl/kaleidl-rs#85) instead
of the two-form maps: every runner is asked for the full record per
element — the core through its `manifest` bin, the runtimes through
their runners' `--manifest` mode — and the diff keeps the key order, so
all seven rows must agree on the provenance (hierarchical path, sequence
value, position, labeller id) in document order, not only on
assignment and reference.

For every seed 1..N (`--cases`, default 25) `tools/gen_fuzz_case.py`
derives ONE case: `profile.yaml`, an mn112/1 label style with a context
tree, labellers bound at several levels, a conditional note template
pair and — one labeller in three — a custom sequence instance (two in
five of them a `CharacterSequence` declaration whose short character
list exercises one of the four expanding rules), plus `tree.json`, a
random content tree over it. The element-type to
labeller bindings, the template shapes and the tree grammar all vary per
seed. Both files are schema-valid against `schemas/`:

    python3 tools/gen_fuzz_case.py 7 /tmp/case
    bundle exec ruby tools/validate_schemas.rb /tmp/case/profile.yaml \
      /tmp/case/tree.json

Each runtime labels the case through its own runner in `tools/runners/`;
the maps are normalized identically (element id → assignment/reference,
keys sorted) and diffed pairwise. The verdict per seed:

- **identical** — every runtime produced the same map.
- **REFUSED by all** — every runtime refused the case (a `%pn` with no
  parent labeller in scope). That is agreement, and it counts as
  identical; a case only some runtimes refuse is a divergence.
- **DIVERGENCE** — the case, every runtime's output and the pairwise
  diffs are saved under `fuzz-failures/<seed>/` with a `DIVERGENCE.txt`
  naming the differing pair, and the run fails.

`--flavors` swaps the synthetic generator for the Metanorma flavor
corpus (kaleidl/kaleidl-testsuite#134). `tools/gen_flavor_fuzz_case.py`
draws one of the 36 vendored flavor profiles per seed — seed N takes
flavor `(N - 1) % 36` of `docs/flavors.md`, so 36 consecutive seeds
sweep the whole corpus exactly once — and builds a seeded content tree
over that profile's declared contexts and labellers: clauses,
subclauses, annexes with annex clauses and annex subclauses, notes and
examples in single-element and repeated groups, figures with
subfigures, tables (with `TableContext` examples where the profile binds
one), formulas and lists. Every declared context and element type comes
from the chosen profile's LML declaration; a type no labeller in the
element's context chain labels is never emitted, so each tree is valid
for its profile. The case carries the flavor's `profile.yaml` (the
vendored YAML realization) and `profile.lml` (the LML SSOT)
byte-for-byte, plus `flavor.txt` naming the flavor; the runtime rows,
normalization and pairwise diff are the same as the normal fuzz:

    python3 tools/gen_flavor_fuzz_case.py 21 /tmp/case  # seed 21 = iso
    tools/fuzz.sh --flavors --cases 36 <the five checkouts>  # every flavor
    tools/fuzz.sh --flavors --seed 21 <the five checkouts>   # one flavor

A flavor divergence is saved under `fuzz-failures/<seed>/` with
`flavor.txt`, `profile.yaml`, `profile.lml` and `tree.json`.
`--flavors` combines with `--explicit-numbers`, `--manifest` and
`--relabel`; `--amended-sequences`, `--catalog-messages` and
`--modules` need the synthetic generator.

`--lint-document` diffs the document lint (kaleidl/kaleidl-rs#136) over
faulted generated trees (kaleidl/kaleidl-testsuite#142).
`tools/fuzz_faults.py faults` applies deterministic document faults to
the case's `tree.json`, writing `faulted-tree.json`: two elements share
a non-empty id (`duplicate_element_id`), elements carry no `id` key and
an empty id (`missing_element_id`), an element targets itself
(`self_target`), an element targets an id no element carries
(`dangling_target`), and an element targets an existing id (a valid
target, which must report nothing). The injection is a pure function of
the tree and the seed — every finding rule fires on every seed, and the
smallest generated trees carry combined findings (a duplicate id that
also targets itself; a missing-id element with a dangling target). Every
runtime's runner lints the faulted tree (`--lint-document <document>`, no
profile; the core through its `kaleidl lint-document --format json` CLI,
the wasm row through `lint_document_json`), and the findings arrays —
codes, severities, element ids, messages and their order — must be
identical across all rows:

    tools/fuzz.sh --lint-document --cases 3 <the five checkouts>
    python3 tools/fuzz_faults.py faults /tmp/case/tree.json \
      /tmp/case/faulted-tree.json --seed 7

`--label-report` diffs the error-tolerant labeling report
(kaleidl/kaleidl-rs#136, kaleidl/kaleidl-testsuite#142) through every
runner's `--label-report` mode over two reports: the generated profile
over the faulted tree, and the `%target` report.
`tools/fuzz_faults.py report` writes the latter's case: `profile-target.yaml`
is the generated profile with an anchor (`<type>-%n`) on every labeller
plus a `reference` labeller (`%target` / `see %target`, anchor
`ref-%target_h`) and a `target` labeller (`%n` / `Target %n`, anchor
`target-%n`) in `DocumentContext`, and `tree-target.json` is the
un-faulted generated tree with a target element, a forward reference
that resolves, a reference with no target and one naming an unknown
target id appended to the root — so the report's `labels`, `anchors`
and `errors` are all non-empty (the fuzzer checks that invariant, and
the lint one, on the first row's output of every seed). Both reports are
compared as parsed JSON with keys sorted (the labels and anchors maps by
element id, the errors array in document/plan order), the core's report
through the `tools/core_probe.py` probe binary:

    tools/fuzz.sh --label-report --cases 3 <the five checkouts>
    python3 tools/fuzz_faults.py report /tmp/case --seed 7

Both passes combine with the generator variant flags
(`--explicit-numbers`, `--amended-sequences`, `--catalog-messages`) and
reject `--flavors` (they need the synthetic generator), `--manifest`,
`--relabel` and `--modules` (they compare their own output), and each
other. A runner that answers exit 3 — the runner interface's
unsupported-mode signal, e.g. a `kaleidl-wasm` package built before
kaleidl/kaleidl-rs#148 — is reported once (`wasm SKIP  <mode>
unsupported: ...`) and skipped for the rest of the pass, like a missing
toolchain, and the report's `runtimes` omits it. A divergence is saved
under `fuzz-failures/<seed>/` with the faulted tree, the `%target` case,
every runtime's raw outputs and the diffs; `--report` adds
`modes.lint_document` and `modes.label_report` to the
`kaleidl-fuzz-status/1` JSON.

A missing toolchain is SKIP with the reason and never affects the
verdict — the discovery posture of `tools/parity.sh`. The native Ruby
runtime needs an ALREADY compiled extension: the fuzzer builds the
core's bins (`cargo build --release --bins`) and never a gem's. The rs
row of `--label-report` builds the core probe once
(`tools/core_probe.py`, a direct `Engine::label_report` call; the core
also ships the `kaleidl label-report` command, kaleidl/kaleidl-rs#156),
and of `--lint-document` needs the core's `kaleidl` CLI.

In CI, `.github/workflows/fuzz.yml` runs the fuzzer nightly and on
dispatch (the generator's switches are the dispatch inputs) against the
default branches of the five runtime repositories, checked out side by
side with every toolchain installed — so no row is SKIP there. The
nightly run includes the flavor-corpus pass (`--flavors --cases 36`,
dispatch inputs `flavors` and `flavor_cases`) over all 36 flavor
profiles, and the document-lint and label-report passes (`--lint-document`
and `--label-report`, dispatch inputs `lint_document` and
`label_report`) over the same seeds and generator flags. A failing run
uploads `fuzz-failures/` as an artifact and
names the seed and the differing pair; reproduce it from that seed as
below.

The Python tooling also has a coverage-guided Atheris target,
`tools/fuzz_atheris.py` (kaleidl/kaleidl-testsuite#187): it drives the
LML text parsers — the LabelStyle scanner and provenance helpers of
`tools/build_flavors_json.py` and the profile parser of
`tools/gen_flavor_fuzz_case.py` — with arbitrary bytes over the seed
corpus in `tools/fuzz_corpus/`, rescuing only their documented parse
errors. `.github/workflows/fuzz-atheris.yml` runs it nightly and on
dispatch; local usage is in
[tools/fuzz_atheris.md](tools/fuzz_atheris.md).

### Reproducing a failure

A case is a pure function of its seed — stdlib only, no clock, no
environment, no hash-order dependence — so the same seed writes
byte-identical files on any platform and Python version:

    python3 tools/gen_fuzz_case.py <seed> /tmp/case    # the failing case
    tools/fuzz.sh --seed <seed> <the five checkouts>    # the failing run

For a flavor-corpus case (`--flavors`) the generator is
`tools/gen_flavor_fuzz_case.py` and the run takes `--flavors` (the
flavor id is in `fuzz-failures/<seed>/flavor.txt`):

    python3 tools/gen_flavor_fuzz_case.py <seed> /tmp/case
    tools/fuzz.sh --flavors --seed <seed> <the five checkouts>

Pass the flags of the failed run again (`--explicit-numbers`,
`--amended-sequences`, `--catalog-messages`). A lint or label-report
failure (`--lint-document`, `--label-report`) also has the helper step
of its pass — the faulted tree, and for `--label-report` the `%target`
case — in the `DIVERGENCE.txt` reproduce block:

    python3 tools/fuzz_faults.py faults /tmp/case/tree.json \
      /tmp/case/faulted-tree.json --seed <seed>
    python3 tools/fuzz_faults.py report /tmp/case --seed <seed>
    tools/fuzz.sh --label-report --seed <seed> <the five checkouts>

A divergence is a contract finding, not a fuzzer bug: minimize it by
hand, then pin it as a vector set — never weaken the generator to hide
one.

`--explicit-numbers` puts an explicit `number` on roughly one clause in
seven. Every runtime — the pure-Ruby reference included — uses the
number verbatim as the element's sequence value and moves the counter
for all-digit numbers, so a binding that drops the field shows up as
divergence.

`--amended-sequences` draws the labellers' sequences from all
thirty-four MN 112 built-ins — the published fifteen, the fifteen of the
sequences amendment (`chinese_ledger`, `chinese_ledger_financial`,
`circled`, `parenthesized`, `cjk_circled`, `thai`, `devanagari`,
`bengali`, `khmer`, `lao`, `myanmar`, `extended_arabic`, `armenian`,
`georgian`, `ethiopic`) and the four national-tradition character
sequences (`KatakanaIroha`, `Katakana`, `Hangul`, `ArabicAbjad`). Case
N draws the run of built-ins starting at `N % 34`, so thirty-four
consecutive seeds exercise every one of them. Every runtime — the
pure-Ruby reference included — resolves all thirty-four from the shared
builtins.json definitions.

`--catalog-messages` adds a host label catalog to every case — MN 112
"Label catalog messages" (metanorma/docs#12). The case carries a third
file, `labels.json`: message id → Fluent pattern, the shape of the
suite's `labels-fr.json`. Its values carry the placeables the engine
binds from the labeller bindings (`{ $n }`, `{ $pn }`, `{ $parent }`,
`{ $self }`) and `{ message-id }` references to other messages of the
catalog, and every labeller template references its designation by
`{key}` token instead of spelling it out. Each role's assignment form,
reference form and lone-element form are separate messages, so the
designation structure a language chooses is drawn per seed — the clause's
own point. The generator also reaches the clause's edges: an unknown
variable (`{ $fuzz_missing }`, rendered as the literal sigil in every
runtime), a six-message chain that renders against the nesting bound, a
seven-message chain and a cyclic reference pair that every runtime
refuses alike, and a plural selector whose arms resolve through the CLDR
cardinal category of `$n` under the catalog's declared `_locale`. All six
rows run — the reference implements the clause too.

## Sync

Vectors are generated from the conformance reference — the kaleidl-rs
`gen_vectors` bin (the Ruby `tools/gen_vectors.rb` flow predates it and
reproduces the same maps). `mn112a-label-style.lml` is the pure-Ruby
implementation's `spec/fixtures/iso_iec_label_style.lml` verbatim — the
fixture source;
re-sync it whenever the fixture changes upstream. The reference
monorepo carries `tools/sync_testsuite.sh` for exactly this: it copies
the canonical fixtures into a checkout of this repository and
regenerates the expected maps, aborting on any drift. Runtime repos
snapshot this repository (vendored `vectors/` copy) and their CI
asserts full parity at the pinned tag.

The monorepo stays the generating reference; this repository is the
consumable snapshot. Versioning: `VERSION` plus `v`-prefixed tags —
this snapshot is `v0.1.18`, engine-verified against the conformance
reference kaleidl/kaleidl-rs (`fd7cdce0`): it builds on the v0.1.13
snapshot — the Metanorma flavor profile corpus (36 real flavor LADL
label-style profiles from the Metanorma flavor gems, metanorma-taste
and the metanorma/ladl-profiles staging repository, each with a probe
tree and a core-generated expected labels map; see `docs/flavors.md`
and the `data/flavors.json` catalogue), the convention profile library
(seven representative profiles with vectors and the
`data/conventions.json` catalogue: IETF RFC, IEEE-SA, legal, patents,
academic, book and Markdown documentation), the engine-feature vectors
for anchors, document lint and error-tolerant labeling
(`anchors_label_style`, `document-lint-tree`, `label-report-tree` and
their schemas), the optional `anchor` member in the manifest contract,
the conformance kit (`tools/conformance.py`, result schema and badge)
and the LML module set, collection cross-references, label manifest and
real-standards corpus of the earlier tranches — and adds the wave-6
tranche: the ISO/IEC Directives, Part 2:2021 clause-prefixed numbering
variant profile `iso_iec_clause_prefixed_label_style` with the
`clause-prefixed-tree` vector and the 2026 edition validation notes
(`docs/directives-part2-validation.md`), the JSON-LD label manifest
projection (`kaleidl-label-manifest-jsonld/1`,
`schemas/label-manifest-jsonld.schema.json`, two generated fixtures,
`tools/build_jsonld_manifest.py` with its `--check` gate, and
`docs/jsonld.md`; derived only, checked by the conformance kit on all
six built-in runtimes through the `--manifest-jsonld` runner mode,
kaleidl/kaleidl-testsuite#163), the
render-time resolution error `label_report` vector
(`render_error_label_style`, `render-error-tree` and
`render-error-report.json`), and the fuzz workflow fixes that pass every
follow-up pass's configured arguments and run all six follow-up passes
on the nightly schedule — and adds the wave-7 tranche: canonical
`$id` URIs (`https://www.kaleidl.org/schemas/<file>`) on the JSON
Schemas and the machine-readable `schemas/index.json` catalogue
(`kaleidl-schemas/1`, generated by `tools/build_schemas_index.py`,
`docs/schemas.md`), the repository `AGENTS.md` guide, and the
conformance kit's `--manifest-jsonld` runner mode checking the JSON-LD
label manifests on every built-in runtime (kaleidl/kaleidl-testsuite#163,
#164, #165) — and adds the wave-8 tranche: the SMART Information Model
2.1 crosswalk for the JSON-LD label manifest
(`docs/smart-information-model.md`, the worked
`docs/smart-manifest-example.jsonld` overlaid from the anchors-tree
manifest, the `tools/fixtures/smart-im-2.1-terms.json` term subset with
its CC BY-SA 4.0 attribution, and
`tools/tests/test_smart_information_model.py`) — and adds the wave-11
tranche: the compiled-profile schema
(`schemas/compiled-profile.schema.json`, `docs/compiled-profiles.md`,
`tools/tests/test_compiled_profile.py` and core-compiled fixtures), the
release-notes workflow creating GitHub Releases from the matching
CHANGELOG section (`.github/workflows/release-notes.yml`), the
explicit single-pass tag scan in `tools/extract_published.rb` with its
test (`tools/tests/test_extract_published.py`), the API-parity refresh
(`docs/api-parity.md`) and the conformance kit's `rs` job and the
contract job building the core's developer bins with `--features tools`
when the pinned core declares that feature
(kaleidl/kaleidl-testsuite#178, #179, #180, #181, #183;
kaleidl/kaleidl-rs#182) — and adds the wave-12 tranche: signed snapshot
releases (`.github/workflows/sign-release.yml` attaching the snapshot
archive, `SHA256SUMS` and a keyless Sigstore bundle, called from
`release-notes.yml` after job-scoped token permissions and documented
in "Verifying releases" above), the Atheris fuzz target for the Python
LML parsers (`tools/fuzz_atheris.py`, the `tools/fuzz_corpus/` seed
corpus, hash-pinned `tools/fuzz-requirements.txt`,
`.github/workflows/fuzz-atheris.yml`, `tools/fuzz_atheris.md` and
`tools/tests/test_fuzz_atheris.py`) and the wave-13 API-parity refresh
(`docs/api-parity.md`, kaleidl/kaleidl-testsuite#185, #186, #187,
#190). The conformance kit
checks all 75 expected
artifacts (61 profiles, 68 documents; 65 vector runs — 21 golden runs,
the anchors vector, seven conventions and 36 flavors — plus the two
JSON-LD label manifests) on every built-in
runtime; the wasm row loads LML modules through the core's in-memory
import map, so no vector is skipped. The
full contract (layout, mn112/1 profile schema, vector formats,
consumption rules) is specified in `RUNTIME-CONTRACT.md`. The contract
workflow pins the conformance reference revision in `KALEIDL_RS_REF`
(`.github/workflows/contract.yml`) and re-proves every profile pair,
labeller coverage and expected map against it.
