# The kaleidl fleet

The cross-repo guide for the kaleidl workspace — the seven repos under one
conformance contract, their commands, the vector sync flow, the
architecture, and the binding conventions. The workspace carries this file
as `CLAUDE.md` at its root, where coding agents read it; this copy is the
mirrored, canonical home. Re-sync the two when the fleet changes.

## Workspace layout

This directory is a workspace of seven **independent git repositories** (the parent dir itself is NOT a git repo). All share the same conformance contract; changes to labeling behavior must land in the Ruby reference first, then flow outward.

| Repo | What | Consumes / feeds |
| --- | --- | --- |
| `kaleidl-rs/` | Rust core crate — **the conformance implementation** (owner directive 2026-12-10); its `gen_vectors`/`check_realization`/`coverage` bins generate and verify the testsuite's vectors | Consumed by the runtime repos as a pinned git dependency |
| `kaleidl-testsuite/` | Cross-runtime conformance vectors + tools | Snapshot published at `v`-prefixed tags; ports vendor it; expected maps regenerate from the kaleidl-rs bins (the `tools/*.rb` Ruby flow is legacy) |
| `kaleidl/` | Pure-Ruby implementation of MN 112 (LADL) — the original reference implementation (last published to RubyGems as 0.1.22; from 0.1.23 the same `kaleidl` gem record carries the native runtime, and the pure gem continues git/tag-only) | SSOT `.lml` fixtures flow into the testsuite |
| `kaleidl-py/` | Python port — PyO3 extension built in-repo (maturin, `kaleidl._native`) + pure-Python fallback; PyPI **`kaleidl`** (bare name) | Vendors `vectors/` from testsuite at a pinned tag; core via pinned git rev of kaleidl-rs |
| `kaleidl-ruby/` | Ruby runtime — magnus extension gem, bare-name **`kaleidl`** on rubygems (publishes new versions of the existing gem record; the native line continues after the reference's 0.1.x) | Vendors `vectors/` from testsuite at a pinned tag; core via pinned git rev of kaleidl-rs |
| `kaleidl-ts/` | TypeScript port (browser-pure core + `node.ts` fs-loader) | Vendors `vectors/` from testsuite at a pinned tag |
| `kaleidl.github.io/` | Astro 7 + Vue 3 site (www.kaleidl.org) | Vendors the TS engine core |

Fleet architecture (owner law): the core repo ships no bindings; each language runtime repo owns its binding (magnus / PyO3) and publishes under the bare package name. Fleet versions move in lockstep — one number across the core crate and all runtimes (e.g. 0.1.9); verify each registry's availability before dispatching.

Dependency floors are kept at the current published versions across the
fleet (rhoella, rhoella-cldr, lutaml, parsanol, PyYAML, pyo3, magnus,
rb-sys, js-yaml); bump them with the rest of a release's PRs.

Never hand-edit vendored copies: the ports' `vectors/` dirs and the site's `src/lib/kaleidl-engine.ts` / `lml.ts` / `lml-artifact.ts` / `lml-writer.ts` are vendored with provenance headers (the site pins and verifies them against kaleidl-ts through `src/lib/VENDORED.json` and `npm run check:vendored`); re-vendor from the source repo instead.

## Releases

Each repo publishes through its own release workflow (crate to crates.io, wheels to PyPI, package to npm, gems to RubyGems), all by Trusted Publishing and all gated on the maintainer's version bump — never publish by hand or pick a version unasked. The pure `kaleidl` repo is the exception on publishing: merging its `release/*` pull request runs the cimas `rubygems-release` leg with `skip_push: true`, which creates the annotated `vX.Y.Z` tag as `github-actions[bot]` and pushes no gem — the pure line is released by tag only.

**Versioning (owner decision 2026-12-26, kaleidl/kaleidl-rs#80): the
fleet uses patch versions.** Each line — the core crate and the ports on
crates.io / PyPI / npm, the pure-Ruby gem's tags, the Ruby runtime's
`kaleidl` gem record — continues on its own 0.1.x line with a patch bump
(0.1.z → 0.1.z+1); there is no cross-line renumbering. Before dispatching
a release, `tools/check_version_available.sh <version>` asserts the
number is unclaimed on crates.io, PyPI, npm and RubyGems (registry
versions are forever).

## Commands

### kaleidl (Ruby gem)
```
bundle install
bundle exec rspec                          # full suite
bundle exec rspec spec/runtime/runtime_spec.rb   # one file
bundle exec rspec -e "some example text"         # one example
bundle exec rubocop                        # lint (.rubocop.yml)
```

### kaleidl-py (Python, >=3.10)
```
.venv/bin/pytest                           # full suite
.venv/bin/pytest tests/test_lml.py -k name # one file / one test
```

### kaleidl-rs (Rust)
```
cargo test
cargo test golden_parity                   # one test target
```

### kaleidl-ts (TypeScript, Node >= 22)
```
npm test                                   # golden + lml parity tests (tsx)
npm run build                              # dual ESM/CJS + .d.ts, verifies the parsanol artifact seal
npm run pack-smoke                         # pack tarball + require()/import() smoke test
```

### kaleidl.github.io
```
npm install
npm run dev                                # astro dev
npm run build                              # astro build
npm run check                              # astro check
```

### kaleidl-testsuite tools
Run under the reference gem's bundle, from a `kaleidl/` checkout:
```
bundle exec ruby tools/gen_vectors.rb <profile.lml> <document.json> <out.json> [labels.json]
bundle exec ruby tools/check_realization.rb <profile.lml> <profile.yaml>
bundle exec ruby tools/coverage.rb <profile.yaml> <documents-dir>
```

The schema gate is the suite's own — it validates every vector file
against the published profile/document/expected-map schemas
(`schemas/`), under the testsuite's minimal `Gemfile`:
```
bundle install && bundle exec ruby tools/validate_schemas.rb
```

## Vector sync flow (do not break this direction)

The Ruby gem is the **generating reference**: its `spec/fixtures/iso_iec_label_style.lml` is the SSOT of the testsuite's `mn112a-label-style` profile.

```
kaleidl (gem) --tools/sync_testsuite.sh <testsuite-checkout>--> kaleidl-testsuite --vendored at pinned tag--> kaleidl-py/-rs/-ts
```

`tools/sync_testsuite.sh` copies fixtures, verifies every LML/YAML pair derives identical instance data, and regenerates expected maps from the reference. A clean run leaves no diff; any diff is the snapshot delta to publish as the next testsuite tag. Ports' CI diffs their vendored `vectors/` against the testsuite at the pinned tag.

## Architecture (the gem; ports mirror it)

LADL models labeling over **three object trees** (MN 112):

- **Content tree** — `Kaleidl::ContentElement`; the elements being labeled, provided by the host.
- **Context tree** — `Kaleidl::LabelContext`; scopes labeller counters (document, clause, annex, list), linked by `parent`.
- **Labeller tree** — `Kaleidl::Labeller`; bound to contexts, linked by `parent`; carries sequences and label templates.

An element carrying `label_context` associates its subtree with a profile context; descendants inherit the nearest declaration — the same element type labels differently under different contexts (clause → "Clause 1" in the document, "A.1" in an annex).

Pipeline:

1. `Kaleidl::Lml::Parser` parses `.lml` (MN 112 instance syntax; also accepts RS 3001 `isa` spelling).
2. `Kaleidl::ProfileLoader` hydrates typed profile models via lutaml-model mappings (`Model.from_hash`) — no hand-written serialization.
3. `Kaleidl::Runtime::Resolver` wires profile references into indexes.
4. `Kaleidl::Runtime::Engine` walks the content tree depth-first: plans and counts first, then renders, so conditional templates see final sibling counts. Counters are scoped by context instance, plus per-parent when the labeller has a `parent` labeller.
5. `Kaleidl::Runtime::Renderer` interpolates `%n`, `%pn`, `%h`, `%parent`, `%self`; `Kaleidl::Runtime::Result` carries labels by element id (`labels_by_element_id`).
6. `Kaleidl::Sequences::Registry` holds the default sequences (decimal, Roman, alphabetic, Cyrillic, Greek, CJK, Arabic, Hebrew) plus expansion rules for profile-defined sequence instances.

Term words in label templates are `{key}` tokens resolved through Fluent message catalogs (rhoella semantics); language selection is catalog selection (e.g. `labels-fr.json`).

## Conformance contract

`kaleidl-testsuite/RUNTIME-CONTRACT.md` is normative. Key points:

- **LML is the single source of truth.** YAML realizations exist for the ports' loaders and must be machine-verified equivalent (`tools/check_realization.rb`).
- Vectors key expected labels by element id with two forms: `assignment` (e.g. `1`, `Annex A`) and `reference` (ISO rule: term word on first-level references only — `Clause 1` but bare `1.1`).
- A port's acceptance target is exact parity across **all** vector sets (the 18 trees under `vectors/documents/`: golden-tree, multi-annex, list-levels, directives-rules, vocab, mn112a, sequences, gb-tree, gb-terms-tree, jis-tree, zoo-tree, numerals-2-tree, explicit-number-tree, ledger-financial-tree, i18n-sota-tree, cldr-plurals-tree, mixed-join-tree, parent-separator-tree).

## Spec decisions

MN 112 is a draft; the gem's `README.adoc` keeps a numbered list of ambiguities and how each was resolved (engine-evidence-backed, each covered by the suite). When the engine behavior disagrees with a spec reading, check that list first — a resolution there is binding unless the user reopens it.
