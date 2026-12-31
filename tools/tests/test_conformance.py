#!/usr/bin/env python3
"""Tests for the conformance kit (kaleidl/kaleidl-testsuite#122).

    python3 -m unittest discover -s tools/tests -v
    python3 tools/tests/test_conformance.py

Runs the kit end to end against a small synthetic suite and a fake
runner (the runner interface the tools/runners/ scripts implement): the
kit reports conformant against the known-good runner and non-conformant
— with the exact failure entries — against a deliberately broken
expected map and a reordered manifest. It also checks the badge
(well-formed, deterministic, the color switch, XML escaping), the
missing-runtime and unknown-runtime exit codes, the published schema
against the fixture, and — when the kaleidl-rs release bins are built
(KALEIDL_RS_DIR or the sibling checkout) — the real vector suite through
the reference core.

Python 3 stdlib only.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
SUITE = TOOLS.parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import badge  # noqa: E402
import conformance  # noqa: E402

FOO_TREE = {
    "type": "clause",
    "id": "a",
    "children": [
        {"type": "clause", "id": "b", "children": [{"type": "clause", "id": "c"}]},
        {"type": "clause", "id": "d"},
    ],
}
FOO_DOCUMENT = {"name": "foo-tree", "root": FOO_TREE}
BAR_TREE = {
    "type": "clause",
    "id": "x",
    "children": [{"type": "clause", "id": "y"}],
}
BAR_DOCUMENT = {"name": "bar-tree", "root": BAR_TREE}
FR_CATALOG = {"clause": "Article"}

FAKE_RUNNER = '''#!/usr/bin/env python3
"""A known-good runner for the synthetic suite: labels every element with
its id, adding the catalog's `clause` term to the reference form; gives
every element an `anchor-<id>` anchor; reports one document-lint finding
and a clean label report."""
import json
import sys

args = sys.argv[1:]
if "--lint-document" in args:
    document = args[args.index("--lint-document") + 1]
    with open(document, encoding="utf-8") as handle:
        json.load(handle)
    print(json.dumps([{
        "code": "missing_element_id",
        "severity": "warning",
        "element": None,
        "message": "Element of type 'clause' has no id.",
    }]))
    sys.exit(0)
label_report = "--label-report" in args
manifest = "--manifest" in args
manifest_jsonld = "--manifest-jsonld" in args
args = [arg for arg in args if arg not in ("--manifest", "--manifest-jsonld", "--label-report")]
profile, tree_path = args[0], args[1]
catalog = args[2] if len(args) > 2 else None
with open(tree_path, encoding="utf-8") as handle:
    document = json.load(handle)
catalog_data = {}
if catalog:
    with open(catalog, encoding="utf-8") as handle:
        catalog_data = json.load(handle)
term = catalog_data.get("clause", "Clause")
out = {}
position = 0


def walk(node):
    global position
    element_id = node.get("id")
    if element_id:
        position += 1
        out[element_id] = {
            "assignment": element_id,
            "reference": f"{term} {element_id}",
            "hierarchical": element_id,
            "sequence_value": element_id,
            "position": position,
            "labeller_id": "fake_labeller",
            "anchor": f"anchor-{element_id}",
        }
    for child in node.get("children") or []:
        walk(child)


walk(document["root"])
if label_report:
    print(json.dumps({
        "labels": {
            key: {"assignment": value["assignment"], "reference": value["reference"]}
            for key, value in out.items()
        },
        "anchors": {key: value["anchor"] for key, value in out.items()},
        "errors": [],
    }))
elif manifest_jsonld:
    print(json.dumps({
        "@context": {
            "@vocab": "https://www.kaleidl.org/ns#",
            "labels": {"@container": "@list"},
        },
        "@type": "LabelManifest",
        "schema": "kaleidl-label-manifest-jsonld/1",
        "labels": [
            {
                "@type": "ElementLabel",
                "element": element_id,
                "assignment": entry["assignment"],
                "reference": entry["reference"],
                "hierarchical": entry["hierarchical"],
                "sequence_value": entry["sequence_value"],
                "position": entry["position"],
                "labeller_id": entry["labeller_id"],
                "anchor": entry["anchor"],
            }
            for element_id, entry in out.items()
        ],
    }, indent=2))
elif manifest:
    print(json.dumps(out))
else:
    print(json.dumps({
        key: {"assignment": value["assignment"], "reference": value["reference"]}
        for key, value in out.items()
    }))
'''


def fake_labels(tree: dict, catalog: dict | None = None) -> dict:
    term = (catalog or {}).get("clause", "Clause")
    out: dict = {}

    def walk(node: dict) -> None:
        element_id = node.get("id")
        if element_id:
            out[element_id] = {"assignment": element_id, "reference": f"{term} {element_id}"}
        for child in node.get("children") or []:
            walk(child)

    walk(tree)
    return out


def fake_manifest(tree: dict, catalog: dict | None = None) -> dict:
    term = (catalog or {}).get("clause", "Clause")
    out: dict = {}
    position = 0

    def walk(node: dict) -> None:
        nonlocal position
        element_id = node.get("id")
        if element_id:
            position += 1
            out[element_id] = {
                "assignment": element_id,
                "reference": f"{term} {element_id}",
                "hierarchical": element_id,
                "sequence_value": element_id,
                "position": position,
                "labeller_id": "fake_labeller",
                "anchor": f"anchor-{element_id}",
            }
        for child in node.get("children") or []:
            walk(child)

    walk(tree)
    return out


def fake_anchors(tree: dict) -> dict:
    anchors: dict = {}

    def walk(node: dict) -> None:
        element_id = node.get("id")
        if element_id:
            anchors[element_id] = f"anchor-{element_id}"
        for child in node.get("children") or []:
            walk(child)

    walk(tree)
    return anchors


def fake_jsonld(manifest: dict) -> dict:
    """The JSON-LD label manifest envelope (`kaleidl-label-manifest-jsonld/1`)
    of a fake manifest map: the fixed member order, `anchor` always present."""
    return {
        "@context": {
            "@vocab": "https://www.kaleidl.org/ns#",
            "labels": {"@container": "@list"},
        },
        "@type": "LabelManifest",
        "schema": "kaleidl-label-manifest-jsonld/1",
        "labels": [
            {
                "@type": "ElementLabel",
                "element": element_id,
                "assignment": entry["assignment"],
                "reference": entry["reference"],
                "hierarchical": entry["hierarchical"],
                "sequence_value": entry["sequence_value"],
                "position": entry["position"],
                "labeller_id": entry["labeller_id"],
                "anchor": entry["anchor"],
            }
            for element_id, entry in manifest.items()
        ],
    }


FAKE_LINT_FINDINGS = [
    {
        "code": "missing_element_id",
        "severity": "warning",
        "element": None,
        "message": "Element of type 'clause' has no id.",
    }
]


def fake_label_report(tree: dict) -> dict:
    return {
        "labels": fake_labels(tree),
        "anchors": fake_anchors(tree),
        "errors": [],
    }


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build_mini_suite(root: Path) -> Path:
    """A two-vector synthetic suite: a flat vector (labels, -fr, manifest,
    anchors, label report) and a conventions-style nested vector
    (heuristic discovery only), plus a document-lint findings vector."""
    vectors = root / "vectors"
    (vectors / "profiles").mkdir(parents=True)
    (vectors / "documents" / "conventions").mkdir(parents=True)
    (vectors / "expected" / "conventions").mkdir(parents=True)
    (root / "VERSION").write_text("9.9.9\n", encoding="utf-8")
    (root / "fake_runner.py").write_text(FAKE_RUNNER, encoding="utf-8")
    (vectors / "profiles" / "foo_label_style.lml").write_text(
        'LabelStyle "Foo" {\n  name = "Foo"\n}\n', encoding="utf-8"
    )
    (vectors / "profiles" / "bar_label_style.lml").write_text(
        'LabelStyle "Bar" {\n  name = "Bar"\n}\n', encoding="utf-8"
    )
    write_json(vectors / "documents" / "foo-tree.json", FOO_DOCUMENT)
    write_json(vectors / "documents" / "conventions" / "bar-tree.json", BAR_DOCUMENT)
    write_json(vectors / "documents" / "labels-fr.json", FR_CATALOG)
    write_json(
        vectors / "documents" / "foo-lint-tree.json",
        {"name": "foo-lint-tree", "root": {"type": "clause", "id": "a"}},
    )
    write_json(vectors / "documents" / "foo-report-tree.json", FOO_DOCUMENT)
    write_json(vectors / "expected" / "foo-tree-labels.json", fake_labels(FOO_TREE))
    write_json(
        vectors / "expected" / "foo-tree-labels-fr.json", fake_labels(FOO_TREE, FR_CATALOG)
    )
    write_json(vectors / "expected" / "foo-tree-manifest.json", fake_manifest(FOO_TREE))
    write_json(
        vectors / "expected" / "foo-tree-manifest-jsonld.json",
        fake_jsonld(fake_manifest(FOO_TREE)),
    )
    write_json(vectors / "expected" / "foo-tree-anchors.json", fake_anchors(FOO_TREE))
    write_json(vectors / "expected" / "foo-lint.json", FAKE_LINT_FINDINGS)
    write_json(vectors / "expected" / "foo-report.json", fake_label_report(FOO_TREE))
    write_json(
        vectors / "expected" / "conventions" / "bar-labels.json", fake_labels(BAR_TREE)
    )
    return root


def _is_type(value: object, name: str) -> bool:
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "null":
        return value is None
    raise AssertionError(f"unsupported schema type {name!r}")


def validate_schema(instance: object, schema: dict, root: dict | None = None) -> None:
    """Validate against the JSON Schema subset schemas/conformance.schema.json uses."""
    if root is None:
        root = schema
    if "$ref" in schema:
        ref = schema["$ref"]
        if not ref.startswith("#/$defs/"):
            raise AssertionError(f"unsupported $ref {ref!r}")
        validate_schema(instance, root["$defs"][ref.rsplit("/", 1)[-1]], root)
        return
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_is_type(instance, name) for name in types):
            raise AssertionError(f"{instance!r} is not of type {types}")
    if "const" in schema and instance != schema["const"]:
        raise AssertionError(f"{instance!r} is not {schema['const']!r}")
    if isinstance(instance, str) and len(instance) < schema.get("minLength", 0):
        raise AssertionError(f"{instance!r} is shorter than {schema['minLength']}")
    if (
        isinstance(instance, int)
        and not isinstance(instance, bool)
        and "minimum" in schema
        and instance < schema["minimum"]
    ):
        raise AssertionError(f"{instance!r} is below {schema['minimum']}")
    if isinstance(instance, dict):
        for key in schema.get("required", []):
            if key not in instance:
                raise AssertionError(f"missing required property {key!r}")
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in properties:
                validate_schema(value, properties[key], root)
            elif additional is False:
                raise AssertionError(f"unexpected property {key!r}")
            elif isinstance(additional, dict):
                validate_schema(value, additional, root)
    if isinstance(instance, list):
        if len(instance) < schema.get("minItems", 0):
            raise AssertionError(f"list shorter than minItems {schema['minItems']}")
        if "items" in schema:
            for item in instance:
                validate_schema(item, schema["items"], root)


def run_kit(
    args: list[str], env_overrides: dict[str, str] | None = None
) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    if env_overrides:
        env.update(env_overrides)
    return subprocess.run(
        [sys.executable, str(TOOLS / "conformance.py"), *args],
        capture_output=True,
        text=True,
        env=env,
    )


class ConformanceKitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmp.name)
        cls.suite = build_mini_suite(cls.tmp / "suite")
        cls.runner_command = (
            f"{shlex.quote(sys.executable)} {shlex.quote(str(cls.suite / 'fake_runner.py'))}"
        )
        cls.schema = json.loads(
            (SUITE / "schemas" / "conformance.schema.json").read_text(encoding="utf-8")
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def kit(
        self,
        suite: Path,
        extra: list[str] | None = None,
        env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess:
        args = [
            "--runtime",
            "fake",
            "--runner-command",
            self.runner_command,
            "--suite-dir",
            str(suite),
            *(extra or []),
        ]
        return run_kit(args, env)

    def test_known_good_runner_is_conformant(self) -> None:
        out_dir = self.tmp / "good"
        json_out = out_dir / "result.json"
        badge_out = out_dir / "kaleidl-conformant.svg"
        proc = self.kit(
            self.suite,
            ["--json-out", str(json_out), "--badge-out", str(badge_out)],
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result, json.loads(json_out.read_text(encoding="utf-8")))
        self.assertEqual(result["schema"], "kaleidl-conformance/1")
        self.assertEqual(result["suite_version"], "9.9.9")
        self.assertEqual(result["runtime"], {"name": "fake", "version": "unknown"})
        self.assertTrue(result["conformant"])
        self.assertEqual(
            result["checked"], {"profiles": 2, "documents": 4, "expected": 8}
        )
        self.assertEqual(result["failures"], [])
        self.assertEqual(
            result["jsonld"],
            {
                "checked": 1,
                "skipped": 0,
                "failures": 0,
                "runs": [
                    {
                        "vector": "vectors/expected/foo-tree-manifest-jsonld.json",
                        "status": "identical",
                    }
                ],
            },
        )
        self.assertNotIn("skipped", result)
        validate_schema(result, self.schema)

        svg = badge_out.read_text(encoding="utf-8")
        ElementTree.fromstring(svg)
        self.assertIn("#4c1", svg)
        self.assertNotIn("#e05d44", svg)
        self.assertIn("kaleidl | conformant", svg)
        self.assertIn("conformance fake unknown: conformant", proc.stderr)

    def test_runtime_version_flag_sets_reported_version(self) -> None:
        proc = self.kit(self.suite, ["--runtime-version", "1.2.3"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result["runtime"], {"name": "fake", "version": "1.2.3"})

    def test_broken_expected_map_is_non_conformant(self) -> None:
        broken = self.tmp / "broken-labels"
        shutil.copytree(self.suite, broken)
        expected_path = broken / "vectors" / "expected" / "foo-tree-labels.json"
        expected = json.loads(expected_path.read_text(encoding="utf-8"))
        expected["a"]["assignment"] = "WRONG"
        expected["d"]["reference"] = "Clause D"
        del expected["c"]
        expected["ghost"] = {"assignment": "g", "reference": "Clause g"}
        write_json(expected_path, expected)

        json_out = self.tmp / "broken-result.json"
        badge_out = self.tmp / "broken.svg"
        proc = self.kit(broken, ["--json-out", str(json_out), "--badge-out", str(badge_out)])
        self.assertEqual(proc.returncode, 1, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result, json.loads(json_out.read_text(encoding="utf-8")))
        self.assertFalse(result["conformant"])
        vector = "vectors/expected/foo-tree-labels.json"
        expected_failures = [
            {
                "vector": vector,
                "element": "a",
                "field": "assignment",
                "expected": "WRONG",
                "actual": "a",
            },
            {
                "vector": vector,
                "element": "d",
                "field": "reference",
                "expected": "Clause D",
                "actual": "Clause d",
            },
            {
                "vector": vector,
                "element": "ghost",
                "field": None,
                "expected": {"assignment": "g", "reference": "Clause g"},
                "actual": None,
            },
            {
                "vector": vector,
                "element": "c",
                "field": None,
                "expected": None,
                "actual": {"assignment": "c", "reference": "Clause c"},
            },
        ]
        self.assertEqual(result["failures"], expected_failures)
        validate_schema(result, self.schema)

        svg = badge_out.read_text(encoding="utf-8")
        ElementTree.fromstring(svg)
        self.assertIn("#e05d44", svg)
        self.assertNotIn("#4c1", svg)
        self.assertIn("kaleidl | non-conformant", svg)

    def test_reordered_manifest_and_field_mismatch(self) -> None:
        broken = self.tmp / "broken-manifest"
        shutil.copytree(self.suite, broken)
        manifest_path = broken / "vectors" / "expected" / "foo-tree-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        reordered = {key: manifest[key] for key in ("a", "c", "b", "d")}
        reordered["b"]["position"] = 99
        write_json(manifest_path, reordered)

        proc = self.kit(broken)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertFalse(result["conformant"])
        vector = "vectors/expected/foo-tree-manifest.json"
        self.assertEqual(
            result["failures"],
            [
                {
                    "vector": vector,
                    "element": "c",
                    "field": "order",
                    "expected": 1,
                    "actual": 2,
                },
                {
                    "vector": vector,
                    "element": "b",
                    "field": "position",
                    "expected": 99,
                    "actual": 2,
                },
            ],
        )

    def test_manifest_anchor_is_optional(self) -> None:
        """An expected `anchor: null` equals an older runtime's absent
        member; a differing anchor value is still a failure."""
        expected = {
            "a": {
                "assignment": "1",
                "reference": "Clause 1",
                "hierarchical": "1",
                "sequence_value": "1",
                "position": 1,
                "labeller_id": "fake_labeller",
                "anchor": None,
            }
        }
        older = {key: {k: v for k, v in entry.items() if k != "anchor"}
                 for key, entry in expected.items()}
        self.assertEqual(conformance.compare_manifest("m", expected, older), [])
        anchored = {"a": {**older["a"], "anchor": "scope"}}
        self.assertEqual(
            conformance.compare_manifest("m", expected, anchored),
            [
                {
                    "vector": "m",
                    "element": "a",
                    "field": "anchor",
                    "expected": None,
                    "actual": "scope",
                }
            ],
        )

    def test_missing_runtime_exit_2_and_allow_missing_exit_0(self) -> None:
        missing = self.tmp / "absent-rs"
        env = {"KALEIDL_RS_DIR": str(missing)}
        json_out = self.tmp / "missing.json"
        badge_out = self.tmp / "missing.svg"
        args = [
            "--runtime",
            "rs",
            "--suite-dir",
            str(self.suite),
            "--json-out",
            str(json_out),
            "--badge-out",
            str(badge_out),
        ]
        proc = run_kit(args, env)
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("unavailable", proc.stderr)
        self.assertEqual(proc.stdout, "")
        self.assertFalse(json_out.exists())
        self.assertFalse(badge_out.exists())

        proc = run_kit([*args, "--allow-missing-runtime"], env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("SKIP runtime rs", proc.stderr)
        self.assertEqual(proc.stdout, "")
        self.assertFalse(json_out.exists())
        self.assertFalse(badge_out.exists())

    def test_unknown_runtime_is_usage_error(self) -> None:
        proc = run_kit(["--runtime", "no-such-engine", "--suite-dir", str(self.suite)])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("unknown runtime", proc.stderr)
        self.assertEqual(proc.stdout, "")

    def test_missing_custom_runner_is_unavailable(self) -> None:
        proc = run_kit(
            [
                "--runtime",
                "fake",
                "--runner-command",
                "/nonexistent/runner --flag",
                "--suite-dir",
                str(self.suite),
            ]
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("runner command not found", proc.stderr)

    def test_missing_expected_map_unresolvable_is_suite_error(self) -> None:
        broken = self.tmp / "unresolvable"
        shutil.copytree(self.suite, broken)
        write_json(
            broken / "vectors" / "expected" / "orphan-labels.json",
            {"a": {"assignment": "a", "reference": "Clause a"}},
        )
        proc = self.kit(broken)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("cannot resolve", proc.stderr)

    def test_real_suite_discovery(self) -> None:
        cases = conformance.discover_cases(SUITE)
        expected_root = SUITE / "vectors" / "expected"
        expected_labels = sorted(
            path.relative_to(expected_root).as_posix()
            for path in expected_root.rglob("*-labels*.json")
        )
        expected_manifests = sorted(
            path.relative_to(expected_root).as_posix()
            for path in expected_root.rglob("*-manifest.json")
        )
        expected_jsonld = sorted(
            path.relative_to(expected_root).as_posix()
            for path in expected_root.rglob("*-manifest-jsonld.json")
        )
        expected_anchors = sorted(
            path.relative_to(expected_root).as_posix()
            for path in expected_root.rglob("*-anchors.json")
        )
        expected_lint = sorted(
            path.relative_to(expected_root).as_posix()
            for path in expected_root.rglob("*-lint.json")
        )
        expected_reports = sorted(
            path.relative_to(expected_root).as_posix()
            for path in expected_root.rglob("*-report.json")
        )
        self.assertEqual(
            sorted(
                Path(case.vector).relative_to("vectors/expected").as_posix()
                for case in cases.labels
            ),
            expected_labels,
        )
        self.assertEqual(
            sorted(
                Path(case.vector).relative_to("vectors/expected").as_posix()
                for case in cases.manifests
            ),
            expected_manifests,
        )
        self.assertEqual(
            sorted(
                Path(case.vector).relative_to("vectors/expected").as_posix()
                for case in cases.jsonld
            ),
            expected_jsonld,
        )
        jsonld_by_vector = {case.vector: case for case in cases.jsonld}
        self.assertEqual(
            sorted(jsonld_by_vector),
            [
                "vectors/expected/anchors-tree-manifest-jsonld.json",
                "vectors/expected/golden-tree-manifest-jsonld.json",
            ],
        )
        self.assertEqual(
            jsonld_by_vector["vectors/expected/golden-tree-manifest-jsonld.json"].profile,
            SUITE / "vectors/profiles/iso_iec_label_style.lml",
        )
        self.assertEqual(
            jsonld_by_vector["vectors/expected/golden-tree-manifest-jsonld.json"].document,
            SUITE / "vectors/documents/golden-tree.json",
        )
        self.assertEqual(
            jsonld_by_vector["vectors/expected/anchors-tree-manifest-jsonld.json"].profile,
            SUITE / "vectors/profiles/anchors_label_style.lml",
        )
        self.assertEqual(
            jsonld_by_vector["vectors/expected/anchors-tree-manifest-jsonld.json"].document,
            SUITE / "vectors/documents/anchors-tree.json",
        )
        self.assertEqual(
            sorted(
                Path(case.vector).relative_to("vectors/expected").as_posix()
                for case in cases.anchors
            ),
            expected_anchors,
        )
        self.assertEqual(
            sorted(
                Path(case.vector).relative_to("vectors/expected").as_posix()
                for case in cases.document_lint
            ),
            expected_lint,
        )
        self.assertEqual(
            sorted(
                Path(case.vector).relative_to("vectors/expected").as_posix()
                for case in cases.label_reports
            ),
            expected_reports,
        )
        for case in cases.all():
            self.assertTrue(case.document.is_file(), case.vector)
            self.assertTrue(case.expected.is_file(), case.vector)
            profile = getattr(case, "profile", None)
            if profile is not None:
                self.assertTrue(profile.is_file(), case.vector)

    def test_real_suite_with_rs_core(self) -> None:
        rs_dir = resolve_rs_dir()
        if rs_dir is None:
            self.skipTest("kaleidl-rs release bins not built (set KALEIDL_RS_DIR)")
        json_out = self.tmp / "real-rs.json"
        badge_out = self.tmp / "real-rs.svg"
        proc = run_kit(
            [
                "--runtime",
                "rs",
                "--suite-dir",
                str(SUITE),
                "--json-out",
                str(json_out),
                "--badge-out",
                str(badge_out),
            ],
            {"KALEIDL_RS_DIR": str(rs_dir)},
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        result = json.loads(proc.stdout)
        self.assertTrue(result["conformant"])
        self.assertEqual(result["failures"], [])
        self.assertNotIn("skipped", result)
        expected_root = SUITE / "vectors" / "expected"
        expected_artifacts = (
            len(list(expected_root.rglob("*-labels*.json")))
            + len(list(expected_root.rglob("*-manifest.json")))
            + len(list(expected_root.rglob("*-manifest-jsonld.json")))
            + len(list(expected_root.rglob("*-anchors.json")))
            + len(list(expected_root.rglob("*-lint.json")))
            + len(list(expected_root.rglob("*-report.json")))
        )
        self.assertEqual(result["checked"]["expected"], expected_artifacts)
        self.assertEqual(
            result["jsonld"],
            {
                "checked": 2,
                "skipped": 0,
                "failures": 0,
                "runs": [
                    {
                        "vector": "vectors/expected/anchors-tree-manifest-jsonld.json",
                        "status": "identical",
                    },
                    {
                        "vector": "vectors/expected/golden-tree-manifest-jsonld.json",
                        "status": "identical",
                    },
                ],
            },
        )
        self.assertEqual(result["runtime"]["name"], "rs")
        self.assertNotEqual(result["runtime"]["version"], "unknown")
        validate_schema(result, self.schema)
        svg = badge_out.read_text(encoding="utf-8")
        ElementTree.fromstring(svg)
        self.assertIn("#4c1", svg)

    def test_runner_exit_3_records_skipped_vectors(self) -> None:
        """A runner that does not implement --lint-document / --label-report
        exits 3 with the reason: the kit records the vectors as skipped and
        still checks the manifest/anchors/labels it does support."""
        suite = self.tmp / "partial"
        shutil.copytree(self.suite, suite)
        runner = suite / "fake_runner.py"
        source = runner.read_text(encoding="utf-8")
        hook = (
            'if "--lint-document" in args:\n'
            '    sys.stderr.write("the lint mode is not implemented\\n")\n'
            "    sys.exit(3)\n"
            'if "--label-report" in args:\n'
            '    sys.stderr.write("the report mode is not implemented\\n")\n'
            "    sys.exit(3)\n"
        )
        runner.write_text(source.replace("args = sys.argv[1:]\n", "args = sys.argv[1:]\n" + hook, 1), encoding="utf-8")
        command = f"{shlex.quote(sys.executable)} {shlex.quote(str(runner))}"
        proc = run_kit([
            "--runtime",
            "fake",
            "--runner-command",
            command,
            "--suite-dir",
            str(suite),
        ])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        result = json.loads(proc.stdout)
        self.assertTrue(result["conformant"])
        self.assertEqual(result["checked"]["expected"], 6)
        skipped = {item["vector"]: item["reason"] for item in result["skipped"]}
        self.assertEqual(
            sorted(skipped),
            ["vectors/expected/foo-lint.json", "vectors/expected/foo-report.json"],
        )
        self.assertIn("not implemented", skipped["vectors/expected/foo-lint.json"])
        self.assertEqual(result["jsonld"]["checked"], 1)
        validate_schema(result, self.schema)

    def test_runner_exit_3_for_jsonld_records_skipped(self) -> None:
        """A runner that does not implement --manifest-jsonld exits 3 with
        the reason: the JSON-LD fixture is recorded under `skipped` (and
        in the `jsonld` section's `skipped` count), not failed."""
        suite = self.tmp / "no-jsonld"
        shutil.copytree(self.suite, suite)
        runner = suite / "fake_runner.py"
        source = runner.read_text(encoding="utf-8")
        hook = (
            'if "--manifest-jsonld" in args:\n'
            '    sys.stderr.write("the jsonld mode is not implemented\\n")\n'
            "    sys.exit(3)\n"
        )
        runner.write_text(
            source.replace("args = sys.argv[1:]\n", "args = sys.argv[1:]\n" + hook, 1),
            encoding="utf-8",
        )
        command = f"{shlex.quote(sys.executable)} {shlex.quote(str(runner))}"
        proc = run_kit([
            "--runtime",
            "fake",
            "--runner-command",
            command,
            "--suite-dir",
            str(suite),
        ])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        result = json.loads(proc.stdout)
        self.assertTrue(result["conformant"])
        self.assertEqual(result["failures"], [])
        self.assertEqual(result["checked"]["expected"], 7)
        vector = "vectors/expected/foo-tree-manifest-jsonld.json"
        skipped = {item["vector"]: item["reason"] for item in result["skipped"]}
        self.assertEqual(list(skipped), [vector])
        self.assertIn("jsonld mode is not implemented", skipped[vector])
        self.assertEqual(
            result["jsonld"],
            {
                "checked": 0,
                "skipped": 1,
                "failures": 0,
                "runs": [{"vector": vector, "status": "skipped"}],
            },
        )
        validate_schema(result, self.schema)

    def test_jsonld_mismatch_via_stub_runner_is_non_conformant(self) -> None:
        """A stub runner whose --manifest-jsonld output reorders keys or
        changes a member fails the JSON-LD check with the exact failure
        entries; the format's key order is significant."""
        suite = self.tmp / "broken-jsonld"
        shutil.copytree(self.suite, suite)
        fixture = json.loads(
            (suite / "vectors" / "expected" / "foo-tree-manifest-jsonld.json").read_text(
                encoding="utf-8"
            )
        )
        broken = {
            "@type": fixture["@type"],
            "@context": fixture["@context"],
            "schema": fixture["schema"],
            "labels": [dict(entry) for entry in fixture["labels"]],
        }
        first = broken["labels"][0]
        broken["labels"][0] = {
            "element": first["element"],
            **{key: value for key, value in first.items() if key != "element"},
        }
        broken["labels"][1]["assignment"] = "WRONG"
        del broken["labels"][2]["anchor"]
        write_json(suite / "broken-jsonld.json", broken)

        wrapper = suite / "jsonld_stub_runner.py"
        wrapper.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "here = os.path.dirname(os.path.abspath(__file__))\n"
            'if "--manifest-jsonld" in sys.argv[1:]:\n'
            '    with open(os.path.join(here, "broken-jsonld.json"), encoding="utf-8") as handle:\n'
            "        envelope = json.load(handle)\n"
            "    print(json.dumps(envelope, indent=2))\n"
            "    sys.exit(0)\n"
            "os.execv(sys.executable, [\n"
            "    sys.executable,\n"
            '    os.path.join(here, "fake_runner.py"),\n'
            "    *sys.argv[1:],\n"
            "])\n",
            encoding="utf-8",
        )
        command = f"{shlex.quote(sys.executable)} {shlex.quote(str(wrapper))}"
        proc = run_kit([
            "--runtime",
            "stub",
            "--runner-command",
            command,
            "--suite-dir",
            str(suite),
        ])
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        result = json.loads(proc.stdout)
        self.assertFalse(result["conformant"])
        vector = "vectors/expected/foo-tree-manifest-jsonld.json"
        entry_keys = [
            "@type",
            "element",
            "assignment",
            "reference",
            "hierarchical",
            "sequence_value",
            "position",
            "labeller_id",
            "anchor",
        ]
        self.assertEqual(
            result["failures"],
            [
                {
                    "vector": vector,
                    "element": None,
                    "field": "order",
                    "expected": ["@context", "@type", "schema", "labels"],
                    "actual": ["@type", "@context", "schema", "labels"],
                },
                {
                    "vector": vector,
                    "element": "a",
                    "field": "order",
                    "expected": entry_keys,
                    "actual": ["element", *[key for key in entry_keys if key != "element"]],
                },
                {
                    "vector": vector,
                    "element": "b",
                    "field": "assignment",
                    "expected": "b",
                    "actual": "WRONG",
                },
                {
                    "vector": vector,
                    "element": "c",
                    "field": "anchor",
                    "expected": "anchor-c",
                    "actual": None,
                },
            ],
        )
        self.assertEqual(
            result["jsonld"],
            {
                "checked": 1,
                "skipped": 0,
                "failures": 4,
                "runs": [{"vector": vector, "status": "differs"}],
            },
        )
        validate_schema(result, self.schema)

    def test_jsonld_comparison_is_exact_and_order_significant(self) -> None:
        expected = fake_jsonld(fake_manifest(FOO_TREE))
        self.assertEqual(
            conformance.compare_jsonld("v", expected, json.loads(json.dumps(expected))),
            [],
        )

        # Same envelope members, different key order.
        envelope = json.loads(json.dumps(expected))
        reordered_envelope = {
            "@type": envelope["@type"],
            "@context": envelope["@context"],
            "schema": envelope["schema"],
            "labels": envelope["labels"],
        }
        self.assertEqual(
            conformance.compare_jsonld("v", expected, reordered_envelope),
            [
                {
                    "vector": "v",
                    "element": None,
                    "field": "order",
                    "expected": ["@context", "@type", "schema", "labels"],
                    "actual": ["@type", "@context", "schema", "labels"],
                }
            ],
        )

        # Same entry members, different key order.
        entry_order = json.loads(json.dumps(expected))
        entry = entry_order["labels"][0]
        entry_order["labels"][0] = {
            "element": entry["element"],
            **{key: value for key, value in entry.items() if key != "element"},
        }
        failures = conformance.compare_jsonld("v", expected, entry_order)
        self.assertEqual(len(failures), 1)
        self.assertEqual(failures[0]["element"], "a")
        self.assertEqual(failures[0]["field"], "order")

        # A missing or unexpected member is a failure on that member.
        extra_member = json.loads(json.dumps(expected))
        extra_member["labels"][0]["extra"] = True
        self.assertEqual(
            conformance.compare_jsonld("v", expected, extra_member),
            [{
                "vector": "v",
                "element": "a",
                "field": "extra",
                "expected": None,
                "actual": True,
            }],
        )
        dropped_anchor = json.loads(json.dumps(expected))
        del dropped_anchor["labels"][0]["anchor"]
        self.assertEqual(
            conformance.compare_jsonld("v", expected, dropped_anchor),
            [{
                "vector": "v",
                "element": "a",
                "field": "anchor",
                "expected": "anchor-a",
                "actual": None,
            }],
        )

        # A reordered labels list is an entry-level mismatch.
        swapped = json.loads(json.dumps(expected))
        swapped["labels"][0], swapped["labels"][1] = (
            swapped["labels"][1],
            swapped["labels"][0],
        )
        failures = conformance.compare_jsonld("v", expected, swapped)
        self.assertTrue(
            any(failure["element"] == "a" and failure["field"] == "element"
                for failure in failures)
        )

        # A missing or unexpected entry is a whole-entry failure.
        short = json.loads(json.dumps(expected))
        dropped = short["labels"].pop()
        self.assertEqual(
            conformance.compare_jsonld("v", expected, short),
            [{
                "vector": "v",
                "element": "d",
                "field": None,
                "expected": dropped,
                "actual": None,
            }],
        )
        ghost = {
            "@type": "ElementLabel",
            "element": "ghost",
            "assignment": "g",
            "reference": "Clause g",
            "hierarchical": "g",
            "sequence_value": "g",
            "position": 9,
            "labeller_id": "fake_labeller",
            "anchor": "anchor-ghost",
        }
        long = json.loads(json.dumps(expected))
        long["labels"].append(ghost)
        self.assertEqual(
            conformance.compare_jsonld("v", expected, long),
            [{
                "vector": "v",
                "element": "ghost",
                "field": None,
                "expected": None,
                "actual": ghost,
            }],
        )

        # A non-object output is a whole-vector failure.
        self.assertEqual(
            conformance.compare_jsonld("v", expected, ["not", "an", "object"]),
            [{
                "vector": "v",
                "element": None,
                "field": None,
                "expected": expected,
                "actual": ["not", "an", "object"],
            }],
        )

    def test_anchors_document_lint_and_label_report_comparisons(self) -> None:
        anchors_expected = {"a": "anchor-a"}
        self.assertEqual(conformance.compare_anchors("v", anchors_expected, {"a": "anchor-a"}), [])
        self.assertEqual(
            conformance.compare_anchors("v", anchors_expected, {"a": "other", "b": "x"}),
            [
                {
                    "vector": "v",
                    "element": "a",
                    "field": "anchor",
                    "expected": "anchor-a",
                    "actual": "other",
                },
                {
                    "vector": "v",
                    "element": "b",
                    "field": "anchor",
                    "expected": None,
                    "actual": "x",
                },
            ],
        )
        finding = {
            "code": "self_target",
            "severity": "error",
            "element": "loop",
            "message": "Element 'loop' targets itself.",
        }
        self.assertEqual(conformance.compare_document_lint("v", [finding], [finding]), [])
        mismatched = dict(finding, message="WRONG")
        self.assertEqual(
            conformance.compare_document_lint("v", [finding], [mismatched]),
            [
                {
                    "vector": "v",
                    "element": "loop",
                    "field": "message",
                    "expected": "Element 'loop' targets itself.",
                    "actual": "WRONG",
                }
            ],
        )
        report = {
            "labels": {"a": {"assignment": "1", "reference": "Clause 1"}},
            "anchors": {"a": "anchor-a"},
            "errors": [{"element": "r", "code": "KALEIDL_RESOLUTION_ERROR", "message": "m"}],
        }
        self.assertEqual(conformance.compare_label_report("v", report, report), [])
        broken = {
            "labels": {"a": {"assignment": "2", "reference": "Clause 1"}},
            "anchors": {},
            "errors": [],
        }
        failures = conformance.compare_label_report("v", report, broken)
        self.assertIn(
            {
                "vector": "v",
                "element": "a",
                "field": "assignment",
                "expected": "1",
                "actual": "2",
            },
            failures,
        )
        self.assertIn(
            {"vector": "v", "element": "a", "field": "anchor", "expected": "anchor-a", "actual": None},
            failures,
        )
        self.assertIn(
            {"vector": "v", "element": None, "field": None,
             "expected": report["errors"][0], "actual": None},
            failures,
        )

    def test_builtin_adapters_skip_no_vector(self) -> None:
        """Every built-in adapter checks every vector: the engine-feature
        vectors (kaleidl/kaleidl-rs#136) and the LML-module vector, which
        the wasm runner loads through the package's
        compile_profile_with_imports (kaleidl/kaleidl-rs#154). No
        built-in adapter declares a skip."""
        for name in ("rs", "py", "ts", "ruby", "pure", "wasm"):
            adapter = conformance.build_runtime(name, SUITE)
            self.assertIsNone(adapter.unsupported, name)

        cases = conformance.discover_cases(SUITE)
        module_cases = [
            case
            for case in cases.labels
            if case.profile == SUITE / "vectors/profiles/modules/child.lml"
        ]
        self.assertEqual(len(module_cases), 1)
        self.assertEqual(
            module_cases[0].vector,
            "vectors/expected/modules-tree-labels.json",
        )


