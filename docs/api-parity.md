# Public-API parity audit (kaleidl/kaleidl#28 item 3)

The Ruby gem is the reference implementation; the three ports must
expose the same public surface, not just pass the same vectors. This
audit enumerates the gem's public API from `lib/` and marks each port's
equivalent entry point:

- **HAVE** — the surface exists with equivalent semantics.
- **PARTIAL** — present but reduced (missing accessors, reduced data,
  different calling convention).
- **MISSING** — absent from the port's public surface.

Run the behavioral half of the contract with the mutual-parity runner:
`tools/parity.sh <kaleidl-gem> <kaleidl-py> <kaleidl-rs> <kaleidl-ts>`.

Port revisions audited: kaleidl 0.1.7, kaleidl-py 0.1.2,
kaleidl-rs 0.1.2, kaleidl-ts 0.1.3 (December 2026). Updated after the
parity-closure wave (py/rs/ts#8): raise-on-unknown-condition, the
`element_count` family, extension-dispatching loaders, common error
bases, and the Rust engine surface made public.

## The reference surface (kaleidl, lib/)

| Area | Surface | Source |
| --- | --- | --- |
| Profile entry | `Kaleidl.load_profile(path)` — dispatches `.lml` / `.yaml` / `.yml` on the extension | `lib/kaleidl.rb` (`load_profile`), `lib/kaleidl/profile_loader.rb` (`load_file`) |
| LML loading | `Kaleidl::Lml::Parser.parse`, `Lml::Document`, `Lml::Instance` | `lib/kaleidl/lml/` |
| Profile | `Kaleidl::Profile` — `style`, lookups `labeller` / `labeller_by_id` / `context` / `template` / `sequence` / `element` / `label`, listings `labeller_names` / `context_names` / `template_names` / `sequence_names` | `lib/kaleidl/profile.rb` |
| Core models | `LabelStyle`, `LabelContext`, `Labeller` (+`first_template`), `LabelTemplate` (+`conditional?`), `LabelContextCondition` (+`evaluate(count)` for `element_count_gt/eq/lt`, raises `Kaleidl::Error` on an unknown type), `NumericSequence`, `CharacterSequence` (both +`value_for_position`) — typed lutaml-model classes with hash mappings | `lib/kaleidl/label_style.rb`, `label_context.rb`, `labeller.rb`, `label_template.rb`, `label_context_condition.rb`, `numeric_sequence.rb`, `character_sequence.rb` |
| Content element | `ContentElement` — `id`, `type`, `label_context`, `children`, `definition`; `add_child`, depth-first `each` | `lib/kaleidl/content_element.rb` |
| Label | `Label` — `value` (assignment), `global_value` (reference), `hierarchical`, `sequence_value`, `position`, `labeller_id`, `content_element`, runtime `element` accessor | `lib/kaleidl/label.rb` |
| Sequences | `Sequences.value_for(sequence, position, lookup:)`; `Sequences::Registry.defaults` / `.lookup` (15 built-ins); `Sequences::Formatters.format` / `roman` / `alpha` / `arabic_indic` / `east_asian` | `lib/kaleidl/sequences.rb`, `sequences/registry.rb`, `sequences/formatters.rb` |
| Engine | `Runtime::Engine.new(profile_or_resolver, labels:)`, `#label(root)` (alias `label_document`), `result` / `resolved` readers, `Entry` struct | `lib/kaleidl/runtime/engine.rb` |
| Result | `Runtime::Result` — `Enumerable`: `add`, `each`, `size`, `empty?`, `label_for(element)`, `local_for(element)`, `global_for(element)`, `labels_by_element_id` | `lib/kaleidl/runtime/result.rb` |
| Resolver | `Runtime::Resolver` — `labeller_for_context`, `context_name`, `contexts_with_parent`, `contexts_named`, `sequence_value`, `descendant_labeller?`, `ancestor_chain`, `instance_name_of`, `parent_labeller_name`, `profile` | `lib/kaleidl/runtime/resolver.rb` |
| Renderer | `Runtime::Renderer.render(pattern, bindings)` — `%n` `%pn` `%parent` `%self` + `{key}` Fluent catalog (rhoella semantics); `Runtime::Defaults::LABEL_VOCABULARY` (English default vocabulary) | `lib/kaleidl/runtime/renderer.rb`, `lib/kaleidl/runtime/defaults.rb` |
| Errors | `Error` (common base), `ParseError`, `ResolutionError`, `SequenceExhaustedError` | `lib/kaleidl/errors.rb` |

## kaleidl-py — `src/kaleidl/__init__.py` (single module)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | `load_profile` / `ProfileLoader.load_file` dispatch on the extension (`.yaml`/`.yml` case-insensitive → YAML, anything else → LML), matching the gem's `load_file`; `load_lml` / `load_lml_file` remain for explicit use. |
| LML loading | HAVE | `load_lml`, `load_lml_file`, `LmlError`, `LML_ARTIFACT_CHECKSUM` through the sealed parsanol `lml` artifact — same role as `Lml::Parser`. |
| Profile | PARTIAL | `Profile(instances: dict)` + `Instance(name, type, properties)` dataclasses; only `profile.instance(name)` — no style, no typed tables, no `*_names`. |
| Core models | MISSING | No typed model classes; attributes are read from raw property dicts inside the engine. |
| ContentElement | PARTIAL | `Element(type, id, context, children)` dataclass — no `definition`, no `add_child` / `each`. |
| Label | PARTIAL | `Label(value, reference)` only — no `hierarchical`, `sequence_value`, `position`, `labeller_id`, `content_element`. |
| Engine | HAVE | `Engine(profile, labels=None).label(root) -> self`; accepts a `Profile` only (the gem also accepts a `Resolver`). |
| Result | MISSING | `engine.labels` is a plain dict id→`Label`; no `label_for` / `local_for` / `global_for` / `labels_by_element_id`. |
| Resolver | PARTIAL | `labeller_for_context`, `instance_name_of`, `ancestor_chain` only. |
| Renderer + vocabulary | HAVE | Module functions `render`, `resolve_message`, `message_table`; exported `LABEL_VOCABULARY`, `FLUENT_MAX_DEPTH` — equivalent rhoella semantics. |
| Sequences | PARTIAL | Exported `Formatters` class and `BUILTIN_SEQUENCE_SPECS`; no public `value_for` / registry (evaluation is private engine methods). |
| Errors | HAVE | `KaleidlError` common base with `ParseError` / `ResolutionError` / `SequenceExhaustedError` / `LmlError` under it; unknown condition types raise with the gem's message shape. |

**Counts:** HAVE 5, PARTIAL 5, MISSING 2.

## kaleidl-rs — `src/lib.rs` + `src/lml.rs`

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | `load_profile(path)` dispatches `.yaml`/`.yml` (case-insensitive) via serde_yaml, everything else through the LML path; `load_yaml(source)` also public — the gem's `load_profile` shape. |
| LML loading | HAVE | `load_lml`, `load_lml_file`, `profile_from_lml_tree`, `LML_ARTIFACT`, `LML_ARTIFACT_CHECKSUM`, `LmlError` (`src/lml.rs`). |
| Profile | PARTIAL | `pub struct Profile` with the instance table now public (`Profile.instances`); still untyped property access, no named lookups/tables. |
| Core models | MISSING | No typed model classes; `Instance.properties` is a raw `serde_json::Value`. |
| ContentElement | PARTIAL | `pub struct Element { etype, id, context, children }` — field named `etype` (not `type`), `id` a plain `String` (no absent-id case). |
| Label | PARTIAL | `pub struct Label { value, reference }` only. |
| Engine | HAVE | `Engine::new(profile, labels) -> Result<Self>`, `label(&tree) -> Result<&mut Self>`; public `labels: HashMap<String, Label>`. |
| Result | MISSING | No `Result` type — the `labels` map is all a consumer gets. |
| Resolver | PARTIAL | `Resolver` is public with a `profile()` accessor; the gem's full accessor set (`labeller_for_context`, `contexts_named`, …) not yet mirrored. |
| Renderer + vocabulary | HAVE | `render`, `resolve_message`, `Bindings`, `LABEL_VOCABULARY`, `FLUENT_MAX_DEPTH` public — equivalent rhoella semantics. |
| Sequences | HAVE | `sequence_value` (= `Sequences.value_for`), `builtin_sequence` (= `Registry.lookup`), `format_number`, `digits` public. |
| Errors | HAVE | `Error` enum as the common LADL base (`Parse` / `Resolution` / `SequenceExhausted` / `Other`); exhaustion is its own variant. |

**Counts:** HAVE 6, PARTIAL 4, MISSING 2.

## kaleidl-ts — `src/index.ts` (+ `src/node.ts`, `src/node-loaders.ts`, `src/lml.ts`)

| Area | Status | Delta |
| --- | --- | --- |
| `load_profile` | HAVE | Node-entry `loadProfile(path)` dispatches on the lowercased extension — `.yaml`/`.yml` → the YAML loader, anything else → LML via the sealed artifact (matches `ProfileLoader.load_file`); the core keeps text-level parsing. `loadProfileFile` (YAML-only) retained for compatibility. |
| LML loading | HAVE | `profileFromLmlTree`, `LML_ARTIFACT`, `LML_ARTIFACT_CHECKSUM` (`src/lml.ts`); `loadLml` / `loadLmlFile` (async, wasm) via `src/node-loaders.ts`. |
| Profile | PARTIAL | `Profile` / `Instance` interfaces with untyped `properties: Record<string, any>`; plain-object instance access; no typed tables. |
| Core models | MISSING | No typed model classes. |
| ContentElement | PARTIAL | `Element` interface (`type`, `id`, optional `context`/`children`) — no `definition`. |
| Label | PARTIAL | `Label { value, reference }` only. |
| Engine | HAVE | `new Engine(profile, labels?).label(tree) -> this`; public `labels: Map<string, Label>`. |
| Result | MISSING | The `labels` Map is all a consumer gets. |
| Resolver | PARTIAL | `labellerForContext`, `instanceNameOf`, `ancestorChain` only. |
| Renderer + vocabulary | HAVE | Exported `render`, `resolveMessage`, `messageTable`, `ref` / `refs`, `LABEL_VOCABULARY`, `FLUENT_MAX_DEPTH`. |
| Sequences | PARTIAL | Exported `Formatters` and `BUILTIN_SEQUENCE_SPECS`; no public `value_for` / registry lookup. |
| Errors | HAVE | `KaleidlError` common base with `ParseError` / `ResolutionError` / `SequenceExhaustedError` under it; profile-shape failures throw `ParseError`; unknown condition types raise with the gem's message shape. |

**Counts:** HAVE 5, PARTIAL 6, MISSING 1.

## Contract deltas — what a consumer would hit

1. **The `Result` surface is reference-only.** No port has
   `Runtime::Result` or the full `Label`: every port exposes a bare
   id→`{value, reference}` map (py dict, rs `HashMap`, ts `Map`), so
   `labels_by_element_id` with assignment/reference forms is portable,
   but `label_for` / `local_for` / `global_for`, the `hierarchical`
   path, `sequence_value`, `position` and `labeller_id` are not.
2. **No port has the extension-dispatching `Kaleidl.load_profile`.**
   py routes every path to the YAML loader (an `.lml` path fails),
   ts's core `loadProfile` is text+YAML-only with the file loader
   banished to the Node entry, rs has no loader at all. The
   LML/YAML realization-equivalence guarantee (RUNTIME-CONTRACT.md)
   cannot be exercised through a single call in any port.
3. **`element_count_eq` is unimplemented in all three ports** (py
   `_condition_holds`, rs `condition_holds`, ts `conditionHolds`
   handle `element_count_gt`/`_lt` only), and an unknown condition
   type silently returns false where the gem raises `Kaleidl::Error`
   (`lib/kaleidl/label_context_condition.rb`). A profile using `eq` —
   or with a typo'd type — mislabels silently on the ports.
4. **Rust stops at the engine kernel.** `Resolver`, the renderer, the
   sequence model and the default vocabulary are private, and
   `Profile`'s instance table is private: a Rust consumer cannot reuse
   sequence evaluation or rendering, nor build/inspect a `Profile`
   outside the LML loaders or serde.
5. **Error taxonomy is not portable.** No common base anywhere (py
   `ValueError` subclasses, ts `Error` subclasses, rs two unrelated
   structs), and rs has no `SequenceExhaustedError` — callers cannot
   distinguish parse vs resolution vs exhaustion across runtimes.
