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

Port revisions audited: kaleidl 0.1.31 (the pure-Ruby reference
implementation), kaleidl-py 0.1.29, kaleidl-rs 0.1.29, kaleidl-ts 0.1.29,
kaleidl-ruby 0.1.40, and kaleidl-testsuite v0.1.11 (December 2026). The
matrix is published as a page of its own at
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
`Profile#to_lml` / `profileToLml`), and the surfaces still beyond the
pure-Ruby reference (the label manifest, the compiled-profile cache, the
incremental relabel, the wasm `Session`) are listed under "Beyond the
reference" below. The command lines are listed under "Command line"
below. The anchors, document lint and error-tolerant labeling surfaces
(kaleidl/kaleidl-rs#136, kaleidl/kaleidl-testsuite#123) are audited in
their own section below; the convention library, conformance kit and
distribution surfaces of the 2026-12-31 wave are summarised under
"Conventions, integrations and distribution" below.

## The reference surface (kaleidl, lib/)

| Area | Surface | Source |
| --- | --- | --- |
| Profile entry | `Kaleidl.load_profile(path)` — dispatches `.lml` / `.yaml` / `.yml` on the extension; resolves an LML module's `import "path"` directives relative to the importing file's directory | `lib/kaleidl.rb` (`load_profile`), `lib/kaleidl/profile_loader.rb` (`load_file`, `load_lml_file`) |
| LML loading | `Kaleidl::Lml::Parser.parse`, `Lml::Document` (`instances`, `imports`), `Lml::Instance` (`override`); `Lml::Loader` (`load_file`, `load_source`) for the LML modules (`import "path"` + whole-instance `override`, kaleidl/kaleidl-rs#87): `Kaleidl.load_lml_with_base(source, base_path)`, `ProfileLoader.load_lml_file(path)` / `load_lml_file_with_imports(path)` / `load_lml_with_base(source, base_path)`. `Kaleidl.load_lml(source)` / `ProfileLoader.load_lml(text)` have no base path and refuse imports and bare overrides | `lib/kaleidl.rb` (`load_lml`, `load_lml_with_base`), `lib/kaleidl/lml/` (`parser.rb`, `document.rb`, `instance.rb`, `loader.rb`), `lib/kaleidl/profile_loader.rb` |
| LML serialization | `Kaleidl::Profile#to_lml` — the canonical LML realization, the inverse of `load_lml` — over `Kaleidl::Lml::Writer.write` / `write_instance` | `lib/kaleidl/profile.rb` (`to_lml`), `lib/kaleidl/lml/writer.rb` |
| Profile | `Kaleidl::Profile` — `style`, lookups `labeller` / `labeller_by_id` / `context` / `template` / `sequence` / `element` / `label`, listings `labeller_names` / `context_names` / `template_names` / `sequence_names` | `lib/kaleidl/profile.rb` |
| Core models | `LabelStyle`, `LabelContext`, `Labeller` (+`first_template`), `LabelTemplate` (+`conditional?`), `LabelContextCondition` (+`evaluate(count)` for `element_count_gt/eq/lt`, raises `Kaleidl::Error` on an unknown type), `NumericSequence`, `CharacterSequence` (both +`value_for_position`) — typed lutaml-model classes with hash mappings | `lib/kaleidl/label_style.rb`, `label_context.rb`, `labeller.rb`, `label_template.rb`, `label_context_condition.rb`, `numeric_sequence.rb`, `character_sequence.rb` |
| Content element | `ContentElement` — `id`, `type`, `label_context`, `children`, `definition`, `number`, `target` (the cross-reference target id, kaleidl/kaleidl-rs#103); `add_child`, depth-first `each` | `lib/kaleidl/content_element.rb` |
| Label | `Label` — `value` (assignment), `global_value` (reference), `hierarchical`, `sequence_value`, `position`, `labeller_id`, `content_element`, runtime `element` accessor | `lib/kaleidl/label.rb` |
| Sequences | `Sequences.value_for(sequence, position, lookup:)`; `Sequences::Registry.defaults` / `.lookup` (34 built-ins from the shared `builtins.json`); `Kaleidl::Builtins`; `Sequences::Formatters.format` / `roman` / `alpha` / `arabic_indic` / `east_asian` | `lib/kaleidl/sequences.rb`, `sequences/registry.rb`, `sequences/formatters.rb` |
| Engine | `Runtime::Engine.new(profile_or_resolver, labels:)`, `#label(root)` (alias `label_document`), `result` / `resolved` readers, `Entry` struct | `lib/kaleidl/runtime/engine.rb` |
| Result | `Runtime::Result` — `Enumerable`: `add`, `each`, `size` (alias `length`), `empty?`, `label_for(element)`, `local_for(element)`, `global_for(element)`, `labels_by_element_id`, `make_shareable` | `lib/kaleidl/runtime/result.rb` |
| Resolver | `Runtime::Resolver` — `labeller_for_context`, `context_name`, `contexts_with_parent`, `contexts_named`, `sequence_value`, `descendant_labeller?`, `ancestor_chain`, `instance_name_of`, `parent_labeller_name`, `lookup_sequence`, `profile` | `lib/kaleidl/runtime/resolver.rb` |
| Renderer | `Runtime::Renderer.render(pattern, bindings)` — `%n` `%pn` `%h` `%parent` `%self` and the cross-reference placeholders `%target` (the target's reference form), `%target_assignment`, `%target_h` (its hierarchical path) and `%target_parent` (the target carrier's global label), resolved from the completed label map after the whole walk + `{key}` Fluent catalog (rhoella semantics: refs, selectors, CLDR plural categories via `_locale`); `Runtime::Defaults::LABEL_VOCABULARY` (English default vocabulary) | `lib/kaleidl/runtime/renderer.rb`, `lib/kaleidl/runtime/engine.rb` (`resolve_targets`), `lib/kaleidl/runtime/defaults.rb` |
| Errors | `Error` (common base), `ParseError`, `ResolutionError`, `SequenceExhaustedError` | `lib/kaleidl/errors.rb` |
| Profile lint | `Kaleidl.lint(profile)` / `Profile#lint` — the five checks, most severe first; `Kaleidl.lint_diagnostics(profile)` / `Kaleidl.diagnostic_for_finding(finding)` return `Precono::Diagnostic` values (an `unreachable_instance` finding carries a safe-deletion `Precono` fix) — see "Profile lint" below | `lib/kaleidl/lint.rb`, `lib/kaleidl.rb` (`lint`, `lint_diagnostics`, `diagnostic_for_finding`), `lib/kaleidl/profile.rb` (`lint`) |
| Anchors | `Labeller` optional `anchor` property (LML/YAML, `to_lml`, compiled), `Label#anchor`, `Runtime::Result#anchors_by_element_id` (keyed like `labels_by_element_id`), manifest `anchor` — see "Anchors, document lint and error-tolerant labeling" below | `lib/kaleidl/runtime/result.rb`, `lib/kaleidl/label.rb`, `lib/kaleidl/runtime/engine.rb` |
| Document lint | `Kaleidl.lint_document(tree)` → `Kaleidl::DocumentFinding` values; `Kaleidl.document_lint_diagnostics(findings)` / `Kaleidl.diagnostic_for_document_finding(finding)` | `lib/kaleidl.rb`, `lib/kaleidl/document_lint.rb` |
| Error-tolerant labeling | `Runtime::Engine#label_report(root)` → `Kaleidl::Runtime::LabelReport` (`result`, `errors`, `labels_by_element_id`, `anchors_by_element_id`); `Kaleidl::Runtime::LabelError` (`element`, `code`, `message`) + `Kaleidl.diagnostic_for_label_error` | `lib/kaleidl/runtime/engine.rb`, `lib/kaleidl/runtime/label_report.rb` |
| Diagnostics (Precono) | `Kaleidl.precono_profile` / `Kaleidl.precono_channels` (the `kaleidl` profile fragment, schema 0.3.0, nine `KALEIDL_*` codes, the `kaleidl.instance` / `kaleidl.path` extensions and the `kaleidl.profile` channel); `Kaleidl.diagnostic_for(error)` / `Kaleidl::Error#diagnostic`; per-Ractor `Kaleidl.channel_logger`, `Kaleidl.channel_handler=` / `Kaleidl.channel_handler`, `Kaleidl.log`; SARIF through `Precono.to_sarif` — see "Diagnostics (Precono)" below | `lib/kaleidl/precono.rb`, `lib/kaleidl.rb`, `lib/kaleidl/errors.rb` (`Error#diagnostic`) |

## kaleidl-py — `python/kaleidl/__init__.py` (single module)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | `load_profile` / `ProfileLoader.load_file` dispatch on the extension (`.yaml`/`.yml` case-insensitive → YAML, anything else → LML); `load_lml` / `load_lml_file` remain for explicit use. Also `profile_to_compiled` / `load_profile_compiled` (`COMPILED_PROFILE_SCHEMA`, kaleidl/kaleidl-rs#86 — see "Beyond the reference" below). |
| LML loading | HAVE | `load_lml`, `load_lml_file`, `load_lml_with_base(source, base_path)`, `load_lml_file_with_imports(path) -> (Profile, composed files)`, `profile_from_lml_tree`, `lml_module_from_tree`, `LmlModule`, `LmlInstanceDecl`, `LmlError`, `LML_ARTIFACT_CHECKSUM` through the sealed parsanol `lml` artifact. The LML modules (`import "path"` + `override`, kaleidl/kaleidl-rs#87) resolve in the file and with-base loaders; `load_lml(source)` refuses imports. |
| LML serialization | HAVE | `profile_to_lml(profile)` and `Profile.to_lml()` over `kaleidl._native.profile_to_lml`, with an identical pure-Python fallback. |
| Profile | HAVE | `Profile(instances)` over `Instance(name, type, properties)` dataclasses; `style` property and the typed lookups + listings (`labeller`, `labeller_by_id`, `context`, `template`, `sequence`, `element`, `label`, `labeller_names`, `context_names`, `template_names`, `sequence_names`). |
| Core models | MISSING | No typed model classes; `Instance.properties` with `ref` / `refs` helpers. |
| ContentElement | HAVE | `Element(type, id, context, children, definition, number, target=None)` dataclass — `add_child`, depth-first `each`; `context` field with the `label_context` property alias; carries the explicit `number` and the optional cross-reference `target` id (kaleidl/kaleidl-rs#103). |
| Label | HAVE | `Label(value, reference, hierarchical, sequence_value, position, labeller_id, content_element)` + `global_value` alias; no runtime `element` backref (the Result carries the identity association). `Label.manifest()` is the explainable-labels record (see "Beyond the reference"). |
| Engine | HAVE | `Engine(profile_or_resolver, labels=None).label(root)`; `relabel(path, subtree)` (the incremental relabel, both backends — see "Beyond the reference" below); `result` (Result), `labels` (id→Label dict), `resolved`; accepts a `Profile` or an existing `Resolver`. |
| Result | HAVE | `add`, `__iter__`, `__len__`, `is_empty`, `label_for`, `local_for`, `global_for`, `labels_by_element_id` (`engine.result`); `manifest()` / `manifest_json()` (the label manifest, kaleidl/kaleidl-rs#85 — see "Beyond the reference" below). |
| Resolver | HAVE | `profile`, `labeller_for_context`, `context_name`, `contexts_with_parent`, `contexts_named`, `sequence_value`, `descendant_labeller`, `ancestor_chain`, `instance_name_of`, `parent_labeller_name`, `lookup_sequence`; validates LabelStyle references and labeller contexts at construction. |
| Renderer + vocabulary | HAVE | `render`, `resolve_message`, `LABEL_VOCABULARY` — rhoella Fluent semantics (references, selectors, CLDR plural categories) and the `%target` placeholders (`%target`, `%target_assignment`, `%target_h`, `%target_parent`) resolved from the completed label map after the walk. |
| Sequences | HAVE | `value_for`, `Registry.defaults` / `.lookup`, `BUILTIN_SEQUENCE_SPECS` (34 built-ins: the 15 published, 15 amended, 4 national character sequences), `Formatters`. |
| Errors | HAVE | `KaleidlError` common base with `ParseError` / `ResolutionError` / `SequenceExhaustedError` / `LmlError`; unknown condition types raise. |
| Profile lint | HAVE | `lint(profile)` / `Profile.lint()` return the five findings with the same codes, severities, messages and ordering as the core's `kaleidl::lint` (pure Python, both backends); `Finding`; `diagnostic_for_finding(finding)` / `Finding.diagnostic`; `lint_diagnostics(profile \| findings)`; `diagnostics_sarif` / `lint_sarif`; `kaleidl lint [--format text\|json\|sarif] [--json] [--sarif]` and `python -m kaleidl lint` (kaleidl/kaleidl-py#103). |
| Diagnostics (Precono) | HAVE | `PRECONO_PROFILE` / `precono_profile()` / `precono_channels()` (schema 0.3.0, nine codes — four failure and five lint), `diagnostic_for(error)` / `KaleidlError.diagnostic`; classification derived from the fragment declarations; `ChannelLogger` / `NullHandler` / `channel_logger()` / `set_channel_handler` / `with_channel_handler` / `log`; profile loading emits on `kaleidl.profile`; an `unreachable_instance` diagnostic carries a Precono `fix` — see "Diagnostics (Precono)" below. |

**Counts:** HAVE 14, PARTIAL 0, MISSING 1.

## kaleidl-rs — `src/lib.rs` + `src/lml.rs` (+ `src/lint.rs`, `src/diagnostics.rs`)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | `load_profile(path)` dispatches `.yaml`/`.yml` (case-insensitive) via serde_yaml, everything else through the LML path; `load_yaml(source)` also public. Also `profile_to_compiled` / `load_profile_compiled` (`COMPILED_PROFILE_SCHEMA`, kaleidl/kaleidl-rs#86 — see "Beyond the reference" below). |
| LML loading | HAVE | `load_lml`, `load_lml_file`, `load_lml_with_base(source, base_path)`, `load_lml_file_with_imports(path) -> Result<(Profile, Vec<String>)>`, `profile_from_lml_tree`, `LML_ARTIFACT`, `LML_ARTIFACT_CHECKSUM`, `LmlError` (`src/lml.rs`, re-exported from `src/lib.rs`). The LML modules (`import "path"` + `override`, kaleidl/kaleidl-rs#87) resolve in `load_lml_file` and `load_lml_with_base`; `load_lml(source)` refuses imports. |
| LML serialization | HAVE | `profile_to_lml(profile)` / `write_instance(instance)` (`src/lml.rs`) — the inverse of `load_lml`, property order preserved. |
| Profile | HAVE | `pub struct Profile { instances: Vec<Instance> }` with `labeller`, `labeller_by_id`, `context`, `template`, `sequence`, `style`, `element`, `label` and the four `*_names` listings; `Profile::lint()` (kaleidl/kaleidl-rs#101 — see "Profile lint" below). |
| Core models | MISSING | No typed model classes; `Instance { name, instance_type, properties }` with `ref_`, `refs`, `prop_str`, `pattern`, `condition`. |
| ContentElement | HAVE | `pub struct Element { etype, id, context, definition, number, target, children }` — `add_child`, `iter` (`DepthFirst`); field named `etype` for `type`, with the `label_context()` accessor; carries the explicit `number` and the optional cross-reference `target: Option<String>` (kaleidl/kaleidl-rs#103). |
| Label | HAVE | `value`, `reference`, `hierarchical`, `sequence_value`, `position`, `labeller_id`, `content_element`; identity association is in `Result`. `Label::manifest()` is the explainable-labels record (see "Beyond the reference"). |
| Engine | HAVE | `Engine::new<R: IntoResolver>(profile_or_resolver, labels) -> Result<Self, Error>`, `label(&tree) -> Result<&mut Self, Error>`, `relabel(path, subtree) -> Result<&mut Self, Error>` and `checkpoint()` (the incremental relabel, kaleidl/kaleidl-rs#91), `result() -> &Result`, `resolved() -> &Resolver`, public `labels: HashMap<String, Label>`; accepts a `Profile` or an existing `Resolver`. |
| Result | HAVE | `new`, `add`, `iter`, `len`, `is_empty`, `label_for`, `local_for`, `global_for`, `labels_by_element_id`; `manifest() -> serde_json::Value` / `manifest_json() -> String` (the label manifest, kaleidl/kaleidl-rs#85 — see "Beyond the reference" below). |
| Resolver | HAVE | `Resolver::new(profile)`, `context_name`, `contexts_with_parent`, `contexts_named`, `lookup_sequence`, `sequence_value`, `descendant_labeller`, `ancestor_chain`, `parent_labeller_name`, `profile`; `labeller_index_for_context` returns a profile index dereferenced via `labeller`; validates LabelStyle references and labeller contexts. |
| Renderer + vocabulary | HAVE | `render`, `resolve_message`, `Bindings`, `LABEL_VOCABULARY`, `label_vocabulary` — rhoella semantics and the `%target` placeholders (`%target`, `%target_assignment`, `%target_h`, `%target_parent`) resolved from the completed label map after the walk (`Engine::resolve_targets`). |
| Sequences | HAVE | `sequence_value`, `builtin_sequence`, `format_number`, `digits`, `condition_holds`; 34 built-ins. |
| Errors | HAVE | `Error` enum (`Parse` / `Resolution` / `SequenceExhausted` / `Other`) over `ParseError` / `ResolutionError` / `SequenceExhaustedError`; `LmlError` converts into `Error::Parse`. |
| Profile lint | HAVE | `kaleidl::lint(&Profile) -> Vec<Finding>`, `Profile::lint()`, `Finding` (`src/lint.rs`); `Finding::diagnostic()` / `diagnostic_for_finding`; `lint_diagnostics`, `lint_sarif`; the `lint` bin (`--format text\|json\|sarif`, `--sarif`) and the unified `kaleidl lint` (`--format text\|json`) — see "Profile lint" below. |
| Diagnostics (Precono) | HAVE | `precono_profile()` / `precono_channels()`, `diagnostic_for(&Error)` / `Error::diagnostic()`, `LmlError::diagnostic()`, `Finding::diagnostic()`; `ChannelLogger` / `ChannelHandler` / `NullHandler` / `channel_handler` / `set_channel_handler` / `clear_channel_handler` / `log`; `diagnostics_sarif(&[Diagnostic])` / `lint_sarif(&Profile)`; schema 0.3.0, nine codes, classification from the fragment declarations, the `unreachable_instance` fix and the `kaleidl.profile` channel — see "Diagnostics (Precono)" below. |

**Counts:** HAVE 14, PARTIAL 0, MISSING 1.

## kaleidl-ts — `src/index.ts` (+ `src/node.ts`, `src/node-loaders.ts`, `src/lml.ts`, `src/lint.ts`, `src/sarif.ts`)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | Node-entry `loadProfile(path)` (async) dispatches on the lowercased extension — `.yaml`/`.yml` → the YAML loader, anything else → LML via the sealed artifact; `loadProfileFile` (sync YAML), `loadLml`, `loadLmlFile`, `loadLmlWithBase` via `src/node-loaders.ts`; the core `loadProfile(text)` keeps text-level YAML parsing; `src/node.ts` wires the sealed rhoella-cldr tables (`useNodeCldrData(artifactsPath())`). Also `profileToCompiled` / `loadProfileCompiled` (`COMPILED_PROFILE_SCHEMA`, kaleidl/kaleidl-rs#86 — see "Beyond the reference" below). |
| LML loading | HAVE | `profileFromLmlTree`, `lmlModuleFromTree`, `LmlModule`, `LML_ARTIFACT`, `LML_ARTIFACT_CHECKSUM` (`src/lml.ts`); `loadLml` / `loadLmlFile` / `loadLmlWithBase(source, basePath)` (async, wasm) via `src/node-loaders.ts`. The LML modules (`import "path"` + `override`, kaleidl/kaleidl-rs#87) resolve in `loadLmlFile` and `loadLmlWithBase`; `loadLml` / `profileFromLmlTree` refuse imports. |
| LML serialization | HAVE | `profileToLml` / `writeInstance` (`src/lml-writer.ts`, re-exported from `src/index.ts`) — the canonical LML writer. |
| Profile | HAVE | `Profile` class with `labeller`, `labellerById`, `context`, `template`, `sequence`, `style`, `element`, `label` and the four name getters; `instances`; `lint(profile)` + `Finding` (`src/lint.ts`, kaleidl/kaleidl-rs#101 — see "Profile lint" below). |
| Core models | MISSING | No typed model classes; `Instance` interface (`name`, `type`, `properties`) with `ref` / `refs` helpers. |
| ContentElement | HAVE | `Element` class (`type`, `id`, `context`, `children`, `definition`, `number`, `target`) — `addChild`, iterable (`Symbol.iterator`); constructor `labelContext` init and `labelContext` getter/setter alias; carries the explicit `number` and the optional cross-reference `target` id (kaleidl/kaleidl-rs#103). |
| Label | HAVE | `Label` interface: `value`, `reference`, `hierarchical`, `sequenceValue`, `position`, `labellerId`, `contentElement`. `labelManifest(label)` produces the explainable-labels record (see "Beyond the reference"). |
| Engine | HAVE | `new Engine(profileOrResolver, labels?).label(tree) -> this`; `relabel(path, subtree) -> this` (the incremental relabel, kaleidl/kaleidl-rs#91); `result` getter (Result), `resolved`; public `labels: Map<string, Label>`; accepts a `Profile` or an existing `Resolver`. |
| Result | HAVE | `add`, iterator, `size`, `length`, `isEmpty`, `labelFor`, `localFor`, `globalFor`, `labelsByElementId`; `manifest()` / `manifestJson()` (the label manifest, kaleidl/kaleidl-rs#85 — see "Beyond the reference" below). |
| Resolver | HAVE | `profile`, `labellerForContext`, `contextName`, `contextsWithParent`, `contextsNamed`, `sequenceValue`, `descendantLabeller`, `ancestorChain`, `instanceNameOf`, `parentLabellerName`, `lookupSequence`; validates LabelStyle references and labeller contexts. |
| Renderer + vocabulary | HAVE | `render`, `resolveMessage`, `ref` / `refs`, `LABEL_VOCABULARY` — rhoella semantics and the `%target` placeholders (`%target`, `%target_assignment`, `%target_h`, `%target_parent`) resolved from the completed label map after the walk (`Engine#resolveTargets`). |
| Sequences | HAVE | `lookupSequence`, `valueFor`, `DEFAULT_SEQUENCES`, `BUILTIN_SEQUENCE_SPECS` (34), `Formatters`, `SequenceLookup`. |
| Errors | HAVE | `KaleidlError` common base with `ParseError` / `ResolutionError` / `SequenceExhaustedError`; profile-shape failures throw `ParseError`; unknown condition types raise. |
| Profile lint | HAVE | `lint(profile)` + `Finding` (`src/lint.ts`, re-exported from `src/index.ts`); `diagnosticForFinding` / `lintDiagnostics`; `lintSarif` (`kaleidl/sarif`); `kaleidl lint [--format text\|json\|sarif]` (`--json`, `--sarif`); the language server exposes the Precono fix as a quick-fix code action. |
| Diagnostics (Precono) | HAVE | `PRECONO_PROFILE` / `preconoProfile()` / `preconoChannels()`, `PRECONO_SCHEMA_VERSION` (`0.3.0`), `diagnosticFor(error)` / `Error#diagnostic`; classification from the fragment declarations; `ChannelLogger` / `NullHandler` / `channelLogger()` / `channelHandler()` / `setChannelHandler` / `withChannelHandler` / `log` / `logProfileLoaded`; profile loading emits on `kaleidl.profile`; `diagnosticsSarif` / `lintSarif` in the ESM-only `kaleidl/sarif` subpath — see "Diagnostics (Precono)" below. |

**Counts:** HAVE 14, PARTIAL 0, MISSING 1.

## kaleidl-ruby — the native runtime gem

kaleidl-ruby 0.1.39 is the magnus extension over the Rust core; its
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

At 0.1.39 the native runtime raises the typed `Kaleidl::Error` /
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
  (kaleidl/kaleidl-rs#85); the `Kaleidl::Engine` exposes the
  `labels_by_element_id` map, not a manifest method;
- the Precono diagnostics contract (kaleidl/kaleidl#114; Precono 0.1.2
  classification, fixes and SARIF in kaleidl/kaleidl-ruby#143) — see
  "Diagnostics (Precono)" below;
- the CLI (`label`, `verify`, `compile`, `to-lml`, `validate`, `lint`,
  `version`) and the Asciidoctor adapter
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
| kaleidl (pure) | `Kaleidl.lint(profile)` / `Profile#lint` (Array of `{code, severity, instance, message}` Hashes), `Kaleidl.lint_diagnostics(profile)` / `Kaleidl.diagnostic_for_finding(finding)` (`Precono::Diagnostic` values), SARIF through `Precono.to_sarif(Kaleidl.lint_diagnostics(profile))`; no CLI. |

## Anchors, document lint and error-tolerant labeling (kaleidl/kaleidl-rs#136)

The three engine features at the conformance core (kaleidl/kaleidl-rs#136;
vectors and the runner modes: kaleidl/kaleidl-testsuite#123) are carried
by every runtime in the wave. The contract for all three is in
[`RUNTIME-CONTRACT.md`](../RUNTIME-CONTRACT.md) ("Anchors", "Document
lint", "Error-tolerant labeling").

| Feature | kaleidl-rs | kaleidl-py | kaleidl-ts | kaleidl-ruby (native) | kaleidl (pure) |
| --- | --- | --- | --- | --- | --- |
| **Anchors**: labeller `anchor` property, `Label.anchor`, `anchors_by_element_id`, manifest `anchor` (`null` when absent), relabel recomputes | `Labeller` `anchor` property; `Label.anchor`; `Result::anchors_by_element_id() -> &HashMap<String, String>`; `Label::manifest()` / `Result::manifest()` `"anchor"`; `relabel` recomputes; `kaleidl diff` compares anchors | `Label.anchor`; `Result.anchors_by_element_id()`; `Label.manifest()` `"anchor"`; `relabel` recomputes; CLI `diff` | `Label.anchor`; `Result#anchorsByElementId()`; `labelManifest(label)` `anchor`; `Engine#relabel` recomputes; CLI `diff` | `Kaleidl::Label#anchor`; `Engine#anchors_by_element_id` (and `Session#anchors_by_element_id`); manifest CLI `--format manifest` `anchor`; `Engine#relabel` recomputes; CLI `diff` | `Kaleidl::Label#anchor`; `Runtime::Result#anchors_by_element_id`; manifest mapping `anchor`; `Engine#relabel` recomputes; no CLI |
| **Document lint**: profile-free `lint_document` → findings (`code`, `severity`, `element`, `message`) in pre-order, fixed per-element order, Precono mapping (`KALEIDL_MISSING_ELEMENT_ID`, `KALEIDL_DUPLICATE_ELEMENT_ID`, `KALEIDL_SELF_TARGET`, `KALEIDL_DANGLING_TARGET`; `kaleidl.element` extension), SARIF | `lint_document(&Element) -> Vec<DocumentFinding>`; `DocumentFinding { code, severity, element, message }` + `to_json()`; `document_lint_diagnostics(&[DocumentFinding])`; `diagnostics_sarif`; CLI `kaleidl lint-document [--format text\|json\|sarif]` | `lint_document(tree) -> list[DocumentFinding]`; `DocumentFinding.to_dict()`; `diagnostic_for_document_finding` / `document_lint_diagnostics`; `diagnostics_sarif`; CLI `kaleidl lint-document [--format text\|json\|sarif]` | `lintDocument(element) -> DocumentFinding[]`; `diagnosticForDocumentFinding` / `documentLintDiagnostics`; `diagnosticsSarif`; CLI `kaleidl lint-document [--format text\|json\|sarif]` | `Kaleidl.lint_document(tree)` → `Kaleidl::DocumentFinding` values; `Kaleidl.document_lint_diagnostics(findings)` / `Diagnostics.document_lint_diagnostics`; SARIF through `Precono.to_sarif`; CLI `kaleidl lint-document [--format text\|json\|sarif]` | `Kaleidl.lint_document(tree)` → `Kaleidl::DocumentFinding` values; `Kaleidl.document_lint_diagnostics(findings)` / `Kaleidl.diagnostic_for_document_finding(finding)`; SARIF through `Precono.to_sarif`; no CLI |
| **Error-tolerant labeling**: `label_report` returning `{ result, errors }` (errors in document order, failing elements omitted, clean run equals `label`) and the `LabelError` Precono mapping | `Engine::label_report(&Element) -> LabelReport`; `LabelReport { result, errors }`; `LabelError { element, code, message }` + `to_json()` / `diagnostic()`; CLI: none (library API) | `Engine.label_report(tree) -> LabelReport`; `LabelReport(result, errors)`; `LabelError` (`element`, `code`, `message`) + `to_dict()` / `diagnostic()`; `diagnostic_for_label_error`; CLI: none | `Engine#labelReport(tree) -> LabelReport` (`{ result, errors }`); `LabelError` (`element`, `code`, `message`); `labelErrorDiagnostic` / `labelErrorDiagnostics`; CLI: none | `Kaleidl::Engine#label_report(tree) -> Kaleidl::LabelReport` (`result`, `errors`, `labels_by_element_id`, `anchors_by_element_id`, `diagnostics`); `Kaleidl::LabelError`; `Kaleidl.label_error_diagnostic` / `Kaleidl.label_error_diagnostics`; `Kaleidl::Native::Engine.label_report(profile, tree, labels)`; CLI: none | `Runtime::Engine#label_report(root) -> Kaleidl::Runtime::LabelReport` (`result`, `errors`, `labels_by_element_id`, `anchors_by_element_id`); `LabelError` (`element`, `code`, `message`) + `diagnostic`; `Kaleidl.diagnostic_for_label_error`; no CLI |

All five runtimes carry the optional labeller `anchor` property through
their LML/YAML loaders, `to_lml` and compiled-profile forms (the
`check_realization` contract treats it like any other property), and
the four new Precono codes plus the `kaleidl.element` extension
(string, public, on `Diagnostic`) in their `kaleidl` profile fragments.

The testsuite's `anchors-tree`, `document-lint-tree` and
`label-report-tree` vectors pin the three features; the conformance kit
checks them for the reference `rs` and records them under `skipped` for
a built-in runtime whose engine does not emit them yet (kaleidl/
kaleidl-testsuite#123).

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
| kaleidl (pure) | `lib/kaleidl/precono.rb`; `Kaleidl.precono_profile` / `Kaleidl.precono_channels`, `PRECONO_PROFILE` / `PRECONO_CHANNELS` | thirteen — the four failure codes, the five lint codes and the four document-lint codes | channel `kaleidl.profile` (debug, internal); `Kaleidl::Error#diagnostic` / `Kaleidl.diagnostic_for(error)`, `Kaleidl.diagnostic_for_finding(finding)` / `Kaleidl.lint_diagnostics(profile)`; per-Ractor `Kaleidl.channel_logger` emitting `Precono::LogEvent` values to the installed handler (default `Kaleidl::NullHandler`), `Kaleidl.channel_handler=` / `Kaleidl.channel_handler` / `Kaleidl.log`; profile loading logs on `kaleidl.profile` | `Precono.to_sarif(Kaleidl.lint_diagnostics(profile))` (the SDK directly; no wrapper and no CLI) |

## Command line

Every runtime except the pure-Ruby reference ships a `kaleidl` command
line over its public API:

| Runtime | Entry point | Subcommands |
| --- | --- | --- |
| kaleidl-rs | unified `kaleidl` bin (`src/bin/kaleidl.rs`, kaleidl/kaleidl-rs#130) | `label` (json/text/manifest, `--catalog`, `--compiled`), `verify`, `compile`, `to-lml`, `validate`, `lint` (text/json), `manifest`, `relabel`, `diff` (text/json), `lint-document` (text/json/sarif), `profile list` (text/json), `init <convention>` (lml/yaml, `--out`), `version`, `help`; the standalone `lint` bin adds `--sarif` / `--format sarif` |
| kaleidl-ts | `kaleidl` npm bin (`dist/cli.js`, `src/cli.ts` → `src/cli-core.ts`, kaleidl/kaleidl-ts#109) | `label`, `verify`, `compile`, `to-lml`, `validate`, `lint` (text/json/sarif, `--json`, `--sarif`), `diff` (text/json), `lint-document` (text/json/sarif), `profile list` (text/json), `init <convention>` (lml/yaml, `--out`), `lsp [--stdio]`, `mcp` (stdio JSON-RPC), `version`, `help` |
| kaleidl-py | console script `kaleidl` (`kaleidl.cli:main`) and `python -m kaleidl` (kaleidl/kaleidl-py#104) | `label`, `verify`, `compile`, `to-lml`, `validate`, `lint` (text/json/sarif, `--json`, `--sarif`), `diff` (text/json), `lint-document` (text/json/sarif), `profile list` (text/json), `init <convention>` (lml/yaml, `--out`), `version`, `help` |
| kaleidl-ruby (native) | `exe/kaleidl` (`Kaleidl::CLI`) | `label` (json/text/manifest, `--catalog`, `--compiled`), `verify`, `compile`, `to-lml`, `validate`, `lint` (text/json, `--sarif`), `diff` (text/json), `lint-document` (text/json/sarif), `profile list` (text/json), `init <convention>` (lml/yaml, `--out`), `version`, `help` |
| kaleidl (pure) | none | — (library only; the gemspec ships no executable) |

The manifest is available through `label --format manifest` on each of
those command lines, and on kaleidl-rs also as the `manifest` subcommand.

## Conventions, integrations and distribution (wave 2026-12-31)

- **Convention profile library** (kaleidl/kaleidl-testsuite#121):
  seven vector-tested profiles — IETF RFC, IEEE-SA, legal, patents,
  academic, book, Markdown documentation — in `vectors/profiles/` with
  trees and expected maps under `vectors/.../conventions/`, and the
  machine-readable catalogue `data/conventions.json`
  (`kaleidl-conventions/1`, ids `ietf-rfc`, `ieee-sa`, `legal`,
  `patents`, `academic`, `book`, `markdown-docs`). Every runtime with a
  CLI exposes `profile list [--json]` and `init <convention> [--format
  lml|yaml] [--out FILE]` (rs embeds `src/conventions.json`; ts
  generates `src/conventions-data.ts` via `scripts/sync-conventions.mjs`;
  py `conventions()` / `convention(id)` over `python/kaleidl/conventions.json`;
  native Ruby `Kaleidl::Conventions` over `lib/kaleidl/conventions.json`).
- **Precono document-lint contract** (kaleidl/kaleidl-rs#136): all five
  runtimes add the four `KALEIDL_*` document-lint codes and the
  `kaleidl.element` extension described above.
- **Conformance kit** (kaleidl/kaleidl-testsuite#122):
  `tools/conformance.py` (result schema `kaleidl-conformance/1`), the
  deterministic SVG badge (`tools/badge.py`) and `docs/conformance-kit.md`;
  the kit drives the test suite's runners or an independent implementer's
  runner (`--runner-command`) and records unsupported engine-feature
  vectors under `skipped`.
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

The pure-Ruby reference (kaleidl 0.1.31) is the baseline of the matrix
above; the surfaces in the subsections below were added to the other
runtimes beyond it and are held to the core by the conformance contract
(`RUNTIME-CONTRACT.md`) and the testsuite runners. Where a surface is
absent in the pure-Ruby reference, its full label of the edited tree
(or its own loader) is the oracle.

### Incremental relabel (kaleidl/kaleidl-rs#91)

The pure-Ruby reference has no relabel; every other runtime gained one
(same labels as a full `label` of the edited tree, held to it by each
runtime's own suite and by `tools/fuzz.sh --relabel`, where the
reference's full label of the edited tree is the oracle):

| Runtime | Surface |
| --- | --- |
| kaleidl-rs | `Engine::relabel(&mut self, path: &[usize], subtree: &Element)`, `Engine::checkpoint()`; `Session::label(profile, labels, tree)` / `Session::relabel(path, subtree)` / `Session::result()` / `Session::tree()` — the engine that keeps the labeled tree alive (what the bindings drive). |
| kaleidl-ruby | `Kaleidl::Engine#relabel(path, subtree)` over `Kaleidl::Native::Session` (`new(profile, tree, labels)`, `#relabel`, `#labels_by_element_id`). |
| kaleidl-py | `Engine.relabel(path, subtree)` on both backends (the pure walk's port; the native `kaleidl._native.Session`). |
| kaleidl-ts | `Engine#relabel(path, subtree)` (pure); `WasmCore#session(profile, tree, labels)` → `WasmSession#relabel(path, subtree) -> Result` (`WasmSession#result()`, `#document`). |
| kaleidl-wasm | `new Session(compiled, documentJson, labelsJson)`, `relabel(path, subtreeJson)` → the edited document's manifest JSON, `manifest()`. |

### Label manifest (kaleidl/kaleidl-rs#85)

The explainable-labels form: every labeled element's full label record
keyed by element id in document order — `assignment`, `reference`,
`hierarchical`, `sequence_value`, `position`, `labeller_id` — as
specified in `RUNTIME-CONTRACT.md` ("Label manifests"):

| Runtime | Surface |
| --- | --- |
| kaleidl-rs | `Result::manifest() -> serde_json::Value`, `Result::manifest_json() -> String`, `Label::manifest()`, the `manifest` bin (`cargo run --bin manifest -- <profile> <document> [labels]`). |
| kaleidl-ruby | `kaleidl label --format manifest` (the CLI; `Kaleidl::Engine` exposes the `labels_by_element_id` map, not a manifest method). |
| kaleidl-py | `Result.manifest() -> dict`, `Result.manifest_json() -> str`, `Label.manifest()` (both backends). |
| kaleidl-ts | `Result.manifest()`, `Result.manifestJson()`, `labelManifest(label)`; `WasmCore#manifest` / `#manifestJson`. |
| kaleidl-wasm | `manifest(profile, document, labels)`, `manifest_compiled(compiled, document, labels)`; `Session#manifest()`. |

### Compiled profile (kaleidl/kaleidl-rs#86)

The cache form: a `kaleidl-profile-compiled/1` envelope beside the
instance list — the same bytes every runtime writes for the same
profile, loaded without the LML grammar (about 100× faster than the LML
load in the core's `bench` table):

| Runtime | Surface |
| --- | --- |
| kaleidl-rs | `COMPILED_PROFILE_SCHEMA`, `profile_to_compiled(&Profile) -> Result<Vec<u8>, Error>`, `load_profile_compiled(&[u8]) -> Result<Profile, Error>`; the wasm `compile_profile` / `label_compiled` / `manifest_compiled`. |
| kaleidl-ruby | `Profile#to_compiled`, `Kaleidl.profile_to_compiled(profile)`, `Kaleidl.load_profile_compiled(source)`; `kaleidl compile PROFILE [OUT]` and `kaleidl label --compiled PROFILE DOCUMENT`. |
| kaleidl-py | `COMPILED_PROFILE_SCHEMA`, `profile_to_compiled(profile) -> str`, `load_profile_compiled(source) -> Profile`. |
| kaleidl-ts | `COMPILED_PROFILE_SCHEMA`, `profileToCompiled(profile) -> string`, `loadProfileCompiled(source) -> Profile`; `WasmCore#compileProfile`, and the compiled form accepted by `WasmCore#label` / `manifest` / `session`. |
| kaleidl (pure) | Not carried. |

### Wasm core (kaleidl-rs `wasm/`)

The core compiled to WebAssembly (`kaleidl-wasm-pkg`, shipped as the
`kaleidl/wasm` export of kaleidl-ts and loaded by the site playground)
exposes the core's JSON-in / JSON-out surface: `label(profile,
documentJson, labelsJson)`, `manifest(...)`, `profile_to_lml(profile)`,
the compiled-profile calls `compile_profile` / `label_compiled` /
`manifest_compiled`, the in-memory CLDR loader
(`load_cldr_data_text` / `set_cldr_artifact`,
kaleidl/kaleidl-rs#102) and the stateful `Session` — `new
Session(compiled, documentJson, labelsJson)`, `relabel(path,
subtreeJson)` → the edited document's manifest JSON, `manifest()`. The
TypeScript wrappers are `WasmCore` and `WasmSession` (exported from
kaleidl-ts). The wasm row takes profile text (imports resolve from the
filesystem), so the LML module vectors run on the native runtimes.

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
  0.1.x (audited here at 0.1.29); the pure-Ruby reference continues the
  pure gem line (0.1.31) and the native kaleidl-ruby runtime continues
  the bare-name `kaleidl` gem record (0.1.40).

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
10. **Beyond-reference surfaces — see "Beyond the reference" above.** The
    pure-Ruby reference carries no label manifest, compiled profile or
    relabel; every runtime except the pure reference has a relabel, the
    manifest is exposed by rs, py, ts, the wasm core and the native Ruby
    CLI, and the compiled profile by rs, py, ts, the wasm core and native
    Ruby. The profile lint and the Precono diagnostics contract
    (fragment, classification, lint fixes, channels and SARIF) are in
    all five runtimes; the pure gem ships no command line.
