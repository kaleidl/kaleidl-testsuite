# Public-API parity audit (kaleidl/kaleidl#28 item 3)

The Ruby gem is the reference implementation; the ports must expose the
same public surface, not just pass the same vectors. This audit
enumerates the gem's public API from `lib/` and marks each port's
equivalent entry point:

- **HAVE** — the surface exists with equivalent semantics.
- **PARTIAL** — present but reduced (missing accessors, reduced data,
  different calling convention).
- **MISSING** — absent from the port's public surface.

Run the behavioral half of the contract with the mutual-parity runner:
`tools/parity.sh <kaleidl-gem> <kaleidl-py> <kaleidl-rs> <kaleidl-ts> [<kaleidl-ruby>]`.
Differential fuzzing lives in `tools/fuzz.sh`.

Port revisions audited: kaleidl 0.1.31+ (the pure-Ruby reference
implementation, including the parity-closure tranche of
kaleidl/kaleidl#128 on main), kaleidl-py 0.1.29+, kaleidl-rs 0.1.29+,
kaleidl-ts 0.1.29+, kaleidl-ruby 0.1.40+, and kaleidl-testsuite
v0.1.12/v0.1.13 (the v0.1.12 flavor-corpus tag and the v0.1.13 snapshot
on main; December 2026). The matrix is published as a page of its own at
https://www.kaleidl.org/reference/. Re-audited after the parity-closure
wave, the rhoella/CLDR tranche, the cross-reference and LML-module
tranche (kaleidl/kaleidl-rs#103, #87), the label manifest
(kaleidl/kaleidl-rs#85), the profile lint (kaleidl/kaleidl-rs#101), the
compiled-profile cache (kaleidl/kaleidl-rs#86), the Precono diagnostics
adoption in all five runtimes (kaleidl/kaleidl#114;
kaleidl/kaleidl-rs#121, kaleidl/kaleidl-py#100, kaleidl/kaleidl-ts#102,
kaleidl/kaleidl-ruby#114), Precono 0.1.2 classification, lint fixes and
SARIF (kaleidl/kaleidl-rs#127, kaleidl/kaleidl-py#103,
kaleidl/kaleidl-ts#107, kaleidl/kaleidl-ruby#143, kaleidl/kaleidl#118)
and the command lines (kaleidl/kaleidl-rs#130, kaleidl/kaleidl-ts#109,
kaleidl/kaleidl-py#104): the Result/Label surfaces, the
extension-dispatching loaders, the cross-reference placeholders, the LML
module loaders, the public sequence evaluation, the rhoella catalog
renderer, the profile lint and the Precono diagnostics contract are in
every runtime — the pure-Ruby reference included. The common error bases
are in every port (the native Ruby runtime's typed hierarchy shipped in
0.1.28), every runtime carries the LML serialization (`profile_to_lml` /
`Profile#to_lml` / `profileToLml`), and the pure-Ruby reference now
carries the label manifest, the incremental relabel, the compiled
profile, the convention library and the `kaleidl` command line
(kaleidl/kaleidl#128): those surfaces moved from "Beyond the reference"
into the matrices below. What remains beyond the pure-Ruby reference —
the wasm core, the Metanorma flavor catalogue, the language integrations
and the C ABI bindings — is listed under "Beyond the reference" below.
The command lines are listed under "Command line"
below. The anchors, document lint and error-tolerant labeling surfaces
(kaleidl/kaleidl-rs#136, kaleidl/kaleidl-testsuite#123) are audited in
their own section below; the Metanorma flavor catalogue, the convention
library, the conformance kit, the dynamic parity tests, the flavor fuzz
mode and the distribution surfaces of the 2026-12-31 wave are summarised
under "Conventions, integrations and distribution" below.

## The reference surface (kaleidl, lib/)

| Area | Surface | Source |
| --- | --- | --- |
| Profile entry | `Kaleidl.load_profile(path)` — dispatches `.lml` / `.yaml` / `.yml` on the extension; resolves an LML module's `import "path"` directives relative to the importing file's directory | `lib/kaleidl.rb` (`load_profile`), `lib/kaleidl/profile_loader.rb` (`load_file`, `load_lml_file`) |
| LML loading | `Kaleidl::Lml::Parser.parse`, `Lml::Document` (`instances`, `imports`), `Lml::Instance` (`override`); `Lml::Loader` (`load_file`, `load_source`) for the LML modules (`import "path"` + whole-instance `override`, kaleidl/kaleidl-rs#87): `Kaleidl.load_lml_with_base(source, base_path)`, `ProfileLoader.load_lml_file(path)` / `load_lml_file_with_imports(path)` / `load_lml_with_base(source, base_path)`. `Kaleidl.load_lml(source)` / `ProfileLoader.load_lml(text)` have no base path and refuse imports and bare overrides | `lib/kaleidl.rb` (`load_lml`, `load_lml_with_base`), `lib/kaleidl/lml/` (`parser.rb`, `document.rb`, `instance.rb`, `loader.rb`), `lib/kaleidl/profile_loader.rb` |
| LML serialization | `Kaleidl::Profile#to_lml` — the canonical LML realization, the inverse of `load_lml` — over `Kaleidl::Lml::Writer.write` / `write_instance` | `lib/kaleidl/profile.rb` (`to_lml`), `lib/kaleidl/lml/writer.rb` |
| Compiled profile | `Kaleidl::COMPILED_PROFILE_SCHEMA` (`kaleidl-profile-compiled/1`), `Kaleidl.profile_to_compiled(profile)` / `Profile#to_compiled` → the compact JSON envelope beside the instance list, `Kaleidl.load_profile_compiled(source)` → `Profile` (the inverse, validated like the source loaders); the same bytes every runtime writes for the same profile | `lib/kaleidl/compiled_profile.rb`, `lib/kaleidl.rb`, `lib/kaleidl/profile.rb` |
| Convention library | `Kaleidl::Conventions` — `SCHEMA` (`kaleidl-conventions/1`), `Convention` (`id`, `title`, `description`, `lml`, `yaml`), `all`, `ids`, `find(id)` over the embedded `lib/kaleidl/conventions.json` — see "Conventions, integrations and distribution" below | `lib/kaleidl/conventions.rb` |
| Profile | `Kaleidl::Profile` — `style`, lookups `labeller` / `labeller_by_id` / `context` / `template` / `sequence` / `element` / `label`, listings `labeller_names` / `context_names` / `template_names` / `sequence_names`; `Profile#==` / `eql?` / `hash` compare the loader's instance data | `lib/kaleidl/profile.rb` |
| Core models | `LabelStyle`, `LabelContext`, `Labeller` (+`first_template`), `LabelTemplate` (+`conditional?`), `LabelContextCondition` (+`evaluate(count)` for `element_count_gt/eq/lt`, raises `Kaleidl::Error` on an unknown type), `NumericSequence`, `CharacterSequence` (both +`value_for_position`) — typed lutaml-model classes with hash mappings | `lib/kaleidl/label_style.rb`, `label_context.rb`, `labeller.rb`, `label_template.rb`, `label_context_condition.rb`, `numeric_sequence.rb`, `character_sequence.rb` |
| Content element | `ContentElement` — `id`, `type`, `label_context`, `children`, `definition`, `number`, `target` (the cross-reference target id, kaleidl/kaleidl-rs#103); `add_child`, depth-first `each` | `lib/kaleidl/content_element.rb` |
| Label | `Label` — `value` (assignment), `global_value` (reference), `hierarchical`, `sequence_value`, `position`, `labeller_id`, `content_element`, runtime `element` accessor | `lib/kaleidl/label.rb` |
| Sequences | `Sequences.value_for(sequence, position, lookup:)`; `Sequences::Registry.defaults` / `.lookup` (34 built-ins from the shared `builtins.json`); `Kaleidl::Builtins`; `Sequences::Formatters.format` / `roman` / `alpha` / `arabic_indic` / `east_asian` | `lib/kaleidl/sequences.rb`, `sequences/registry.rb`, `sequences/formatters.rb` |
| Engine | `Runtime::Engine.new(profile_or_resolver, labels:)`, `#label(root)` (alias `label_document`), `#label_report(root)`, `#relabel(path, subtree)`, `result` / `resolved` readers, `Entry` struct | `lib/kaleidl/runtime/engine.rb` |
| Incremental relabel | `Runtime::Engine#relabel(path, subtree)` — replaces the subtree at a child-index path (an empty path replaces the root), rebuilds the labeling over the edited tree so it equals a full `label` of the edited tree (anchors included) and raises `Kaleidl::Error` without a completed `label` or for a path not in the labeled tree; edits the engine's own tree snapshot | `lib/kaleidl/runtime/engine.rb` |
| Result | `Runtime::Result` — `Enumerable`: `add`, `each`, `size` (alias `length`), `empty?`, `label_for(element)`, `local_for(element)`, `global_for(element)`, `labels_by_element_id`, `make_shareable` | `lib/kaleidl/runtime/result.rb` |
| Label manifest | `Runtime::Result#manifest` → every labeled element's `Label#manifest` record keyed by element id in document order (`assignment`, `reference`, `hierarchical`, `sequence_value`, `position`, `labeller_id`, `anchor` null when absent), `Result#manifest_json`; `Runtime::Engine#manifest` / `#manifest_json`; `#labels_by_element_id` (alias `labels`) / `#anchors_by_element_id` | `lib/kaleidl/runtime/result.rb`, `lib/kaleidl/label.rb`, `lib/kaleidl/runtime/engine.rb` |
| Resolver | `Runtime::Resolver` — `labeller_for_context`, `context_name`, `contexts_with_parent`, `contexts_named`, `sequence_value`, `descendant_labeller?`, `ancestor_chain`, `instance_name_of`, `parent_labeller_name`, `lookup_sequence`, `profile` | `lib/kaleidl/runtime/resolver.rb` |
| Renderer | `Runtime::Renderer.render(pattern, bindings)` — `%n` `%pn` `%h` `%parent` `%self` and the cross-reference placeholders `%target` (the target's reference form), `%target_assignment`, `%target_h` (its hierarchical path) and `%target_parent` (the target carrier's global label), resolved from the completed label map after the whole walk + `{key}` Fluent catalog (rhoella semantics: refs, selectors, CLDR plural categories via `_locale`); `Runtime::Defaults::LABEL_VOCABULARY` (English default vocabulary) | `lib/kaleidl/runtime/renderer.rb`, `lib/kaleidl/runtime/engine.rb` (`resolve_targets`), `lib/kaleidl/runtime/defaults.rb` |
| Errors | `Error` (common base), `ParseError`, `ResolutionError`, `SequenceExhaustedError` | `lib/kaleidl/errors.rb` |
| Profile lint | `Kaleidl.lint(profile)` / `Profile#lint` — the five checks, most severe first; `Kaleidl.lint_diagnostics(profile)` / `Kaleidl.diagnostic_for_finding(finding)` return `Precono::Diagnostic` values (an `unreachable_instance` finding carries a safe-deletion `Precono` fix) — see "Profile lint" below | `lib/kaleidl/lint.rb`, `lib/kaleidl.rb` (`lint`, `lint_diagnostics`, `diagnostic_for_finding`), `lib/kaleidl/profile.rb` (`lint`) |
| Anchors | `Labeller` optional `anchor` property (LML/YAML, `to_lml`, compiled), `Label#anchor`, `Runtime::Result#anchors_by_element_id` (keyed like `labels_by_element_id`), manifest `anchor` — see "Anchors, document lint and error-tolerant labeling" below | `lib/kaleidl/runtime/result.rb`, `lib/kaleidl/label.rb`, `lib/kaleidl/runtime/engine.rb` |
| Document lint | `Kaleidl.lint_document(tree)` → `Kaleidl::DocumentFinding` values; `Kaleidl.document_lint_diagnostics(findings)` / `Kaleidl.diagnostic_for_document_finding(finding)` | `lib/kaleidl.rb`, `lib/kaleidl/document_lint.rb` |
| Error-tolerant labeling | `Runtime::Engine#label_report(root)` → `Kaleidl::Runtime::LabelReport` (`result`, `errors`, `labels_by_element_id`, `anchors_by_element_id`); `Kaleidl::Runtime::LabelError` (`element`, `code`, `message`) + `Kaleidl.diagnostic_for_label_error` | `lib/kaleidl/runtime/engine.rb`, `lib/kaleidl/runtime/label_report.rb` |
| Diagnostics (Precono) | `Kaleidl.precono_profile` / `Kaleidl.precono_channels` (the `kaleidl` profile fragment, schema 0.3.0, nine `KALEIDL_*` codes, the `kaleidl.instance` / `kaleidl.path` extensions and the `kaleidl.profile` channel); `Kaleidl.diagnostic_for(error)` / `Kaleidl::Error#diagnostic`; per-Ractor `Kaleidl.channel_logger`, `Kaleidl.channel_handler=` / `Kaleidl.channel_handler`, `Kaleidl.log`; SARIF through `Precono.to_sarif` — see "Diagnostics (Precono)" below | `lib/kaleidl/precono.rb`, `lib/kaleidl.rb`, `lib/kaleidl/errors.rb` (`Error#diagnostic`) |
| Command line | `exe/kaleidl` (the gemspec ships the executable) over `Kaleidl::CLI` — `label`, `verify`, `compile`, `to-lml`, `validate`, `lint`, `diff`, `lint-document`, `profile list`, `init`, `version`, `help`; see "Command line" below | `exe/kaleidl`, `lib/kaleidl/cli.rb` |

## kaleidl-py — `python/kaleidl/__init__.py` (single module)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | `load_profile` / `ProfileLoader.load_file` dispatch on the extension (`.yaml`/`.yml` case-insensitive → YAML, anything else → LML); `load_lml` / `load_lml_file` remain for explicit use. Also `profile_to_compiled` / `load_profile_compiled` (`COMPILED_PROFILE_SCHEMA`, kaleidl/kaleidl-rs#86 — see "Compiled profile" below). |
| LML loading | HAVE | `load_lml`, `load_lml_file`, `load_lml_with_base(source, base_path)`, `load_lml_file_with_imports(path) -> (Profile, composed files)`, `profile_from_lml_tree`, `lml_module_from_tree`, `LmlModule`, `LmlInstanceDecl`, `LmlError`, `LML_ARTIFACT_CHECKSUM` through the sealed parsanol `lml` artifact. The LML modules (`import "path"` + `override`, kaleidl/kaleidl-rs#87) resolve in the file and with-base loaders; `load_lml(source)` refuses imports. |
| LML serialization | HAVE | `profile_to_lml(profile)` and `Profile.to_lml()` over `kaleidl._native.profile_to_lml`, with an identical pure-Python fallback. |
| Compiled profile | HAVE | `COMPILED_PROFILE_SCHEMA` (`kaleidl-profile-compiled/1`), `profile_to_compiled(profile) -> str`, `load_profile_compiled(source) -> Profile`, `Profile.to_compiled()`. |
| Convention library | HAVE | `CONVENTIONS_SCHEMA` (`kaleidl-conventions/1`), `Convention` (`id`, `title`, `description`, `lml`, `yaml`), `conventions()` / `convention(id)` over embedded `python/kaleidl/conventions.json`; CLI `profile list` / `init`. |
| Profile | HAVE | `Profile(instances)` over `Instance(name, type, properties)` dataclasses; `style` property and the typed lookups + listings (`labeller`, `labeller_by_id`, `context`, `template`, `sequence`, `element`, `label`, `labeller_names`, `context_names`, `template_names`, `sequence_names`). |
| Core models | MISSING | No typed model classes; `Instance.properties` with `ref` / `refs` helpers. |
| ContentElement | HAVE | `Element(type, id, context, children, definition, number, target=None)` dataclass — `add_child`, depth-first `each`; `context` field with the `label_context` property alias; carries the explicit `number` and the optional cross-reference `target` id (kaleidl/kaleidl-rs#103). |
| Label | HAVE | `Label(value, reference, hierarchical, sequence_value, position, labeller_id, content_element)` + `global_value` alias; no runtime `element` backref (the Result carries the identity association). `Label.manifest()` is the explainable-labels record (see "Label manifest" below). |
| Engine | HAVE | `Engine(profile_or_resolver, labels=None).label(root)`; `relabel(path, subtree)` (the incremental relabel, both backends — see "Incremental relabel" below); `result` (Result), `labels` (id→Label dict), `resolved`; accepts a `Profile` or an existing `Resolver`. |
| Incremental relabel | HAVE | `Engine.relabel(path, subtree)` on both backends (the pure walk's port and the native `kaleidl._native.Session`); the result equals a full `label` of the edited tree, anchors included. |
| Result | HAVE | `add`, `__iter__`, `__len__`, `is_empty`, `label_for`, `local_for`, `global_for`, `labels_by_element_id` (`engine.result`); `manifest()` / `manifest_json()` (the label manifest, kaleidl/kaleidl-rs#85 — see "Label manifest" below). |
| Label manifest | HAVE | `Result.manifest()` / `manifest_json()`, `Label.manifest()`, `Result.anchors_by_element_id()` (both backends). |
| Resolver | HAVE | `profile`, `labeller_for_context`, `context_name`, `contexts_with_parent`, `contexts_named`, `sequence_value`, `descendant_labeller`, `ancestor_chain`, `instance_name_of`, `parent_labeller_name`, `lookup_sequence`; validates LabelStyle references and labeller contexts at construction. |
| Renderer + vocabulary | HAVE | `render`, `resolve_message`, `LABEL_VOCABULARY` — rhoella Fluent semantics (references, selectors, CLDR plural categories) and the `%target` placeholders (`%target`, `%target_assignment`, `%target_h`, `%target_parent`) resolved from the completed label map after the walk. |
| Sequences | HAVE | `value_for`, `Registry.defaults` / `.lookup`, `BUILTIN_SEQUENCE_SPECS` (34 built-ins: the 15 published, 15 amended, 4 national character sequences), `Formatters`. |
| Errors | HAVE | `KaleidlError` common base with `ParseError` / `ResolutionError` / `SequenceExhaustedError` / `LmlError`; unknown condition types raise. |
| Profile lint | HAVE | `lint(profile)` / `Profile.lint()` return the five findings with the same codes, severities, messages and ordering as the core's `kaleidl::lint` (pure Python, both backends); `Finding`; `diagnostic_for_finding(finding)` / `Finding.diagnostic`; `lint_diagnostics(profile \| findings)`; `diagnostics_sarif` / `lint_sarif`; `kaleidl lint [--format text\|json\|sarif] [--json] [--sarif]` and `python -m kaleidl lint` (kaleidl/kaleidl-py#103). |
| Diagnostics (Precono) | HAVE | `PRECONO_PROFILE` / `precono_profile()` / `precono_channels()` (schema 0.3.0, nine codes — four failure and five lint), `diagnostic_for(error)` / `KaleidlError.diagnostic`; classification derived from the fragment declarations; `ChannelLogger` / `NullHandler` / `channel_logger()` / `set_channel_handler` / `with_channel_handler` / `log`; profile loading emits on `kaleidl.profile`; an `unreachable_instance` diagnostic carries a Precono `fix` — see "Diagnostics (Precono)" below. |

**Counts:** HAVE 18, PARTIAL 0, MISSING 1.

## kaleidl-rs — `src/lib.rs` + `src/lml.rs` (+ `src/lint.rs`, `src/diagnostics.rs`)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | `load_profile(path)` dispatches `.yaml`/`.yml` (case-insensitive) via serde_yaml, everything else through the LML path; `load_yaml(source)` also public. Also `profile_to_compiled` / `load_profile_compiled` (`COMPILED_PROFILE_SCHEMA`, kaleidl/kaleidl-rs#86 — see "Compiled profile" below). |
| LML loading | HAVE | `load_lml`, `load_lml_file`, `load_lml_with_base(source, base_path)`, `load_lml_file_with_imports(path) -> Result<(Profile, Vec<String>)>`, `profile_from_lml_tree`, `LML_ARTIFACT`, `LML_ARTIFACT_CHECKSUM`, `LmlError` (`src/lml.rs`, re-exported from `src/lib.rs`). The LML modules (`import "path"` + `override`, kaleidl/kaleidl-rs#87) resolve in `load_lml_file` and `load_lml_with_base`; `load_lml(source)` refuses imports. |
| LML serialization | HAVE | `profile_to_lml(profile)` / `write_instance(instance)` (`src/lml.rs`) — the inverse of `load_lml`, property order preserved. |
| Compiled profile | HAVE | `COMPILED_PROFILE_SCHEMA`, `profile_to_compiled(&Profile) -> Result<Vec<u8>, Error>`, `load_profile_compiled(&[u8]) -> Result<Profile, Error>`; the wasm `compile_profile` / `compile_profile_with_imports` / `label_compiled` / `manifest_compiled`. |
| Convention library | PARTIAL | CLI `profile list [--conventions\|--flavors]` and `init` over embedded `src/conventions.json` (and `src/flavors.json`); no library accessor. |
| Profile | HAVE | `pub struct Profile { instances: Vec<Instance> }` with `labeller`, `labeller_by_id`, `context`, `template`, `sequence`, `style`, `element`, `label` and the four `*_names` listings; `Profile::lint()` (kaleidl/kaleidl-rs#101 — see "Profile lint" below). |
| Core models | MISSING | No typed model classes; `Instance { name, instance_type, properties }` with `ref_`, `refs`, `prop_str`, `pattern`, `condition`. |
| ContentElement | HAVE | `pub struct Element { etype, id, context, definition, number, target, children }` — `add_child`, `iter` (`DepthFirst`); field named `etype` for `type`, with the `label_context()` accessor; carries the explicit `number` and the optional cross-reference `target: Option<String>` (kaleidl/kaleidl-rs#103). |
| Label | HAVE | `value`, `reference`, `hierarchical`, `sequence_value`, `position`, `labeller_id`, `content_element`; identity association is in `Result`. `Label::manifest()` is the explainable-labels record (see "Label manifest" below). |
| Engine | HAVE | `Engine::new<R: IntoResolver>(profile_or_resolver, labels) -> Result<Self, Error>`, `label(&tree) -> Result<&mut Self, Error>`, `relabel(path, subtree) -> Result<&mut Self, Error>` and `checkpoint()` (the incremental relabel, kaleidl/kaleidl-rs#91), `result() -> &Result`, `resolved() -> &Resolver`, public `labels: HashMap<String, Label>`; accepts a `Profile` or an existing `Resolver`. |
| Incremental relabel | HAVE | `Engine::relabel(&mut self, path: &[usize], subtree: &Element)` / `checkpoint()`; `Session::label` / `relabel` / `result` / `tree`; CLI `relabel`. |
| Result | HAVE | `new`, `add`, `iter`, `len`, `is_empty`, `label_for`, `local_for`, `global_for`, `labels_by_element_id`; `manifest() -> serde_json::Value` / `manifest_json() -> String` (the label manifest, kaleidl/kaleidl-rs#85 — see "Label manifest" below). |
| Label manifest | HAVE | `Result::manifest()` / `manifest_json()`, `Label::manifest()`, `Result::anchors_by_element_id()`; the `manifest` bin and CLI `label --format manifest` / `manifest`. |
| Resolver | HAVE | `Resolver::new(profile)`, `context_name`, `contexts_with_parent`, `contexts_named`, `lookup_sequence`, `sequence_value`, `descendant_labeller`, `ancestor_chain`, `parent_labeller_name`, `profile`; `labeller_index_for_context` returns a profile index dereferenced via `labeller`; validates LabelStyle references and labeller contexts. |
| Renderer + vocabulary | HAVE | `render`, `resolve_message`, `Bindings`, `LABEL_VOCABULARY`, `label_vocabulary` — rhoella semantics and the `%target` placeholders (`%target`, `%target_assignment`, `%target_h`, `%target_parent`) resolved from the completed label map after the walk (`Engine::resolve_targets`). |
| Sequences | HAVE | `sequence_value`, `builtin_sequence`, `format_number`, `digits`, `condition_holds`; 34 built-ins. |
| Errors | HAVE | `Error` enum (`Parse` / `Resolution` / `SequenceExhausted` / `Other`) over `ParseError` / `ResolutionError` / `SequenceExhaustedError`; `LmlError` converts into `Error::Parse`. |
| Profile lint | HAVE | `kaleidl::lint(&Profile) -> Vec<Finding>`, `Profile::lint()`, `Finding` (`src/lint.rs`); `Finding::diagnostic()` / `diagnostic_for_finding`; `lint_diagnostics`, `lint_sarif`; the `lint` bin (`--format text\|json\|sarif`, `--sarif`) and the unified `kaleidl lint` (`--format text\|json`) — see "Profile lint" below. |
| Diagnostics (Precono) | HAVE | `precono_profile()` / `precono_channels()`, `diagnostic_for(&Error)` / `Error::diagnostic()`, `LmlError::diagnostic()`, `Finding::diagnostic()`; `ChannelLogger` / `ChannelHandler` / `NullHandler` / `channel_handler` / `set_channel_handler` / `clear_channel_handler` / `log`; `diagnostics_sarif(&[Diagnostic])` / `lint_sarif(&Profile)`; schema 0.3.0, nine codes, classification from the fragment declarations, the `unreachable_instance` fix and the `kaleidl.profile` channel — see "Diagnostics (Precono)" below. |

**Counts:** HAVE 17, PARTIAL 1, MISSING 1.

## kaleidl-ts — `src/index.ts` (+ `src/node.ts`, `src/node-loaders.ts`, `src/lml.ts`, `src/lint.ts`, `src/sarif.ts`)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | Node-entry `loadProfile(path)` (async) dispatches on the lowercased extension — `.yaml`/`.yml` → the YAML loader, anything else → LML via the sealed artifact; `loadProfileFile` (sync YAML), `loadLml`, `loadLmlFile`, `loadLmlWithBase` via `src/node-loaders.ts`; the core `loadProfile(text)` keeps text-level YAML parsing; `src/node.ts` wires the sealed rhoella-cldr tables (`useNodeCldrData(artifactsPath())`). Also `profileToCompiled` / `loadProfileCompiled` (`COMPILED_PROFILE_SCHEMA`, kaleidl/kaleidl-rs#86 — see "Compiled profile" below). |
| LML loading | HAVE | `profileFromLmlTree`, `lmlModuleFromTree`, `LmlModule`, `LML_ARTIFACT`, `LML_ARTIFACT_CHECKSUM` (`src/lml.ts`); `loadLml` / `loadLmlFile` / `loadLmlWithBase(source, basePath)` (async, wasm) via `src/node-loaders.ts`. The LML modules (`import "path"` + `override`, kaleidl/kaleidl-rs#87) resolve in `loadLmlFile` and `loadLmlWithBase`; `loadLml` / `profileFromLmlTree` refuse imports. |
| LML serialization | HAVE | `profileToLml` / `writeInstance` (`src/lml-writer.ts`, re-exported from `src/index.ts`) — the canonical LML writer. |
| Compiled profile | HAVE | `COMPILED_PROFILE_SCHEMA`, `profileToCompiled(profile) -> string`, `loadProfileCompiled(source) -> Profile`; `WasmCore#compileProfile`, and the compiled form accepted by `WasmCore#label` / `manifest` / `session`. |
| Convention library | PARTIAL | CLI `profile list [--conventions\|--flavors]` and `init` over generated `src/conventions-data.ts` (and `src/flavors-data.ts`); no library accessor. |
| Profile | HAVE | `Profile` class with `labeller`, `labellerById`, `context`, `template`, `sequence`, `style`, `element`, `label` and the four name getters; `instances`; `lint(profile)` + `Finding` (`src/lint.ts`, kaleidl/kaleidl-rs#101 — see "Profile lint" below). |
| Core models | MISSING | No typed model classes; `Instance` interface (`name`, `type`, `properties`) with `ref` / `refs` helpers. |
| ContentElement | HAVE | `Element` class (`type`, `id`, `context`, `children`, `definition`, `number`, `target`) — `addChild`, iterable (`Symbol.iterator`); constructor `labelContext` init and `labelContext` getter/setter alias; carries the explicit `number` and the optional cross-reference `target` id (kaleidl/kaleidl-rs#103). |
| Label | HAVE | `Label` interface: `value`, `reference`, `hierarchical`, `sequenceValue`, `position`, `labellerId`, `contentElement`. `labelManifest(label)` produces the explainable-labels record (see "Label manifest" below). |
| Engine | HAVE | `new Engine(profileOrResolver, labels?).label(tree) -> this`; `relabel(path, subtree) -> this` (the incremental relabel, kaleidl/kaleidl-rs#91); `result` getter (Result), `resolved`; public `labels: Map<string, Label>`; accepts a `Profile` or an existing `Resolver`. |
| Incremental relabel | HAVE | `Engine#relabel(path, subtree)`; `WasmCore#session(profile, tree, labels)` → `WasmSession#relabel(path, subtree)` (`#result()`, `#document`). |
| Result | HAVE | `add`, iterator, `size`, `length`, `isEmpty`, `labelFor`, `localFor`, `globalFor`, `labelsByElementId`; `manifest()` / `manifestJson()` (the label manifest, kaleidl/kaleidl-rs#85 — see "Label manifest" below). |
| Label manifest | HAVE | `Result.manifest()` / `manifestJson()`, `labelManifest(label)`, `Result#anchorsByElementId()`; `WasmCore#manifest` / `#manifestJson`. |
| Resolver | HAVE | `profile`, `labellerForContext`, `contextName`, `contextsWithParent`, `contextsNamed`, `sequenceValue`, `descendantLabeller`, `ancestorChain`, `instanceNameOf`, `parentLabellerName`, `lookupSequence`; validates LabelStyle references and labeller contexts. |
| Renderer + vocabulary | HAVE | `render`, `resolveMessage`, `ref` / `refs`, `LABEL_VOCABULARY` — rhoella semantics and the `%target` placeholders (`%target`, `%target_assignment`, `%target_h`, `%target_parent`) resolved from the completed label map after the walk (`Engine#resolveTargets`). |
| Sequences | HAVE | `lookupSequence`, `valueFor`, `DEFAULT_SEQUENCES`, `BUILTIN_SEQUENCE_SPECS` (34), `Formatters`, `SequenceLookup`. |
| Errors | HAVE | `KaleidlError` common base with `ParseError` / `ResolutionError` / `SequenceExhaustedError`; profile-shape failures throw `ParseError`; unknown condition types raise. |
| Profile lint | HAVE | `lint(profile)` + `Finding` (`src/lint.ts`, re-exported from `src/index.ts`); `diagnosticForFinding` / `lintDiagnostics`; `lintSarif` (`kaleidl/sarif`); `kaleidl lint [--format text\|json\|sarif]` (`--json`, `--sarif`); the language server exposes the Precono fix as a quick-fix code action. |
| Diagnostics (Precono) | HAVE | `PRECONO_PROFILE` / `preconoProfile()` / `preconoChannels()`, `PRECONO_SCHEMA_VERSION` (`0.3.0`), `diagnosticFor(error)` / `Error#diagnostic`; classification from the fragment declarations; `ChannelLogger` / `NullHandler` / `channelLogger()` / `channelHandler()` / `setChannelHandler` / `withChannelHandler` / `log` / `logProfileLoaded`; profile loading emits on `kaleidl.profile`; `diagnosticsSarif` / `lintSarif` in the ESM-only `kaleidl/sarif` subpath — see "Diagnostics (Precono)" below. |

**Counts:** HAVE 17, PARTIAL 1, MISSING 1.

## kaleidl-ruby — the native runtime gem

kaleidl-ruby 0.1.40+ is the magnus extension over the Rust core; its
public surface is the runtime contract, not the gem's full model API:
`Kaleidl.load_profile` / `load_yaml` / `load_lml` return a
`Kaleidl::Profile` (`instances` of typed `Kaleidl::Instance` records —
`name`, `type`, `properties`, `ref(key)` / `refs(key)` — with `style`,
the `labeller` / `labeller_by_id` / `context` / `template` / `sequence` /
`element` / `label` lookups and the four `*_names` listings), built
directly by the native tier (`Kaleidl::Native.load_*`), as is
`Kaleidl::Native::Engine.label`'s per-element `Kaleidl::Label` structs
(`value`, `reference`, `hierarchical`, `sequence_value`, `position`,
`labeller_id`, with `global_value` as the alias of `reference`);
`Kaleidl::Engine.new(profile, labels = {}, context: nil).label(tree)`
returns `self` and exposes `labels_by_element_id` (alias `labels`) of
`Kaleidl::Label` structs; `Kaleidl::ContentElement`
is the typed content tree (`id`, `type`, `context` — alias
`label_context`, `definition`, `number`, `target`, `children`;
`add_child`, `Enumerable`); `Kaleidl.sequence_value` / `lookup_sequence`
expose the sequence registry. Every operation runs against a
`Kaleidl::Context` (`Kaleidl.context` is the calling Ractor's default;
`register_sequence` / `load_profile` / `load_yaml` / `load_lml` /
`profile_to_lml` / `sequence_value` / `engine`), and accepts `context:`.

At 0.1.40+ the native runtime raises the typed `Kaleidl::Error` /
`ParseError` / `ResolutionError` / `SequenceExhaustedError` hierarchy
mapped from the core's `Error` enum (0.1.28), carries
`Kaleidl::Profile#to_lml` (with `Kaleidl::Native.profile_to_lml`) and the
`Kaleidl::Label#global_value` alias of `reference` (0.1.28), and ships:

- the LML modules (`import "path"` + `override`, kaleidl/kaleidl-rs#87)
  through the file loader: `Kaleidl.load_profile(path)` resolves the
  imports relative to the importing file's directory, while
  `Kaleidl.load_lml(source)` — a source string with no base path —
  refuses them (there is no `load_lml_with_base` in the native API);
- the cross-references (`ContentElement#target` and the `%target`
  placeholders, kaleidl/kaleidl-rs#103);
- the incremental relabel — `Kaleidl::Engine#relabel(path, subtree)` over
  `Kaleidl::Native::Session` (`new(profile, tree, labels)`, `#relabel`,
  `#labels_by_element_id`) (kaleidl/kaleidl-rs#91);
- the profile lint — `Kaleidl.lint(profile)` / `Profile#lint` (the
  findings as Hashes: `code`, `severity`, `instance`, `message`, most
  severe first), `Kaleidl.lint_diagnostics(profile)` (the same findings
  as `Precono::Diagnostic` values) and `kaleidl lint [--format
  text|json] [--sarif] PROFILE...` (kaleidl/kaleidl-rs#101;
  `--sarif` emits SARIF 2.1.0 through `Precono.to_sarif`, see
  "Profile lint" below);
- the compiled-profile cache — `Profile#to_compiled`,
  `Kaleidl.profile_to_compiled(profile)`,
  `Kaleidl.load_profile_compiled(source)`, `kaleidl compile PROFILE
  [OUT]` and `kaleidl label --compiled PROFILE DOCUMENT`
  (kaleidl/kaleidl-rs#86);
- the label manifest through the CLI — `kaleidl label --format manifest`
  (kaleidl/kaleidl-rs#85; `anchor` since #136). The `Kaleidl::Engine`
  exposes the `labels_by_element_id` and `anchors_by_element_id` maps,
  not a `manifest` method — the one library-API difference against the
  pure-Ruby reference's `Result#manifest` / `Engine#manifest`;
- the convention profile library — `Kaleidl::Conventions` (`SCHEMA`,
  `Convention`, `all`, `ids`, `find`) over `lib/kaleidl/conventions.json`;
- the Metanorma flavor profile library — `Kaleidl::Flavors` (`SCHEMA`,
  `Flavor`, `all`, `ids`, `find`) over `lib/kaleidl/flavors.json`,
  backing `kaleidl profile list --flavors` and `kaleidl init --flavor`
  (kaleidl/kaleidl-ruby#159);
- the Precono diagnostics contract (kaleidl/kaleidl#114; Precono 0.1.2
  classification, fixes and SARIF in kaleidl/kaleidl-ruby#143) — see
  "Diagnostics (Precono)" below;
- the CLI (`label`, `verify`, `compile`, `to-lml`, `validate`, `lint`,
  `diff`, `lint-document`, `profile list`, `init`, `version`, `help`)
  and the Asciidoctor adapter
  (`lib/kaleidl/asciidoctor_numbering.rb`: `KaleidlAsciidoctor.registry(profile)`
  / `KaleidlAsciidoctor.register!`).

## Profile lint (kaleidl/kaleidl-rs#101)

Computed from the profile alone: instances no path from the style
reaches (`unreachable_instance`), contexts no labeller labels in
(`context_without_labeller`), labellers without a template
(`labeller_without_template`, an error), duplicate labeller ids
(`duplicate_labeller_id`) and sequences shadowing a built-in
(`sequence_shadows_builtin`), most severe first. All five runtimes
carry the lint with the same codes, severities, messages and ordering;
an `unreachable_instance` diagnostic carries a Precono safe-deletion fix
(see "Diagnostics (Precono)" below).

| Runtime | Surface |
| --- | --- |
| kaleidl-rs | `kaleidl::lint(&Profile) -> Vec<Finding>`, `Profile::lint()`, `Finding` (`src/lint.rs`); `Finding::diagnostic()` / `diagnostic_for_finding`, `lint_diagnostics`, `lint_sarif`; the `lint` bin (`--format text\|json\|sarif`, `--sarif`) and the unified `kaleidl lint [--format text\|json]`. |
| kaleidl-ruby | `Kaleidl.lint(profile)` / `Profile#lint` (Array of `{code, severity, instance, message}` Hashes), `Kaleidl.lint_diagnostics(profile)` (`Precono::Diagnostic` values), `kaleidl lint [--format text\|json] [--sarif] PROFILE...`. |
| kaleidl-ts | `lint(profile)` and `Finding` (`src/lint.ts`, exported from `src/index.ts`); `diagnosticForFinding` / `lintDiagnostics`; `lintSarif` (`kaleidl/sarif`); `kaleidl lint [--format text\|json\|sarif]` (`--json`, `--sarif`); the language server maps the Precono fix to a quick-fix code action. |
| kaleidl-py | `lint(profile)` / `Profile.lint()` (pure Python on both backends), `Finding`, `diagnostic_for_finding` / `Finding.diagnostic`, `lint_diagnostics`, `diagnostics_sarif` / `lint_sarif`; `kaleidl lint [--format text\|json\|sarif]` (`--json`, `--sarif`). |
| kaleidl (pure) | `Kaleidl.lint(profile)` / `Profile#lint` (Array of `{code, severity, instance, message}` Hashes), `Kaleidl.lint_diagnostics(profile)` / `Kaleidl.diagnostic_for_finding(finding)` (`Precono::Diagnostic` values), SARIF through `Precono.to_sarif(Kaleidl.lint_diagnostics(profile))`; `kaleidl lint [--format text\|json\|sarif] [--sarif] PROFILE...`. |

## Anchors, document lint and error-tolerant labeling (kaleidl/kaleidl-rs#136)

The three engine features at the conformance core (kaleidl/kaleidl-rs#136;
vectors and the runner modes: kaleidl/kaleidl-testsuite#123) are carried
by every runtime in the wave. The contract for all three is in
[`RUNTIME-CONTRACT.md`](../RUNTIME-CONTRACT.md) ("Anchors", "Document
lint", "Error-tolerant labeling").

| Feature | kaleidl-rs | kaleidl-py | kaleidl-ts | kaleidl-ruby (native) | kaleidl (pure) |
| --- | --- | --- | --- | --- | --- |
| **Anchors**: labeller `anchor` property, `Label.anchor`, `anchors_by_element_id`, manifest `anchor` (`null` when absent), relabel recomputes | `Labeller` `anchor` property; `Label.anchor`; `Result::anchors_by_element_id() -> &HashMap<String, String>`; `Label::manifest()` / `Result::manifest()` `"anchor"`; `relabel` recomputes; `kaleidl diff` compares anchors | `Label.anchor`; `Result.anchors_by_element_id()`; `Label.manifest()` `"anchor"`; `relabel` recomputes; CLI `diff` | `Label.anchor`; `Result#anchorsByElementId()`; `labelManifest(label)` `anchor`; `Engine#relabel` recomputes; CLI `diff` | `Kaleidl::Label#anchor`; `Engine#anchors_by_element_id` (and `Session#anchors_by_element_id`); manifest CLI `--format manifest` `anchor`; `Engine#relabel` recomputes; CLI `diff` | `Kaleidl::Label#anchor`; `Runtime::Result#anchors_by_element_id`; manifest mapping `anchor`; `Engine#relabel` recomputes; CLI `diff` compares anchors and `label --format manifest` carries `anchor` |
| **Document lint**: profile-free `lint_document` → findings (`code`, `severity`, `element`, `message`) in pre-order, fixed per-element order, Precono mapping (`KALEIDL_MISSING_ELEMENT_ID`, `KALEIDL_DUPLICATE_ELEMENT_ID`, `KALEIDL_SELF_TARGET`, `KALEIDL_DANGLING_TARGET`; `kaleidl.element` extension), SARIF | `lint_document(&Element) -> Vec<DocumentFinding>`; `DocumentFinding { code, severity, element, message }` + `to_json()`; `document_lint_diagnostics(&[DocumentFinding])`; `diagnostics_sarif`; CLI `kaleidl lint-document [--format text\|json\|sarif]` | `lint_document(tree) -> list[DocumentFinding]`; `DocumentFinding.to_dict()`; `diagnostic_for_document_finding` / `document_lint_diagnostics`; `diagnostics_sarif`; CLI `kaleidl lint-document [--format text\|json\|sarif]` | `lintDocument(element) -> DocumentFinding[]`; `diagnosticForDocumentFinding` / `documentLintDiagnostics`; `diagnosticsSarif`; CLI `kaleidl lint-document [--format text\|json\|sarif]` | `Kaleidl.lint_document(tree)` → `Kaleidl::DocumentFinding` values; `Kaleidl.document_lint_diagnostics(findings)` / `Diagnostics.document_lint_diagnostics`; SARIF through `Precono.to_sarif`; CLI `kaleidl lint-document [--format text\|json\|sarif]` | `Kaleidl.lint_document(tree)` → `Kaleidl::DocumentFinding` values; `Kaleidl.document_lint_diagnostics(findings)` / `Kaleidl.diagnostic_for_document_finding(finding)`; SARIF through `Precono.to_sarif`; CLI `kaleidl lint-document [--format text\|json\|sarif]` |
| **Error-tolerant labeling**: `label_report` returning `{ result, errors }` (errors in document order, failing elements omitted, clean run equals `label`) and the `LabelError` Precono mapping | `Engine::label_report(&Element) -> LabelReport`; `LabelReport { result, errors }`; `LabelError { element, code, message }` + `to_json()` / `diagnostic()`; CLI: none (library API) | `Engine.label_report(tree) -> LabelReport`; `LabelReport(result, errors)`; `LabelError` (`element`, `code`, `message`) + `to_dict()` / `diagnostic()`; `diagnostic_for_label_error`; CLI: none | `Engine#labelReport(tree) -> LabelReport` (`{ result, errors }`); `LabelError` (`element`, `code`, `message`); `labelErrorDiagnostic` / `labelErrorDiagnostics`; CLI: none | `Kaleidl::Engine#label_report(tree) -> Kaleidl::LabelReport` (`result`, `errors`, `labels_by_element_id`, `anchors_by_element_id`, `diagnostics`); `Kaleidl::LabelError`; `Kaleidl.label_error_diagnostic` / `Kaleidl.label_error_diagnostics`; `Kaleidl::Native::Engine.label_report(profile, tree, labels)`; CLI: none | `Runtime::Engine#label_report(root) -> Kaleidl::Runtime::LabelReport` (`result`, `errors`, `labels_by_element_id`, `anchors_by_element_id`); `LabelError` (`element`, `code`, `message`) + `diagnostic`; `Kaleidl.diagnostic_for_label_error`; CLI: none (library API) |

All five runtimes carry the optional labeller `anchor` property through
their LML/YAML loaders, `to_lml` and compiled-profile forms (the
`check_realization` contract treats it like any other property), and
the four new Precono codes plus the `kaleidl.element` extension
(string, public, on `Diagnostic`) in their `kaleidl` profile fragments.

The testsuite's `anchors-tree`, `document-lint-tree` and
`label-report-tree` vectors pin the three features; the conformance kit
checks them for every built-in runtime (kaleidl/kaleidl-testsuite#123,
#132).

## Diagnostics (Precono) (kaleidl/kaleidl#114)

The diagnostic contract follows Precono (Precono P4; schema 0.3.0 since
Precono 0.1.2 — kaleidl/kaleidl-rs#127, kaleidl/kaleidl-py#103,
kaleidl/kaleidl-ts#107, kaleidl/kaleidl-ruby#143, kaleidl/kaleidl#118):
diagnostics are `Precono::Diagnostic` values with stable `KALEIDL_*`
codes declared by each runtime's `kaleidl` profile fragment, telemetry
flows through the declared `kaleidl.profile` channel, and SARIF 2.1.0
is projected through the SDK's `to_sarif`. All five runtimes carry the
contract.

Every fragment declares the three extensions `kaleidl.instance` (public,
on a diagnostic), `kaleidl.path` (internal, on a diagnostic or log
event) and `kaleidl.element` (public, on a diagnostic — a document-lint
finding's element id), and the `kaleidl.profile` channel (internal).
Since Precono
0.1.2 every diagnostic and log event carries a `classification` derived
from those declarations — a message naming the profile path or
travelling on `kaleidl.profile` is internal, everything else public
(the two Ruby lines mark every diagnostic `internal`) — and an
`unreachable_instance` lint finding carries a Precono `fix`: a `safe`
deletion of the instance, anchored on an abstract `Location` whose
`symbol` names the instance and with no replacement text; the other four
lint findings need a human choice and carry no fix. The default handler
is a no-op — the libraries print nothing unless a host installs one.

| Runtime | Fragment and provider API | Codes | Channel and diagnostics | SARIF |
| --- | --- | --- | --- | --- |
| kaleidl-rs | `src/diagnostics.rs`; `precono_profile()` / `precono_channels()` | thirteen — `KALEIDL_ERROR`, `KALEIDL_PARSE_ERROR`, `KALEIDL_RESOLUTION_ERROR`, `KALEIDL_SEQUENCE_EXHAUSTED`, the five lint codes and the four document-lint codes | channel `kaleidl.profile` (info, internal); `ChannelLogger`, `ChannelHandler` / `NullHandler`, `channel_handler` / `set_channel_handler` / `clear_channel_handler`, `log`; `diagnostic_for(&Error)` / `Error::diagnostic()`, `LmlError::diagnostic()`, `diagnostic_for_finding` / `Finding::diagnostic()`, `lint_diagnostics`; profile loading emits on `kaleidl.profile` | `diagnostics_sarif(&[Diagnostic])`, `lint_sarif(&Profile)`; the `lint` bin `--sarif` / `--format sarif` |
| kaleidl-py | `python/kaleidl/__init__.py`; `PRECONO_PROFILE` / `precono_profile()` / `precono_channels()` | thirteen — the four failure codes, the five lint codes and the four document-lint codes | channel `kaleidl.profile` (debug, internal); `ChannelLogger`, `NullHandler`, `channel_logger()`, `set_channel_handler` / `with_channel_handler`, `log`; `diagnostic_for(error)` / `KaleidlError.diagnostic`, `diagnostic_for_finding(finding)` / `Finding.diagnostic`, `lint_diagnostics`; `load_profile` emits on `kaleidl.profile` | `diagnostics_sarif`, `lint_sarif`; CLI `kaleidl lint --sarif` / `--format sarif` |
| kaleidl-ts | `src/index.ts`; `PRECONO_PROFILE` / `preconoProfile()` / `preconoChannels()`, `PRECONO_SCHEMA_VERSION`, `PRECONO_PROFILE_CHANNEL` | thirteen — the four failure codes, the five lint codes and the four document-lint codes | channel `kaleidl.profile` (info, internal); `ChannelLogger`, `NullHandler`, `channelLogger()`, `channelHandler()` / `setChannelHandler` / `withChannelHandler`, `log`, `logProfileLoaded`; `diagnosticFor(error)` / `Error#diagnostic`, `diagnosticForFinding(finding)` / `lintDiagnostics`; loading emits on `kaleidl.profile` | `diagnosticsSarif` / `lintSarif` from the ESM-only `kaleidl/sarif` subpath (`src/sarif.ts`); CLI `kaleidl lint --sarif` / `--format sarif`; the language server maps the fix to a quick-fix code action |
| kaleidl-ruby (native) | `lib/kaleidl/diagnostics/profile.json`; `Kaleidl.precono_profile` / `Kaleidl.precono_channels`; `Kaleidl::Diagnostics.profile` / `.channels` | sixteen — the four failure codes, the five lint codes, the four document-lint codes, `KALEIDL_NO_PROFILE_ATTRIBUTE` (Asciidoctor), `KALEIDL_PROFILE_INVALID`, `KALEIDL_CLI_ERROR` | channel `kaleidl.profile` (info, internal); `Kaleidl::Diagnostics` — per-Ractor diagnostic sink (default `StderrHandler`, `handler=` / `with_handler`), channel handler (default `NullHandler`, `channel_handler=` / `with_channel_handler`), `diagnostic` / `emit` / `warn` / `lint_diagnostics` / `log`; `Kaleidl.lint_diagnostics(profile)` returns one diagnostic per lint finding; CLI and Asciidoctor warnings are `Precono::Diagnostic` values; profile loading emits telemetry on `kaleidl.profile` | `Precono.to_sarif` over `Kaleidl.lint_diagnostics(profile)`; CLI `kaleidl lint --sarif` |
| kaleidl (pure) | `lib/kaleidl/precono.rb`; `Kaleidl.precono_profile` / `Kaleidl.precono_channels`, `PRECONO_PROFILE` / `PRECONO_CHANNELS` | thirteen — the four failure codes, the five lint codes and the four document-lint codes | channel `kaleidl.profile` (debug, internal); `Kaleidl::Error#diagnostic` / `Kaleidl.diagnostic_for(error)`, `Kaleidl.diagnostic_for_finding(finding)` / `Kaleidl.lint_diagnostics(profile)`; per-Ractor `Kaleidl.channel_logger` emitting `Precono::LogEvent` values to the installed handler (default `Kaleidl::NullHandler`), `Kaleidl.channel_handler=` / `Kaleidl.channel_handler` / `Kaleidl.log`; profile loading logs on `kaleidl.profile` | `Precono.to_sarif(Kaleidl.lint_diagnostics(profile))` (the SDK directly, no wrapper); CLI `kaleidl lint --sarif` / `--format sarif` |

## Command line

Every runtime — the pure-Ruby reference included since
kaleidl/kaleidl#128 — ships a `kaleidl` command line over its public
API:

| Runtime | Entry point | Subcommands |
| --- | --- | --- |
| kaleidl-rs | unified `kaleidl` bin (`src/bin/kaleidl.rs`, kaleidl/kaleidl-rs#130; flavor flags kaleidl/kaleidl-rs#150) | `label` (json/text/manifest, `--catalog`, `--compiled`), `verify`, `compile`, `to-lml`, `validate`, `lint` (text/json), `manifest`, `relabel`, `diff` (text/json), `lint-document` (text/json/sarif), `profile list [--conventions\|--flavors]` (text/json), `init <convention>` / `init --flavor <id>` (lml/yaml, `--out`), `version`, `help`; the standalone `lint` bin adds `--sarif` / `--format sarif` |
| kaleidl-ts | `kaleidl` npm bin (`dist/cli.js`, `src/cli.ts` → `src/cli-core.ts`, kaleidl/kaleidl-ts#109; flavor flags kaleidl/kaleidl-ts#140) | `label`, `verify`, `compile`, `to-lml`, `validate`, `lint` (text/json/sarif, `--json`, `--sarif`), `diff` (text/json), `lint-document` (text/json/sarif), `profile list [--conventions\|--flavors]` (text/json), `init <convention>` / `init --flavor <id>` (lml/yaml, `--out`), `lsp [--stdio]`, `mcp` (stdio JSON-RPC), `version`, `help` |
| kaleidl-py | console script `kaleidl` (`kaleidl.cli:main`) and `python -m kaleidl` (kaleidl/kaleidl-py#104; flavor flags kaleidl/kaleidl-py#121) | `label`, `verify`, `compile`, `to-lml`, `validate`, `lint` (text/json/sarif, `--json`, `--sarif`), `diff` (text/json), `lint-document` (text/json/sarif), `profile list [--conventions\|--flavors]` (text/json), `init <convention>` / `init --flavor <id>` (lml/yaml, `--out`), `version`, `help` |
| kaleidl-ruby (native) | `exe/kaleidl` (`Kaleidl::CLI`; flavor flags kaleidl/kaleidl-ruby#159) | `label` (json/text/manifest, `--catalog`, `--compiled`), `verify`, `compile`, `to-lml`, `validate`, `lint` (text/json, `--sarif`), `diff` (text/json), `lint-document` (text/json/sarif), `profile list [--conventions\|--flavors]` (text/json), `init <convention>` / `init --flavor <id>` (lml/yaml, `--out`), `version`, `help` |
| kaleidl (pure) | `exe/kaleidl` (`Kaleidl::CLI`; the gemspec ships the executable, kaleidl/kaleidl#128) | `label` (json/text/manifest, `--catalog`, `--compiled`), `verify` (`--labels`, `--catalog`, `--format text\|json`, `--compiled`), `compile`, `to-lml`, `validate`, `lint` (text/json/sarif, `--sarif`), `diff` (text/json), `lint-document` (text/json/sarif), `profile list` (text/json; the convention catalogue only), `init <convention>` (lml/yaml, `--out`), `version`, `help` |

The manifest is available through `label --format manifest` on each of
those command lines, and on kaleidl-rs also as the `manifest` subcommand.
`profile list` defaults to the convention catalogue; `--conventions` and
`--flavors` are mutually exclusive, and `init` takes either a convention
argument or `--flavor <id>`, not both. The pure-Ruby command line carries
the convention library only (`profile list [--json]` /
`init <convention>`); the Metanorma flavor catalogue is on the rs, py,
ts and ruby command lines.

## Conventions, integrations and distribution (wave 2026-12-31)

- **Pure-Ruby parity closure** (kaleidl/kaleidl#128): the pure-Ruby
  reference gains the `kaleidl` command line (above), the label manifest
  (`Result#manifest` / `Label#manifest`), the incremental relabel
  (`Engine#relabel`), the compiled-profile cache and the convention
  library; those surfaces moved from "Beyond the reference" into the
  matrices above.
- **Convention profile library** (kaleidl/kaleidl-testsuite#121;
  pure-Ruby CLI and `Kaleidl::Conventions` in kaleidl/kaleidl#128):
  seven vector-tested profiles — IETF RFC, IEEE-SA, legal, patents,
  academic, book, Markdown documentation — in `vectors/profiles/` with
  trees and expected maps under `vectors/.../conventions/`, and the
  machine-readable catalogue `data/conventions.json`
  (`kaleidl-conventions/1`, ids `ietf-rfc`, `ieee-sa`, `legal`,
  `patents`, `academic`, `book`, `markdown-docs`). Every runtime exposes
  `profile list [--json]` and `init <convention> [--format lml|yaml]
  [--out FILE]` (rs, py, ts and native Ruby add `--conventions` /
  `--flavors` to `profile list`, defaulting to the conventions):
  pure `Kaleidl::Conventions` over `lib/kaleidl/conventions.json` (with
  its `kaleidl` CLI), rs's embedded `src/conventions.json`, ts's
  generated `src/conventions-data.ts` via
  `scripts/sync-conventions.mjs`, py's `conventions()` / `convention(id)`
  over `python/kaleidl/conventions.json`, and native Ruby's
  `Kaleidl::Conventions` over `lib/kaleidl/conventions.json`.
- **Metanorma flavor profile catalogue and CLIs**
  (kaleidl/kaleidl-testsuite#133; kaleidl/kaleidl-rs#150,
  kaleidl/kaleidl-py#121, kaleidl/kaleidl-ts#140,
  kaleidl/kaleidl-ruby#159): the 36 real Metanorma flavor profiles of
  `docs/flavors.md` in the machine-readable catalogue `data/flavors.json`
  (schema `kaleidl-flavors/1`, generated by
  `tools/build_flavors_json.py` from `vectors/profiles/` and the
  provenance table, checked in CI with `--check`), each entry carrying
  `id`, `title`, `description`, `upstream`, `home` and the vendored `lml`
  and `yaml` sources. The four port command lines expose
  `profile list --flavors [--json]` (one `<id><TAB><title><TAB>
  <description>` line per flavor in catalogue id order; `--conventions`
  and `--flavors` are mutually exclusive) and
  `init --flavor <id> [--format lml|yaml] [--out FILE]` (an unknown id
  exits 2 naming the valid ids; `init` takes a convention argument or
  `--flavor`, not both). rs embeds `src/flavors.json`; ts generates
  `src/flavors-data.ts` via `scripts/sync-flavors.mjs` (checked in
  `npm run build`); py exposes `flavors()` / `flavor(id)` and
  `Flavor` records over `python/kaleidl/flavors.json`; native Ruby
  exposes `Kaleidl::Flavors` (`SCHEMA`, `Flavor`, `all`, `ids`, `find`)
  over `lib/kaleidl/flavors.json`. The pure-Ruby reference does not carry
  the flavor catalogue (see "Beyond the reference").
- **Precono document-lint contract** (kaleidl/kaleidl-rs#136): all five
  runtimes add the four `KALEIDL_*` document-lint codes and the
  `kaleidl.element` extension described above.
- **Conformance kit** (kaleidl/kaleidl-testsuite#122, #132, #148):
  `tools/conformance.py` (result schema `kaleidl-conformance/1`), the
  deterministic SVG badge (`tools/badge.py`) and `docs/conformance-kit.md`;
  the kit checks the whole vector suite — all 71 expected artifacts at
  v0.1.12 (66 expected labels maps: the 20 golden, 7 convention and 36
  flavor runs, collection, modules and anchors; plus the two manifests,
  the anchors map, the document-lint findings and the label report) —
  against the six built-in runtimes (`rs`, `py`, `ts`, `ruby`, `pure`,
  `wasm`) or an independent implementer's runner (`--runner-command`;
  exit 3 for a mode the runner does not support records the vector under
  `skipped`). The `rs` adapter drives the core's `gen_vectors` and
  `manifest` bins, the `kaleidl lint-document` CLI and the
  `tools/core_probe.py` probe for `label_report`; each port runs its
  `tools/runners/` runner. Every runner implements `--manifest` (with
  the `anchor` member), `--lint-document` and `--label-report`; all six
  built-in runtimes check all 71 artifacts — the wasm runner through
  the package's `lint_document_json` and `label_report_json` exports
  (kaleidl/kaleidl-rs#148) and, for the LML-module vector, its
  `compile_profile_with_imports` export over the module directory's
  `.lml` files as an in-memory map (kaleidl/kaleidl-rs#154) — with no
  skips. The conformance-kit workflow runs the self-test and all
  six runtimes; the py and ruby jobs build each port's extension first.
- **Dynamic full-suite parity tests** (kaleidl/kaleidl-rs#149,
  kaleidl/kaleidl-py#120, kaleidl/kaleidl-ts#139,
  kaleidl/kaleidl-ruby#158): the four port suites discover every
  expected labels map under `vectors/expected/**/*-labels*.json`
  instead of a hardcoded list — `tests/golden_parity.rs` (rs),
  `tests/test_golden.py` (py, both native and `KALEIDL_PURE=1`
  backends), `test/golden.test.ts` (ts) and
  `spec/golden_parity_spec.rb` (native Ruby) — resolving each map's
  profile, document and optional catalog with the conformance kit's
  path rules (`tools/conformance.py::_heuristic_metadata` plus the
  registered golden sets), and exercise all 66 expected labels maps of
  v0.1.12 (the golden sets, the seven conventions, the 36 Metanorma
  flavors, collection, modules and anchors). A new vector tranche is
  exercised with no test-list edit.
- **Flavor-corpus differential fuzzing**
  (kaleidl/kaleidl-testsuite#134): `tools/fuzz.sh --flavors` swaps the
  synthetic generator for `tools/gen_flavor_fuzz_case.py`: seed N takes
  Metanorma flavor `(N - 1) % 36`, so 36 consecutive seeds sweep the
  whole corpus, and builds a seeded content tree over that profile's
  declared contexts and labellers (clauses, subclauses, annexes with
  annex clauses and subclauses, notes and examples in single and
  repeated groups, figures and subfigures, tables, formulas and lists).
  The case carries the flavor's `profile.yaml` and `profile.lml`
  byte-for-byte plus `flavor.txt`; the runtime rows, normalization and
  pairwise diff are the fuzzer's own. It combines with
  `--explicit-numbers`, `--manifest` and `--relabel` (not
  `--amended-sequences`, `--catalog-messages` or `--modules`), saves
  divergences under `fuzz-failures/<seed>/` with the flavor id and
  profile files, and adds `modes.flavors` to the `--report` JSON; the
  nightly fuzz workflow runs a 36-case flavor sweep.
- **Integrations** (kaleidl/kaleidl-ts#124, #125, #126, #127): the
  standalone `kaleidl lsp` server (also the `./lsp` export and the VS Code
  extension's engine), the `editors/tree-sitter-lml` grammar, the
  ESM-only `kaleidl/remark` Markdown plugin, the composite GitHub Action
  `actions/verify`, `.pre-commit-hooks.yaml`, the stdio MCP server
  `kaleidl mcp` (six read-only tools), and the Cloudflare Worker API
  source in `worker/` with `openapi.json` (not deployed; hosted at the
  owner's discretion).
- **C ABI and language bindings** (kaleidl/kaleidl-rs#138): the
  standalone `c-abi/` crate (`kaleidl_version`, `kaleidl_call`,
  `kaleidl_free`; JSON request/response envelope; ops `label`,
  `manifest`, `verify`, `lint`, `validate`, `compile`, `to_lml`,
  `sequences`, `lint_document`, `label_report`), `include/kaleidl.h`,
  Java (FFM) / Go (cgo) / .NET (P/Invoke) bindings under `bindings/`, and
  a `wasm32-wasip1` build of the CLI.
- **Downstream example** (kaleidl/kaleidl-ruby#151):
  `examples/metanorma_style/` numbers a Metanorma-flavoured AsciiDoc
  standard through the Asciidoctor adapter.

## Beyond the reference

The pure-Ruby reference (kaleidl 0.1.31+) is the baseline of the matrix
above. With the parity closure of kaleidl/kaleidl#128 it carries every
audited API surface itself — the label manifest, the incremental relabel,
the compiled profile, the convention library, document lint and
error-tolerant labeling — and ships a `kaleidl` command line; those
surfaces are audited in the matrices above. The subsections below are
the surfaces that remain beyond the pure-Ruby reference, held to the
core by the conformance contract (`RUNTIME-CONTRACT.md`) and the
testsuite runners.

### Metanorma flavor profile catalogue (kaleidl/kaleidl-testsuite#133)

The 36 real Metanorma flavor profiles of `docs/flavors.md`, exposed by
`data/flavors.json` (schema `kaleidl-flavors/1`): the four port CLIs
carry `profile list --flavors [--json]` and `init --flavor <id>
[--format lml|yaml] [--out FILE]` (rs embeds `src/flavors.json`; ts
generates `src/flavors-data.ts` via `scripts/sync-flavors.mjs`; py
`flavors()` / `flavor(id)` and `Flavor` records over
`python/kaleidl/flavors.json`; native Ruby `Kaleidl::Flavors` over
`lib/kaleidl/flavors.json`). The pure-Ruby reference carries the
convention library only (`profile list [--json]` / `init <convention>`).

### Wasm core (kaleidl-rs `wasm/`)

The core compiled to WebAssembly (`kaleidl-wasm-pkg`, shipped as the
`kaleidl/wasm` export of kaleidl-ts and loaded by the site playground)
exposes the core's JSON-in / JSON-out surface: `label(profile,
documentJson, labelsJson)`, `manifest(...)`, `profile_to_lml(profile)`,
the compiled-profile calls `compile_profile` / `label_compiled` /
`manifest_compiled` and `compile_profile_with_imports(profileSource,
basePath, filesJson)` — the compiled envelope of an LML module whose
`import "path"` directives resolve from the in-memory files map
(kaleidl/kaleidl-rs#154; the profile-taking entry points accept the
compiled envelope beside the LML and YAML sources); the in-memory CLDR
loader (`load_cldr_data_text` / `set_cldr_artifact`,
kaleidl/kaleidl-rs#102), the document lint and error-tolerant labeling
calls `lint_document_json(documentJson)` and `label_report_json(
profileText, documentJson, labelsJson)` (kaleidl/kaleidl-rs#148), and the
stateful `Session` — `new Session(compiled, documentJson, labelsJson)`,
`relabel(path, subtreeJson)` → the edited document's manifest JSON,
`manifest()`. The TypeScript wrappers are `WasmCore` and `WasmSession`
(exported from kaleidl-ts). The wasm row takes profile text for a
single-file profile and compiles an LML module from the profile
directory's `.lml` files through `compile_profile_with_imports`
(kaleidl/kaleidl-rs#154), so the LML-module vector runs on the wasm
runtime too and the conformance kit's wasm adapter checks all 71
artifacts with no skips.

## Fleet notes

- **Dependency floors (all repos):** kept at the current published
  versions — kaleidl-rs `precono 0.1` / `rhoella 0.3.63` / `parsanol
  1.8.20`; pure `precono ~> 0.1` / `rhoella ~> 0.3.83` / `rhoella-cldr
  ~> 0.2.44` / `lutaml ~> 0.12.48`; kaleidl-ruby `precono ~> 0.1` /
  `rb_sys ~> 0.9.130` / `magnus 0.9.5`; kaleidl-py `PyYAML>=6.0.5` /
  `precono~=0.1.1` / `rhoella>=0.3.58` / `rhoella-cldr>=0.2.44`
  (`parsanol~=1.8.19.1` is already the newest PyPI release); kaleidl-ts
  `js-yaml ^5.6.1` / `parsanol ^1.8.200` / `precono ^0.1.1` / `rhoella
  ^0.3.61` / `rhoella-cldr ^0.2.44`.
- **Ractor Context split (Ruby lines):** global read-only content is
  built in the main Ractor and shared; a run's profile, resolver, engine
  and labels are per-Ractor Context. The pure-Ruby reference publishes
  its shareable tier at require (`Kaleidl.publish_ractor_state!`) and
  exposes `Result#make_shareable`; the native runtime registers the
  extension Ractor-safe (`rb_ext_ractor_safe`), keeps per-Ractor state
  in `Kaleidl::Context` and `Kaleidl::Diagnostics`, and `Kaleidl.warm!`
  resolves the autoload tree for worker Ractors.
- **Fleet versions:** the core crate and the runtimes move in lockstep at
  0.1.x (audited here at 0.1.29+, with the post-0.1.29 flavor-catalogue
  and parity-test work on main); the pure-Ruby reference continues the
  pure gem line (0.1.31+, with the parity closure of kaleidl/kaleidl#128
  on main) and the native kaleidl-ruby runtime continues the bare-name
  `kaleidl` gem record (0.1.40+, with the flavor-catalogue tranche on
  main).

## Contract deltas — what remains

1. **Typed model classes are reference-only.** The gem hydrates
   lutaml-model classes (`LabelStyle`, `LabelContext`, `Labeller`,
   `LabelTemplate`, `LabelContextCondition`, `NumericSequence`,
   `CharacterSequence`, `ContentElement`, `Label`); the ports model the
   same instance data as `Instance` / `Record` / `dict` records with
   typed lookup helpers on `Profile` and free-function sequence
   evaluation. Same semantics, different shape — consumers needing the
   typed model API use the gem.
2. **`Profile` tables — closed.** All three ports expose the `style`
   reader and the `element` / `label` typed lookups alongside the base
   tables (rs `Profile::style` / `element` / `label`, ts
   `Profile.style` / `element` / `label`, py `Profile.style` /
   `element` / `label`).
3. **`Resolver` accessor set — closed.** All three ports mirror the gem's
   resolver accessors (`context_name`, `contexts_with_parent`,
   `contexts_named`, `sequence_value`, `descendant_labeller`,
   `parent_labeller_name`, `lookup_sequence`; rs spells the context lookup
   `labeller_index_for_context` returning a profile index dereferenced via
   `labeller`), and validate the LabelStyle reference lists and labeller
   contexts at construction.
4. **`ContentElement` naming — closed.** Ports expose the declared
   association as `context` and the gem's `label_context` (rs
   `Element::label_context()`, py `Element.label_context` property, ts
   `Element.labelContext` getter/setter and constructor init). All four
   implementations (the pure-Ruby reference included) carry explicit
   element `number`s, and the fuzzer's explicit-number cases include the
   reference row.
5. **`Label.content_element` — closed.** All three ports carry the labeled
   element id (`content_element` in py and rs, `contentElement` in ts); the
   gem's runtime `element` backref is replaced in every port by the Result
   identity lookup.
6. **Engine inputs — closed.** All three ports accept a `Profile` or an
   existing `Resolver` (rs `IntoResolver`, ts `Engine(profile | resolver)`,
   py `Engine(profile | resolver)`) and expose the resolver (rs
   `Engine::resolved()`, ts `engine.resolved`, py `engine.resolved`).
7. **Built-in sequences — closed.** All runtimes load the same
   thirty-four built-in definitions from the shared `builtins.json`
   SSOT (mn112-builtins/1): the default sequences, the labeling formats
   they render, and the default English label vocabulary. No runtime
   hardcodes its own sequence tables.
8. **LML loading — closed.** The gem ships a pure-Ruby LML parser
   (`Kaleidl::Lml::Parser`); the ports parse through the sealed parsanol
   LML artifact (checksum-pinned). Both accept the same realization: the
   `instance Name < Type` and `Type "Name"` headers and the lutaml-lml
   `isa Type;` body statement (quoted or bare instance names; a header
   `< Type` takes precedence, the last `isa` wins). The LML modules
   (`import "path"` + whole-instance `override`, kaleidl/kaleidl-rs#87)
   have the same semantics in every runtime — depth-first in file
   order, a diamond loads once, a cycle is an error, an override keeps
   the instance's position and requires the same type — through the
   pure reference's `Kaleidl.load_lml_with_base` /
   `ProfileLoader.load_lml_file_with_imports`, the ports'
   `load_lml_with_base` / `load_lml_file_with_imports` (rs, py),
   `loadLmlWithBase` / `loadLmlFile` (ts) and the native Ruby runtime's
   `Kaleidl.load_profile(path)`.
9. **Cross-references — closed.** Every runtime carries the element
   `target` and the `%target`, `%target_assignment`, `%target_h` and
   `%target_parent` placeholders resolved from the completed label map
   after the whole walk, so forward references, cross-part references
   and chains resolve alike; an unknown target, a cycle, `%target_h` on
   a sequence-less target and a placeholder on an element with no target
   are errors. The testsuite's `collection-tree` vector pins parity.
10. **Pure-Ruby parity closure — closed (kaleidl/kaleidl#128).** The
    pure-Ruby reference now carries the label manifest, the incremental
    relabel, the compiled profile and the convention library, and ships a
    `kaleidl` command line; all five runtimes carry these surfaces. The
    native Ruby runtime's one library-API difference is the label
    manifest: `Kaleidl::Engine` exposes `labels_by_element_id` /
    `anchors_by_element_id` and the manifest through
    `kaleidl label --format manifest`, not a `manifest` method.
11. **Beyond-reference surfaces — see "Beyond the reference" above.** The
    wasm core (with its `lint_document_json` / `label_report_json`
    exports), the Metanorma flavor catalogue (`profile list --flavors` /
    `init --flavor` in the rs, py, ts and ruby command lines, py
    `flavors()` / `flavor(id)` and native Ruby `Kaleidl::Flavors`), the
    language integrations and the C ABI bindings sit outside the
    reference matrix. The profile lint and the Precono diagnostics
    contract (fragment, classification, lint fixes, channels and SARIF)
    are in all five runtimes.
