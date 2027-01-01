#!/usr/bin/env python3
"""Tests for the SMART Information Model 2.1 crosswalk (kaleidl/kaleidl-testsuite#171).

    python3 -m unittest discover -s tools/tests -v
    python3 tools/tests/test_smart_information_model.py

Checks the crosswalk `docs/smart-information-model.md`, its worked example
`docs/smart-manifest-example.jsonld` (derived from
`vectors/expected/anchors-tree-manifest-jsonld.json`) and the term fixture
`tools/fixtures/smart-im-2.1-terms.json`: the example and the fixture are
valid JSON; every IM IRI the example uses is in the fixture; the crosswalk
table's IM terms are in the fixture and every fixture term is used in the
document or the example; the fixture carries the CC BY-SA 4.0 attribution
and only the IM terms used; the inline example is the committed file; the
anchors-tree manifest entries are represented in order with their manifest
members, their `@id`/anchor targeting and their IM types; the crosswalk is
linked from `docs/jsonld.md`, `docs/schemas.md` and the README; and, when
the `information-model` package is importable, every fixture IRI is
cross-checked against the packaged 2.1 JSON-LD context.

Python 3 stdlib only.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
SUITE = TOOLS.parent
DOC_PATH = SUITE / "docs" / "smart-information-model.md"
EXAMPLE_PATH = SUITE / "docs" / "smart-manifest-example.jsonld"
FIXTURE_PATH = TOOLS / "fixtures" / "smart-im-2.1-terms.json"
ANCHORS_MANIFEST_PATH = SUITE / "vectors" / "expected" / "anchors-tree-manifest-jsonld.json"
ANCHORS_TREE_PATH = SUITE / "vectors" / "documents" / "anchors-tree.json"
JSONLD_DOC_PATH = SUITE / "docs" / "jsonld.md"
SCHEMAS_DOC_PATH = SUITE / "docs" / "schemas.md"
README_PATH = SUITE / "README.md"

FIXTURE_SCHEMA = "kaleidl-smart-im-terms/1"
MANIFEST_SCHEMA = "kaleidl-label-manifest-jsonld/1"
MANIFEST_VOCAB = "https://www.kaleidl.org/ns#"
DOCUMENT_IRI = "https://example.org/anchors-tree"
REPRESENTATION_URL = "https://example.org/anchors-tree.html"

MANIFEST_ENTRY_MEMBERS = [
    "element",
    "assignment",
    "reference",
    "hierarchical",
    "sequence_value",
    "position",
    "labeller_id",
    "anchor",
]

# The IM class each anchors-tree content-tree element type is overlaid with.
ELEMENT_IM_TYPES = {
    "clause": "smart:Clause",
    "subclause": "smart:Clause",
    "note": "smart:ProvisionSupplement",
    "example": "smart:ProvisionSupplement",
    "reference": "oa:Annotation",
}

# The IM terms the crosswalk table must map (its IM-term column).
CROSSWALK_REQUIRED_IM_TERMS = {
    "smart:Provision",
    "smart:Clause",
    "smart:ProvisionSupplement",
    "smart:hasSectionNumber",
    "skos:notation",
    "skosxl:Label",
    "schema:identifier",
    "dcterms:references",
    "oa:Annotation",
    "oa:hasTarget",
    "oa:SpecificResource",
}

MAPPING_STRENGTHS = {"exact", "close", "contextual", "none"}

FENCED_JSON = re.compile(r"```json\n(.*?)\n```", re.DOTALL)


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def compact_pattern(prefixes: dict) -> re.Pattern:
    names = "|".join(re.escape(name) for name in sorted(prefixes, key=len, reverse=True))
    return re.compile(rf"(?<![A-Za-z0-9_-])({names}):([A-Za-z_][A-Za-z0-9_-]*)")


def compact_iris(text: str, prefixes: dict) -> set:
    """Every `prefix:local` compact IRI in `text` whose prefix is known."""
    pattern = compact_pattern(prefixes)
    return {f"{match.group(1)}:{match.group(2)}" for match in pattern.finditer(text)}


def example_iris(node: object, prefixes: dict) -> set:
    """Every IM IRI in the example, as `prefix:local` compact IRIs."""
    pattern = compact_pattern(prefixes)
    found: set = set()
    namespaces = {namespace: prefix for prefix, namespace in prefixes.items()}

    def scan(value: object) -> None:
        if isinstance(value, str):
            for match in pattern.finditer(value):
                found.add(f"{match.group(1)}:{match.group(2)}")
            for namespace, prefix in namespaces.items():
                if value.startswith(namespace) and len(value) > len(namespace):
                    local = value[len(namespace):]
                    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*", local):
                        found.add(f"{prefix}:{local}")
        elif isinstance(value, dict):
            for key, item in value.items():
                scan(key)
                scan(item)
        elif isinstance(value, list):
            for item in value:
                scan(item)

    scan(node)
    return found


def manifest_node(example: dict) -> dict:
    graph = example.get("@graph", [example])
    nodes = [
        node
        for node in graph
        if node.get("@type") == "LabelManifest"
        or (
            isinstance(node.get("@type"), list)
            and "LabelManifest" in node["@type"]
        )
    ]
    if len(nodes) != 1:
        raise AssertionError(f"expected one LabelManifest node, found {len(nodes)}")
    return nodes[0]


def graph_node(example: dict, iri: str) -> dict:
    graph = example.get("@graph", [example])
    nodes = [node for node in graph if node.get("@id") == iri]
    if len(nodes) != 1:
        raise AssertionError(f"expected one node {iri!r}, found {len(nodes)}")
    return nodes[0]


def crosswalk_rows(doc_text: str) -> list:
    """The crosswalk table's data rows as cell lists."""
    section = doc_text.split("## Crosswalk", 1)[1].split("\n## ", 1)[0]
    rows = []
    for line in section.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells == ["Kaleidl (`kaleidl-label-manifest-jsonld/1`)", "SMART IM 2.1 term(s)", "Mapping", "Notes"]:
            continue
        if all(set(cell) <= set("-: ") for cell in cells):
            continue
        rows.append(cells)
    return rows


