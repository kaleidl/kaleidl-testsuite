# Compiled profiles (`kaleidl-profile-compiled/1`)

A profile is authored in LML (the single source of truth) or its YAML
realization, and the loaders parse it into the MN 112 instance list. The
**compiled profile** is that instance list cached as a compact JSON
envelope beside the `kaleidl-profile-compiled/1` schema tag: the loader
data without the grammar. Every runtime's compilers write the same
envelope for the same profile, and loading it restores a `Profile` that
labels exactly like the source it was compiled from.

The envelope is a public wire format: the CLI `compile` command and
`--compiled` option every runtime carries, the wasm `compile_profile*`
calls and the hosted API Worker's `POST /compile` all produce or consume
it. It is published as the testsuite's tenth JSON Schema,
[`schemas/compiled-profile.schema.json`](../schemas/compiled-profile.schema.json).

## Files

| File | What |
| --- | --- |
| [`schemas/compiled-profile.schema.json`](../schemas/compiled-profile.schema.json) | JSON Schema draft 2020-12 of the envelope; canonical `$id` `https://www.kaleidl.org/schemas/compiled-profile.schema.json` ([docs/schemas.md](schemas.md)) |
| `tools/tests/fixtures/compiled/*-compiled.json` | core `compile` output for ten representative fixture profiles |
| `tools/tests/test_compiled_profile.py` | the schema and fixture tests |
| [`schemas/index.json`](../schemas/index.json) | the schema catalogue (`kaleidl-schemas/1`), carrying the compiled-profile entry |

## Format

```json
{"schema":"kaleidl-profile-compiled/1","instances":[{"name":"DocumentContext","type":"LabelContext","properties":{"name":"document","definition":"Top-level document context"}},{"name":"NoteLabeller","type":"Labeller","properties":{"id":"note_labeller","type":"note","context":{"ref":"ClauseContext"},"sequence":{"ref":"NoteSequence"},"template":{"ref":"NoteLabelTemplate"}}}]}
```

The document is a JSON object with exactly two members:

| Member | Value |
| --- | --- |
| `schema` | the format tag, always `kaleidl-profile-compiled/1` |
| `instances` | the instance list the profile loaders produce, in the profile's order |

Each instance is the YAML realization's `{ name, type, properties }`
record: `name` is a non-empty string unique in the profile, `type` one of
the shared `data/builtins.json` `profile_instance_types`, and
`properties` the model's attributes with every reference written as a
`{"ref": "<instance or built-in sequence name>"}` mapping.

The core writes the envelope as **compact JSON** — no insignificant
whitespace and no trailing newline (`serde_json::to_vec`); the runtime
compilers produce the same bytes for the same profile. The CLI adds a
newline when it prints the envelope to stdout, and writes the file
verbatim when given an output path.

Because the compiled form is the loader's instance data, its properties
are what the *source* declared: a compiled profile of an LML profile
omits engine defaults and writes a single-valued `template` /
`global_template` as one `{"ref": ...}` mapping, while the YAML
realization spells defaults out and always lists templates. Both forms
are valid — the schema takes the same per-type property constraints as
the YAML profile (`referenceOrList` accepts either).

## Validation rules

`schemas/compiled-profile.schema.json` holds the envelope to the same
instance definitions as `profile.schema.json` — its `$defs` are that
schema's `$defs` verbatim, and the `schemas` gate fails if they drift:

- the top level is an object with exactly `schema` and `instances`, and
  `schema` is the constant `kaleidl-profile-compiled/1`;
- `instances` is an array of objects with exactly `name`, `type` and
  `properties`; `type` is one of the `profile_instance_types` enum and
  `properties` is held to that type's constraints (`LabelStyle`,
  `LabelContext`, `Labeller`, `LabelTemplate`, `NumericSequence`,
  `CharacterSequence` — reference mappings carry only `ref`, the
  template `condition` is `element_count_gt` / `element_count_eq` /
  `element_count_lt` over an integer `threshold`, and the numbering
  `format` and `expansion_rule` are closed sets);
- beyond what JSON Schema can express: instance names are unique within
  the profile, every reference resolves to a declared instance or a
  built-in registry sequence, and `properties` is present.

The loaders enforce the same rules on read (`load_profile_compiled` and
its ports run the same validation as the YAML realization), and reject
any other `schema` tag as a `ParseError` — a compiled file from another
version never labels differently from its source.

