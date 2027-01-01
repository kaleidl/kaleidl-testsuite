# JSON Schemas (`https://www.kaleidl.org/schemas/`)

`schemas/` holds the suite's ten JSON Schema artifacts (draft 2020-12,
`"$schema": "https://json-schema.org/draft/2020-12/schema"`). Together
they pin the compatibility surface every runtime depends on: the
`mn112/1` profile, the content-tree documents, the expected labels maps
and the derived artifacts. The site serves the directory at
[`https://www.kaleidl.org/schemas/`](https://www.kaleidl.org/schemas/)
(kaleidl/kaleidl.github.io), so every schema declares a canonical `$id`
and the directory carries a machine-readable catalogue,
[`schemas/index.json`](../schemas/index.json) (`kaleidl-schemas/1`).

## Canonical `$id`s

Every `schemas/*.schema.json` file carries `$id` right after `$schema`:

    "$id": "https://www.kaleidl.org/schemas/<file>"

The URL is the file's own name under `https://www.kaleidl.org/schemas/`
— e.g. `https://www.kaleidl.org/schemas/profile.schema.json`. A schema
can therefore be fetched and referenced by URI, and a validator can
resolve `$ref`s against it. The `$id` is derived from the filename, so
renaming a schema file changes its URI — treat a rename like breaking the
contract and version it with the snapshot (see the README's "Schema
versioning").

| Schema | Canonical `$id` | What it validates | `applies_to` |
| --- | --- | --- | --- |
| [`profile.schema.json`](../schemas/profile.schema.json) | `https://www.kaleidl.org/schemas/profile.schema.json` | the `mn112/1` profile, YAML realization — `schema` + `instances`, each instance exactly `{ name, type, properties }`; the `type` and numbering `format` enums mirror `data/builtins.json` (`profile_instance_types`, `formats`), with per-type property constraints for `LabelStyle`, `LabelContext`, `Labeller`, `LabelTemplate`, `NumericSequence` and `CharacterSequence` | `vectors/profiles/*.yaml` |
| [`compiled-profile.schema.json`](../schemas/compiled-profile.schema.json) | `https://www.kaleidl.org/schemas/compiled-profile.schema.json` | the compiled-profile cache envelope (`kaleidl-profile-compiled/1`) — `schema` + `instances`, the same instance list the YAML realization carries, held to `profile.schema.json`'s `$defs` (shared verbatim); the CLI `compile` / `--compiled`, wasm `compile_profile*` and Worker `/compile` wire format ([docs/compiled-profiles.md](compiled-profiles.md)) | `tools/tests/fixtures/compiled/*-compiled.json` |
| [`document.schema.json`](../schemas/document.schema.json) | `https://www.kaleidl.org/schemas/document.schema.json` | the content-tree document — `{ name, description, root, labels? }`, an element being `{ type, id, context?, number?, definition?, children? }`; also the host i18n vocabulary definition (`documents/labels-*.json`) and the relaxed `lintDocument` definition for the document-lint tree (ids optional, empty or repeated) | `vectors/documents/**/*-tree.json`, `vectors/documents/labels-*.json` |
| [`expected.schema.json`](../schemas/expected.schema.json) | `https://www.kaleidl.org/schemas/expected.schema.json` | the expected labels map — `{ "<element-id>": { assignment, reference } }`: the two label forms, and no others | `vectors/expected/**/*-labels*.json` |
| [`manifest.schema.json`](../schemas/manifest.schema.json) | `https://www.kaleidl.org/schemas/manifest.schema.json` | the label manifest — `{ "<element-id>": { assignment, reference, hierarchical, sequence_value, position, labeller_id, anchor? } }`: the full provenance record, the nilable members null when absent, `anchor` optional (a runtime that predates anchors omits it) | `vectors/expected/*-manifest.json` |
| [`label-manifest-jsonld.schema.json`](../schemas/label-manifest-jsonld.schema.json) | `https://www.kaleidl.org/schemas/label-manifest-jsonld.schema.json` | the JSON-LD label manifest envelope (`kaleidl-label-manifest-jsonld/1`) — `@context` (`@vocab` `https://www.kaleidl.org/ns#`), `@type`, `schema`, `labels` as an ordered list of `ElementLabel` nodes ([docs/jsonld.md](jsonld.md), [SMART Information Model 2.1 crosswalk](smart-information-model.md)) | `vectors/expected/*-manifest-jsonld.json` |
| [`anchors.schema.json`](../schemas/anchors.schema.json) | `https://www.kaleidl.org/schemas/anchors.schema.json` | the expected anchors map — `{ "<element-id>": "<anchor>" }`: the rendered non-empty anchors in document order (the manifest's non-null `anchor` projection) | `vectors/expected/**/*-anchors.json` |
| [`document-lint.schema.json`](../schemas/document-lint.schema.json) | `https://www.kaleidl.org/schemas/document-lint.schema.json` | the expected document-lint findings — an array of `{ code, severity, element, message }` with the four rule codes, the two severities, the element id or null, and the exact message; order is significant | `vectors/expected/document-lint.json` |
| [`label-report.schema.json`](../schemas/label-report.schema.json) | `https://www.kaleidl.org/schemas/label-report.schema.json` | the expected label report — `{ labels, anchors, errors }`: the rendered labels (two forms), their anchors, and the ordered `{ element, code, message }` errors | `vectors/expected/*-report.json` |
| [`conformance.schema.json`](../schemas/conformance.schema.json) | `https://www.kaleidl.org/schemas/conformance.schema.json` | the conformance kit result (`kaleidl-conformance/1`) produced by `tools/conformance.py` ([docs/conformance-kit.md](conformance-kit.md)) | `tools/tests/fixtures/conformance-result.json` |

`applies_to` patterns are repo-relative globs; they mirror the file
classes of `tools/validate_schemas.rb`.

## `schemas/index.json` (`kaleidl-schemas/1`)

The machine-readable catalogue covers every `schemas/*.schema.json` file
exactly once, in a fixed order: `profile`, `compiled-profile`,
`document`, `expected`,
`manifest`, `label-manifest-jsonld`, `anchors`, `document-lint`,
`label-report`, `conformance`.

```json
{
  "schema": "kaleidl-schemas/1",
  "schemas": [
    {
      "name": "profile",
      "file": "profile.schema.json",
      "id": "https://www.kaleidl.org/schemas/profile.schema.json",
      "title": "MN 112 label style profile — the mn112/1 YAML realization",
      "description": "The profile contract of this suite: ...",
      "applies_to": [
        "vectors/profiles/*.yaml"
      ]
    }
  ]
}
```

(Abridged: the committed file carries all ten entries with their full
titles and descriptions.)

| Member | Type | Meaning |
| --- | --- | --- |
| `schema` | `"kaleidl-schemas/1"` | the catalogue format identifier |
| `schemas` | array of entries | one entry per `schemas/*.schema.json` file, in catalogue order |

Each entry carries exactly:

| Member | Type | Meaning |
| --- | --- | --- |
| `name` | string | the short schema name (the filename without `.schema.json`) |
| `file` | string | the filename under `schemas/` |
| `id` | string | the canonical `$id`, `https://www.kaleidl.org/schemas/<file>`; equals the schema's own `$id` |
| `title` | string | copied from the schema's `title` |
| `description` | string | copied from the schema's `description` |
| `applies_to` | array of strings | the repo-relative globs of the vectors the schema validates |

### Generation and determinism

`schemas/index.json` is generated from the schema files by
`tools/build_schemas_index.py` — never hand-written:

    python3 tools/build_schemas_index.py           # regenerate schemas/index.json
    python3 tools/build_schemas_index.py --check   # CI up-to-date gate

The title, description and `$id` are read from each schema file, so an
edited schema without the regenerated catalogue fails `--check` (run in
the CI `schemas` job). A new `schemas/*.schema.json` file must also be
registered in the generator's `CATALOGUE` (name, file, `applies_to`),
which is what fixes its place in the catalogue order. The output is
UTF-8, pretty-printed with a 2-space indent and a trailing newline, with
the key order above — the site vendors `schemas/` and `schemas/index.json`
byte-for-byte at a pinned commit, so nothing in the output may vary
between runs.

## Verification

The CI `schemas` job and the self-tests check the schemas and the
catalogue:

    bundle exec ruby tools/validate_schemas.rb          # schema gate
    python3 tools/build_schemas_index.py --check        # catalogue up to date
    python3 -m unittest discover -s tools/tests -v      # tools/tests/test_schemas_index.py

`tools/validate_schemas.rb` validates every schema against the draft
2020-12 meta-schema and asserts its `$id` is
`https://www.kaleidl.org/schemas/<basename>`; it also checks that every
`schemas/*.schema.json` file appears in `schemas/index.json` exactly once
and vice versa, that names, files and ids are unique, that ids match the
schemas' own `$id`s, that titles and descriptions agree with the schemas,
and that every `applies_to` pattern matches at least one file.
`tools/tests/test_schemas_index.py` repeats the catalogue assertions
independently and covers the generator's `--check` drift detection;
`tools/tests/test_compiled_profile.py` checks the compiled-profile schema
and its fixtures ([docs/compiled-profiles.md](compiled-profiles.md)).
`tools/validate_schemas.rb` also validates the committed compiled-profile
fixtures against `compiled-profile.schema.json`, a compiled envelope
derived from every fixture profile's YAML realization, and that the
compiled schema's `$defs` equal `profile.schema.json`'s.
