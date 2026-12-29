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

Port revisions audited: kaleidl 0.1.29 (the pure-Ruby reference
implementation), kaleidl-py 0.1.26, kaleidl-rs 0.1.26, kaleidl-ts 0.1.26,
kaleidl-ruby 0.1.38, and kaleidl-testsuite v0.1.10 (December 2026). The
matrix is published as a page of its own at
https://www.kaleidl.org/reference/. Re-audited after the parity-closure
wave, the rhoella/CLDR tranche, the cross-reference and LML-module
tranche (kaleidl/kaleidl-rs#103, #87), the label manifest
(kaleidl/kaleidl-rs#85), the profile lint (kaleidl/kaleidl-rs#101), the
compiled-profile cache (kaleidl/kaleidl-rs#86) and the Precono
diagnostics adoption (kaleidl/kaleidl#114): the Result/Label surfaces,
the extension-dispatching loaders, the cross-reference placeholders,
the LML module loaders, the public sequence evaluation and the rhoella
catalog renderer are in every port. The common error bases are in every
port (the native Ruby runtime's typed hierarchy shipped in 0.1.28),
every runtime carries the LML serialization (`profile_to_lml` /
`Profile#to_lml` / `profileToLml`), and the surfaces beyond the
pure-Ruby reference (the label manifest, the profile lint, the
compiled-profile cache, the incremental relabel, the wasm `Session`),
together with the Ruby-only Precono diagnostics contract, are listed
under "Beyond the reference" below.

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

**Counts:** HAVE 12, PARTIAL 0, MISSING 1.

## kaleidl-rs — `src/lib.rs` + `src/lml.rs`

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | `load_profile(path)` dispatches `.yaml`/`.yml` (case-insensitive) via serde_yaml, everything else through the LML path; `load_yaml(source)` also public. Also `profile_to_compiled` / `load_profile_compiled` (`COMPILED_PROFILE_SCHEMA`, kaleidl/kaleidl-rs#86 — see "Beyond the reference" below). |
| LML loading | HAVE | `load_lml`, `load_lml_file`, `load_lml_with_base(source, base_path)`, `load_lml_file_with_imports(path) -> Result<(Profile, Vec<String>)>`, `profile_from_lml_tree`, `LML_ARTIFACT`, `LML_ARTIFACT_CHECKSUM`, `LmlError` (`src/lml.rs`, re-exported from `src/lib.rs`). The LML modules (`import "path"` + `override`, kaleidl/kaleidl-rs#87) resolve in `load_lml_file` and `load_lml_with_base`; `load_lml(source)` refuses imports. |
| LML serialization | HAVE | `profile_to_lml(profile)` / `write_instance(instance)` (`src/lml.rs`) — the inverse of `load_lml`, property order preserved. |
| Profile | HAVE | `pub struct Profile { instances: Vec<Instance> }` with `labeller`, `labeller_by_id`, `context`, `template`, `sequence`, `style`, `element`, `label` and the four `*_names` listings; `Profile::lint()` (kaleidl/kaleidl-rs#101 — see "Beyond the reference" below). |
| Core models | MISSING | No typed model classes; `Instance { name, instance_type, properties }` with `ref_`, `refs`, `prop_str`, `pattern`, `condition`. |
| ContentElement | HAVE | `pub struct Element { etype, id, context, definition, number, target, children }` — `add_child`, `iter` (`DepthFirst`); field named `etype` for `type`, with the `label_context()` accessor; carries the explicit `number` and the optional cross-reference `target: Option<String>` (kaleidl/kaleidl-rs#103). |
| Label | HAVE | `value`, `reference`, `hierarchical`, `sequence_value`, `position`, `labeller_id`, `content_element`; identity association is in `Result`. `Label::manifest()` is the explainable-labels record (see "Beyond the reference"). |
| Engine | HAVE | `Engine::new<R: IntoResolver>(profile_or_resolver, labels) -> Result<Self, Error>`, `label(&tree) -> Result<&mut Self, Error>`, `relabel(path, subtree) -> Result<&mut Self, Error>` and `checkpoint()` (the incremental relabel, kaleidl/kaleidl-rs#91), `result() -> &Result`, `resolved() -> &Resolver`, public `labels: HashMap<String, Label>`; accepts a `Profile` or an existing `Resolver`. |
| Result | HAVE | `new`, `add`, `iter`, `len`, `is_empty`, `label_for`, `local_for`, `global_for`, `labels_by_element_id`; `manifest() -> serde_json::Value` / `manifest_json() -> String` (the label manifest, kaleidl/kaleidl-rs#85 — see "Beyond the reference" below). |
| Resolver | HAVE | `Resolver::new(profile)`, `context_name`, `contexts_with_parent`, `contexts_named`, `lookup_sequence`, `sequence_value`, `descendant_labeller`, `ancestor_chain`, `parent_labeller_name`, `profile`; `labeller_index_for_context` returns a profile index dereferenced via `labeller`; validates LabelStyle references and labeller contexts. |
| Renderer + vocabulary | HAVE | `render`, `resolve_message`, `Bindings`, `LABEL_VOCABULARY`, `label_vocabulary` — rhoella semantics and the `%target` placeholders (`%target`, `%target_assignment`, `%target_h`, `%target_parent`) resolved from the completed label map after the walk (`Engine::resolve_targets`). |
| Sequences | HAVE | `sequence_value`, `builtin_sequence`, `format_number`, `digits`, `condition_holds`; 34 built-ins. |
| Errors | HAVE | `Error` enum (`Parse` / `Resolution` / `SequenceExhausted` / `Other`) over `ParseError` / `ResolutionError` / `SequenceExhaustedError`; `LmlError` converts into `Error::Parse`. |

**Counts:** HAVE 12, PARTIAL 0, MISSING 1.

## kaleidl-ts — `src/index.ts` (+ `src/node.ts`, `src/node-loaders.ts`, `src/lml.ts`)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | Node-entry `loadProfile(path)` (async) dispatches on the lowercased extension — `.yaml`/`.yml` → the YAML loader, anything else → LML via the sealed artifact; `loadProfileFile` (sync YAML), `loadLml`, `loadLmlFile`, `loadLmlWithBase` via `src/node-loaders.ts`; the core `loadProfile(text)` keeps text-level YAML parsing; `src/node.ts` wires the sealed rhoella-cldr tables (`useNodeCldrData(artifactsPath())`). Also `profileToCompiled` / `loadProfileCompiled` (`COMPILED_PROFILE_SCHEMA`, kaleidl/kaleidl-rs#86 — see "Beyond the reference" below). |
| LML loading | HAVE | `profileFromLmlTree`, `lmlModuleFromTree`, `LmlModule`, `LML_ARTIFACT`, `LML_ARTIFACT_CHECKSUM` (`src/lml.ts`); `loadLml` / `loadLmlFile` / `loadLmlWithBase(source, basePath)` (async, wasm) via `src/node-loaders.ts`. The LML modules (`import "path"` + `override`, kaleidl/kaleidl-rs#87) resolve in `loadLmlFile` and `loadLmlWithBase`; `loadLml` / `profileFromLmlTree` refuse imports. |
| LML serialization | HAVE | `profileToLml` / `writeInstance` (`src/lml-writer.ts`, re-exported from `src/index.ts`) — the canonical LML writer. |
| Profile | HAVE | `Profile` class with `labeller`, `labellerById`, `context`, `template`, `sequence`, `style`, `element`, `label` and the four name getters; `instances`; `lint(profile)` + `Finding` (`src/lint.ts`, kaleidl/kaleidl-rs#101 — see "Beyond the reference" below). |
| Core models | MISSING | No typed model classes; `Instance` interface (`name`, `type`, `properties`) with `ref` / `refs` helpers. |
| ContentElement | HAVE | `Element` class (`type`, `id`, `context`, `children`, `definition`, `number`, `target`) — `addChild`, iterable (`Symbol.iterator`); constructor `labelContext` init and `labelContext` getter/setter alias; carries the explicit `number` and the optional cross-reference `target` id (kaleidl/kaleidl-rs#103). |
| Label | HAVE | `Label` interface: `value`, `reference`, `hierarchical`, `sequenceValue`, `position`, `labellerId`, `contentElement`. `labelManifest(label)` produces the explainable-labels record (see "Beyond the reference"). |
| Engine | HAVE | `new Engine(profileOrResolver, labels?).label(tree) -> this`; `relabel(path, subtree) -> this` (the incremental relabel, kaleidl/kaleidl-rs#91); `result` getter (Result), `resolved`; public `labels: Map<string, Label>`; accepts a `Profile` or an existing `Resolver`. |
| Result | HAVE | `add`, iterator, `size`, `length`, `isEmpty`, `labelFor`, `localFor`, `globalFor`, `labelsByElementId`; `manifest()` / `manifestJson()` (the label manifest, kaleidl/kaleidl-rs#85 — see "Beyond the reference" below). |
| Resolver | HAVE | `profile`, `labellerForContext`, `contextName`, `contextsWithParent`, `contextsNamed`, `sequenceValue`, `descendantLabeller`, `ancestorChain`, `instanceNameOf`, `parentLabellerName`, `lookupSequence`; validates LabelStyle references and labeller contexts. |
| Renderer + vocabulary | HAVE | `render`, `resolveMessage`, `ref` / `refs`, `LABEL_VOCABULARY` — rhoella semantics and the `%target` placeholders (`%target`, `%target_assignment`, `%target_h`, `%target_parent`) resolved from the completed label map after the walk (`Engine#resolveTargets`). |
| Sequences | HAVE | `lookupSequence`, `valueFor`, `DEFAULT_SEQUENCES`, `BUILTIN_SEQUENCE_SPECS` (34), `Formatters`, `SequenceLookup`. |
| Errors | HAVE | `KaleidlError` common base with `ParseError` / `ResolutionError` / `SequenceExhaustedError`; profile-shape failures throw `ParseError`; unknown condition types raise. |

**Counts:** HAVE 12, PARTIAL 0, MISSING 1.

## kaleidl-ruby — the native runtime gem

kaleidl-ruby 0.1.38 is the magnus extension over the Rust core; its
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

At 0.1.38 the native runtime raises the typed `Kaleidl::Error` /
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
  text|json] PROFILE...` (kaleidl/kaleidl-rs#101);
- the compiled-profile cache — `Profile#to_compiled`,
  `Kaleidl.profile_to_compiled(profile)`,
  `Kaleidl.load_profile_compiled(source)`, `kaleidl compile PROFILE
  [OUT]` and `kaleidl label --compiled PROFILE DOCUMENT`
  (kaleidl/kaleidl-rs#86);
- the label manifest through the CLI — `kaleidl label --format manifest`
  (kaleidl/kaleidl-rs#85); the `Kaleidl::Engine` exposes the
  `labels_by_element_id` map, not a manifest method;
- the Precono diagnostics contract (kaleidl/kaleidl#114) — see
  "Precono diagnostics" below;
- the CLI (`label`, `verify`, `compile`, `to-lml`, `validate`, `lint`,
  `version`) and the Asciidoctor adapter
  (`lib/kaleidl/asciidoctor_numbering.rb`: `KaleidlAsciidoctor.registry(profile)`
  / `KaleidlAsciidoctor.register!`).

## Beyond the reference

The pure-Ruby reference (kaleidl 0.1.29) is the baseline of the matrix
above; the surfaces in the first five subsections were added to the
other runtimes beyond it and are held to the core by the conformance
contract (`RUNTIME-CONTRACT.md`) and the testsuite runners. Where a
surface is absent in the pure-Ruby reference, its full label of the
edited tree (or its own loader) is the oracle. The last subsection, the
Precono diagnostics contract, is carried by the two Ruby lines only.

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

### Profile lint (kaleidl/kaleidl-rs#101)

Computed from the profile alone: instances no path from the style
reaches (`unreachable_instance`), contexts no labeller labels in
(`context_without_labeller`), labellers without a template
(`labeller_without_template`, an error), duplicate labeller ids
(`duplicate_labeller_id`) and sequences shadowing a built-in
(`sequence_shadows_builtin`), most severe first.

| Runtime | Surface |
| --- | --- |
| kaleidl-rs | `kaleidl::lint(&Profile) -> Vec<Finding>`, `Profile::lint()`, `Finding`, the `lint` bin (`--format text|json`). |
| kaleidl-ruby | `Kaleidl.lint(profile)` / `Profile#lint` (Array of `{code, severity, instance, message}` Hashes), `Kaleidl.lint_diagnostics(profile)` (`Precono::Diagnostic` values), `kaleidl lint [--format text|json] PROFILE...`. |
| kaleidl-ts | `lint(profile)` and `Finding` (`src/lint.ts`, exported from `src/index.ts`). |
| kaleidl-py | Not exposed. |
| kaleidl (pure) | Not carried (the reference has no lint). |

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

### Precono diagnostics (Ruby-only, kaleidl/kaleidl#114)

The diagnostic contract follows Precono (Precono P4): diagnostics are
`Precono::Diagnostic` values with stable `KALEIDL_*` codes declared by a
profile fragment, and telemetry flows through the declared
`kaleidl.profile` channel. The contract is carried by the two Ruby lines
only — kaleidl-ruby 0.1.37+ (audited at 0.1.38) and the pure-Ruby
reference 0.1.29; the Python, Rust and TypeScript runtimes do not declare
a Precono profile yet (the matrix above does not count the contract).

| Line | Definition | Codes | Channel and API |
| --- | --- | --- | --- |
| kaleidl-ruby (native) | `lib/kaleidl/diagnostics/profile.json`; `Kaleidl.precono_profile` / `Kaleidl.precono_channels` | `KALEIDL_UNREACHABLE_INSTANCE`, `KALEIDL_CONTEXT_WITHOUT_LABELLER`, `KALEIDL_LABELLER_WITHOUT_TEMPLATE`, `KALEIDL_DUPLICATE_LABELLER_ID`, `KALEIDL_SEQUENCE_SHADOWS_BUILTIN` (the lint findings); `KALEIDL_NO_PROFILE_ATTRIBUTE` (Asciidoctor), `KALEIDL_PROFILE_INVALID`, `KALEIDL_CLI_ERROR`; extensions `kaleidl.instance`, `kaleidl.path` | channel `kaleidl.profile` (info); `Kaleidl::Diagnostics` — per-Ractor diagnostic sink (default `StderrHandler`, `handler=` / `with_handler`), channel handler (default `NullHandler`, `channel_handler=` / `with_channel_handler`), `diagnostic` / `emit` / `warn` / `lint_diagnostics` / `log`; `Kaleidl.lint_diagnostics(profile)` returns one diagnostic per lint finding; CLI and Asciidoctor warnings are `Precono::Diagnostic` values; profile loading emits telemetry on `kaleidl.profile` |
| kaleidl (pure) | `lib/kaleidl/precono.rb`; `Kaleidl.precono_profile` / `Kaleidl.precono_channels` | `KALEIDL_ERROR`, `KALEIDL_PARSE_ERROR`, `KALEIDL_RESOLUTION_ERROR`, `KALEIDL_SEQUENCE_EXHAUSTED` | channel `kaleidl.profile` (debug); `Kaleidl::Error#diagnostic` / `Kaleidl.diagnostic_for(error)` return the `Precono::Diagnostic`; per-Ractor `Kaleidl.channel_logger` emitting `Precono::LogEvent` values to the installed handler (default `NullHandler`), `Kaleidl.channel_handler=` / `Kaleidl.log`; profile loading logs on `kaleidl.profile` |

## Fleet notes

- **Dependency floors (all repos):** kept at the current published
  versions — kaleidl-rs `rhoella 0.3.63` / `parsanol 1.8.20`; pure
  `precono ~> 0.1` / `rhoella ~> 0.3.83` / `rhoella-cldr ~> 0.2.44` /
  `lutaml ~> 0.12.48`; kaleidl-ruby `precono ~> 0.1` / `rb_sys ~> 0.9.130`
  / `magnus 0.9.5`; kaleidl-py `PyYAML>=6.0.5` / `rhoella>=0.3.58` /
  `rhoella-cldr>=0.2.44` (`parsanol~=1.8.19.1` is already the newest
  PyPI release); kaleidl-ts `js-yaml ^5.6.1` / `parsanol ^1.8.200` /
  `rhoella ^0.3.61` / `rhoella-cldr ^0.2.44`.
- **Ractor Context split (Ruby lines):** global read-only content is
  built in the main Ractor and shared; a run's profile, resolver, engine
  and labels are per-Ractor Context. The pure-Ruby reference publishes
  its shareable tier at require (`Kaleidl.publish_ractor_state!`) and
  exposes `Result#make_shareable`; the native runtime registers the
  extension Ractor-safe (`rb_ext_ractor_safe`), keeps per-Ractor state
  in `Kaleidl::Context` and `Kaleidl::Diagnostics`, and `Kaleidl.warm!`
  resolves the autoload tree for worker Ractors.
- **Fleet versions:** the core crate and the runtimes move in lockstep at
  0.1.x (audited here at 0.1.26); the pure-Ruby reference continues the
  pure gem line (0.1.29) and the native kaleidl-ruby runtime continues
  the bare-name `kaleidl` gem record (0.1.38).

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
    pure-Ruby reference carries no label manifest, lint, compiled profile
    or relabel; every runtime except the pure reference has a relabel,
    the manifest is exposed by rs, py, ts, the wasm core and the native
    Ruby CLI, the lint by rs, ts and native Ruby, and the compiled
    profile by rs, py, ts, the wasm core and native Ruby. Precono
    diagnostics are declared by the two Ruby lines only.
