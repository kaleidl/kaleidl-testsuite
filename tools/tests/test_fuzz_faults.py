#!/usr/bin/env python3
"""Tests for the fault-injection and %target report-case helper
(kaleidl/kaleidl-testsuite#142).

    python3 -m unittest discover -s tools/tests -v
    python3 tools/tests/test_fuzz_faults.py

tools/fuzz_faults.py is the deterministic helper behind
`tools/fuzz.sh --lint-document` (the faulted tree) and `--label-report`
(the faulted tree plus the %target report case): the same seed writes the
same bytes; the faulted tree carries every document-lint rule's finding
(duplicate id, missing id, self target, dangling target, in the contract's
per-element rule order) and a valid target that reports nothing; the
%target case's profile uses `%target` placeholders and anchors and its
tree carries a resolving forward reference, a reference with no target
and one naming an unknown target id. tools/fuzz.sh rejects the flag
combinations the two passes do not support and lists both passes in its
usage.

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
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import fuzz_faults  # noqa: E402
import gen_fuzz_case  # noqa: E402

FAULT_CODES = {
    "duplicate_element_id",
    "missing_element_id",
    "self_target",
    "dangling_target",
}


def walk(root):
    """The elements of a tree in depth-first pre-order."""
    yield root
    for child in root.get("children", []):
        yield from walk(child)


def lint_document(root):
    """The document-lint rules of RUNTIME-CONTRACT.md, over a tree root:
    depth-first pre-order, per element missing, duplicate, self,
    dangling."""
    elements = list(walk(root))
    ids = {node["id"] for node in elements
           if isinstance(node.get("id"), str) and node["id"]}
    seen = set()
    findings = []
    for node in elements:
        element_id = node.get("id")
        has_id = isinstance(element_id, str) and element_id != ""
        if not has_id:
            findings.append({
                "code": "missing_element_id",
                "severity": "warning",
                "element": None,
                "message": f"Element of type '{node['type']}' has no id.",
            })
        elif element_id in seen:
            findings.append({
                "code": "duplicate_element_id",
                "severity": "error",
                "element": element_id,
                "message": f"Element id '{element_id}' is used by more than "
                           "one element.",
            })
        if has_id:
            seen.add(element_id)
        target = node.get("target")
        if target is not None and has_id and target == element_id:
            findings.append({
                "code": "self_target",
                "severity": "error",
                "element": element_id,
                "message": f"Element '{element_id}' targets itself.",
            })
        if target is not None and target not in ids:
            if has_id:
                message = (f"Element '{element_id}' targets unknown element "
                           f"id '{target}'.")
            else:
                message = (f"Element without id targets unknown element id "
                           f"'{target}'.")
            findings.append({
                "code": "dangling_target",
                "severity": "error",
                "element": element_id if has_id else None,
                "message": message,
            })
    return findings


class FaultInjectionTest(unittest.TestCase):
    def test_faulted_trees_carry_every_rule_without_corrupting_the_original(self):
        for seed in range(1, 61):
            case = gen_fuzz_case.Case(seed).build()
            document = case.tree_document()
            before = json.dumps(document, sort_keys=True)
            faulted = fuzz_faults.inject_document_faults(document, seed)
            self.assertEqual(json.dumps(document, sort_keys=True), before,
                             f"seed {seed}: the input document changed")
            self.assertEqual(faulted["name"], document["name"])
            original = list(walk(document["root"]))
            mutated = list(walk(faulted["root"]))
            self.assertEqual(len(mutated), len(original))
            for old, new in zip(original, mutated):
                # Only the id and target members are ever faulted; the
                # children are the same elements (compared by the walk).
                for key in set(old) | set(new):
                    if key in ("id", "target", "children"):
                        continue
                    self.assertEqual(old.get(key), new.get(key),
                                     f"seed {seed}: {key} changed")
                self.assertEqual(len(old.get("children", [])),
                                 len(new.get("children", [])),
                                 f"seed {seed}: children changed")
            findings = lint_document(faulted["root"])
            codes = {finding["code"] for finding in findings}
            self.assertTrue(FAULT_CODES <= codes,
                            f"seed {seed}: missing {FAULT_CODES - codes}")
            # The valid target: an element whose target is an existing id
            # other than its own reports nothing for the target rules.
            ids = {node.get("id") for node in mutated if node.get("id")}
            valid = [node for node in mutated
                     if node.get("target") in ids
                     and node.get("target") != node.get("id")]
            self.assertTrue(valid, f"seed {seed}: no valid target")
            for node in valid:
                for finding in findings:
                    if finding["element"] == node.get("id"):
                        self.assertNotIn(finding["code"],
                                         ("self_target", "dangling_target"),
                                         f"seed {seed}: valid target reported")

    def test_faults_are_deterministic_per_seed_and_vary_across_seeds(self):
        for seed in (1, 2, 3, 9, 21, 57):
            case = gen_fuzz_case.Case(seed).build()
            first = fuzz_faults.inject_document_faults(case.tree_document(), seed)
            second = fuzz_faults.inject_document_faults(case.tree_document(), seed)
            self.assertEqual(json.dumps(first, sort_keys=True),
                             json.dumps(second, sort_keys=True))
        shapes = {
            json.dumps(fuzz_faults.inject_document_faults(
                gen_fuzz_case.Case(seed).build().tree_document(), seed),
                sort_keys=True)
            for seed in range(1, 11)
        }
        self.assertGreater(len(shapes), 1, "the faults do not vary by seed")

    def test_smallest_generated_tree_carries_every_rule(self):
        # A root and two children — the smallest tree the generator emits.
        document = {
            "name": "three-elements",
            "description": "the smallest generated tree shape",
            "root": {
                "type": "document",
                "id": "e1",
                "children": [
                    {"type": "clause", "id": "e2", "children": []},
                    {"type": "clause", "id": "e3", "children": []},
                ],
            },
        }
        for seed in range(1, 41):
            faulted = fuzz_faults.inject_document_faults(document, seed)
            codes = {finding["code"]
                     for finding in lint_document(faulted["root"])}
            self.assertTrue(FAULT_CODES <= codes,
                            f"seed {seed}: missing {FAULT_CODES - codes}")

    def test_missing_id_forms_over_the_seed_range(self):
        forms = set()
        for seed in range(1, 41):
            case = gen_fuzz_case.Case(seed).build()
            faulted = fuzz_faults.inject_document_faults(case.tree_document(), seed)
            for node in walk(faulted["root"]):
                if "id" not in node:
                    forms.add("absent")
                elif node["id"] == "":
                    forms.add("empty")
        self.assertEqual(forms, {"absent", "empty"})

    def test_faults_cli_writes_the_faulted_tree(self):
        with tempfile.TemporaryDirectory() as out:
            case = gen_fuzz_case.write_case(1, out)
            tree = Path(out) / "tree.json"
            faulted_path = Path(out) / "faulted-tree.json"
            result = subprocess.run(
                [sys.executable, str(TOOLS / "fuzz_faults.py"), "faults",
                 str(tree), str(faulted_path), "--seed", "1"],
                check=True, capture_output=True, text=True,
            )
            self.assertIn("faulted tree", result.stdout)
            faulted = json.loads(faulted_path.read_text())
            self.assertEqual(
                faulted,
                fuzz_faults.inject_document_faults(
                    case.tree_document(), 1),
            )


class TargetReportCaseTest(unittest.TestCase):
    def test_report_case_is_deterministic_and_targeted(self):
        for seed in (1, 9, 21):
            with tempfile.TemporaryDirectory() as first, \
                    tempfile.TemporaryDirectory() as second:
                gen_fuzz_case.write_case(seed, first)
                gen_fuzz_case.write_case(seed, second)
                fuzz_faults.write_report_case(first, seed)
                fuzz_faults.write_report_case(second, seed)
                for name in ("profile-target.yaml", "tree-target.json"):
                    self.assertEqual(
                        (Path(first) / name).read_bytes(),
                        (Path(second) / name).read_bytes(),
                        f"seed {seed}: {name} differs between runs",
                    )
                tree = json.loads(
                    (Path(first) / "tree-target.json").read_text())
                original = json.loads((Path(first) / "tree.json").read_text())
                # The un-faulted generated tree plus the four report
                # elements appended to its root.
                self.assertEqual(
                    tree["root"]["children"][:-4],
                    original["root"]["children"],
                )
                appended = {node["id"]: node
                            for node in tree["root"]["children"][-4:]}
                self.assertEqual(
                    set(appended),
                    {fuzz_faults.REFERENCE_OK_ID,
                     fuzz_faults.TARGET_ELEMENT_ID,
                     fuzz_faults.REFERENCE_NO_TARGET_ID,
                     fuzz_faults.REFERENCE_DANGLING_ID},
                )
                self.assertEqual(
                    appended[fuzz_faults.REFERENCE_OK_ID]["target"],
                    fuzz_faults.TARGET_ELEMENT_ID,
                )
                self.assertNotIn("target",
                                 appended[fuzz_faults.REFERENCE_NO_TARGET_ID])
                self.assertEqual(
                    appended[fuzz_faults.REFERENCE_DANGLING_ID]["target"],
                    fuzz_faults.REFERENCE_DANGLING_TARGET,
                )
                # A forward reference: the resolving reference precedes its
                # target in document order.
                order = [node["id"] for node in walk(tree["root"])]
                self.assertLess(order.index(fuzz_faults.REFERENCE_OK_ID),
                                order.index(fuzz_faults.TARGET_ELEMENT_ID))

    def test_target_profile_uses_target_placeholders_and_anchors(self):
        for seed in (1, 5, 21):
            with tempfile.TemporaryDirectory() as out:
                case = gen_fuzz_case.write_case(seed, out)
                fuzz_faults.write_report_case(out, seed)
                instances = fuzz_faults._target_profile_instances(case)
                labellers = [instance for instance in instances
                             if instance["type"] == "Labeller"]
                self.assertTrue(labellers)
                for labeller in labellers:
                    self.assertIn("anchor", labeller["properties"],
                                  f"seed {seed}: labeller "
                                  f"{labeller['name']} has no anchor")
                by_type = {labeller["properties"]["type"]: labeller
                           for labeller in labellers}
                self.assertIn("reference", by_type)
                patterns = {
                    instance["properties"]["pattern"]
                    for instance in instances
                    if instance["type"] == "LabelTemplate"
                }
                self.assertIn("%target", patterns)
                self.assertIn("see %target", patterns)
                text = (Path(out) / "profile-target.yaml").read_text()
                self.assertIn('pattern: "%target"', text)
                self.assertIn('pattern: "see %target"', text)
                self.assertIn('anchor: "ref-%target_h"', text)
                self.assertIn('anchor: "target-%n"', text)

    def test_report_case_refuses_a_mismatched_seed_or_flag(self):
        with tempfile.TemporaryDirectory() as out:
            gen_fuzz_case.write_case(1, out)
            with self.assertRaises(fuzz_faults.FaultCaseError):
                fuzz_faults.write_report_case(out, 2)
            with self.assertRaises(fuzz_faults.FaultCaseError):
                fuzz_faults.write_report_case(out, 1, amended_sequences=True)
            result = subprocess.run(
                [sys.executable, str(TOOLS / "fuzz_faults.py"), "report",
                 out, "--seed", "2"],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("not the seed 2", result.stderr)

    def test_report_case_accepts_the_generator_variant_flags(self):
        for flag, keyword in (("--explicit-numbers", "explicit_numbers"),
                              ("--amended-sequences", "amended_sequences"),
                              ("--catalog-messages", "catalog_messages")):
            with tempfile.TemporaryDirectory() as out:
                gen_fuzz_case.write_case(7, out, **{keyword: True})
                result = subprocess.run(
                    [sys.executable, str(TOOLS / "fuzz_faults.py"), "report",
                     out, "--seed", "7", flag],
                    check=True, capture_output=True, text=True,
                )
                self.assertIn("target report case", result.stdout)
                self.assertTrue((Path(out) / "profile-target.yaml").is_file())
                self.assertTrue((Path(out) / "tree-target.json").is_file())


class FuzzFlagCombinationTest(unittest.TestCase):
    def run_fuzz(self, *flags):
        return subprocess.run(
            ["bash", str(TOOLS / "fuzz.sh"), *flags],
            capture_output=True, text=True,
        )

    def test_new_passes_are_mutually_exclusive(self):
        result = self.run_fuzz("--lint-document", "--label-report",
                               "a", "b", "c", "d", "e")
        self.assertEqual(result.returncode, 2)
        self.assertIn("separate passes", result.stderr)

    def test_new_passes_need_the_synthetic_generator(self):
        for flag in ("--lint-document", "--label-report"):
            result = self.run_fuzz("--flavors", flag, "a", "b", "c", "d", "e")
            self.assertEqual(result.returncode, 2)
            self.assertIn("need the synthetic generator", result.stderr)
        for flag in ("--lint-document", "--label-report"):
            result = self.run_fuzz("--modules", flag, "a", "b", "c", "d", "e")
            self.assertEqual(result.returncode, 2)
            self.assertIn("combine with the generator variant flags only",
                          result.stderr)

    def test_new_passes_reject_the_label_map_modes(self):
        for flag in ("--lint-document", "--label-report"):
            for other in ("--manifest", "--relabel", "--modules"):
                result = self.run_fuzz(flag, other, "a", "b", "c", "d", "e")
                self.assertEqual(result.returncode, 2, f"{flag} {other}")
                self.assertIn("combine with the generator variant flags only",
                              result.stderr)

    def test_usage_names_the_new_passes(self):
        result = self.run_fuzz()
        self.assertEqual(result.returncode, 2)
        self.assertIn("--lint-document", result.stderr)
        self.assertIn("--label-report", result.stderr)


if __name__ == "__main__":
    unittest.main()
