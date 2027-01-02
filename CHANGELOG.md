# Changelog

All notable changes to the kaleidl-testsuite snapshot are documented here.
Versioning: `VERSION` plus `v`-prefixed tags.

## [0.1.18] - 2027-01-02

### Added

- Signed snapshot releases (kaleidl/kaleidl-testsuite#185): the
  reusable `.github/workflows/sign-release.yml` checks out the tagged
  tree, builds `kaleidl-testsuite-<version>.tar.gz` with `git archive`,
  writes `SHA256SUMS`, signs it keyless with cosign through the
  workflow's OIDC identity, self-verifies the bundle, and attaches the
  archive, `SHA256SUMS` and `SHA256SUMS.sigstore.json` to the GitHub
  Release; `release-notes.yml` calls it through a `sign` job after
  creating the release, and it can be dispatched with a `tag` input to
  backfill earlier releases. `README.md` documents the
  `cosign verify-blob` and `sha256sum -c` verification. The release
  workflows scope token permissions per job — top-level
  `permissions: {}`, `contents: write` on the release job and
  `contents: write` plus `id-token: write` on the sign job
  (kaleidl/kaleidl-testsuite#186).

- Atheris fuzz target for the Python LML parsers
  (kaleidl/kaleidl-testsuite#187): `tools/fuzz_atheris.py` drives the
  pure-stdlib Python LML text parsers — `build_flavors_json.py`'s
  LabelStyle scanner and provenance helpers and
  `gen_flavor_fuzz_case.py`'s profile parser — with arbitrary bytes
  decoded as UTF-8 with replacement, rescuing only their documented
  parse errors (SystemExit / ValueError) and checking the parse
  post-conditions; `tools/fuzz_corpus/` seeds a valid profile and
  malformed inputs, `tools/fuzz-requirements.txt` pins atheris 3.1.0
  with PyPI wheel hashes, `.github/workflows/fuzz-atheris.yml` runs it
  nightly and on dispatch, `tools/fuzz_atheris.md` documents local
  runs, and `tools/tests/test_fuzz_atheris.py` covers the harness.

### Changed

- The conformance reference pin `KALEIDL_RS_REF` moves to kaleidl-rs
  0.1.36 (`fd7cdce0`) in `.github/workflows/contract.yml` and
  `.github/workflows/conformance-kit.yml`. The vectors are unchanged
  from v0.1.17 (68 document trees, 61 profiles, 75 expected artifacts).

- API-parity audit refreshed for the wave-13 fleet
  (kaleidl/kaleidl-testsuite#190): audited revisions (kaleidl-rs 0.1.36+,
  kaleidl-ts 0.1.37+, kaleidl-py 0.1.36+, kaleidl-ruby 0.1.47+, the
  pure-Ruby reference 0.1.38+, kaleidl-testsuite v0.1.18+), the current
  dependency floors, the wave-12 signed release manifests (SHA256SUMS
  plus a keyless Sigstore bundle) and coverage-guided fuzzing (Atheris,
  fast-check, ClusterFuzzLite + ruzzy), the C ABI version (0.1.36) and
  v0.1.18 vendoring.

## [0.1.17] - 2027-01-02

### Added

- Compiled-profile schema (kaleidl/kaleidl-testsuite#178): the
  `kaleidl-profile-compiled/1` envelope the core and every runtime write
  is published as `schemas/compiled-profile.schema.json` (JSON Schema
  draft 2020-12, canonical `$id`
  `https://www.kaleidl.org/schemas/compiled-profile.schema.json`,
  sharing `profile.schema.json`'s `$defs` verbatim) and catalogued in
  `schemas/index.json` as the tenth schema. `docs/compiled-profiles.md`
  describes the envelope, its validation rules and where it is
  consumed; `tools/tests/fixtures/compiled/` carries core-compiled
  fixtures for ten representative fixture profiles and
  `tools/tests/test_compiled_profile.py` checks the schema and fixtures.
  `tools/validate_schemas.rb` validates the fixtures, pairs each with
  its fixture profile, checks the shared `$defs` and validates a
  compiled envelope derived from all 61 fixture profiles' YAML
  realizations.

- Release-notes workflow (kaleidl/kaleidl-testsuite#180):
  `.github/workflows/release-notes.yml` creates the GitHub Release for a
  `v*` snapshot tag (and on `workflow_dispatch` with a `tag` input, for
  backfills) from the matching `CHANGELOG.md` section: title
  `kaleidl-testsuite v<version>`, notes from the CHANGELOG, the tag's
  `VERSION` checked against the tag, `permissions: contents: write` and
  the default `GH_TOKEN` (so the release chains no other workflow).

### Changed

- API-parity audit refreshed for the wave-11 fleet
  (kaleidl/kaleidl-testsuite#181): audited revisions (kaleidl-rs and
  kaleidl-py 0.1.34+, kaleidl-ts 0.1.35+, kaleidl-ruby 0.1.45+, the
  pure-Ruby reference 0.1.36+, kaleidl-testsuite v0.1.16+), the current
  dependency floors, the 68-document/61-profile/75-artifact counts and
  v0.1.16 vendoring, the JSON-LD `--manifest-jsonld` conformance-kit
  contradiction resolved, the compiled-profile schema, the C ABI version
  (0.1.34) and the release-attestation, MCP and OpenAPI surfaces.

- The conformance-kit `rs` job and the contract job build the core's
  developer bins with `--features tools` when the checked-out core's
  `Cargo.toml` declares that feature and plain `--bins` otherwise
  (kaleidl/kaleidl-testsuite#183, kaleidl/kaleidl-rs#182);
  `docs/conformance-kit.md` documents the conditional build. The
  conformance reference pin `KALEIDL_RS_REF` moves to kaleidl-rs 0.1.35
  (`13a0c1d5`) in `.github/workflows/contract.yml` and
  `.github/workflows/conformance-kit.yml`. The vectors are unchanged
  from v0.1.16 (68 document trees, 61 profiles, 75 expected artifacts).

### Fixed

- `tools/extract_published.rb` (kaleidl/kaleidl-testsuite#179): the
  HTML tag stripping is an explicit left-to-right scan (`strip_tags`)
  rather than a regex substitution, satisfying CodeQL
  `rb/incomplete-multi-character-sanitization` with unchanged output;
  `tools/tests/test_extract_published.py` pins the extractor's output
  over headings, captions, entities, no-break spaces and nested
  tag-like text.

## [0.1.16] - 2027-01-01

### Added

- SMART Information Model 2.1 crosswalk (kaleidl/kaleidl-testsuite#171):
  `docs/smart-information-model.md` maps the JSON-LD label manifest
  (`kaleidl-label-manifest-jsonld/1`) member by member to the IEC & ISO
  Information Model for SMART content 2.1 (`information-model` 2.1.0,
  CC BY-SA 4.0): `smart:Provision`, `smart:Clause`,
  `smart:ProvisionSupplement`, `smart:hasSectionNumber`, `skos:notation`,
  `skosxl:Label`, `schema:identifier`, `dcterms:references`,
  `oa:SpecificResource`, `oa:XPathSelector` and `oa:hasTarget`, with
  exact / close / contextual strengths and what Kaleidl adds beyond the
  IM. The worked example `docs/smart-manifest-example.jsonld` overlays
  the anchors-tree manifest with the IM terms;
  `tools/fixtures/smart-im-2.1-terms.json` holds the 52 IM terms used
  (attributed) and `tools/tests/test_smart_information_model.py` checks
  the example and the crosswalk against it.

## [0.1.15] - 2027-01-01

### Added

- JSON-LD label manifest conformance (kaleidl/kaleidl-testsuite#163):
  the conformance kit gains the `--manifest-jsonld <profile> <document>
  [catalog]` runner mode and checks the two committed fixtures
  (`vectors/expected/golden-tree-manifest-jsonld.json`,
  `anchors-tree-manifest-jsonld.json`) by exact JSON equality (key order
  included) on all six built-in runtimes (`rs`, `py`, `ts`, `ruby`,
  `pure`, `wasm`). The result JSON (`kaleidl-conformance/1`) gains the
  additive `jsonld` section, the expected-artifact count is 75, and the
  runners implement the mode through each runtime's own
  `manifest_jsonld` API. `tools/contract_matrix.py` checks the JSON-LD
  fixtures too; `docs/jsonld.md` and `docs/conformance-kit.md` document
  the mode.

- Canonical schema `$id`s and catalogue (kaleidl/kaleidl-testsuite#164):
  every `schemas/*.schema.json` file declares
  `"$id": "https://www.kaleidl.org/schemas/<file>"`, and
  `schemas/index.json` (`kaleidl-schemas/1`, generated by
  `tools/build_schemas_index.py` with a `--check` gate) lists the nine
  schemas with their `$id`, title, description and `applies_to`
  patterns; `docs/schemas.md` documents them. `tools/validate_schemas.rb`
  asserts the `$id`s and the index.

- Repository guide `AGENTS.md` (kaleidl/kaleidl-testsuite#165).

## [0.1.14] - 2026-12-31

### Added

- ISO/IEC Directives, Part 2:2021 clause-prefixed numbering
  (kaleidl/kaleidl-testsuite#150): the profile variant
  `iso_iec_clause_prefixed_label_style` (LML + YAML realization,
  equivalent) gives body-clause figures, tables and formulae the clause
  number as a prefix with a hyphen separator (`Figure 1-1`,
  `Table 1-1`, `(1-1)` / `Formula (1-1)`), restarting per clause, with
  `parent_separator` `-` so a subfigure renders `Figure 3-1 a)` and a
  figure in a subclause takes its enclosing clause's prefix (27.3,
  28.3.1, 29.3); annex figures, tables and formulae keep the annex
  letter (`Figure A.1`, `Table A.1`, `Formula (A.1)`), and every other
  labeller is unchanged from `iso_iec_label_style`.
  `vectors/documents/clause-prefixed-tree.json` and its core-generated
  expected map `vectors/expected/clause-prefixed-tree-labels.json`
  cover multiple assets per clause, a single-figure clause, a subclause
  figure with note and subfigure, and an annex; the set is registered in
  `tools/contract_matrix.py` (GOLDEN), `tools/bench.sh` and the
  README/RUNTIME-CONTRACT/conformance-kit counts.
  `docs/directives-part2-validation.md` records the 2026 edition status
  (Part 1:2026 single aligned edition; Amendment 1 to Part 2:2021 = MSS
  Clause 35 harmonized approach, numbering unchanged), moves rule 16
  from N/A to CONFORMING via the variant with the clause-prefixed-tree
  evidence, and documents the hyphen-separator rule, the annex and
  subclause interpretations and the not-modelled continuation forms
  (`Figure x (1 of #)`, `Table x (continued)`).
- JSON-LD label manifest projection (`kaleidl-label-manifest-jsonld/1`,
  kaleidl/kaleidl-testsuite#151):
  `schemas/label-manifest-jsonld.schema.json` (JSON Schema draft
  2020-12) for the envelope and `ElementLabel` shape;
  `vectors/expected/golden-tree-manifest-jsonld.json` and
  `vectors/expected/anchors-tree-manifest-jsonld.json` generated
  deterministically from the manifest maps by
  `tools/build_jsonld_manifest.py` (regenerate, `--check`, or convert a
  single manifest), with the `--check` gate in CI's `schemas` job;
  `tools/tests/test_jsonld_manifest.py` covers the corpus, the schema
  (positive and negative), the exact transformation, fixed key order,
  the empty manifest, CLI conversion and drift detection, and
  `tools/validate_schemas.rb` validates both fixtures against the
  schema and pairs each with its manifest map. `docs/jsonld.md`
  documents the format; the projection is derived only, adds no
  labeling semantics and is not a conformance-kit runner mode.
- Render-time resolution error label report
  (kaleidl/kaleidl-testsuite#155):
  `vectors/profiles/render_error_label_style.{lml,yaml}`,
  `vectors/documents/render-error-tree.json` and
  `vectors/expected/render-error-report.json` pin the ordered
  `KALEIDL_RESOLUTION_ERROR` messages for a `%pn.%n` labeller declaring
  no parent labeller, a `%pn.%n` subclause under an annex whose parent
  labeller is out of scope (the seed-14 shape) and a `{missing_term} %n`
  token in neither the labels dictionary nor the default vocabulary,
  around clauses, a parent-bound subclause, a figure, notes (including
  one nested in a failing element) and an annex that label normally.
  Registered in `tools/contract_matrix.py` (LABEL_REPORT);
  `tools/validate_schemas.rb` validates every
  `vectors/expected/*-report.json` and `tools/conformance.py`'s
  label-report fallback resolves `<base>-tree.json` with the `-report`
  suffix stripped. The conformance-kit counts move to 61 profiles, 68
  documents and 73 expected artifacts (65 vector runs: 21 golden runs
  plus the anchors vector, seven conventions and 36 flavors).

### Fixed

- The nightly `fuzz` workflow now passes the full configured argument
  list to every follow-up pass — label manifests, incremental relabel,
  LML modules, document lint and label report — instead of only its
  first element (kaleidl/kaleidl-testsuite#149). The workflow wrote the
  base pass's bash array to `/tmp/fuzz-args` with `echo "$args"`, which
  expands only `--cases`, so every follow-up pass invoked
  `tools/fuzz.sh --cases --manifest ...`: the seed loop compared
  `--manifest` as an integer, ran zero times and the pass printed
  `0 identical, 0 refused by all, 0 divergent` / `overall: OK` with
  exit 0 (only the base pass and the 36-case `--flavors` pass ran).
  The workflow writes one argument per line with `printf '%s\n'
  "${args[@]}"` and each follow-up step reads the file back into a bash
  array. `tools/fuzz.sh` now rejects any `--cases` or `--seed` value
  that is not a positive integer — including the flag-looking
  `--cases --manifest` form and a missing value — with a usage error
  (exit 2), fails nonzero when the seed range is empty, and refuses to
  report `overall: OK` when no case was checked;
  `tools/tests/test_fuzz_args.py` covers the argument validation, the
  zero-case guard and the workflow scripts' argument round-trip.
- The six follow-up `fuzz` workflow passes — label manifests,
  incremental relabel, LML modules, Metanorma flavor profiles,
  document lint and label report — now also run on the nightly
  `schedule` (kaleidl/kaleidl-testsuite#157). Their step conditions
  were `inputs.<name> != false`; on `schedule` `inputs.*` is null and
  GitHub's loose equality makes `null != false` false, so every
  follow-up pass of the scheduled run 52965128583 was skipped and the
  run reported green. The conditions are now
  `github.event_name != 'workflow_dispatch' || inputs.<name> != false`:
  a non-dispatch run always executes the pass, and a dispatch can still
  disable it with `false`. The schedule defaults (`--cases 25` and
  `--flavors --cases 36`) are unchanged, and
  `tools/tests/test_fuzz_args.py` evaluates the six conditions on a
  schedule and on dispatch with `true`/`false` inputs.

## [0.1.13] - 2026-12-31

### Added

- `data/flavors.json` (schema `kaleidl-flavors/1`): the machine-readable
  catalogue of the 36 Metanorma flavor profiles
  (kaleidl/kaleidl-testsuite#133), generated by
  `tools/build_flavors_json.py` from `vectors/profiles/` and the
  provenance table in `docs/flavors.md` and checked in CI's `schemas`
  job. The 36 flavors are in stable id order (`iala-guideline`,
  `oiml-cs`), each carrying `id`, `title` (the `LabelStyle` name),
  `description` (its definition), `upstream` (`{ repo, path, commit,
  date }`), `home` (`flavor gem`, `flavor gem data`, `taste data` or
  `staging repo`) and the full vendored `lml` and `yaml` sources; the
  build validates the schema, the 36 ids, no duplicates, the files
  present, the sources byte-identical to `vectors/profiles/` and the
  provenance matching the docs/flavors.md table and each profile's
  header comment, and `--check` fails nonzero on any drift.
- The conformance kit runs the engine-feature vectors on every port
  runtime (kaleidl/kaleidl-testsuite#132): `runner_py.py`,
  `runner_ts.mts`, `runner_ruby.rb` and `runner_gem.rb` implement the
  `--lint-document` mode (`[ { code, severity, element, message } ]`,
  no profile) and the `--label-report` mode
  (`{ labels, anchors, errors }`) in the shapes of
  `vectors/expected/document-lint.json` and
  `vectors/expected/label-report.json`, and their `--manifest` mode
  emits the `anchor` member of every labeled element (the
  `vectors/expected/anchors-tree-manifest.json` shape); the two Ruby
  runners share the manifest walk in `tools/runners/manifest.rb`.
- `runner_wasm.mjs` implements `--lint-document` and `--label-report`
  against the wasm package's `lint_document_json` and
  `label_report_json` exports (kaleidl/kaleidl-rs#148), exiting 3 when
  a package predates them; the pinned package exports both.
- Flavor-corpus differential fuzzing (`tools/fuzz.sh --flavors`,
  kaleidl/kaleidl-testsuite#134): `tools/gen_flavor_fuzz_case.py`
  draws one of the 36 vendored Metanorma flavor profiles per seed —
  seed N is flavor `(N - 1) % 36`, so 36 consecutive seeds sweep the
  whole corpus — and builds a seeded content tree over that profile's
  declared contexts and labellers (clauses, subclauses, annexes with
  annex clauses and annex subclauses, notes and examples in single and
  repeated groups, figures with subfigures, tables, formulas and
  lists). The case carries the flavor's `profile.yaml` and
  `profile.lml` byte-for-byte plus `flavor.txt` naming the canonical
  flavor id; the runtime rows, normalization and pairwise diff are the
  fuzzer's own. A divergence is saved under `fuzz-failures/<seed>/`
  with the flavor id and profile files; `--report` adds
  `modes.flavors` to the `kaleidl-fuzz-status/1` JSON. The nightly
  `fuzz` workflow runs a 36-case flavor sweep (`flavors`/`flavor_cases`
  dispatch inputs) and README documents the mode.
- Differential fuzzing of the error-tolerant label report and the
  document lint (`tools/fuzz.sh --label-report`, `--lint-document`,
  kaleidl/kaleidl-testsuite#142): `tools/fuzz_faults.py faults` applies
  deterministic document faults to a generated tree — a duplicate
  element id, missing ids (an absent `id` key and an empty id), a self
  target, a dangling target and a valid target that must report nothing
  — and every runtime's runner lints the faulted tree through its
  `--lint-document` mode (the core through its `kaleidl lint-document
  --format json` CLI); the findings arrays — codes, severities, element
  ids, messages and order — are compared identically across all rows.
  `tools/fuzz_faults.py report` writes the `%target` report case:
  `profile-target.yaml` (the generated profile with an anchor on every
  labeller plus `%target` / `see %target` reference labellers and the
  `ref-%target_h` / `target-%n` anchors) and `tree-target.json` (the
  un-faulted generated tree with a target element, a resolving forward
  reference, a reference with no target and one naming an unknown target
  id), and every runner's `--label-report` output is compared across
  rows over that case and over the generated profile + faulted tree (the
  core through the `tools/core_probe.py` probe, the wasm row included; a
  runner answering exit 3 for the mode — a `kaleidl-wasm` package
  predating kaleidl/kaleidl-rs#148 — is skipped with its reason for the
  rest of the pass). The fuzzer checks the passes' invariants (every
  lint rule's finding on the faulted tree; the `%target` report's
  `labels`, `anchors` and `errors` all non-empty), saves divergences
  under `fuzz-failures/<seed>/` with the faulted tree and the `%target`
  case, adds `modes.lint_document` and `modes.label_report` to the
  `--report` JSON, rejects both passes with `--flavors` (they need the
  synthetic generator), `--manifest`/`--relabel`/`--modules` and each
  other, and the nightly `fuzz` workflow runs both passes
  (`lint_document`, `label_report` dispatch inputs).
- The wasm runner loads LML module profiles
  (kaleidl/kaleidl-testsuite#141, kaleidl/kaleidl-rs#154):
  `tools/runners/runner_wasm.mjs` reads the profile directory's `.lml`
  files into an in-memory files map (POSIX paths relative to that
  directory) and compiles the importing file with the wasm package's
  `compile_profile_with_imports(profileText, ".", filesJson)`, then runs
  labels, manifest, label report and relabel from the compiled envelope
  (`label_compiled`, `manifest_compiled`, `label_report_json`, `Session`);
  a package predating the export exits 3 with the reason. Non-module
  profiles keep the direct profile-text path. `tools/fuzz.sh --modules`
  now includes the wasm row.

### Changed

- `tools/conformance.py` removes the wasm `unsupported` skip for the
  LML-module vector: all six built-in runtimes check all 71 expected
  artifacts (66 labels maps, 2 manifests, the anchors map, the
  document-lint findings and the label report) with no skips; the wasm
  runner loads the module through the package's
  `compile_profile_with_imports`, and `tools/fuzz.sh --modules` runs the
  wasm row (kaleidl/kaleidl-testsuite#141). `KALEIDL_RS_REF` bumped to
  `f42a0e8c54a3ae819d3e8d991de54dfafd5cad61` (the merged
  kaleidl/kaleidl-rs#154 wasm export) in
  `.github/workflows/contract.yml` and
  `.github/workflows/conformance-kit.yml`; the self-test asserts no
  built-in adapter skips a vector, and `docs/conformance-kit.md`,
  `tools/runners/README.md`, `RUNTIME-CONTRACT.md` and
  `docs/api-parity.md` document the module support.
- `tools/conformance.py` removes the pre-#136 `ENGINE_FEATURES_PENDING`
  skip gate from the `py`, `ts`, `ruby` and `pure` adapters: they now
  check all 71 expected artifacts, the anchors-tree manifest and anchors
  map, the document-lint findings and the label report included.
- `KALEIDL_RS_REF` bumped to `9a86f0120b6c6cac52ac4b8d8ecb2518d0fc9ee9`
  (the merged kaleidl/kaleidl-rs#148 wasm exports) in
  `.github/workflows/contract.yml` and
  `.github/workflows/conformance-kit.yml`. The wasm adapter's
  `ENGINE_FEATURES_PENDING` gate is removed too, so all six built-in
  runtimes check all 71 expected artifacts (the LML-module vector
  included, through the `compile_profile_with_imports` bump above).
- The conformance-kit self-tests assert no built-in adapter skips a
  vector; `tools/runners/README.md`, `docs/conformance-kit.md` and
  `RUNTIME-CONTRACT.md` document the completed runner modes.
- `docs/api-parity.md` refreshed for the v0.1.12/v0.1.13 fleet
  (kaleidl/kaleidl-testsuite#135): the audited revisions, the pure-Ruby
  parity closure (CLI, label manifest, relabel, compiled profile,
  convention library — kaleidl/kaleidl#128), the Metanorma flavor
  catalogue and the `profile list --flavors` / `init --flavor` CLI flags,
  the six-runtime conformance kit (all 71 expected artifacts; wasm's
  `lint_document_json` / `label_report_json` exports), the dynamic
  full-suite parity tests and the `tools/fuzz.sh --flavors` mode; the
  moved surfaces and the port counts are updated.
- `docs/api-parity.md` refreshed for the wave-5 fleet
  (kaleidl/kaleidl-testsuite#143): the audited revisions (kaleidl-rs,
  kaleidl-py and kaleidl-ts 0.1.30+, pure-Ruby 0.1.32+, kaleidl-ruby
  0.1.41+, testsuite v0.1.12/v0.1.13). The Convention library rows of
  kaleidl-rs and kaleidl-ts move from PARTIAL to HAVE — the Rust
  `kaleidl::catalogue` module (`CONVENTIONS_SCHEMA` / `FLAVORS_SCHEMA`,
  `Convention` / `Flavor` records, `conventions()`, `convention(id)`,
  `flavors()`, `flavor(id)`, `parse_conventions` / `parse_flavors`;
  kaleidl/kaleidl-rs#155) and the TypeScript `CONVENTIONS_SCHEMA` /
  `FLAVORS_SCHEMA`, `Convention` / `Flavor` types and the four accessors
  (kaleidl/kaleidl-ts#144) — with the CLI reading the same accessors;
  the pure-Ruby reference table gains the Metanorma flavor library
  (`Kaleidl::Flavors`, `profile list --flavors`, `init --flavor` —
  kaleidl/kaleidl#130) and the empty-`manifest_json` normalization of
  both Ruby lines (`"{}\n"` on every Ruby version; kaleidl/kaleidl#132,
  kaleidl/kaleidl-ruby#165). The native Ruby section records the closed
  label manifest library API (`Kaleidl::Label#manifest`,
  `Kaleidl::Result#manifest` / `#manifest_json`, `Kaleidl::Engine#manifest`
  / `#manifest_json`; kaleidl/kaleidl-ruby#163) and the `label-report`
  command line now audited in all five runtimes (kaleidl/kaleidl-rs#156,
  kaleidl/kaleidl-py#125, kaleidl/kaleidl-ts#147, kaleidl/kaleidl-ruby#164,
  kaleidl/kaleidl#131). The wasm section records the LML-module vector
  through `compile_profile_with_imports` (all 71 artifacts, no skips),
  compiled-profile acceptance and the `WasmCore` wrappers
  (`lintDocument`, `labelReport`, `compileProfileWithImports`; all six
  runtimes 71/71); "Beyond the reference" now lists the twelve-tool MCP
  server, the hosted API worker routes (`/lint-document`, `/label-report`,
  `/compile`, the convention and flavor catalogues, optional `files`) and
  the wasm wrappers; the document-lint and label-report differential fuzz
  modes (`tools/fuzz.sh --lint-document`, `--label-report`;
  kaleidl/kaleidl-testsuite#142) are recorded; the document-lint Precono
  code counts are corrected to thirteen; and "Contract deltas — what
  remains" leaves only the typed model classes reference-only (with the
  native Ruby source-string loader note). `RUNTIME-CONTRACT.md`,
  `docs/conformance-kit.md`, `tools/runners/README.md` and `README.md`
  were refreshed for the wasm LML-module row, the manifest surfaces, the
  current conformance-kit counts (59 profiles / 66 documents / 71
  expected artifacts) and the probe wording (the pinned core now also
  ships `kaleidl label-report`, kaleidl/kaleidl-rs#156; the tools keep
  driving `tools/core_probe.py` over the library API).

## [0.1.12] - 2026-12-31

### Added

- Metanorma flavor profile corpus (docs/flavors.md): the 36 real LADL
  label-style profiles the Metanorma flavors ship — 17 from the flavor
  gems, 11 taste-data profiles, the two IALA S-doctype variants and six
  staging profiles from metanorma/ladl-profiles — vendored as
  `vectors/profiles/<flavor>_label_style.{lml,yaml}` with the upstream
  repository, path and commit in the header. Each has a probe tree
  `vectors/documents/flavors/<id>-tree.json` and a core-generated
  expected labels map `vectors/expected/flavors/<id>-labels.json`:
  - four probe-tree shapes (flavor, plateau, iala, ietf) exercising
    every declared labeller in isolation — clauses, subclauses, annexes
    with annex clauses and subclauses, single and repeated notes and
    examples (the `element_count_gt` conditional templates), figures
    with subfigures, tables, formulas, unordered and four-level ordered
    lists, and the PLATEAU table-context example labeller;
  - all 36 profiles validate, lint without error findings (four carry the
    upstream `context_without_labeller` warning on `SubclauseContext`),
    realize equivalent LML/YAML instance data and pass isolated
    coverage;
  - `tools/contract_matrix.py` carries the `FLAVORS` table, includes the
    36 runs in `VECTOR_RUNS` (64 expected maps in total) and isolates
    each flavor profile's coverage to its own tree.
- The conformance-kit workflow now runs the kit against all six runtimes
  — `rs`, `wasm`, `pure`, `ts`, `py` and `ruby` — building the Python
  (PyO3) and native-Ruby (magnus) extensions from their checkouts before
  checking them against the same vector suite.

## [0.1.11] - 2026-12-31

### Added

- Conformance vectors for anchors, document lint and error-tolerant
  labeling (kaleidl/kaleidl-testsuite#123, kaleidl/kaleidl-rs#136):
  - `vectors/profiles/anchors_label_style.{lml,yaml}` (equivalent per
    `check_realization`, schema-valid, lint-clean and coverage-clean)
    and `vectors/documents/anchors-tree.json`: hierarchical anchors
    (`clause-%h`), a per-clause resetting note sequence whose second
    clause re-renders the base anchors and takes collision suffixes
    (`note-1-2`, `note-2-2`), an empty anchor pattern (no anchor, no
    error), a labeller without `anchor`, and a target-derived anchor
    (`ref-%target_h`). `vectors/expected/anchors-tree-labels.json`,
    `anchors-tree-manifest.json` and `anchors-tree-anchors.json` (the
    manifest's non-null `anchor` projection, `{ "<id>": "<anchor>" }`)
    are generated by the core (the manifest through its `manifest` bin).
  - `vectors/documents/document-lint-tree.json` and
    `vectors/expected/document-lint.json`: the `lint_document` findings
    covering missing/duplicate element ids, self and dangling targets
    (with and without an element id), the per-element rule order and
    exact messages, generated by the core CLI
    (`kaleidl lint-document --format json`).
  - `vectors/documents/label-report-tree.json` and
    `vectors/expected/label-report.json`: the `label_report` result
    `{ labels, anchors, errors }` on a tree with a `%target` template on
    an element with no target, a dangling target, a resolving forward
    reference and successfully labeled elements, generated through the
    core's `label_report` API by `tools/core_probe.py` (the reference
    core has no `label-report` bin at the pinned revision; the probe is
    compiled offline against the core checkout).
  - Schemas: `schemas/anchors.schema.json`,
    `schemas/document-lint.schema.json`,
    `schemas/label-report.schema.json`; the labeller `anchor` property
    in `schemas/profile.schema.json`; the relaxed `lintDocument`
    definition in `schemas/document.schema.json` for the deliberately
    invalid document-lint tree; all wired into
    `tools/validate_schemas.rb`.
  - Tools: `tools/contract_matrix.py` checks the anchors map (derived
    from the manifest), the document-lint findings (core CLI) and the
    label report (core probe), and lints/realizes/covers the new
    profile; `tools/conformance.py` adds the anchors, document-lint and
    label-report vectors, the runner modes `--lint-document` and
    `--label-report` (exit 3 = unsupported, recorded under `skipped`),
    and records the engine-feature vectors under `skipped` for the
    built-in port runtimes that predate #136 while the reference `rs`
    checks all of them. The runner protocol is documented in
    `tools/runners/README.md` and `docs/conformance-kit.md`.
  - `KALEIDL_RS_REF` bumped to `581c994de0f25fdbf2311ffb8c9407603db039c2`
    (the merged core #136) in `contract.yml` and `conformance-kit.yml`.
    The `pins` job awaits the parallel pin bumps in kaleidl-py,
    kaleidl-ts and the kaleidl-ruby native PR.
- The convention profile library (kaleidl/kaleidl-testsuite#121): seven
  representative labeling-convention profiles — `ietf_rfc`
  (`ietf_rfc_label_style`), `ieee_sa` (`ieee_sa_label_style`), `legal`
  (`legal_label_style`), `patents` (`patents_label_style`), `academic`
  (`academic_label_style`), `book` (`book_label_style`) and
  `markdown_docs` (`markdown_docs_label_style`) — each with an LML
  profile and its equivalent YAML realization, a tree under
  `vectors/documents/conventions/<id>-tree.json` and an expected labels
  map under `vectors/expected/conventions/<id>-labels.json` generated by
  the core's `gen_vectors`. Every tree exercises every labeller of its
  profile; every profile is lint-clean (zero findings) and passes
  `coverage` over its own tree. The profiles use the optional `target`
  element key for cross-references (`%target`). `docs/conventions.md`
  records each convention's
  real-world basis, hierarchy, assignment/reference forms and element
  table — starting points, not normative reproductions of any
  organization's style manual.
- The convention catalogue: `data/conventions.json` (schema
  `kaleidl-conventions/1`) carries the seven conventions in stable order
  with id, title, description and the full LML and YAML sources, for the
  `kaleidl init` CLIs and the website. Generated by
  `tools/build_conventions_json.py`; the `schemas` CI job runs its
  `--check` up-to-date gate.
- `tools/contract_matrix.py` now runs the seven convention vectors
  (27 expected maps in all at that point; 28 with the anchors vector
  below) and the labeller coverage over every profile
  (a convention profile is covered by its own tree only), recording
  `coverage` in `contract.json`; the separate coverage step was folded
  into the matrix. `tools/validate_schemas.rb` validates the convention
  trees and expected maps as well (`**` globs for `documents/` and
  `expected/`).
- The label manifest's optional `anchor` member (kaleidl/kaleidl-rs#136):
  `vectors/expected/golden-tree-manifest.json` is regenerated from the
  core main (581c994), so every entry carries `"anchor": null` after
  `labeller_id`; `schemas/manifest.schema.json` allows the optional
  string-or-null member; `tools/conformance.py` compares it in
  `MANIFEST_FIELDS`; and `tools/contract_matrix.py` compares the manifest
  field by field with an absent `anchor` equal to null, so a core or
  runtime that predates the member still passes.

## [0.1.10] - 2026-12-29

### Added

- `tools/fuzz.sh --modules` (kaleidl/kaleidl-rs#87): every case is
  labelled from an LML module — `tools/gen_fuzz_module.py` writes the
  case's profile as its LML realization (`base.lml`) and a child module
  (`import "base.lml"` plus a whole-instance `override` whose definition
  text changed) — and each runtime loads `child.lml`; the core's
  `gen_vectors` on the flat profile is the oracle. The wasm row is
  skipped (it takes profile text; imports resolve from the filesystem),
  and the fuzz workflow runs the pass as its fourth mode.
- The collection cross-reference vector (kaleidl/kaleidl-rs#103): a
  collection is one content tree — `vectors/profiles/collection_label_style.lml`
  (and its YAML twin) is a two-part collection profile (parts, per-part
  clauses, citations through `%target` / `%target_parent` /
  `%target_assignment` / `%target_h`); `vectors/documents/collection-tree.json`
  cites a clause of the other part, makes a cross-part citation and
  reads a part's forms; `vectors/expected/collection-tree-labels.json`
  is the map `contract_matrix.py` regenerates under `collection`. The
  document schema's element gains the optional `target` id.
- Live conformance status (kaleidl/kaleidl-testsuite#96): the contract
  job runs `tools/contract_matrix.py` — lint, realization equivalence,
  the twenty golden vector runs, the manifest and the ISA parity in one
  script, emitting `conformance/contract.json` — and publishes it to the
  `conformance-contract` branch; the nightly fuzz workflow runs
  `tools/fuzz.sh --report <file>` and publishes its summary JSON to the
  `conformance-fuzz` branch. The site's conformance page reads both at
  build time. `RUNTIME-CONTRACT.md` documents the two schemas.
- `tools/fuzz.sh --relabel`: the incremental relabel (kaleidl/kaleidl-rs#91)
  diffed across the fleet. Every runner labels the case, applies the
  fuzzer's deterministic edit (the root's first child, or the root, plus
  one appended copy of its first child, the copy's id suffixed `--added`)
  and re-labels only that subtree through its `relabel`; the core goes
  through its `relabel` bin (self-checked against a full label), the wasm
  row through the package's `Session`, and the pure-Ruby reference —
  which has no relabel — labels the edited tree in full as the oracle.
  Combines with `--manifest`; the nightly workflow runs it as a third
  pass (`relabel` dispatch input). The contract reference moves to
  5e7bf9a (the core `Session`), so every runtime pins agree.

- The real-standards corpus (kaleidl/kaleidl-testsuite#84): `real/`
  carries the IEC 17301-1 rice sample (metanorma/mn-samples-iec, English
  and French) imported to the content-tree JSON by
  `tools/import_asciidoc.rb` (under the kaleidl-ruby bundle), the core's
  labels, and the numbering extracted from the published HTML
  (`*-published.json`); `tools/check_real_corpus.rb` compares them. Both
  documents reproduce all 62 published numbered headings in order, and
  both tables (`Table 1`, `Table D.1`); two divergences are documented
  in `real/README.md` (a titled example the sample renders as Figure
  C.2; the `Appendix 1` run-in heading of Annex E). The trees validate
  against `schemas/document.schema.json`.
- The `wasm` fuzz row (kaleidl/kaleidl.github.io#115):
  `tools/runners/runner_wasm.mjs` runs the core's `kaleidl-wasm` package
  in node (the package the site playground loads) through the same
  seeded cases as the other rows, labels and `--manifest` alike;
  `tools/fuzz.sh` discovers the package at `KALEIDL_WASM_PKG` (default
  `<kaleidl-rs>/wasm/pkg`) and skips the row when it is not built. The
  fuzz workflow builds the package (wasm-bindgen `--target web` at the
  lock's version) so no row is SKIP there. Seven runtime rows now.
- `tools/bench-external.sh` (kaleidl/kaleidl-testsuite#84): kaleidl
  against the alternatives — a synthetic 200-clause standard (figure,
  table, note, list and subclause each, plus an annex; 1,803 labels)
  generated as AsciiDoc and as the equivalent content tree, converted by
  Asciidoctor with its built-in `:sectnums:` and with a kaleidl profile
  through the Asciidoctor adapter in the same Ruby process (only the
  numbering engine differs), kaleidl's walk alone in the native Ruby and
  Python runtimes, and one-command-per-run process rows with their
  caveat stated. Kaleidl rows print their label count.
- Explainable labels — the label manifest (kaleidl/kaleidl-rs#85):
  `vectors/expected/golden-tree-manifest.json` carries every labeled
  element's full record (`assignment`, `reference`, `hierarchical`,
  `sequence_value`, `position`, `labeller_id`) keyed by element id in
  document order, generated by the core's `manifest` bin and
  regenerated by the contract workflow (which now pins kaleidl-rs
  935325f, the manifest core). `schemas/manifest.schema.json` publishes
  the shape, and the schema gate checks every manifest against its
  expected labels map (same ids, same two forms). Every runner
  (`tools/runners/`) takes `--manifest`; `tools/fuzz.sh --manifest`
  diffs the manifests across the six runtime rows with the key order
  kept, and the CI fuzz workflow runs that pass after the label maps.
  RUNTIME-CONTRACT records the form.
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