def resolve_rs_dir() -> Path | None:
    candidates: list[Path] = []
    raw = os.environ.get("KALEIDL_RS_DIR")
    if raw:
        candidates.append(Path(raw))
    candidates.append(SUITE.parent / "kaleidl-rs")
    for candidate in candidates:
        bins = candidate / "target" / "release"
        if (bins / "gen_vectors").is_file() and (bins / "manifest").is_file():
            return candidate
    return None


class BadgeTests(unittest.TestCase):
    def test_conformant_badge_is_green_and_well_formed(self) -> None:
        svg = badge.conformance_badge(True)
        root = ElementTree.fromstring(svg)
        self.assertTrue(root.tag.endswith("svg"))
        self.assertIn('fill="#4c1"', svg)
        self.assertNotIn("#e05d44", svg)
        self.assertIn("kaleidl | conformant", svg)
        texts = [element.text for element in root.iter() if element.tag.endswith("text")]
        self.assertEqual(texts, ["kaleidl", "conformant"])

    def test_non_conformant_badge_is_red_and_wider(self) -> None:
        conformant = badge.conformance_badge(True)
        non_conformant = badge.conformance_badge(False)
        root = ElementTree.fromstring(non_conformant)
        self.assertIn('fill="#e05d44"', non_conformant)
        self.assertNotIn("#4c1", non_conformant)
        self.assertIn("kaleidl | non-conformant", non_conformant)
        texts = [element.text for element in root.iter() if element.tag.endswith("text")]
        self.assertEqual(texts, ["kaleidl", "non-conformant"])
        self.assertGreater(
            int(root.attrib["width"]), int(ElementTree.fromstring(conformant).attrib["width"])
        )

    def test_badge_is_deterministic(self) -> None:
        self.assertEqual(badge.conformance_badge(True), badge.conformance_badge(True))
        self.assertEqual(badge.conformance_badge(False), badge.conformance_badge(False))

    def test_badge_escapes_text(self) -> None:
        svg = badge.render("a<b&\"c", "x>y", "#4c1")
        root = ElementTree.fromstring(svg)
        texts = [element.text for element in root.iter() if element.tag.endswith("text")]
        self.assertEqual(texts, ['a<b&"c', "x>y"])
        self.assertIn("a&lt;b&amp;&quot;c", svg)
        self.assertIn("x&gt;y", svg)

    def test_badge_width_from_text_lengths(self) -> None:
        short = int(ElementTree.fromstring(badge.render("a", "b", "#4c1")).attrib["width"])
        long = int(
            ElementTree.fromstring(badge.render("aaaa", "bbbb", "#4c1")).attrib["width"]
        )
        self.assertGreater(long, short)
        self.assertEqual(short, badge.text_width("a") * 2 + 2 * badge.PADDING)


class SchemaFixtureTests(unittest.TestCase):
    def test_fixture_validates_against_the_schema(self) -> None:
        schema = json.loads(
            (SUITE / "schemas" / "conformance.schema.json").read_text(encoding="utf-8")
        )
        fixture = json.loads(
            (TOOLS / "tests" / "fixtures" / "conformance-result.json").read_text(
                encoding="utf-8"
            )
        )
        validate_schema(fixture, schema)
        self.assertEqual(fixture["schema"], "kaleidl-conformance/1")
        self.assertFalse(fixture["conformant"])
        self.assertIn("skipped", fixture)


if __name__ == "__main__":
    unittest.main(verbosity=2)
