# SMART Information Model 2.1 crosswalk

The JSON-LD label manifest (`kaleidl-label-manifest-jsonld/1`,
[docs/jsonld.md](jsonld.md)) is Kaleidl's **addressing layer** for a
document's labeled elements: for every labeled element it records the
element id, the two rendered label forms, the hierarchical path, the raw
sequence value, the 1-based position, the assigning labeller and the
optional document-unique anchor. The IEC & ISO **Information Model for
SMART content** (SMART IM) is the RDF model of the content those elements
belong to — publication documents, clauses, provisions, supplements and
term entries — published with SKOS taxonomies, SHACL shapes and JSON-LD
contexts that use W3C Web Annotation targeting.

This document is the crosswalk between the two: it maps the manifest's
members to the SMART IM 2.1 terminology they correspond to, marks how
tight each correspondence is, and states what the IM does not define and
Kaleidl adds. It is a documentation-level mapping — the manifest format
stays `kaleidl-label-manifest-jsonld/1` and no vector or schema changes.

## Files

| File | What |
| --- | --- |
| `docs/smart-information-model.md` | this crosswalk |
| `docs/smart-manifest-example.jsonld` | the worked example: the anchors-tree manifest overlaid with SMART IM 2.1 terms |
| `tools/fixtures/smart-im-2.1-terms.json` | the IM 2.1 terms and IRIs used here, with the CC BY-SA 4.0 attribution |
| `tools/tests/test_smart_information_model.py` | the example, fixture and crosswalk tests |

## Sources and attribution

- **IEC & ISO Information Model for SMART content**, version **2.1.0**
  (2026-11-24), published by the IEC & ISO Single Delivery Unit as the
  Python package `information-model` 2.1.0 on PyPI;
  <https://smartsdu.org/informationmodel> (documentation:
  <https://smartsdu.bitbucket.io/docs/im/dev/>). The IM is an OWL core
  ontology (`smart` = `https://w3id.org/standards/smart/ontologies/core/`),
  eight SKOS taxonomies (bindingness, provision, provision supplement,
  publication, publication component, term form, part of speech,
  identifier type), SHACL shapes (JSON-LD and Turtle) and JSON-LD
  contexts (`https://w3id.org/standards/smart/jsonldcontext/vocab`).
