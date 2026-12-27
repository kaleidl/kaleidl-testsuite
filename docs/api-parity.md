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

Port revisions audited: kaleidl 0.1.27 (the pure-Ruby reference
implementation), kaleidl-py 0.1.25, kaleidl-rs 0.1.25, kaleidl-ts 0.1.25,
kaleidl-ruby 0.1.35, and kaleidl-testsuite v0.1.9 (December 2026; the
LML-serialization, typed-error and CLI rows re-audited after the
kaleidl-ruby 0.1.28–0.1.35 line). The
matrix is published as a page of its own at
https://www.kaleidl.org/reference/. Re-audited after the parity-closure
wave and the rhoella/CLDR tranche: the Result/Label surfaces, the
extension-dispatching loaders, the public sequence evaluation and the
rhoella catalog renderer are in every port. The common error bases are in
every port (the native Ruby runtime's typed hierarchy shipped in 0.1.28),
and every port carries the LML serialization (`profile_to_lml` /
`Profile#to_lml` / `profileToLml`).

## The reference surface (kaleidl, lib/)

| Area | Surface | Source |
| --- | --- | --- |
| Profile entry | `Kaleidl.load_profile(path)` — dispatches `.lml` / `.yaml` / `.yml` on the extension | `lib/kaleidl.rb` (`load_profile`), `lib/kaleidl/profile_loader.rb` (`load_file`) |
| LML loading | `Kaleidl::Lml::Parser.parse`, `Lml::Document`, `Lml::Instance` | `lib/kaleidl/lml/` |
| Profile | `Kaleidl::Profile` — `style`, lookups `labeller` / `labeller_by_id` / `context` / `template` / `sequence` / `element` / `label`, listings `labeller_names` / `context_names` / `template_names` / `sequence_names` | `lib/kaleidl/profile.rb` |
| Core models | `LabelStyle`, `LabelContext`, `Labeller` (+`first_template`), `LabelTemplate` (+`conditional?`), `LabelContextCondition` (+`evaluate(count)` for `element_count_gt/eq/lt`, raises `Kaleidl::Error` on an unknown type), `NumericSequence`, `CharacterSequence` (both +`value_for_position`) — typed lutaml-model classes with hash mappings | `lib/kaleidl/label_style.rb`, `label_context.rb`, `labeller.rb`, `label_template.rb`, `label_context_condition.rb`, `numeric_sequence.rb`, `character_sequence.rb` |
| Content element | `ContentElement` — `id`, `type`, `label_context`, `children`, `definition`, `number`; `add_child`, depth-first `each` | `lib/kaleidl/content_element.rb` |
| Label | `Label` — `value` (assignment), `global_value` (reference), `hierarchical`, `sequence_value`, `position`, `labeller_id`, `content_element`, runtime `element` accessor | `lib/kaleidl/label.rb` |
| Sequences | `Sequences.value_for(sequence, position, lookup:)`; `Sequences::Registry.defaults` / `.lookup` (34 built-ins from the shared `builtins.json`); `Kaleidl::Builtins`; `Sequences::Formatters.format` / `roman` / `alpha` / `arabic_indic` / `east_asian` | `lib/kaleidl/sequences.rb`, `sequences/registry.rb`, `sequences/formatters.rb` |
| Engine | `Runtime::Engine.new(profile_or_resolver, labels:)`, `#label(root)` (alias `label_document`), `result` / `resolved` readers, `Entry` struct | `lib/kaleidl/runtime/engine.rb` |
| Result | `Runtime::Result` — `Enumerable`: `add`, `each`, `size`, `empty?`, `label_for(element)`, `local_for(element)`, `global_for(element)`, `labels_by_element_id` | `lib/kaleidl/runtime/result.rb` |
| Resolver | `Runtime::Resolver` — `labeller_for_context`, `context_name`, `contexts_with_parent`, `contexts_named`, `sequence_value`, `descendant_labeller?`, `ancestor_chain`, `instance_name_of`, `parent_labeller_name`, `lookup_sequence`, `profile` | `lib/kaleidl/runtime/resolver.rb` |
| Renderer | `Runtime::Renderer.render(pattern, bindings)` — `%n` `%pn` `%parent` `%self` + `{key}` Fluent catalog (rhoella semantics: refs, selectors, CLDR plural categories via `_locale`); `Runtime::Defaults::LABEL_VOCABULARY` (English default vocabulary) | `lib/kaleidl/runtime/renderer.rb`, `lib/kaleidl/runtime/defaults.rb` |
| Errors | `Error` (common base), `ParseError`, `ResolutionError`, `SequenceExhaustedError` | `lib/kaleidl/errors.rb` |

## kaleidl-py — `python/kaleidl/__init__.py` (single module)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | `load_profile` / `ProfileLoader.load_file` dispatch on the extension (`.yaml`/`.yml` case-insensitive → YAML, anything else → LML); `load_lml` / `load_lml_file` remain for explicit use. |
| LML loading | HAVE | `load_lml`, `load_lml_file`, `profile_from_lml_tree`, `LmlError`, `LML_ARTIFACT_CHECKSUM` through the sealed parsanol `lml` artifact. |
| LML serialization | HAVE | `profile_to_lml(profile)` and `Profile.to_lml()` over `kaleidl._native.profile_to_lml`, with an identical pure-Python fallback. |
| Profile | HAVE | `Profile(instances)` over `Instance(name, type, properties)` dataclasses; `style` property and the typed lookups + listings (`labeller`, `labeller_by_id`, `context`, `template`, `sequence`, `element`, `label`, `labeller_names`, `context_names`, `template_names`, `sequence_names`). |
| Core models | MISSING | No typed model classes; `Instance.properties` with `ref` / `refs` helpers. |
| ContentElement | HAVE | `Element(type, id, context, children, definition, number)` dataclass — `add_child`, depth-first `each`; `context` field with the `label_context` property alias; carries the explicit `number`. |
| Label | HAVE | `Label(value, reference, hierarchical, sequence_value, position, labeller_id, content_element)` + `global_value` alias; no runtime `element` backref (the Result carries the identity association). |
| Engine | HAVE | `Engine(profile_or_resolver, labels=None).label(root)`; `relabel(path, subtree)` (the incremental relabel, both backends — see "Beyond the reference" below); `result` (Result), `labels` (id→Label dict), `resolved`; accepts a `Profile` or an existing `Resolver`. |
| Result | HAVE | `add`, `__iter__`, `__len__`, `is_empty`, `label_for`, `local_for`, `global_for`, `labels_by_element_id` (`engine.result`). |
| Resolver | HAVE | `profile`, `labeller_for_context`, `context_name`, `contexts_with_parent`, `contexts_named`, `sequence_value`, `descendant_labeller`, `ancestor_chain`, `instance_name_of`, `parent_labeller_name`, `lookup_sequence`; validates LabelStyle references and labeller contexts at construction. |
| Renderer + vocabulary | HAVE | `render`, `resolve_message`, `LABEL_VOCABULARY` — rhoella Fluent semantics (references, selectors, CLDR plural categories). |
| Sequences | HAVE | `value_for`, `Registry.defaults` / `.lookup`, `BUILTIN_SEQUENCE_SPECS` (34 built-ins: the 15 published, 15 amended, 4 national character sequences), `Formatters`. |
| Errors | HAVE | `KaleidlError` common base with `ParseError` / `ResolutionError` / `SequenceExhaustedError` / `LmlError`; unknown condition types raise. |

**Counts:** HAVE 12, PARTIAL 0, MISSING 1.

## kaleidl-rs — `src/lib.rs` + `src/lml.rs`

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | `load_profile(path)` dispatches `.yaml`/`.yml` (case-insensitive) via serde_yaml, everything else through the LML path; `load_yaml(source)` also public. |
| LML loading | HAVE | `load_lml`, `load_lml_file`, `profile_from_lml_tree`, `LML_ARTIFACT`, `LML_ARTIFACT_CHECKSUM`, `LmlError` (`src/lml.rs`). |
| LML serialization | HAVE | `profile_to_lml(profile)` / `write_instance(instance)` (`src/lml.rs`) — the inverse of `load_lml`, property order preserved. |
| Profile | HAVE | `pub struct Profile { instances: Vec<Instance> }` with `labeller`, `labeller_by_id`, `context`, `template`, `sequence`, `style`, `element`, `label` and the four `*_names` listings. |
| Core models | MISSING | No typed model classes; `Instance { name, instance_type, properties }` with `ref_`, `refs`, `prop_str`, `pattern`, `condition`. |
| ContentElement | HAVE | `pub struct Element { etype, id, context, definition, number, children }` — `add_child`, `iter` (`DepthFirst`); field named `etype` for `type`, with the `label_context()` accessor; carries the explicit `number`. |
| Label | HAVE | `value`, `reference`, `hierarchical`, `sequence_value`, `position`, `labeller_id`, `content_element`; identity association is in `Result`. |
| Engine | HAVE | `Engine::new<R: IntoResolver>(profile_or_resolver, labels) -> Result<Self, Error>`, `label(&tree) -> Result<&mut Self, Error>`, `relabel(path, subtree) -> Result<&mut Self, Error>` and `checkpoint()` (the incremental relabel, kaleidl/kaleidl-rs#91), `result() -> &Result`, `resolved() -> &Resolver`, public `labels: HashMap<String, Label>`; accepts a `Profile` or an existing `Resolver`. |
| Result | HAVE | `new`, `add`, `iter`, `len`, `is_empty`, `label_for`, `local_for`, `global_for`, `labels_by_element_id`. |
| Resolver | HAVE | `Resolver::new(profile)`, `context_name`, `contexts_with_parent`, `contexts_named`, `lookup_sequence`, `sequence_value`, `descendant_labeller`, `ancestor_chain`, `parent_labeller_name`, `profile`; `labeller_index_for_context` returns a profile index dereferenced via `labeller`; validates LabelStyle references and labeller contexts. |
| Renderer + vocabulary | HAVE | `render`, `resolve_message`, `Bindings`, `LABEL_VOCABULARY`, `label_vocabulary` — rhoella semantics. |
| Sequences | HAVE | `sequence_value`, `builtin_sequence`, `format_number`, `digits`, `condition_holds`; 34 built-ins. |
| Errors | HAVE | `Error` enum (`Parse` / `Resolution` / `SequenceExhausted` / `Other`) over `ParseError` / `ResolutionError` / `SequenceExhaustedError`; `LmlError` converts into `Error::Parse`. |

**Counts:** HAVE 12, PARTIAL 0, MISSING 1.

## kaleidl-ts — `src/index.ts` (+ `src/node.ts`, `src/node-loaders.ts`, `src/lml.ts`)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | Node-entry `loadProfile(path)` (async) dispatches on the lowercased extension — `.yaml`/`.yml` → the YAML loader, anything else → LML via the sealed artifact; `loadProfileFile` (sync YAML), `loadLml`, `loadLmlFile` via `src/node-loaders.ts`; the core `loadProfile(text)` keeps text-level YAML parsing; `src/node.ts` wires the sealed rhoella-cldr tables (`useNodeCldrData(artifactsPath())`). |
| LML loading | HAVE | `profileFromLmlTree`, `LML_ARTIFACT`, `LML_ARTIFACT_CHECKSUM` (`src/lml.ts`); `loadLml` / `loadLmlFile` (async, wasm) via `src/node-loaders.ts`. |
| LML serialization | HAVE | `profileToLml` / `writeInstance` (`src/lml-writer.ts`, re-exported from `src/index.ts`) — the canonical LML writer. |
| Profile | HAVE | `Profile` class with `labeller`, `labellerById`, `context`, `template`, `sequence`, `style`, `element`, `label` and the four name getters; `instances`. |
| Core models | MISSING | No typed model classes; `Instance` interface (`name`, `type`, `properties`) with `ref` / `refs` helpers. |
| ContentElement | HAVE | `Element` class (`type`, `id`, `context`, `children`, `definition`, `number`) — `addChild`, iterable (`Symbol.iterator`); constructor `labelContext` init and `labelContext` getter/setter alias; carries the explicit `number`. |
| Label | HAVE | `Label` interface: `value`, `reference`, `hierarchical`, `sequenceValue`, `position`, `labellerId`, `contentElement`. |
| Engine | HAVE | `new Engine(profileOrResolver, labels?).label(tree) -> this`; `relabel(path, subtree) -> this` (the incremental relabel, kaleidl/kaleidl-rs#91); `result` getter (Result), `resolved`; public `labels: Map<string, Label>`; accepts a `Profile` or an existing `Resolver`. |
| Result | HAVE | `add`, iterator, `size`, `length`, `isEmpty`, `labelFor`, `localFor`, `globalFor`, `labelsByElementId`. |
| Resolver | HAVE | `profile`, `labellerForContext`, `contextName`, `contextsWithParent`, `contextsNamed`, `sequenceValue`, `descendantLabeller`, `ancestorChain`, `instanceNameOf`, `parentLabellerName`, `lookupSequence`; validates LabelStyle references and labeller contexts. |
| Renderer + vocabulary | HAVE | `render`, `resolveMessage`, `ref` / `refs`, `LABEL_VOCABULARY` — rhoella semantics. |
| Sequences | HAVE | `lookupSequence`, `valueFor`, `DEFAULT_SEQUENCES`, `BUILTIN_SEQUENCE_SPECS` (34), `Formatters`, `SequenceLookup`. |
| Errors | HAVE | `KaleidlError` common base with `ParseError` / `ResolutionError` / `SequenceExhaustedError`; profile-shape failures throw `ParseError`; unknown condition types raise. |

**Counts:** HAVE 12, PARTIAL 0, MISSING 1.

## kaleidl-ruby — the native runtime gem

kaleidl-ruby 0.1.35 is the magnus extension over the Rust core; its
public surface is the runtime contract, not the gem's full model API:
`Kaleidl.load_profile` / `load_yaml` / `load_lml` return a
`Kaleidl::Profile` (`instances` of typed `Kaleidl::Instance` records —
`name`, `type`, `properties`, `ref(key)` / `refs(key)` — with `style`,
the `labeller` / `labeller_by_id` / `context` / `template` / `sequence` /
`element` / `label` lookups and the four `*_names` listings), built
directly by the native tier (`Kaleidl::Native.load_*`), as is
`Kaleidl::Native::Engine.label`'s per-element `Kaleidl::Label` structs
(`value`, `reference`, `hierarchical`, `sequence_value`, `position`,
`labeller_id`); `Kaleidl::Engine.new(profile, labels).label(tree)` returns
`self` and exposes `labels_by_element_id` (alias `labels`) of
`Kaleidl::Label` structs; `Kaleidl::ContentElement`
is the typed content tree (`id`, `type`, `context` — alias
`label_context`, `definition`, `number`, `children`; `add_child`,
`Enumerable`); `Kaleidl.sequence_value` / `lookup_sequence` expose the
sequence registry.

At 0.1.35 the native runtime raises the typed `Kaleidl::Error` /
`ParseError` / `ResolutionError` / `SequenceExhaustedError` hierarchy
mapped from the core's `Error` enum (0.1.28), carries
`Kaleidl::Profile#to_lml` (with `Kaleidl::Native.profile_to_lml`) and the
`Kaleidl::Label#global_value` alias of `reference` (0.1.28), and ships
the compiled-profile cache (`Kaleidl.profile_to_compiled` /
`load_profile_compiled`), the `kaleidl` CLI (`label`, `compile`,
`to-lml`, `validate`, `verify`), the label manifest (`label --format
manifest`) and the Asciidoctor adapter (`lib/kaleidl/asciidoctor_numbering.rb`).
`Kaleidl::Engine#relabel(path, subtree)` (over `Kaleidl::Native::Session`)
carries the incremental relabel (kaleidl/kaleidl-rs#91) — see below.

## Beyond the reference: incremental relabel (kaleidl/kaleidl-rs#91)

The pure-Ruby reference has no relabel; every other runtime gained one
(same labels as a full `label` of the edited tree, held to it by each
runtime's own suite and by `tools/fuzz.sh --relabel`, where the
reference's full label of the edited tree is the oracle):

| Runtime | Surface |
| --- | --- |
| kaleidl-rs | `Engine::relabel(&mut self, path: &[usize], subtree: &Element)`, `Engine::checkpoint()`; `Session::label(profile, labels, tree)` / `Session::relabel(path, subtree)` — the engine that keeps the labeled tree alive (what the bindings drive). |
| kaleidl-ruby | `Kaleidl::Engine#relabel(path, subtree)` over `Kaleidl::Native::Session` (`new(profile, tree, labels)`, `#relabel`, `#labels_by_element_id`). |
| kaleidl-py | `Engine.relabel(path, subtree)` on both backends (the pure walk's port; the native `kaleidl._native.Session`). |
| kaleidl-ts | `Engine#relabel(path, subtree)` (pure); `WasmCore#session(profile, tree, labels)` → `WasmSession#relabel(path, subtree)`. |
| kaleidl-wasm | `new Session(compiled, documentJson, labelsJson)`, `relabel(path, subtreeJson)` → the edited document's manifest JSON, `manifest()`. |

## Shipped since the audit / landed on main

The kaleidl-ruby 0.1.28–0.1.35 line and the pure-Ruby reference 0.1.27
shipped; the Rust core and Python rows describe 0.1.25 on the registries
with the serialization on main for the next patch.

- **kaleidl-rs 0.1.25 → next:** `profile_to_lml(profile)` /
  `write_instance(instance)` (`src/lml.rs`) — the LML serializer, the
  inverse of `load_lml`; property order preserved via serde_json
  `preserve_order`.
- **kaleidl-py 0.1.25 → next:** `profile_to_lml(profile)` and
  `Profile.to_lml()` over `kaleidl._native.profile_to_lml`, with an
  identical pure-Python fallback.
- **kaleidl-ruby 0.1.27 → next:** `Profile#to_lml`,
  `Kaleidl::Native.profile_to_lml`, the typed error hierarchy, and
  `Kaleidl::Label#global_value` (alias of `reference`).
- **kaleidl (pure) 0.1.25 → next:** `Kaleidl.load_lml(source)` /
  `Kaleidl.load_yaml(source)` module-level loaders (delegating to
  `ProfileLoader`), `Kaleidl::Label#reference` (alias of `global_value`)
  — the same entry points the native runtime exposes, so code moves
  between the two gem lines unchanged — and `Kaleidl.publish_ractor_state!`
  (the Context split's global read-only publication step: rhoella's Ractor
  state, shareable builtin caches).
- **Ractor Context split (all runtimes):** global read-only content is
  built in the main Ractor and shared; a run's profile, resolver, engine
  and labels are per-Ractor Context. Worker-side loading on Ruby 4.1 needs
  the lutaml release carrying lutaml/lutaml#1853 (0.12.37–0.12.39 compile
  model state from the worker and raise `Ractor::IsolationError` there).
- **Dependency floors (all repos):** raised to the current published
  versions — kaleidl-rs `rhoella 0.3.63` / `parsanol 1.8.20`; pure `rhoella
  ~> 0.3.79` / `rhoella-cldr ~> 0.2.44` / `lutaml ~> 0.12.37`;
  kaleidl-ruby `magnus 0.9.4` / `rb-sys 0.9.130`; kaleidl-py `PyYAML>=6.0.5`
  / `rhoella>=0.3.58` / `rhoella-cldr>=0.2.44` (`parsanol~=1.8.19.1` is
  already the newest PyPI release); kaleidl-ts `js-yaml ^4.3.3` /
  `parsanol ^1.8.200` / `rhoella ^0.3.61` / `rhoella-cldr ^0.2.44`.
- **kaleidl-ts 0.1.25:** already carries `profileToLml` /
  `writeInstance` (published 0.1.23).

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
   `< Type` takes precedence, the last `isa` wins).
