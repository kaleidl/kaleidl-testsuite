# Changelog

All notable changes to the kaleidl-testsuite snapshot are documented here.
Versioning: `VERSION` plus `v`-prefixed tags.

## [Unreleased]

### Added

- `tools/bench.sh`: cross-runtime benchmark over the 20 vector sets —
  each runtime's own runner (process start-up + profile load + label),
  wall-clock ms, mean over `--rounds` (kaleidl/kaleidl-rs#78). The
  in-process core numbers are the kaleidl-rs `bench` bin.
- `tools/check_version_available.sh <version>`: before a release wave,
  asserts the number is unclaimed on crates.io, PyPI, npm and RubyGems
  (one line per registry; exit 1 when claimed). FLEET.md records the
  owner's versioning decision — the fleet uses patch versions, each line
  on its own 0.1.x line (kaleidl/kaleidl-rs#80).
- CI: the `fuzz` workflow runs `tools/fuzz.sh` nightly and on dispatch
  (cases/seed and the generator's switches as inputs) against the
  default branches of the five runtime repositories, checked out side
  by side with every toolchain installed — the pure-Ruby reference
  bundle, the native Ruby runtime compiled from source, the Python
  port's extension in a venv, the core's bins and the TypeScript port's
  runner — so no runtime row is SKIP. A divergence uploads
  `fuzz-failures/` as an artifact and fails the run
  (kaleidl/kaleidl-testsuite#79).

## [0.1.9] - 2026-12-19

### Added

- CI: the contract workflow pins kaleidl-rs f4194ae (the
  parent-separator core at testsuite v0.1.8).
- `vectors/profiles/isa_syntax_label_style.{lml,yaml}` — the ISO/IEC
  profile in the unified grammar's `isa` body-statement spelling; the
  contract workflow checks realization equivalence and golden-tree label
  parity for it.
- `tools/parity.sh` accepts an optional fifth `<kaleidl-ruby>` checkout
  and reports its vector diff and rspec suite in the parity matrix
  (prebuilt-extension posture, like the fuzzer); it also discovers a
  sibling rhoella-cldr data package for `RHOELLA_CLDR_DATA`.
- CI: the contract workflow pins kaleidl-rs 958b253 (the unified LML
  grammar with `isa` body statements, negative integers,
  definition-only attribute shorthand, integer array items and spaced
  `ref:` tokens); all profile pairs, labeller coverage and expected-map
  regenerations were re-verified against it.
- Docs: the `--catalog-messages` fuzzer section describes the
  generator's catalog edges (unknown variable, cycle, six- and
  seven-message chains, plural selector); RUNTIME-CONTRACT records the
  unified LML `isa` spelling and api-parity closes LML loading.
- `schemas/profile.schema.json` mirrors the shared `data/builtins.json`
  enums — the instance `type` enum is the full `profile_instance_types`
  list and the numbering `format` enum is the `formats` table — and
  `tools/validate_schemas.rb` fails the gate when the schema drifts from
  the shared data.
- `schemas/` — the profile, document and expected-map contract as
  versioned JSON Schema (draft 2020-12) artifacts: the `mn112/1` profile
  shape with per-instance-type property constraints, the content-tree
  document format, and the expected labels map format.
- `tools/validate_schemas.rb` — the schema gate: validates every
  profile, document and expected map under `vectors/` against its
  schema, plus the structural rules JSON Schema cannot express (unique
  instance names, unique element ids). Runs in CI as the `schemas` job
  (`.github/workflows/ci.yml`).
- `tools/fuzz.sh` and `tools/gen_fuzz_case.py` — the seeded
  differential fuzzer: one schema-valid case per seed (an mn112/1
  profile plus a content tree), labeled by every runtime through
  `tools/runners/` and diffed pairwise across the four independent
  implementations. Manual (`tools/fuzz.sh`, N default 25) — deliberately
  not a CI job. `tools/validate_schemas.rb` now also accepts files
  outside `vectors/`, so a generated case is held to the same schemas.
- `data/builtins.json` — the runtime-independent `mn112-builtins/1`
  SSOT shared by every runtime: the 34 default sequences, the data-driven
  labeling format rules (additive tables, positional zeroes, enclosed
  ranges, CJK compound tables, Ethiopic marks) and the default English
  label vocabulary. Every runtime vendors this file byte-identical.

## [0.1.8] - 2026-12-18

### Added

- The `parent-separator` vector set (`parent_separator_label_style`,
  `parent-separator-tree`): `Labeller.parent_separator` joins figures
  and subfigures to their parent's path with a hyphen ("1-1", "1-1-1",
  "A-1-1") while subclauses and annex clauses stay dotted, and a
  labeller without it keeps the default join. The profile schema
  accepts the property, and the contract workflow pins kaleidl-rs
  a20c5be, the reference revision that implements it
  (kaleidl/kaleidl-rs#61).

## [0.1.1] - 2026-12-10

### Added

- The `sequence_zoo`, `gb_2020` and `jis_2019` profile pairs (LML + YAML)
  and the zoo-tree, gb-tree, gb-terms-tree and jis-tree vector sets with
  their expected maps, engine-generated at kaleidl/kaleidl@49bfcd4.
  Every declared labeller is exercised (zoo 9/9, gb 18/18, jis 14/14).

## [0.1.0] - 2026-11-29

### Added

- The initial snapshot: golden-tree, multi-annex-tree, list-levels-tree,
  directives-rules-tree, vocab-tree and sequences-tree vector sets with
  the mn112/1 profile schema, generated from kaleidl/kaleidl@a4a60d7.
- The tools: `gen_vectors.rb`, `check_realization.rb`, `coverage.rb`,
  and the runtime contract (`RUNTIME-CONTRACT.md`).

## Legacy

- `tools/*.rb` are the original Ruby-reference generation flow;
  kaleidl/kaleidl-rs's `gen_vectors` / `check_realization` / `coverage`
  bins superseded them (2026-12-10) and reproduce the expected maps
  byte-identically.
