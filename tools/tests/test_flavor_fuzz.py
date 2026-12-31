#!/usr/bin/env python3
"""Tests for the flavor-corpus fuzz generator (kaleidl/kaleidl-testsuite#134).

    python3 -m unittest discover -s tools/tests -v
    python3 tools/tests/test_flavor_fuzz.py

The generator is a pure function of its seed: the same seed writes
byte-identical files; seeds 1..36 sweep the 36 vendored Metanorma flavor
profiles exactly once each; every generated tree is valid for its
profile (profile-declared contexts only, every element labeled by a
labeller of the profile, unique ids, schema-shaped) and carries the
structure the flavor corpus exercises (clauses, subclauses, annexes with
annex clauses, single and repeated note and example groups, figures with
subfigures, tables, formulas and lists where the profile declares them).

Python 3 stdlib only.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
SUITE = TOOLS.parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import gen_flavor_fuzz_case as generator  # noqa: E402


def walk(node, parent_chain=()):
    context = node.get("context")
    chain = ((context,) if context else ()) + tuple(parent_chain)
    yield node, chain
    for child in node.get("children", []):
        yield from walk(child, chain)


class FlavorFuzzGeneratorTest(unittest.TestCase):
    def test_flavor_corpus_matches_the_vendored_profiles(self):
        self.assertEqual(len(generator.FLAVORS), 36)
        self.assertEqual(len(set(generator.FLAVORS)), 36)
        probe_stems = sorted(
            path.name[: -len("-tree.json")]
            for path in (SUITE / "vectors" / "documents" / "flavors").glob("*-tree.json")
        )
        self.assertEqual(
            sorted(flavor.replace("_", "-") for flavor in generator.FLAVORS),
            probe_stems,
        )
        for flavor in generator.FLAVORS:
            stem = SUITE / "vectors" / "profiles" / f"{flavor}_label_style"
            self.assertTrue(stem.with_suffix(".lml").is_file(), flavor)
            self.assertTrue(stem.with_suffix(".yaml").is_file(), flavor)

    def test_flavor_selection_sweeps_the_corpus(self):
        selected = [
            generator.Case(seed).flavor for seed in range(1, len(generator.FLAVORS) + 1)
        ]
        self.assertEqual(tuple(selected), generator.FLAVORS)
        # The selection is a pure function of the seed: seed 37 repeats
        # the first flavor, seed 38 the second.
        self.assertEqual(generator.Case(37).flavor, generator.FLAVORS[0])
        self.assertEqual(generator.Case(38).flavor, generator.FLAVORS[1])
        # The canonical flavor id is the hyphenated form of docs/flavors.md.
        self.assertEqual(generator.Case(14).flavor_id, "iala-guideline")
        self.assertEqual(generator.Case(30).flavor_id, "oiml-cs")

    def test_same_seed_is_byte_identical(self):
        for seed in (1, 7, 21, 32, 36):
            with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
                generator.write_case(seed, first)
                generator.write_case(seed, second)
                names = sorted(p.name for p in Path(first).iterdir())
                self.assertEqual(
                    names, ["flavor.txt", "profile.lml", "profile.yaml", "tree.json"]
                )
                for name in names:
                    self.assertEqual(
                        (Path(first) / name).read_bytes(),
                        (Path(second) / name).read_bytes(),
                        f"seed {seed}: {name} differs between runs",
                    )

    def test_cases_copy_the_vendored_profile(self):
        with tempfile.TemporaryDirectory() as out:
            case = generator.write_case(21, out)
            self.assertEqual(case.flavor, "iso")
            self.assertEqual(
                (Path(out) / "profile.yaml").read_bytes(),
                (SUITE / "vectors" / "profiles" / "iso_label_style.yaml").read_bytes(),
            )
            self.assertEqual(
                (Path(out) / "profile.lml").read_bytes(),
                (SUITE / "vectors" / "profiles" / "iso_label_style.lml").read_bytes(),
            )
            self.assertIn("flavor: iso", (Path(out) / "flavor.txt").read_text())

    def test_generated_trees_are_valid_for_their_profiles(self):
        expected_feature_types = {
            "clause",
            "subclause",
            "annex",
            "note",
            "figure",
            "table",
        }
        seen_types = set()
        for seed in range(1, len(generator.FLAVORS) + 1):
            case = generator.Case(seed).build()
            root = case.tree_document()["root"]
            self.assertEqual(root["type"], "document")
            self.assertEqual(root.get("context"), "DocumentContext")
            self.assertTrue(root.get("children"), f"seed {seed}: empty document")
            ids = set()
            note_counts = []
            example_counts = []
            for node, chain in walk(root):
                self.assertNotIn(node["id"], ids, f"seed {seed}: duplicate id")
                ids.add(node["id"])
                context = node.get("context")
                if context is not None:
                    self.assertIn(context, case.profile.contexts)
                if node["type"] == "document":
                    continue
                self.assertIn(node["type"], case.profile.types)
                self.assertTrue(
                    case.profile.labelable(chain, node["type"]),
                    f"seed {seed}: {node['type']} under {chain} not labelable",
                )
                seen_types.add(node["type"])
                for kind, bucket in (("note", note_counts), ("example", example_counts)):
                    count = sum(
                        1 for c in node.get("children", []) if c.get("type") == kind
                    )
                    if count:
                        bucket.append(count)
            # Every tree carries single-element and repeated note groups.
            self.assertIn(1, note_counts, f"seed {seed}: no single note")
            self.assertTrue(
                any(count >= 2 for count in note_counts),
                f"seed {seed}: no repeated notes",
            )
            if "example" in case.profile.types:
                self.assertIn(1, example_counts, f"seed {seed}: no single example")
                self.assertTrue(
                    any(count >= 2 for count in example_counts),
                    f"seed {seed}: no repeated examples",
                )
            # The flavor walk shape: clauses, subclauses, annexes with
            # annex clauses, and figures/tables at least.
            node_types = {}
            for node, _ in walk(root):
                node_types.setdefault(node["type"], []).append(node)
            for required in ("clause", "subclause", "annex", "note", "figure", "table"):
                self.assertIn(required, node_types, f"seed {seed}: no {required}")
            annexes = node_types["annex"]
            self.assertTrue(
                any(
                    child["type"] == "clause"
                    for annex in annexes
                    for child in annex.get("children", [])
                ),
                f"seed {seed}: no annex clause",
            )
        # Across the 36 profiles every feature type the corpus declares is
        # generated at least once.
        self.assertTrue(expected_feature_types <= seen_types, expected_feature_types - seen_types)
        for feature in ("example", "formula", "list", "subfigure", "list_item_ordered_level4"):
            self.assertIn(feature, seen_types)

    def test_explicit_numbers(self):
        numbers = set()
        for seed in range(1, len(generator.FLAVORS) + 1):
            case = generator.Case(seed, explicit_numbers=True).build()
            for node, _ in walk(case.tree_document()["root"]):
                if "number" in node:
                    self.assertIn(node["number"], generator.EXPLICIT_NUMBERS)
                    numbers.add(node["number"])
        self.assertTrue(numbers)

    def test_cli_writes_the_case_and_names_the_flavor(self):
        with tempfile.TemporaryDirectory() as out:
            result = subprocess.run(
                [
                    sys.executable,
                    str(TOOLS / "gen_flavor_fuzz_case.py"),
                    "21",
                    out,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("flavor iso", result.stdout)
            document = json.loads((Path(out) / "tree.json").read_text())
            self.assertEqual(document["name"], "flavor-fuzz-iso-21")
            self.assertIn("root", document)
        with tempfile.TemporaryDirectory() as out:
            result = subprocess.run(
                [
                    sys.executable,
                    str(TOOLS / "gen_flavor_fuzz_case.py"),
                    "14",
                    out,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("flavor iala-guideline", result.stdout)
            self.assertIn("flavor: iala-guideline", (Path(out) / "flavor.txt").read_text())
            self.assertEqual(
                json.loads((Path(out) / "tree.json").read_text())["name"],
                "flavor-fuzz-iala-guideline-14",
            )

    def test_fuzz_sh_rejects_flavor_incompatible_modes(self):
        result = subprocess.run(
            [
                "bash",
                str(TOOLS / "fuzz.sh"),
                "--flavors",
                "--modules",
                "a",
                "b",
                "c",
                "d",
                "e",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--flavors combines only", result.stderr)


if __name__ == "__main__":
    unittest.main()
