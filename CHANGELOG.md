# Changelog

All notable changes to the kaleidl-testsuite snapshot are documented here.
Versioning: `VERSION` plus `v`-prefixed tags.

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
