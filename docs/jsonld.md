# JSON-LD label manifest (`kaleidl-label-manifest-jsonld/1`)

The label manifest records, for every labeled element of a document, the
full provenance behind its label — the two rendered forms, the
hierarchical path, the raw sequence value, the 1-based position, the
assigning labeller and the optional document-unique anchor
([`RUNTIME-CONTRACT.md`](../RUNTIME-CONTRACT.md), "Label manifests").
The JSON-LD projection wraps that same record in a JSON-LD envelope so
standards pipelines and agents get a machine-readable addressing layer:
each element is a typed node in the kaleidl vocabulary and `anchor`
doubles as a stable fragment identifier (ISO/IEC SMART Information Model
2.0 / W3C Web Annotation style targeting). The
[SMART Information Model 2.1 crosswalk](smart-information-model.md) maps
the manifest's members to the IEC & ISO Information Model for SMART
content 2.1 terminology, with a worked example
([`docs/smart-manifest-example.jsonld`](smart-manifest-example.jsonld)).

The projection is **derived only** — it adds no labeling semantics. It
is a deterministic re-shaping of the existing manifest map. The
conformance kit checks it on all six built-in runtimes through its
`--manifest-jsonld` runner mode: the runner prints the JSON-LD envelope
and the kit compares it with the committed fixture — exact JSON
equality, key order included (see "Verification status" below).

## Files

| File | What |
| --- | --- |
| `schemas/label-manifest-jsonld.schema.json` | JSON Schema draft 2020-12 of the envelope; canonical `$id` `https://www.kaleidl.org/schemas/label-manifest-jsonld.schema.json` ([docs/schemas.md](schemas.md)) |
| `vectors/expected/golden-tree-manifest-jsonld.json` | the golden-tree manifest as JSON-LD (every `anchor` null) |
| `vectors/expected/anchors-tree-manifest-jsonld.json` | the anchors-tree manifest as JSON-LD (the rendered anchors) |
| `tools/build_jsonld_manifest.py` | the deterministic converter and `--check` gate |
| `tools/tests/test_jsonld_manifest.py` | the fixtures, schema and `--check` tests |
| [`docs/smart-information-model.md`](smart-information-model.md) | the [SMART Information Model 2.1 crosswalk](smart-information-model.md) of the manifest, with the worked example [`docs/smart-manifest-example.jsonld`](smart-manifest-example.jsonld) and the term fixture `tools/fixtures/smart-im-2.1-terms.json` |

The fixtures are generated from the manifest maps
(`vectors/expected/*-manifest.json`) — never hand-written:

    python3 tools/build_jsonld_manifest.py           # regenerate both fixtures
    python3 tools/build_jsonld_manifest.py --check   # CI up-to-date gate
    python3 tools/build_jsonld_manifest.py <manifest.json> <out.json> [--check]

An edit to a manifest map without the regenerated JSON-LD fixture fails
`--check` (run in the CI `schemas` job), like the convention and flavor
catalogues. The schemas gate (`tools/validate_schemas.rb`) validates both
fixtures against `schemas/label-manifest-jsonld.schema.json` and checks
that each fixture's entries agree with its manifest map.

The schema declares its canonical `$id`
(`https://www.kaleidl.org/schemas/label-manifest-jsonld.schema.json`, the
URL the site serves it at) and is listed in the schema catalogue
[`schemas/index.json`](../schemas/index.json) (`kaleidl-schemas/1`); see
[docs/schemas.md](schemas.md) for every schema and its `$id`.

## Format

```json
{
  "@context": {
    "@vocab": "https://www.kaleidl.org/ns#",
    "labels": { "@container": "@list" }
  },
  "@type": "LabelManifest",
  "schema": "kaleidl-label-manifest-jsonld/1",
  "labels": [
    {
      "@type": "ElementLabel",
      "element": "scope",
      "assignment": "1",
      "reference": "Clause 1",
      "hierarchical": "1",
      "sequence_value": "1",
      "position": 1,
      "labeller_id": "clause_labeller",
      "anchor": null
    }
  ]
}
```

(The golden-tree entry above; the full fixture carries all 17 labeled
elements of `golden-tree`, in document order.)

### Envelope members

| Member | Type | Meaning |
| --- | --- | --- |
| `@context` | object | `@vocab` is `https://www.kaleidl.org/ns#`; `labels` is declared with `@container: "@list"` so the manifest's document order survives RDF conversion |
| `@type` | `"LabelManifest"` | expands to `https://www.kaleidl.org/ns#LabelManifest` |
| `schema` | `"kaleidl-label-manifest-jsonld/1"` | the format identifier |
| `labels` | array of `ElementLabel` | one entry per manifest map entry, in the manifest's order |

### `ElementLabel` members

The member names and types are the manifest's own:

| Member | Type | Meaning |
| --- | --- | --- |
| `@type` | `"ElementLabel"` | expands to `https://www.kaleidl.org/ns#ElementLabel` |
| `element` | string (non-empty) | the element's `id` — the manifest map's key |
| `assignment` | string | the label as assigned on the element (`value` in the reference model) |
| `reference` | string | the reference form (`global_value`; ISO rule: term word on first-level references only — `Clause 1`, bare `1.1`) |
| `hierarchical` | string or null | the ancestor-chain path (`1.1`, `A.1.a`); null without a sequence |
| `sequence_value` | string or null | the raw sequence value (`1`, `IV`, `a`); null without a sequence |
| `position` | integer (>= 1) or null | the 1-based position among like-labeled siblings; null when the element takes no sequence position |
| `labeller_id` | string or null | the assigning labeller's `id`; null when it declares none |
| `anchor` | string or null | the document-unique anchor rendered from the assigning labeller's `anchor` pattern; null when the labeller declares no anchor pattern (or it renders empty). **Always present**, unlike the manifest map where a runtime predating anchors may omit it |