- **License: CC BY-SA 4.0**
  (<https://creativecommons.org/licenses/by-sa/4.0/>). The IM is
  © IEC & ISO; the terms reproduced in this repository
  (`tools/fixtures/smart-im-2.1-terms.json`) are the subset the crosswalk
  uses, with that attribution. The full vocabulary is not vendored.
- **Kaleidl's side** is this repository: the JSON-LD label manifest
  (`docs/jsonld.md`, `schemas/label-manifest-jsonld.schema.json`,
  kaleidl/kaleidl-testsuite#151).

The IM's JSON-LD context spells the schema.org prefix `schemaorg`; the
crosswalk and the example use the conventional `schema` prefix for the
same namespace (`https://schema.org/`). Every other prefix is the IM
context's own: `smart`, `oa`, `skos`, `skosxl`, `dcterms`, `dcat`, `rdf`.

## How the manifest relates to the IM 2.1

- The manifest is the **addressing layer**. Every `ElementLabel` carries
  `element` (the join key into the content tree), the rendered
  `assignment` and `reference` strings, the `hierarchical` path, the raw
  `sequence_value`, the 1-based `position`, the `labeller_id` and the
  optional `anchor` (a document-unique fragment identifier). The manifest
  is a derived, deterministic projection of the manifest map — it adds no
  labeling semantics.
- The IM is the **content and knowledge model**. It defines the classes
  and properties of the publication document, its clauses, provisions,
  supplements and term entries, the representations (`dcat:distribution`)
  that address them with Web Annotation selectors, identifiers,
  controlled vocabularies and SHACL validation.
- **Neither subsumes the other.** The manifest gives the IM consumer what
  the IM leaves to the labeling and rendering pipeline: the rendered
  label strings, the labeller provenance, the sequence state, the chained
  hierarchical path and the anchor. The IM gives the manifest consumer
  typed RDF classes, relations and shapes for the content the labels
  address.
- **Joining them.** `element` joins a manifest entry to the host content
  tree's element `id`; the element's `type` selects the IM class
  (`clause` / `subclause` → `smart:Clause`, `note` / `example` →
  `smart:ProvisionSupplement`, and so on); the `anchor` is the fragment
  (`doc.html#clause-1`) a consumer can match to an IM representation's
  selector; `hierarchical` matches `smart:hasSectionNumber` on the
  representation.
- **An overlay, not a format change.** The example below keeps every
  manifest member verbatim and adds IM vocabulary alongside; the
  `kaleidl-label-manifest-jsonld/1` envelope and its schema are
  untouched.

## What the IM 2.1 defines (the terms used here)

- **Documents, clauses, provisions, supplements.** `smart:PublicationDocument`
  is the publication itself (`dcterms:title`, identifiers, and its
  `dcat:distribution` representations). `smart:Clause` is a
  `smart:ProvisionSet`: the IM's scope note says `smart:Clause` covers
  subclauses. `smart:Provision` is a provision of the document, with
  eight subclasses — `smart:Requirement`, `smart:Recommendation`,
  `smart:Permission`, `smart:Instruction`, `smart:Statement`,
  `smart:Capability`, `smart:Possibility` and
  `smart:ExternalConstraint` — classified by `smart:hasProvisionType`
  (`smart:ProvisionType`, governing or assertional) and
  `smart:hasBindingnessType` (`smart:BindingnessType`, normative or
  informative). A provision links its supplements with `smart:hasSupplement`
  → `smart:ProvisionSupplement`, whose kind is `smart:hasSupplementType`
  → `smart:ProvisionSupplementType` (note, example, footnote).
- **Representations and addressing.** Each provision, clause and term
  entry has one or more representations: `dcat:distribution` to a
  `dcat:Distribution` that is also an `oa:SpecificResource`, with
  `dcat:downloadURL` and `oa:hasSource`; the selected fragment is
  `oa:hasSelector` — an `oa:XPathSelector` for a clause, an
  `oa:RangeSelector` (refined by an `oa:TextPositionSelector`) for a
  provision. A clause or term entry's section number within a
  representation is `smart:hasSectionNumber`, attached to the
  representation rather than to the clause. Adjacent representations are
  ordered with `smart:isSuccessorOf`.
- **References and annotations.** `dcterms:references` relates a provision
  to the Clause, PublicationDocument or TermEntry it cites.
  `oa:Annotation` targets an `oa:SpecificResource` with `oa:hasTarget`
  and carries its content as `oa:hasBody`.
- **Terms and definitions.** `smart:TermEntry` (a `skos:Concept`) with its
  terms as `smart:Term` (`skosxl:Label`) labelled via `skosxl:prefLabel`
  and `skosxl:literalForm`; SKOS concepts use `skos:prefLabel`, and
  `skos:notation` is declared as an annotation property in the core
  ontology.
- **Identifiers and hierarchy.** `schema:identifier` on any `smart:Entity`
  points to a `schema:PropertyValue` with `schema:propertyID` and
  `rdf:value`. `dcterms:isPartOf` / `dcterms:hasPart` link a clause to its
  parent clause and to the publication document.
- **Shapes and contexts.** The SHACL shapes (under
  `schemas/shacl/jsonld/`) state the required properties;
  `jsonldcontext/vocab.json` is the IM's JSON-LD context.

## Crosswalk

Mapping strength, used in the table:

- **exact** — the same concept with the same structure; none of the
  manifest's members is exact. The IM defines no label-manifest
  vocabulary, so every correspondence is either **close** (the same role,
  with a structural difference: carrier, cardinality or a join) or
  **contextual** (a usable primitive from the IM's context, overlaid
  where the IM defines no such concept).
- **close** — same role, different carrier or structure.
- **contextual** — an overlay on an IM vocabulary primitive; the IM
  defines no such concept for the manifest member.

| Kaleidl (`kaleidl-label-manifest-jsonld/1`) | SMART IM 2.1 term(s) | Mapping | Notes |
| --- | --- | --- | --- |
| `LabelManifest` envelope, `schema` (`kaleidl-label-manifest-jsonld/1`) | `smart:PublicationDocument`, `dcterms:hasPart` | contextual | The envelope is an addressing layer over one document's labeled elements, not a description of the document: the IM describes the publication document itself (`smart:PublicationDocument`) and links its parts through `dcterms:hasPart` / `dcterms:isPartOf`. The IM has no manifest class or format; `schema` is Kaleidl's own format identifier. |
| `labels` (ordered `@list`) | `smart:isSuccessorOf` | contextual | Document order is the manifest's ordered list (JSON-LD `@container: "@list"`). The IM orders adjacent representations with `smart:isSuccessorOf` on an `oa:SpecificResource` (at most one predecessor), not with a list member. |
| `ElementLabel` (entry node) | `smart:Clause`, `smart:ProvisionSet`, `smart:Provision`, `smart:ProvisionSupplement` | close | By the content tree's element `type` — the manifest entry does not carry it, so the type is joined through `element` against the document: `clause` / `subclause` → `smart:Clause` (a subclass of `smart:ProvisionSet`, whose scope note covers subclauses); `note` / `example` / `footnote` → `smart:ProvisionSupplement` (attached to its provision through `smart:hasSupplement` and classified by `smart:hasSupplementType` → `smart:ProvisionSupplementType`); provision wording → one of the eight `smart:Provision` subclasses (`smart:Requirement`, `smart:Recommendation`, `smart:Permission`, `smart:Instruction`, `smart:Statement`, `smart:Capability`, `smart:Possibility`, `smart:ExternalConstraint`), classified by `smart:hasProvisionType` (`smart:ProvisionType`). Kaleidl labels document structure, not provision wording: only a host tree that types elements as provisions maps to `smart:Provision`. |
| `element` | `smart:Entity`, `schema:identifier`, `schema:PropertyValue`, `schema:propertyID`, `rdf:value` | close | Both identify the node. In the IM, `schema:identifier` is the identifier of a `smart:Entity` and its objects are `schema:PropertyValue` nodes carrying `schema:propertyID` and `rdf:value` (e.g. document identifiers such as URNs). Kaleidl's `element` is the host content tree's element `id` — the manifest map's key, an internal join key, not a publication-level identifier. The example overlays `schema:identifier` with `propertyID: "element"` and `rdf:value: "<element>"`. |
| `@id` / `anchor` | `oa:SpecificResource`, `oa:hasSource`, `oa:hasSelector`, `oa:XPathSelector`, `oa:hasTarget` | close | `anchor` is a document-unique fragment identifier (`doc.html#clause-1`) rendered from the assigning labeller's anchor pattern; the example uses `doc URL + "#" + anchor` as the node's `@id`, and leaves `anchor: null` entries as blank nodes. The IM locates a Clause or Provision inside a representation with `dcat:distribution` → `oa:SpecificResource` (`oa:hasSource` the representation, `oa:hasSelector` an `oa:XPathSelector` for a Clause or an `oa:RangeSelector` for a Provision), and an `oa:Annotation` targets a `SpecificResource` with `oa:hasTarget`. Kaleidl's anchor is a bare string, not an `oa:Selector`: the manifest carries no XPath, character offsets or range. |
| `assignment` | `skos:notation`, `skosxl:Label`, `skosxl:literalForm` | contextual | `assignment` is the rendered label printed on the element (`1.1`, `NOTE`, `see Clause 2`), produced by the labeller's templates. The IM defines no rendered-assignment property for clauses or provisions: content is identified by `dcterms:title` (the heading) and `smart:hasSectionNumber` (a section number on the representation). `skos:notation` — an annotation property in the IM core ontology — or a `skosxl:Label` with `skosxl:literalForm` can carry the string as an overlay; the IM uses `skosxl:Label` for `smart:Term` labels. The example overlays `skos:notation`. |
| `reference` | `dcterms:references`, `oa:Annotation`, `oa:hasTarget`, `oa:hasBody` | contextual | `reference` is the reference form another element uses when citing this one (`Clause 1` vs bare `1.1`) — a rendered string, not a graph edge. The IM relates a `smart:Provision` to what it cites via `dcterms:references` (`smart:Clause`, `smart:PublicationDocument` or `smart:TermEntry`), and models an annotation as an `oa:Annotation` with an `oa:hasTarget` (`oa:SpecificResource`) and an `oa:hasBody` (`smart:Clause`, `smart:Provision`, `smart:ProvisionSupplement`, `skos:Concept` or `smart:Entity`, among others). The example overlays the anchors-tree reference element (`r1`, whose content-tree `target` is `c2`) as an `oa:Annotation` with `oa:hasTarget` and `dcterms:references` to the target clause. |
| `hierarchical` | `smart:hasSectionNumber` | close | `hierarchical` is the ancestor-chain path (`1.1`, `A.1.a`) the engine chains through the parent labellers and their `hierarchical_separator`. The IM's `smart:hasSectionNumber` (a string) is the section number of a clause or term entry within a representation, attached to the `oa:SpecificResource` (`dcat:distribution`) rather than to the `smart:Clause` itself, and at most once. Same section-number role, different carrier; the IM defines no chained-path join, annex lettering or separator. For supplement elements (`note`, `example`) the manifest's `hierarchical` is the clause path the supplement sits in. |
| `sequence_value` | `skos:notation`, `smart:isSuccessorOf` | contextual | The raw sequence value at the element's position (`1`, `IV`, `a`) — numbering state from the labeller's sequence. The IM has no sequence-value member: `skos:notation` can carry the literal as an overlay, and `smart:isSuccessorOf` records only that one representation follows another. |
| `position` | `smart:isSuccessorOf` | contextual | The 1-based position among like-labeled siblings — counting state (scoped per context and per parent labeller, resetting per context). The IM defines no positions, counts or resets; `smart:isSuccessorOf` cannot express them. |
| `labeller_id` | — (no IM term) | none — Kaleidl-only | The IM has no labeller concept: labels are rendered by a Kaleidl profile's labeller tree (`clause_labeller`, `note_labeller`, ...), which records the provenance of the rendered forms and the anchor. |
| label-style term words in `assignment` / `reference` (`Clause` in `Clause 1`, `NOTE`) | `skos:prefLabel`, `skosxl:prefLabel`, `skosxl:Label` | contextual | The term words come from the profile's localized label-style vocabulary (Fluent catalogs, e.g. `labels-fr.json`), selected by language. The IM labels SKOS concepts with `skos:prefLabel` and term entries with `skosxl:prefLabel` → `smart:Term` (a `skosxl:Label` with `skosxl:literalForm`); the style's term words are not SKOS concepts. |

## What the IM does not define — what Kaleidl adds

- **Rendered assignment and reference strings.** `assignment` and
  `reference` are rendered by label templates from the profile (`%n`,
  `%pn`, `%h`, `%target`, ...) with localized term words; the IM defines
  section numbers (`smart:hasSectionNumber`) and titles (`dcterms:title`),
  not rendered label strings.
- **Labeller provenance.** `labeller_id` names the profile labeller that
  assigned the label (`clause_labeller`, `note_labeller`, ...); the IM
  has no labeller concept.
- **Sequence state.** `sequence_value` and `position` record the numbering
  sequence (decimal, Roman, alphabetic, CJK, ...) and the 1-based
  position under the declaring labeller's counter scoping (per context,
  per parent); the IM has no counters and only `smart:isSuccessorOf` for
  adjacency.
- **The chained hierarchical path.** `hierarchical` is composed by
  chaining parent labellers through `hierarchical_separator` /
  `parent_separator`; the IM carries a single section number per
  representation.
- **Anchor rendering and collision suffixes.** `anchor` is rendered from
  the labeller's anchor pattern (`clause-%h`, `note-%n`, `ref-%target_h`)
  and colliding anchors take suffixes in document order (`note-1-2`);
  the IM's representation addressing is `oa:SpecificResource` with
  selectors.
- **The manifest format itself.** `kaleidl-label-manifest-jsonld/1`, its
  deterministic key order, and the conformance vectors checked on all six
  built-in runtimes.
- **The label-style vocabulary.** Term words (`Clause`, `Annex`, `NOTE`,
  ...) come from the profile's localized Fluent catalogs; the IM's SKOS
  taxonomies classify content (bindingness, provision type, supplement
  type, publication type, ...), not label styles.

## IM 2.1 terms with no manifest counterpart

The IM describes content the manifest does not carry; a consumer joining
the two gets these from the content tree or the IM graph, not from the
manifest:

| SMART IM 2.1 term(s) | What the IM carries | Why the manifest has none |
| --- | --- | --- |
| `dcterms:title` | The title of a `smart:PublicationDocument` or `smart:Clause` (required by the IM shapes) | The manifest records labels, not document headings |
| `smart:hasProvisionType`, `smart:ProvisionType`, `smart:hasBindingnessType`, `smart:BindingnessType` | Provision classification (governing / assertional) and bindingness (normative / informative) | Content classification, not labeling |
| `smart:hasSupplement`, `smart:hasSupplementType`, `smart:ProvisionSupplementType` | The provision each supplement supplies and the supplement kind (note, example, footnote) | The manifest has no provision link; the content tree's parentage gives the clause path in `hierarchical` |
| `smart:TermEntry`, `smart:Term`, `skos:Concept`, `skos:prefLabel`, `skosxl:prefLabel`, `skosxl:Label`, `skosxl:literalForm` | Terms and definitions entries, their preferred/admitted/deprecated terms, and SKOS concept labels | Kaleidl labels tree elements (a `vocab_term` element can be labelled), but the manifest carries no definitions, term forms or parts of speech |
| `smart:Requirement`, `smart:Recommendation`, `smart:Permission`, `smart:Instruction`, `smart:Statement`, `smart:Capability`, `smart:Possibility`, `smart:ExternalConstraint`, `smart:Provision` | The provision wording types | Kaleidl element types are document structure, not provision wording |
| `smart:Entity`, `dcat:Distribution`, `dcat:downloadURL`, `oa:RangeSelector`, `oa:TextPositionSelector`, `oa:hasBody`, `schema:PropertyValue`, `schema:propertyID`, `rdf:value`, `schema:identifier` | Representations (media type, checksum, language, download URL), text-span selectors, annotation bodies, entity identifiers, and the common superclass | The manifest carries no representations, offsets, bodies or publication-level identifiers |

## Worked example

[`docs/smart-manifest-example.jsonld`](smart-manifest-example.jsonld) is
derived from `vectors/expected/anchors-tree-manifest-jsonld.json` (the
anchors-tree manifest) and its content tree
`vectors/documents/anchors-tree.json`. It is one JSON-LD document, a
`@graph` of two nodes:

- a `smart:PublicationDocument` node (`https://example.org/anchors-tree`)
  with `dcterms:title` "anchors-tree" and a `schema:identifier`
  (`schema:PropertyValue` with `schema:propertyID: "document"` and
  `rdf:value: "anchors-tree"`) — the base document the anchors hang off;
- the `LabelManifest` node
  (`https://example.org/anchors-tree.html#label-manifest`) with
  `schema: "kaleidl-label-manifest-jsonld/1"` and the nine anchors-tree
  entries in order.

The example's `@context` is the manifest's `@vocab` and `labels` list plus
the IM prefixes it uses (`smart`, `oa`, `skos`, `schema`, `dcterms`,
`dcat`, `rdf`). The overlay:

- `@id` is `https://example.org/anchors-tree.html#<anchor>` for the
  entries that carry an anchor; the entries with `anchor: null` (`s1`,
  `e1`) stay blank nodes, because the manifest assigns them no fragment
  identifier.
- `@type` is `["ElementLabel", <IM class>]` by the content tree's element
  `type`: `clause` and `subclause` → `smart:Clause`; `note` and `example`
  → `smart:ProvisionSupplement`; `reference` → `oa:Annotation`.
- `assignment` is overlaid as `skos:notation`.
- `element` is overlaid as `schema:identifier` (`schema:PropertyValue`
  with `schema:propertyID: "element"` and `rdf:value: "<element>"`).
- Clauses and subclauses: `dcterms:isPartOf` to the publication document
  (the subclause also to its parent clause), and `dcat:distribution` → an
  `oa:SpecificResource` with `dcat:downloadURL`, `oa:hasSource`, an
  `oa:XPathSelector` (`//*[@id='<element>']`) and `smart:hasSectionNumber`
  = `hierarchical`; the second clause's representation adds
  `smart:isSuccessorOf` pointing at the first clause's representation.
- The reference element (`r1`, target `c2` in the content tree):
  `dcterms:references` → `#clause-2`, and `oa:hasTarget` → an
  `oa:SpecificResource` selecting `c2` with an `oa:XPathSelector`.

Two caveats, stated plainly:

1. **Not a SHACL-valid IM graph.** The example shows the crosswalk
   vocabulary in place; it does not satisfy the IM's SHACL shapes: the
   manifest carries no clause titles (`dcterms:title` is required on a
   `smart:Clause`), no provision or bindingness types
   (`smart:hasProvisionType`, `smart:hasBindingnessType`), no language
   tags, checksums or document distributions. A consumer building a
   conforming IM graph supplies those from the content tree and the IM
   pipeline.
2. **The selectors are illustrative.** The manifest carries `element`
   ids and anchors, not XPath expressions: the `oa:XPathSelector` values
   are derived from the element ids (`//*[@id='c1']`) to show where an
   IM selector would sit. Kaleidl does not emit selectors.

Every IM IRI in the example exists in the IM 2.1 JSON-LD context and in
`tools/fixtures/smart-im-2.1-terms.json`. The committed file is:

```json
{
  "@context": {
    "@vocab": "https://www.kaleidl.org/ns#",
    "labels": {
      "@container": "@list"
    },
    "smart": "https://w3id.org/standards/smart/ontologies/core/",
    "oa": "http://www.w3.org/ns/oa#",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "schema": "https://schema.org/",
    "dcterms": "http://purl.org/dc/terms/",
    "dcat": "http://www.w3.org/ns/dcat#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
  },
  "@graph": [
    {
      "@id": "https://example.org/anchors-tree",
      "@type": "smart:PublicationDocument",
      "dcterms:title": "anchors-tree",
      "schema:identifier": {
        "@type": "schema:PropertyValue",
        "schema:propertyID": "document",
        "rdf:value": "anchors-tree"
      }
    },
    {
      "@id": "https://example.org/anchors-tree.html#label-manifest",
      "@type": "LabelManifest",
      "schema": "kaleidl-label-manifest-jsonld/1",
      "labels": [
        {
          "@id": "https://example.org/anchors-tree.html#clause-1",
          "@type": [
            "ElementLabel",
            "smart:Clause"
          ],
          "element": "c1",
          "assignment": "1",
          "reference": "Clause 1",
          "hierarchical": "1",
          "sequence_value": "1",
          "position": 1,
          "labeller_id": "clause_labeller",
          "anchor": "clause-1",
          "skos:notation": "1",
          "schema:identifier": {
            "@type": "schema:PropertyValue",
            "schema:propertyID": "element",
            "rdf:value": "c1"
          },
          "dcterms:isPartOf": {
            "@id": "https://example.org/anchors-tree"
          },
          "dcat:distribution": {
            "@id": "https://example.org/anchors-tree.html#c1-representation",
            "@type": "oa:SpecificResource",
            "dcat:downloadURL": {
              "@id": "https://example.org/anchors-tree.html"
            },
            "oa:hasSource": {
              "@id": "https://example.org/anchors-tree.html"
            },
            "oa:hasSelector": {
              "@type": "oa:XPathSelector",
              "rdf:value": "//*[@id='c1']"
            },
            "smart:hasSectionNumber": "1"
          }
        },
        {
          "@type": [
            "ElementLabel",
            "smart:Clause"
          ],
          "element": "s1",
          "assignment": "1.1",
          "reference": "1.1",
          "hierarchical": "1.1",
          "sequence_value": "1",
          "position": 1,
          "labeller_id": "subclause_labeller",
          "anchor": null,
          "skos:notation": "1.1",
          "schema:identifier": {
            "@type": "schema:PropertyValue",
            "schema:propertyID": "element",
            "rdf:value": "s1"
          },
          "dcterms:isPartOf": [
            {
              "@id": "https://example.org/anchors-tree"
            },
            {
              "@id": "https://example.org/anchors-tree.html#clause-1"
            }
          ],
          "dcat:distribution": {
            "@id": "https://example.org/anchors-tree.html#s1-representation",
            "@type": "oa:SpecificResource",
            "dcat:downloadURL": {
              "@id": "https://example.org/anchors-tree.html"
            },
            "oa:hasSource": {
              "@id": "https://example.org/anchors-tree.html"
            },
            "oa:hasSelector": {
              "@type": "oa:XPathSelector",
              "rdf:value": "//*[@id='s1']"
            },
            "smart:hasSectionNumber": "1.1"
          }
        },
        {
          "@id": "https://example.org/anchors-tree.html#note-1",
          "@type": [
            "ElementLabel",
            "smart:ProvisionSupplement"
          ],
          "element": "n1",
          "assignment": "NOTE",
          "reference": "NOTE",
          "hierarchical": "1",
          "sequence_value": "1",
          "position": 1,
          "labeller_id": "note_labeller",
          "anchor": "note-1",
          "skos:notation": "NOTE",
          "schema:identifier": {
            "@type": "schema:PropertyValue",
            "schema:propertyID": "element",
            "rdf:value": "n1"
          }
        },
        {
          "@id": "https://example.org/anchors-tree.html#note-2",
          "@type": [
            "ElementLabel",
            "smart:ProvisionSupplement"
          ],
          "element": "n2",
          "assignment": "NOTE",
          "reference": "NOTE",
          "hierarchical": "2",
          "sequence_value": "2",
          "position": 2,
          "labeller_id": "note_labeller",
          "anchor": "note-2",
          "skos:notation": "NOTE",
          "schema:identifier": {
            "@type": "schema:PropertyValue",
            "schema:propertyID": "element",
            "rdf:value": "n2"
          }
        },
        {
          "@type": [
            "ElementLabel",
            "smart:ProvisionSupplement"
          ],
          "element": "e1",
          "assignment": "EXAMPLE",
          "reference": "EXAMPLE",
          "hierarchical": "1",
          "sequence_value": "1",
          "position": 1,
          "labeller_id": "example_labeller",
          "anchor": null,
          "skos:notation": "EXAMPLE",
          "schema:identifier": {
            "@type": "schema:PropertyValue",
            "schema:propertyID": "element",
            "rdf:value": "e1"
          }
        },
        {
          "@id": "https://example.org/anchors-tree.html#ref-2",
          "@type": [
            "ElementLabel",
            "oa:Annotation"
          ],
          "element": "r1",
          "assignment": "see Clause 2",
          "reference": "see Clause 2",
          "hierarchical": "1",
          "sequence_value": "1",
          "position": 1,
          "labeller_id": "reference_labeller",
          "anchor": "ref-2",
          "skos:notation": "see Clause 2",
          "schema:identifier": {
            "@type": "schema:PropertyValue",
            "schema:propertyID": "element",
            "rdf:value": "r1"
          },
          "dcterms:references": {
            "@id": "https://example.org/anchors-tree.html#clause-2"
          },
          "oa:hasTarget": {
            "@type": "oa:SpecificResource",
            "oa:hasSource": {
              "@id": "https://example.org/anchors-tree.html"
            },
            "oa:hasSelector": {
              "@type": "oa:XPathSelector",
              "rdf:value": "//*[@id='c2']"
            }
          }
        },
        {
          "@id": "https://example.org/anchors-tree.html#clause-2",
          "@type": [
            "ElementLabel",
            "smart:Clause"
          ],
          "element": "c2",
          "assignment": "2",
          "reference": "Clause 2",
          "hierarchical": "2",
          "sequence_value": "2",
          "position": 2,
          "labeller_id": "clause_labeller",
          "anchor": "clause-2",
          "skos:notation": "2",
          "schema:identifier": {
            "@type": "schema:PropertyValue",
            "schema:propertyID": "element",
            "rdf:value": "c2"
          },
          "dcterms:isPartOf": {
            "@id": "https://example.org/anchors-tree"
          },
          "dcat:distribution": {
            "@id": "https://example.org/anchors-tree.html#c2-representation",
            "@type": "oa:SpecificResource",
            "dcat:downloadURL": {
              "@id": "https://example.org/anchors-tree.html"
            },
            "oa:hasSource": {
              "@id": "https://example.org/anchors-tree.html"
            },
            "oa:hasSelector": {
              "@type": "oa:XPathSelector",
              "rdf:value": "//*[@id='c2']"
            },
            "smart:hasSectionNumber": "2",
            "smart:isSuccessorOf": {
              "@id": "https://example.org/anchors-tree.html#c1-representation"
            }
          }
        },
        {
          "@id": "https://example.org/anchors-tree.html#note-1-2",
          "@type": [
            "ElementLabel",
            "smart:ProvisionSupplement"
          ],
          "element": "n3",
          "assignment": "NOTE",
          "reference": "NOTE",
          "hierarchical": "1",
          "sequence_value": "1",
          "position": 1,
          "labeller_id": "note_labeller",
          "anchor": "note-1-2",
          "skos:notation": "NOTE",
          "schema:identifier": {
            "@type": "schema:PropertyValue",
            "schema:propertyID": "element",
            "rdf:value": "n3"
          }
        },
        {
          "@id": "https://example.org/anchors-tree.html#note-2-2",
          "@type": [
            "ElementLabel",
            "smart:ProvisionSupplement"
          ],
          "element": "n4",
          "assignment": "NOTE",
          "reference": "NOTE",
          "hierarchical": "2",
          "sequence_value": "2",
          "position": 2,
          "labeller_id": "note_labeller",
          "anchor": "note-2-2",
          "skos:notation": "NOTE",
          "schema:identifier": {
            "@type": "schema:PropertyValue",
            "schema:propertyID": "element",
            "rdf:value": "n4"
          }
        }
      ]
    }
  ]
}
```

## Verification

    python3 -m unittest discover -s tools/tests -v    # tools/tests/test_smart_information_model.py

`tools/tests/test_smart_information_model.py` checks that the example and
the fixture are valid JSON; that every IM IRI the example uses is in the
fixture; that every IM term in the crosswalk table is in the fixture and
every fixture term is used in the document or the example; that the
inline example is the committed file; that the anchors-tree manifest
entries are represented in order with their manifest members, their
`@id`/anchor targeting and their IM types; that the fixture carries the
CC BY-SA 4.0 source attribution; that the crosswalk is linked from
`docs/jsonld.md`, `docs/schemas.md` and the README; and — when the
`information-model` package is importable — that every fixture IRI exists
in the packaged 2.1 JSON-LD context.
