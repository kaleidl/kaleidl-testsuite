#!/usr/bin/env python3
"""Tests for the compiled-profile schema and fixtures
(kaleidl/kaleidl-testsuite#178).

    python3 -m unittest discover -s tools/tests -v
    python3 tools/tests/test_compiled_profile.py

`schemas/compiled-profile.schema.json` is the JSON Schema (draft 2020-12)
for the `kaleidl-profile-compiled/1` cache envelope every runtime writes
(`profile_to_compiled` / `profileToCompiled` /
`Kaleidl.profile_to_compiled`; CLI `compile` / `--compiled`, wasm
`compile_profile*`, Worker `/compile`). It shares the instance definitions
of `profile.schema.json` (`$defs`), so a compiled profile validates the
same instances its YAML realization does. The fixtures under
`tools/tests/fixtures/compiled/` are the core `compile` output for
representative fixture profiles — the LML SSOT — and are held to the
schema by `tools/validate_schemas.rb` (which also validates a compiled
envelope derived from every fixture profile).

Python 3 stdlib only.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
SUITE = TOOLS.parent
SCHEMAS = SUITE / "schemas"
COMPILED_SCHEMA = SCHEMAS / "compiled-profile.schema.json"
PROFILE_SCHEMA = SCHEMAS / "profile.schema.json"
INDEX_PATH = SCHEMAS / "index.json"
BUILTINS_PATH = SUITE / "data" / "builtins.json"
COMPILED_DIR = TOOLS / "tests" / "fixtures" / "compiled"

DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"
SCHEMA_ID = "https://www.kaleidl.org/schemas/compiled-profile.schema.json"
SCHEMA_TAG = "kaleidl-profile-compiled/1"

# The representative fixture profiles compiled under
# tools/tests/fixtures/compiled/ (core `compile` output from the LML SSOT).
FIXTURE_STEMS = [
    "anchors_label_style",
    "chinese_ledger_financial_label_style",
    "cldr_plurals_label_style",
    "iso_iec_label_style",
    "legal_label_style",
    "mixed_join_label_style",
    "mn112-sequences",
    "numerals_2_label_style",
    "parent_separator_label_style",
    "sequence_zoo_label_style",
]

# The instance types and property shapes the fixtures cover together: every
# type and every property key the 61 fixture profiles compile to, with both
# reference forms (`template` / `global_template` written as a single `ref`
# mapping or as a list).
EXPECTED_TYPES = {
    "CharacterSequence",
    "LabelContext",
    "LabelStyle",
    "LabelTemplate",
    "Labeller",
    "NumericSequence",
}
EXPECTED_KEYS = {
    "CharacterSequence": {
        "characters", "definition", "expansion_prefix", "expansion_rule",
    },
    "LabelContext": {"definition", "name", "parent"},
    "LabelStyle": {
        "contexts", "definition", "labellers", "name", "sequences", "templates",
    },
    "LabelTemplate": {"condition", "definition", "direction", "pattern"},
    "Labeller": {
        "anchor", "context", "definition", "global_template",
        "global_template:list", "global_template:ref",
        "hierarchical_separator", "id", "parent", "parent_separator",
        "sequence", "template", "template:list", "template:ref", "type",
    },
    "NumericSequence": {
        "base_sequence", "cycle_length", "definition", "format", "increment",
        "initial_value",
    },
}


def fixture_paths() -> list[Path]:
    return sorted(COMPILED_DIR.glob("*-compiled.json"))


class CompiledProfileSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = json.loads(COMPILED_SCHEMA.read_text(encoding="utf-8"))
        cls.profile_schema = json.loads(PROFILE_SCHEMA.read_text(encoding="utf-8"))

    def test_schema_declares_the_canonical_envelope(self) -> None:
        schema = self.schema
        self.assertEqual(list(schema.keys())[:2], ["$schema", "$id"])
        self.assertEqual(schema["$schema"], DRAFT_2020_12)
        self.assertEqual(schema["$id"], SCHEMA_ID)
        for member in ("title", "description"):
            self.assertIsInstance(schema[member], str)
            self.assertTrue(schema[member])
        self.assertEqual(schema["type"], "object")
        self.assertEqual(schema["required"], ["schema", "instances"])
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(list(schema["properties"].keys()), ["schema", "instances"])
        self.assertEqual(schema["properties"]["schema"]["const"], SCHEMA_TAG)
        instances = schema["properties"]["instances"]
        self.assertEqual(instances["type"], "array")
        self.assertEqual(instances["items"], {"$ref": "#/$defs/instance"})

    def test_schema_shares_the_profile_instance_definitions(self) -> None:
        self.assertEqual(self.schema["$defs"], self.profile_schema["$defs"])

    def test_index_catalogues_the_compiled_profile_schema(self) -> None:
        index = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
        entries = [e for e in index["schemas"] if e["name"] == "compiled-profile"]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual(entry["file"], "compiled-profile.schema.json")
        self.assertEqual(entry["id"], SCHEMA_ID)
        self.assertEqual(entry["title"], self.schema["title"])
        self.assertEqual(entry["description"], self.schema["description"])
        self.assertEqual(len(index["schemas"]), 10)
        matched = sorted(
            str(p.relative_to(SUITE))
            for pattern in entry["applies_to"]
            for p in SUITE.glob(pattern)
            if p.is_file()
        )
        self.assertEqual(
            matched,
            [
                str(p.relative_to(SUITE))
                for p in fixture_paths()
            ],
        )

    def test_validate_schemas_covers_the_compiled_class(self) -> None:
        source = (TOOLS / "validate_schemas.rb").read_text(encoding="utf-8")
        self.assertIn('"compiled_profile" =>', source)
        self.assertIn("compiled-profile.schema.json", source)
        self.assertIn("*-compiled.json", source)


class CompiledProfileFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.builtins = json.loads(BUILTINS_PATH.read_text(encoding="utf-8"))
        cls.instance_types = cls.builtins["profile_instance_types"]
        cls.fixtures = fixture_paths()
        cls.payloads = {
            path: json.loads(path.read_text(encoding="utf-8"))
            for path in cls.fixtures
        }

    def test_the_expected_fixture_set_is_committed(self) -> None:
        self.assertEqual(
            [path.name for path in self.fixtures],
            [f"{stem}-compiled.json" for stem in FIXTURE_STEMS],
        )

    def test_fixtures_are_canonical_core_compiled_profiles(self) -> None:
        for path in self.fixtures:
            with self.subTest(fixture=path.name):
                text = path.read_text(encoding="utf-8")
                data = self.payloads[path]
                # The core writes compact JSON (serde_json::to_vec): no
                # insignificant whitespace and no trailing newline.
                self.assertNotIn("\n", text)
                self.assertEqual(
                    text,
                    json.dumps(data, ensure_ascii=False, separators=(",", ":")),
                )
                self.assertEqual(list(data.keys()), ["schema", "instances"])
                self.assertEqual(data["schema"], SCHEMA_TAG)
                self.assertIsInstance(data["instances"], list)
                self.assertTrue(data["instances"])
                names = []
                for instance in data["instances"]:
                    self.assertEqual(
                        list(instance.keys()), ["name", "type", "properties"]
                    )
                    self.assertIsInstance(instance["name"], str)
                    self.assertTrue(instance["name"])
                    self.assertIn(instance["type"], self.instance_types)
                    self.assertIsInstance(instance["properties"], dict)
                    names.append(instance["name"])
                self.assertEqual(len(names), len(set(names)))

    def test_fixtures_name_real_fixture_profiles(self) -> None:
        for stem in FIXTURE_STEMS:
            with self.subTest(stem=stem):
                for extension in (".lml", ".yaml"):
                    profile = SUITE / "vectors" / "profiles" / f"{stem}{extension}"
                    self.assertTrue(profile.is_file(), f"missing {profile}")

    def test_fixtures_cover_every_instance_type_and_property_shape(self) -> None:
        types: set[str] = set()
        keys: dict[str, set[str]] = {}
        for path in self.fixtures:
            for instance in self.payloads[path]["instances"]:
                types.add(instance["type"])
                bucket = keys.setdefault(instance["type"], set())
                properties = instance["properties"]
                bucket.update(properties.keys())
                for member in ("template", "global_template"):
                    value = properties.get(member)
                    if value is not None:
                        bucket.add(
                            f"{member}:{'list' if isinstance(value, list) else 'ref'}"
                        )
        self.assertEqual(types, EXPECTED_TYPES)
        self.assertEqual(keys, EXPECTED_KEYS)


if __name__ == "__main__":
    unittest.main(verbosity=2)