def walk_types(node: dict, types: dict, targets: dict) -> None:
    if "id" in node:
        types[node["id"]] = node["type"]
        if "target" in node:
            targets[node["id"]] = node["target"]
    for child in node.get("children", []) or []:
        walk_types(child, types, targets)


class SmartInformationModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.doc_text = DOC_PATH.read_text(encoding="utf-8")
        cls.example_text = EXAMPLE_PATH.read_text(encoding="utf-8")
        cls.example = json.loads(cls.example_text)
        cls.fixture_text = FIXTURE_PATH.read_text(encoding="utf-8")
        cls.fixture = json.loads(cls.fixture_text)
        cls.prefixes = cls.fixture["prefixes"]
        cls.terms = cls.fixture["terms"]
        cls.anchors = load_json(ANCHORS_MANIFEST_PATH)
        cls.tree = load_json(ANCHORS_TREE_PATH)
        cls.element_types: dict = {}
        cls.targets: dict = {}
        walk_types(cls.tree["root"], cls.element_types, cls.targets)

    # -- files and JSON shape -------------------------------------------------

    def test_files_exist_and_are_not_empty(self) -> None:
        for path in (DOC_PATH, EXAMPLE_PATH, FIXTURE_PATH):
            with self.subTest(path=path.name):
                self.assertTrue(path.is_file())
                self.assertGreater(path.stat().st_size, 0)

    def test_example_is_valid_pretty_json_with_trailing_newline(self) -> None:
        self.assertTrue(self.example_text.endswith("}\n"))
        self.assertNotIn("\r", self.example_text)
        self.assertEqual(
            self.example_text,
            json.dumps(self.example, indent=2, ensure_ascii=False) + "\n",
        )

    def test_fixture_is_valid_pretty_json_with_trailing_newline(self) -> None:
        self.assertTrue(self.fixture_text.endswith("}\n"))
        self.assertEqual(
            self.fixture_text,
            json.dumps(self.fixture, indent=2, ensure_ascii=False) + "\n",
        )

    # -- fixture: attribution, scope, prefix expansion ------------------------

    def test_fixture_carries_the_cc_by_sa_4_attribution(self) -> None:
        self.assertEqual(self.fixture["schema"], FIXTURE_SCHEMA)
        source = self.fixture["source"]
        self.assertEqual(source["name"], "IEC & ISO Information Model for SMART content")
        self.assertEqual(source["version"], "2.1.0")
        self.assertEqual(source["package"], "information-model")
        self.assertEqual(source["package_version"], "2.1.0")
        self.assertEqual(source["homepage"], "https://smartsdu.org/informationmodel")
        self.assertEqual(source["jsonld_context"], "https://w3id.org/standards/smart/jsonldcontext/vocab")
        self.assertEqual(source["license"], "CC BY-SA 4.0")
        self.assertEqual(source["license_url"], "https://creativecommons.org/licenses/by-sa/4.0/")
        attribution = source["attribution"]
        for fragment in (
            "CC BY-SA 4.0",
            "https://creativecommons.org/licenses/by-sa/4.0/",
            "IEC",
            "ISO",
            "Information Model for SMART content",
            "2.1.0",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, attribution)

    def test_fixture_is_a_scoped_term_list_not_a_vendored_vocabulary(self) -> None:
        self.assertNotIn("@context", self.fixture)
        self.assertNotIn("@id", self.fixture)
        self.assertIsInstance(self.fixture["terms"], dict)
        self.assertGreater(len(self.terms), 10)
        self.assertIn("only", self.fixture["description"].lower())
        self.assertIn("not vendored", self.fixture["description"].lower())

    def test_fixture_terms_expand_through_the_fixture_prefixes(self) -> None:
        for term, iri in self.terms.items():
            with self.subTest(term=term):
                prefix, local = term.split(":", 1)
                self.assertIn(prefix, self.prefixes)
                self.assertEqual(iri, self.prefixes[prefix] + local)
                self.assertNotIn(" ", iri)

    # -- example: valid JSON-LD envelope and IM IRIs --------------------------

    def test_example_context_keeps_the_manifest_vocab_and_declares_im_prefixes(self) -> None:
        context = self.example["@context"]
        self.assertEqual(context["@vocab"], MANIFEST_VOCAB)
        self.assertEqual(context["labels"], {"@container": "@list"})
        declared = {
            key: value
            for key, value in context.items()
            if isinstance(value, str) and not key.startswith("@")
        }
        self.assertIn("smart", declared)
        self.assertIn("oa", declared)
        for prefix, namespace in declared.items():
            with self.subTest(prefix=prefix):
                self.assertIn(prefix, self.prefixes)
                self.assertEqual(namespace, self.prefixes[prefix])
        self.assertIsInstance(self.example["@graph"], list)

    def test_every_example_im_iri_is_in_the_fixture(self) -> None:
        used = example_iris(self.example, self.prefixes)
        self.assertTrue(used)
        self.assertEqual(sorted(used - set(self.terms)), [])
        declared = {
            key
            for key, value in self.example["@context"].items()
            if isinstance(value, str) and not key.startswith("@")
        }
        for term in used:
            with self.subTest(term=term):
                self.assertIn(term.split(":", 1)[0], declared)
                self.assertEqual(self.terms[term], self._expand(term))

    def _expand(self, term: str) -> str:
        prefix, local = term.split(":", 1)
        return self.prefixes[prefix] + local

    def test_example_uses_the_crosswalked_im_terms(self) -> None:
        used = example_iris(self.example, self.prefixes)
        for term in (
            "smart:PublicationDocument",
            "smart:Clause",
            "smart:ProvisionSupplement",
            "smart:hasSectionNumber",
            "smart:isSuccessorOf",
            "oa:Annotation",
            "oa:SpecificResource",
            "oa:hasTarget",
            "oa:XPathSelector",
            "schema:identifier",
            "skos:notation",
            "dcterms:references",
            "dcterms:isPartOf",
            "dcat:distribution",
        ):
            with self.subTest(term=term):
                self.assertIn(term, used)

    # -- crosswalk table ------------------------------------------------------

    def test_crosswalk_table_rows_and_mapping_strengths(self) -> None:
        rows = crosswalk_rows(self.doc_text)
        self.assertGreaterEqual(len(rows), 12)
        strengths = set()
        for row in rows:
            with self.subTest(row=row[0]):
                self.assertEqual(len(row), 4, f"expected 4 cells: {row}")
                mapping = row[2].split()[0]
                self.assertIn(mapping, MAPPING_STRENGTHS)
                strengths.add(mapping)
        self.assertIn("close", strengths)
        self.assertIn("contextual", strengths)
        for phrase in (
            "- **exact**",
            "- **close**",
            "- **contextual**",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.doc_text)

    def test_crosswalk_table_im_terms_appear_in_the_fixture(self) -> None:
        rows = crosswalk_rows(self.doc_text)
        im_column_terms: set = set()
        table_terms: set = set()
        for row in rows:
            with self.subTest(row=row[0]):
                im_column_terms |= compact_iris(row[1], self.prefixes)
                for cell in row:
                    table_terms |= compact_iris(cell, self.prefixes)
        for term in sorted(CROSSWALK_REQUIRED_IM_TERMS):
            with self.subTest(required=term):
                self.assertIn(term, im_column_terms)
        self.assertTrue(im_column_terms)
        self.assertEqual(sorted(im_column_terms - set(self.terms)), [])
        self.assertEqual(sorted(table_terms - set(self.terms)), [])

    def test_every_fixture_term_is_used_in_the_doc_or_example(self) -> None:
        doc_terms = compact_iris(self.doc_text, self.prefixes)
        example_terms = example_iris(self.example, self.prefixes)
        self.assertEqual(sorted(doc_terms - set(self.terms)), [])
        self.assertEqual(sorted(example_terms - set(self.terms)), [])
        self.assertEqual(set(self.terms), doc_terms | example_terms)

    # -- inline example is the committed file ---------------------------------

    def test_inline_example_is_the_committed_file(self) -> None:
        blocks = FENCED_JSON.findall(self.doc_text)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0], self.example_text.rstrip("\n"))
        self.assertEqual(json.loads(blocks[0]), self.example)

    # -- anchors manifest representation --------------------------------------

    def test_anchors_manifest_entries_are_represented(self) -> None:
        node = manifest_node(self.example)
        self.assertEqual(node["@type"], "LabelManifest")
        self.assertEqual(node["schema"], MANIFEST_SCHEMA)
        labels = node["labels"]
        expected = self.anchors["labels"]
        self.assertEqual(len(labels), len(expected))
        self.assertEqual([entry["element"] for entry in labels], [entry["element"] for entry in expected])
        for entry, source in zip(labels, expected):
            with self.subTest(element=source["element"]):
                self.assertEqual(
                    {member: entry[member] for member in MANIFEST_ENTRY_MEMBERS},
                    {member: source[member] for member in MANIFEST_ENTRY_MEMBERS},
                )
                self.assertIn("ElementLabel", entry["@type"])
                self.assertEqual(entry["skos:notation"], source["assignment"])
                self.assertEqual(
                    entry["schema:identifier"],
                    {
                        "@type": "schema:PropertyValue",
                        "schema:propertyID": "element",
                        "rdf:value": source["element"],
                    },
                )
                if source["anchor"] is None:
                    self.assertNotIn("@id", entry)
                else:
                    self.assertEqual(
                        entry["@id"],
                        f"{REPRESENTATION_URL}#{source['anchor']}",
                    )

    def test_example_types_entries_from_the_content_tree(self) -> None:
        labels = manifest_node(self.example)["labels"]
        for entry in labels:
            with self.subTest(element=entry["element"]):
                kind = self.element_types[entry["element"]]
                self.assertEqual(
                    entry["@type"],
                    ["ElementLabel", ELEMENT_IM_TYPES[kind]],
                )

    def test_example_document_node(self) -> None:
        node = graph_node(self.example, DOCUMENT_IRI)
        self.assertEqual(node["@type"], "smart:PublicationDocument")
        self.assertEqual(node["dcterms:title"], self.tree["name"])
        self.assertEqual(
            node["schema:identifier"],
            {
                "@type": "schema:PropertyValue",
                "schema:propertyID": "document",
                "rdf:value": self.tree["name"],
            },
        )

    def test_example_clause_representations_carry_the_section_number(self) -> None:
        labels = {
            entry["element"]: entry
            for entry in manifest_node(self.example)["labels"]
        }
        for element in ("c1", "s1", "c2"):
            with self.subTest(element=element):
                entry = labels[element]
                distribution = entry["dcat:distribution"]
                self.assertEqual(distribution["@type"], "oa:SpecificResource")
                self.assertEqual(distribution["oa:hasSource"], {"@id": REPRESENTATION_URL})
                self.assertEqual(distribution["dcat:downloadURL"], {"@id": REPRESENTATION_URL})
                self.assertEqual(
                    distribution["smart:hasSectionNumber"],
                    entry["hierarchical"],
                )
                selector = distribution["oa:hasSelector"]
                self.assertEqual(selector["@type"], "oa:XPathSelector")
                self.assertIn(f"'{element}'", selector["rdf:value"])
        self.assertEqual(
            labels["c2"]["dcat:distribution"]["smart:isSuccessorOf"],
            {"@id": labels["c1"]["dcat:distribution"]["@id"]},
        )
        self.assertEqual(labels["c1"]["dcterms:isPartOf"], {"@id": DOCUMENT_IRI})
        self.assertEqual(labels["c2"]["dcterms:isPartOf"], {"@id": DOCUMENT_IRI})
        self.assertEqual(
            labels["s1"]["dcterms:isPartOf"],
            [
                {"@id": DOCUMENT_IRI},
                {"@id": labels["c1"]["@id"]},
            ],
        )
        for element in ("n1", "n2", "n3", "n4", "e1"):
            with self.subTest(element=element):
                self.assertNotIn("dcat:distribution", labels[element])
                self.assertNotIn("dcterms:isPartOf", labels[element])

    def test_example_reference_is_an_annotation_targeting_its_clause(self) -> None:
        labels = {
            entry["element"]: entry
            for entry in manifest_node(self.example)["labels"]
        }
        reference = labels["r1"]
        target = labels[self.targets["r1"]]
        self.assertIn("oa:Annotation", reference["@type"])
        self.assertEqual(reference["dcterms:references"], {"@id": target["@id"]})
        annotation_target = reference["oa:hasTarget"]
        self.assertEqual(annotation_target["@type"], "oa:SpecificResource")
        self.assertEqual(annotation_target["oa:hasSource"], {"@id": REPRESENTATION_URL})
        selector = annotation_target["oa:hasSelector"]
        self.assertEqual(selector["@type"], "oa:XPathSelector")
        self.assertIn(f"'{self.targets['r1']}'", selector["rdf:value"])

    # -- links and attribution in the prose -----------------------------------

    def test_crosswalk_is_linked_from_jsonld_schemas_and_readme(self) -> None:
        jsonld_doc = JSONLD_DOC_PATH.read_text(encoding="utf-8")
        schemas_doc = SCHEMAS_DOC_PATH.read_text(encoding="utf-8")
        readme = README_PATH.read_text(encoding="utf-8")
        self.assertIn("[SMART Information Model 2.1 crosswalk](smart-information-model.md)", jsonld_doc)
        self.assertIn("[SMART Information Model 2.1 crosswalk](smart-information-model.md)", schemas_doc)
        self.assertIn("[SMART Information Model 2.1 crosswalk](docs/smart-information-model.md)", readme)

    def test_doc_states_the_source_attribution_and_scope(self) -> None:
        for fragment in (
            "IEC & ISO Information Model for SMART content",
            "2.1.0",
            "information-model",
            "https://smartsdu.org/informationmodel",
            "CC BY-SA 4.0",
            "https://creativecommons.org/licenses/by-sa/4.0/",
            "https://w3id.org/standards/smart/jsonldcontext/vocab",
            "tools/fixtures/smart-im-2.1-terms.json",
            "docs/smart-manifest-example.jsonld",
            "tools/tests/test_smart_information_model.py",
            "not a SHACL-valid IM graph",
            "does not define",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment.lower(), self.doc_text.lower())

    # -- optional cross-check against the packaged IM -------------------------

    def test_fixture_iris_exist_in_the_im_package_when_available(self) -> None:
        try:
            import information_model  # type: ignore
        except ImportError:
            self.skipTest("information-model package is not installed")
        vocabulary = json.loads(
            information_model.read_text("jsonldcontext/vocab.json")
        )
        context = vocabulary["@context"]
        iri_values = set()
        for value in context.values():
            if isinstance(value, str):
                iri_values.add(value)
            elif isinstance(value, dict) and "@id" in value:
                iri_values.add(value["@id"])
        missing = sorted(
            term for term, iri in self.terms.items() if iri not in iri_values
        )
        self.assertEqual(missing, [])
        vocab_prefixes = {
            key: value
            for key, value in context.items()
            if isinstance(value, str) and (value.endswith("/") or value.endswith("#"))
        }
        for prefix, namespace in self.prefixes.items():
            with self.subTest(prefix=prefix):
                key = "schemaorg" if prefix == "schema" else prefix
                self.assertEqual(namespace, vocab_prefixes[key])
        # The fixture lists only the terms used, not the whole vocabulary.
        self.assertLess(len(self.terms), len(context))


if __name__ == "__main__":
    unittest.main(verbosity=2)