## Producers and consumers

| Runtime | Surface |
| --- | --- |
| kaleidl-rs | `COMPILED_PROFILE_SCHEMA`, `profile_to_compiled(&Profile) -> Result<Vec<u8>, Error>` (the compact bytes), `load_profile_compiled(&[u8]) -> Result<Profile, Error>`; CLI `kaleidl compile PROFILE [OUT]` and `--compiled` on `label`, `label-report`, `verify`, `manifest`, `relabel`; wasm `compile_profile(profileSource)`, `compile_profile_with_imports(profileSource, basePath, filesJson)`, `label_compiled`, `manifest_compiled`, `manifest_jsonld_compiled`, and the compiled envelope accepted beside the LML and YAML sources by `label`, `manifest`, `manifest_jsonld`, `profile_to_lml`, `label_report_json` and `Session`. |
| kaleidl-py | `COMPILED_PROFILE_SCHEMA`, `profile_to_compiled(profile) -> str`, `load_profile_compiled(source) -> Profile`, `Profile.to_compiled()`; CLI `kaleidl compile PROFILE [OUT]` and `--compiled` on `label`, `label-report`, `verify`. |
| kaleidl-ts | `COMPILED_PROFILE_SCHEMA`, `profileToCompiled(profile) -> string`, `loadProfileCompiled(source) -> Profile`; `WasmCore#compileProfile(profileSource)` / `#compileProfileWithImports(profileSource, files, basePath?)` and the compiled form accepted by `WasmCore#label`, `#manifest`, `#labelReport` and `#session`; CLI `kaleidl compile PROFILE [OUT]` and `--compiled` on `label`, `label-report`, `verify`; the hosted API Worker's `POST /compile` (with an optional `files` map for LML modules). |
| kaleidl-ruby (native) | `Kaleidl::COMPILED_PROFILE_SCHEMA`, `Kaleidl.profile_to_compiled(profile)`, `Kaleidl.load_profile_compiled(source)`, `Profile#to_compiled` over `Kaleidl::Native.profile_to_compiled` / `load_profile_compiled`; CLI `kaleidl compile PROFILE [OUT]` and `--compiled` on `label`, `label-report`, `verify`. |
| kaleidl (pure) | `Kaleidl::COMPILED_PROFILE_SCHEMA`, `Kaleidl::CompiledProfile` (`encode` / `decode`), `Kaleidl.profile_to_compiled(profile)`, `Kaleidl.load_profile_compiled(source)`, `Profile#to_compiled`; CLI `kaleidl compile PROFILE [OUT]` and `--compiled` on `label`, `label-report`, `verify`. |

The public-API parity matrix is in [docs/api-parity.md](api-parity.md).

## Verification

The committed fixtures under `tools/tests/fixtures/compiled/` are the
core's `compile` output from the LML SSOT for the fixture profiles
`anchors_label_style`, `chinese_ledger_financial_label_style`,
`cldr_plurals_label_style`, `iso_iec_label_style`, `legal_label_style`,
`mixed_join_label_style`, `mn112-sequences`, `numerals_2_label_style`,
`parent_separator_label_style` and `sequence_zoo_label_style` — together
covering every instance type and every property shape the 61 fixture
profiles compile to (including both single-reference and list template
forms). Regenerate one from a kaleidl-rs checkout with:

    kaleidl-rs/target/release/kaleidl compile \
      vectors/profiles/<stem>.lml \
      tools/tests/fixtures/compiled/<stem>-compiled.json

The schema gate (`tools/validate_schemas.rb`, run in the CI `schemas`
job) validates the ten fixtures against
`schemas/compiled-profile.schema.json`, pairs each with the instance
names and types of its fixture profile's YAML realization, checks that
the compiled schema's `$defs` equal `profile.schema.json`'s, and
validates a compiled envelope derived from every fixture profile's YAML
realization (all 61). `tools/tests/test_compiled_profile.py` checks the
schema envelope, the shared `$defs`, the catalogue entry and the
fixtures' canonical compact core form:

    bundle exec ruby tools/validate_schemas.rb
    python3 tools/build_schemas_index.py --check
    python3 tools/tests/test_compiled_profile.py

The schemas are catalogued in [docs/schemas.md](schemas.md) and listed in
the suite [README](../README.md#profile-contract); the compiled-profile
surface of every runtime is audited in
[docs/api-parity.md](api-parity.md).