### Ordering, determinism and serialization

- `labels` carries one `ElementLabel` per entry of the existing manifest
  map, in exactly that manifest's order and under that manifest's rules:
  elements without an id are omitted; a repeated id keeps its first
  position and takes the last label.
- The key order is fixed for byte-for-byte parity: top level `@context`,
  `@type`, `schema`, `labels`; each entry `@type`, `element`,
  `assignment`, `reference`, `hierarchical`, `sequence_value`,
  `position`, `labeller_id`, `anchor` (manifest member order with
  `anchor` last).
- The serialized form is pretty-printed JSON (2-space indent, UTF-8, raw
  non-ASCII) with a trailing newline — the same shape as the manifest
  JSON.
- An empty manifest still emits the envelope with `"labels": []`.

## Relationship to the manifest and the anchors map

```
manifest map (*-manifest.json)  ──projection──▶  JSON-LD manifest (*-manifest-jsonld.json)
        │
        └── non-null `anchor` projection ──▶  anchors map (*-anchors.json)
```

- The **manifest map** is the source of truth of the projection. Every
  `ElementLabel` is one manifest entry: `element` is the map key;
  `assignment`, `reference`, `hierarchical`, `sequence_value`,
  `position`, `labeller_id` and `anchor` are the manifest entry's own
  members, with an absent optional `anchor` equal to `null`.
- The **anchors map** (`{ "<id>": "<anchor>" }`) is independently the
  non-null `anchor` projection of the same manifest; the JSON-LD
  `anchor` member is the same string, so an anchors-map entry is the
  same fragment identifier.
- The projection does not change ordering, filtering or duplicate-id
  handling — it inherits them from the manifest it projects.

## Consumer usage

- **Terms.** Because `@vocab` is `https://www.kaleidl.org/ns#`, the
  unqualified names expand to `https://www.kaleidl.org/ns#LabelManifest`,
  `#ElementLabel`, `#element`, `#assignment`, `#reference`,
  `#hierarchical`, `#sequence_value`, `#position`, `#labeller_id` and
  `#anchor`. A JSON-LD processor (or an RDF triplestore / SPARQL
  endpoint) sees the envelope as a `LabelManifest` node with an ordered
  `labels` list of `ElementLabel` nodes (blank nodes — entries carry no
  `@id` of their own; address an element by its `element` id or by its
  `anchor`).
- **Fragment identifiers.** `anchor` is a document-unique string (e.g.
  `clause-1`, `note-1-2`); append it as a URL fragment (`doc.html#clause-1`)
  to target an element in standards-as-data pipelines. `null` means the
  element has no anchor.
- **Lookup.** Match `element` against the content tree's element `id`
  to join labels to the source document; the two rendered label forms
  are `assignment` (as printed on the element) and `reference` (as
  referenced from another element).
- **Order.** `labels` is an `@list`: RDF triples keep the manifest's
  document order, so a consumer walking the list sees elements in
  tree order.

## Verification status

- Generated and pinned in this repository:
  `python3 tools/build_jsonld_manifest.py --check` and
  `python3 -m unittest discover -s tools/tests -v` (the JSON-LD
  manifest tests), plus the schema gate
  (`bundle exec ruby tools/validate_schemas.rb`).
- Runtimes expose the projection as their own export (`manifest_jsonld`
  / `manifest_jsonld_json` in the reference core and wasm, `--format
  jsonld` on the command lines, matching methods in the Python and
  TypeScript ports and both Ruby lines; kaleidl/kaleidl-rs#161 and the
  parallel runtime issues).
- **Conformance-kit runner mode** (kaleidl/kaleidl-testsuite#163).
  `tools/conformance.py` checks the projection on every runtime through
  the runner mode `--manifest-jsonld <profile> <document> [catalog]`:
  same arguments as `--manifest`, one JSON object — the JSON-LD
  envelope — on stdout, exit 0. A runner that does not implement the
  mode exits 3 with the reason; the kit records that fixture under
  `skipped` rather than failing. For every vector run whose expected
  directory has a `<name>-manifest-jsonld.json` (today `golden-tree` and
  `anchors-tree`), the kit compares the runner's output with the
  committed fixture — exact JSON equality, key order significant — and
  reports the counts in the result JSON's `jsonld` section (`checked` /
  `skipped` / `failures` and one `runs` entry per fixture, status
  `identical`, `differs` or `skipped`). The `checked.expected` count
  includes the JSON-LD fixtures (75 expected artifacts on the 0.1.14
  corpus, 73 before them).
- All six built-in runtimes implement the mode through their real
  JSON-LD export: the reference core's `kaleidl manifest --format
  jsonld`; `Result.manifest_jsonld_json()` in kaleidl-py;
  `Result#manifestJsonLdJson()` in kaleidl-ts;
  `Kaleidl::Engine#manifest_jsonld_json` in both Ruby lines (native and
  pure); and the wasm package's `manifest_jsonld` /
  `manifest_jsonld_compiled` exports (with `Session#manifest_jsonld()`
  after a relabel). A wasm package built before kaleidl/kaleidl-rs#161
  exits 3 with the reason.
- `tools/contract_matrix.py` also checks the core CLI's `kaleidl
  manifest --format jsonld` output against the fixtures byte for byte
  (key order included) in the contract workflow, alongside the manifest
  maps.
