#!/usr/bin/env python3
"""tools/contract_matrix.py — the contract, computed once and published.

Runs the reference core's bins over the suite (kaleidl/kaleidl-testsuite#96,
the live conformance status) and writes the result as JSON:

* the profile lint over every vector profile (no error finding);
* the LML/YAML realization equivalence over every profile pair;
* the labeller coverage over every vector profile (no unused labeller);
* the twenty golden vector runs, the seven convention vector runs
  (kaleidl/kaleidl-testsuite#121) and the anchors vector run, the ISA
  spelling parity and the label manifests — the regenerated maps must
  equal `vectors/expected/`;
* the anchors map derived from the core's manifest (kaleidl/kaleidl-rs#136),
  the document-lint findings from the core CLI's `lint-document`, and
  the label report from the core's `label_report` API (through
  `tools/core_probe.py`) — each compared against its expected file.

    python3 tools/contract_matrix.py --core <kaleidl-rs checkout> \
        [--json <out.json>]

Exit 1 on any failure. `RHOELLA_CLDR_DATA` (the CLDR plural tables) is
read from the environment, as by the bins themselves. `--json` writes the
status the site's conformance page reads from the `conformance` branch.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SUITE = Path(__file__).resolve().parent.parent
VECTORS = SUITE / "vectors"
TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import core_probe  # noqa: E402  (the label-report probe against the core)

# The golden vector sets: (profile.lml, document, expected map, catalog).
GOLDEN = [
    ("iso_iec_label_style.lml", "golden-tree.json", "golden-tree-labels.json", None),
    ("iso_iec_label_style.lml", "multi-annex-tree.json", "multi-annex-tree-labels.json", None),
    ("iso_iec_label_style.lml", "list-levels-tree.json", "list-levels-tree-labels.json", None),
    ("iso_iec_label_style.lml", "directives-rules-tree.json", "directives-rules-tree-labels.json", None),
    ("vocab-label-style.lml", "vocab-tree.json", "vocab-tree-labels.json", None),
    ("vocab-label-style.lml", "vocab-tree.json", "vocab-tree-labels-fr.json", "labels-fr.json"),
    ("mn112a-label-style.lml", "mn112a-tree.json", "mn112a-tree-labels.json", None),
    ("mn112a-label-style.lml", "mn112a-tree.json", "mn112a-tree-labels-fr.json", "labels-fr.json"),
    ("mn112-sequences.lml", "sequences-tree.json", "sequences-tree-labels.json", None),
    ("sequence_zoo_label_style.lml", "zoo-tree.json", "zoo-tree-labels.json", None),
    ("gb_2020_label_style.lml", "gb-tree.json", "gb-tree-labels.json", None),
    ("gb_2020_label_style.lml", "gb-terms-tree.json", "gb-terms-tree-labels.json", None),
    ("jis_2019_label_style.lml", "jis-tree.json", "jis-tree-labels.json", None),
    ("iso_iec_label_style.lml", "explicit-number-tree.json", "explicit-number-tree-labels.json", None),
    ("numerals_2_label_style.lml", "numerals-2-tree.json", "numerals-2-tree-labels.json", None),
    ("chinese_ledger_financial_label_style.lml", "ledger-financial-tree.json",
     "ledger-financial-tree-labels.json", None),
    ("cldr_plurals_label_style.lml", "cldr-plurals-tree.json",
     "cldr-plurals-tree-labels.json", "cldr-plurals-labels.json"),
    ("i18n_sota_label_style.lml", "i18n-sota-tree.json",
     "i18n-sota-tree-labels.json", "i18n-sota-labels.json"),
    ("mixed_join_label_style.lml", "mixed-join-tree.json", "mixed-join-tree-labels.json", None),
    ("parent_separator_label_style.lml", "parent-separator-tree.json",
     "parent-separator-tree-labels.json", None),
]

# The convention profile library (kaleidl/kaleidl-testsuite#121): each
# convention profile is exercised by its own tree, and the regenerated
# labels must equal the committed expected map.
CONVENTIONS = [
    ("ietf_rfc_label_style.lml", "conventions/ietf-rfc-tree.json",
     "conventions/ietf-rfc-labels.json"),
    ("ieee_sa_label_style.lml", "conventions/ieee-sa-tree.json",
     "conventions/ieee-sa-labels.json"),
    ("legal_label_style.lml", "conventions/legal-tree.json",
     "conventions/legal-labels.json"),
    ("patents_label_style.lml", "conventions/patents-tree.json",
     "conventions/patents-labels.json"),
    ("academic_label_style.lml", "conventions/academic-tree.json",
     "conventions/academic-labels.json"),
    ("book_label_style.lml", "conventions/book-tree.json",
     "conventions/book-labels.json"),
    ("markdown_docs_label_style.lml", "conventions/markdown-docs-tree.json",
     "conventions/markdown-docs-labels.json"),
]

# Anchors (kaleidl/kaleidl-rs#136): (profile, document, expected labels
# map, expected manifest, expected anchors map). The anchors map is the
# non-null `anchor` projection of the core's manifest output — derived
# from the manifest, not emitted by a bin of its own.
ANCHORS = [
    ("anchors_label_style.lml", "anchors-tree.json", "anchors-tree-labels.json",
     "anchors-tree-manifest.json", "anchors-tree-anchors.json"),
]

# Every expected label manifest: (profile, document, expected manifest).
MANIFESTS = [
    ("iso_iec_label_style.lml", "golden-tree.json", "golden-tree-manifest.json"),
    ("anchors_label_style.lml", "anchors-tree.json", "anchors-tree-manifest.json"),
]

# Document lint (kaleidl/kaleidl-rs#136): (document, expected findings).
DOCUMENT_LINT = [
    ("document-lint-tree.json", "document-lint.json"),
]

# Error-tolerant labeling (kaleidl/kaleidl-rs#136): (profile, document,
# expected report).
LABEL_REPORT = [
    ("anchors_label_style.lml", "label-report-tree.json", "label-report.json"),
]

# The vector runs the matrix re-proves: the golden sets plus the
# convention library and the anchors vector's labels map.
VECTOR_RUNS = (
    GOLDEN
    + [(profile, document, expected, None)
       for profile, document, expected in CONVENTIONS]
    + [(profile, document, expected, None)
       for profile, document, expected, _manifest, _anchors in ANCHORS]
)

# The members of a label manifest entry (kaleidl/kaleidl-rs#85, #136).
# `anchor` is optional: the reference core emits it (null when the
# labeller declares no anchor pattern); a core that predates anchors
# omits the member, which compares equal to null through `.get`.
MANIFEST_FIELDS = (
    "assignment",
    "reference",
    "hierarchical",
    "sequence_value",
    "position",
    "labeller_id",
    "anchor",
)


def manifest_matches(expected: dict, actual: dict) -> bool:
    """Whether a runtime's manifest reproduces the expected one: the same
    element ids in document order, the same value for every manifest
    field (an absent optional member equals null), and no other member."""
    if list(expected) != list(actual):
        return False
    for element_id, expected_entry in expected.items():
        actual_entry = actual[element_id]
        if not isinstance(expected_entry, dict) or not isinstance(actual_entry, dict):
            return False
        if any(expected_entry.get(field) != actual_entry.get(field) for field in MANIFEST_FIELDS):
            return False
        if any(field not in expected_entry for field in actual_entry):
            return False
    return True


def run(argv: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(argv, capture_output=True, text=True)


def git_rev(directory: Path) -> str | None:
    result = run(["git", "-C", str(directory), "rev-parse", "HEAD"])
    return result.stdout.strip() if result.returncode == 0 else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", required=True, help="the kaleidl-rs checkout (bins under target/release)")
    parser.add_argument("--json", help="write the status JSON here")
    opts = parser.parse_args()

    core = Path(opts.core).resolve()
    bins = core / "target" / "release"
    failures: list[str] = []
    report: dict = {
        "schema": "kaleidl-conformance/1",
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "suite": {
            "version": (SUITE / "VERSION").read_text(encoding="utf-8").strip()
            if (SUITE / "VERSION").is_file() else None,
            "commit": os.environ.get("GITHUB_SHA"),
        },
        "core": {"rev": os.environ.get("KALEIDL_RS_REF") or git_rev(core)},
    }

    # The profile lint: no vector profile carries an error finding.
    lint = {"profiles": 0, "status": "pass"}
    for profile in sorted((VECTORS / "profiles").glob("*.yaml")):
        lint["profiles"] += 1
        result = run([str(bins / "lint"), str(profile)])
        if result.returncode != 0:
            lint["status"] = "fail"
            failures.append(f"lint {profile.name}: {result.stderr.strip() or result.stdout.strip()}")
    report["lint"] = lint
    print(f"lint: {lint['profiles']} profiles, {lint['status']}")

    # The realization equivalence over every LML/YAML profile pair.
    realizations = []
    for lml in sorted((VECTORS / "profiles").glob("*.lml")):
        yaml = lml.with_suffix(".yaml")
        status = "equivalent"
        if not yaml.is_file():
            status = "missing-yaml"
        else:
            result = run([str(bins / "check_realization"), str(lml), str(yaml)])
            if result.returncode != 0:
                status = "differs"
                failures.append(f"realization {lml.stem}: {result.stderr.strip()[:200]}")
        realizations.append({"profile": lml.stem, "status": status})
    report["realizations"] = realizations
    equal = sum(1 for item in realizations if item["status"] == "equivalent")
    print(f"realizations: {equal}/{len(realizations)} equivalent")

    # The LML module set (kaleidl/kaleidl-rs#87): `modules/child.lml`
    # imports `modules/base.lml` and overrides its clause templates. The
    # composed profile and its flattened twin `modules/child.flat.lml`
    # realize equivalent instance data, and both label the modules-tree
    # document identically — the expected map the composed run produces.
    modules = {"status": "pass"}
    composed = VECTORS / "profiles" / "modules" / "child.lml"
    flat = VECTORS / "profiles" / "modules" / "child.flat.lml"
    if not composed.is_file() or not flat.is_file():
        modules["status"] = "missing"
        failures.append("modules: the module vector files are missing")
    else:
        result = run([str(bins / "check_realization"), str(composed), str(flat)])
        if result.returncode != 0:
            modules["status"] = "differs"
            failures.append(f"modules: {result.stderr.strip()[:200]}")
        with tempfile.TemporaryDirectory() as scratch:
            composed_out = Path(scratch) / "modules-composed.json"
            flat_out = Path(scratch) / "modules-flat.json"
            document = str(VECTORS / "documents" / "modules-tree.json")
            for profile, out in ((composed, composed_out), (flat, flat_out)):
                result = run([str(bins / "gen_vectors"), str(profile), document, str(out)])
                if result.returncode != 0:
                    modules["status"] = "differs"
                    failures.append(f"modules: gen_vectors failed: {result.stderr.strip()[:200]}")
            if modules["status"] == "pass":
                want = (VECTORS / "expected" / "modules-tree-labels.json").read_bytes()
                if composed_out.read_bytes() != want:
                    modules["status"] = "differs"
                    failures.append("modules: the composed labels differ from the expected map")
                if flat_out.read_bytes() != want:
                    modules["status"] = "differs"
                    failures.append("modules: the flattened twin labels differ from the expected map")
    report["modules"] = modules
    print(f"modules: {modules['status']}")

    # The collection vector (kaleidl/kaleidl-rs#103): a collection is one
    # content tree whose citations resolve their target's label by
    # element id (the `%target` placeholders). The regenerated labels
    # equal the expected map.
    collection = {"status": "pass"}
    collection_profile = VECTORS / "profiles" / "collection_label_style.lml"
    collection_document = VECTORS / "documents" / "collection-tree.json"
    if not collection_profile.is_file() or not collection_document.is_file():
        collection["status"] = "missing"
        failures.append("collection: the collection vector files are missing")
    else:
        with tempfile.TemporaryDirectory() as scratch:
            out = Path(scratch) / "collection-tree-labels.json"
            result = run([
                str(bins / "gen_vectors"),
                str(collection_profile),
                str(collection_document),
                str(out),
            ])
            want = (VECTORS / "expected" / "collection-tree-labels.json").read_bytes()
            if result.returncode != 0 or out.read_bytes() != want:
                collection["status"] = "differs"
                failures.append(f"collection: {result.stderr.strip()[:200] or 'labels differ'}")
    report["collection"] = collection
    print(f"collection: {collection['status']}")

    # The golden and convention vector runs: the regenerated maps equal
    # the expected ones.
    vectors = []
    with tempfile.TemporaryDirectory() as scratch:
        for profile, document, expected, catalog in VECTOR_RUNS:
            out = Path(scratch) / Path(expected).name
            argv = [
                str(bins / "gen_vectors"),
                str(VECTORS / "profiles" / profile),
                str(VECTORS / "documents" / document),
                str(out),
            ]
            if catalog:
                argv.append(str(VECTORS / "documents" / catalog))
            result = run(argv)
            want = (VECTORS / "expected" / expected).read_bytes()
            status = "identical" if result.returncode == 0 and out.read_bytes() == want else "differs"
            if status != "identical":
                failures.append(f"vector {expected}: {result.stderr.strip()[:200] or 'differs'}")
            vectors.append({
                "profile": Path(profile).stem,
                "document": document,
                "expected": expected,
                "catalog": catalog,
                "status": status,
            })
    report["vectors"] = vectors
    identical = sum(1 for item in vectors if item["status"] == "identical")
    print(f"vectors: {identical}/{len(vectors)} identical")

    # The labeller coverage: every declared labeller is exercised by the
    # vector documents. A convention profile is exercised by its own tree
    # only — the other conventions' trees use different element types and
    # would otherwise mask a missing labeller.
    convention_trees = {Path(profile).stem: document for profile, document, _ in CONVENTIONS}
    coverage = {"profiles": 0, "status": "pass"}
    for profile in sorted((VECTORS / "profiles").glob("*.yaml")):
        coverage["profiles"] += 1
        with tempfile.TemporaryDirectory() as scratch:
            if profile.stem in convention_trees:
                documents = Path(scratch)
                source = VECTORS / "documents" / convention_trees[profile.stem]
                shutil.copyfile(source, documents / source.name)
            else:
                documents = VECTORS / "documents"
            result = run([str(bins / "coverage"), str(profile), str(documents)])
        output = result.stdout + result.stderr
        if result.returncode != 0 or "unused" in output.lower():
            coverage["status"] = "fail"
            failures.append(
                f"coverage {profile.name}: {output.strip()[:200] or 'unused labeller'}"
            )
    report["coverage"] = coverage
    print(f"coverage: {coverage['profiles']} profiles, {coverage['status']}")

    # The label manifests: the element order and every manifest member,
    # compared field by field (see manifest_matches — an absent optional
    # `anchor` equals null). The golden manifest carries null anchors;
    # the anchors manifest carries the rendered anchors.
    manifest_status = "identical"
    for profile, document, expected in MANIFESTS:
        result = run([
            str(bins / "manifest"),
            str(VECTORS / "profiles" / profile),
            str(VECTORS / "documents" / document),
        ])
        want = json.loads(
            (VECTORS / "expected" / expected).read_text(encoding="utf-8")
        )
        if result.returncode != 0:
            manifest_status = "differs"
            failures.append(f"manifest {expected}: {result.stderr.strip()[:200]}")
            continue
        try:
            actual = json.loads(result.stdout)
        except json.JSONDecodeError:
            manifest_status = "differs"
            failures.append(f"manifest {expected}: output is not JSON")
            continue
        if not isinstance(actual, dict) or not manifest_matches(want, actual):
            manifest_status = "differs"
            failures.append(f"manifest {expected}: differs")
    report["manifest"] = {"status": manifest_status}
    print(f"manifest: {manifest_status}")

    # The anchors maps (kaleidl/kaleidl-rs#136): the non-null `anchor`
    # members of the core manifest, in document order, equal the
    # expected map.
    anchors_status = "identical"
    for profile, document, _labels, _manifest, expected in ANCHORS:
        result = run([
            str(bins / "manifest"),
            str(VECTORS / "profiles" / profile),
            str(VECTORS / "documents" / document),
        ])
        want = json.loads(
            (VECTORS / "expected" / expected).read_text(encoding="utf-8")
        )
        if result.returncode != 0:
            anchors_status = "differs"
            failures.append(f"anchors {expected}: {result.stderr.strip()[:200]}")
            continue
        try:
            manifest = json.loads(result.stdout)
        except json.JSONDecodeError:
            anchors_status = "differs"
            failures.append(f"anchors {expected}: manifest output is not JSON")
            continue
        derived = {
            element_id: entry.get("anchor")
            for element_id, entry in manifest.items()
            if isinstance(entry, dict) and entry.get("anchor") is not None
        }
        if list(derived.items()) != list(want.items()):
            anchors_status = "differs"
            failures.append(f"anchors {expected}: differs from the manifest's anchors")
    report["anchors"] = {"status": anchors_status}
    print(f"anchors: {anchors_status}")

    # The document-lint findings (kaleidl/kaleidl-rs#136): the core
    # CLI's `lint-document --format json` output equals the expected
    # findings array, order included.
    lint_document_status = "identical"
    for document, expected in DOCUMENT_LINT:
        result = run([
            str(bins / "kaleidl"),
            "lint-document",
            "--format",
            "json",
            str(VECTORS / "documents" / document),
        ])
        want = json.loads(
            (VECTORS / "expected" / expected).read_text(encoding="utf-8")
        )
        if result.returncode != 0:
            lint_document_status = "differs"
            failures.append(f"document lint {expected}: {result.stderr.strip()[:200]}")
            continue
        try:
            actual = json.loads(result.stdout)
        except json.JSONDecodeError:
            lint_document_status = "differs"
            failures.append(f"document lint {expected}: output is not JSON")
            continue
        if actual != want:
            lint_document_status = "differs"
            failures.append(f"document lint {expected}: differs")
    report["document_lint"] = {"status": lint_document_status}
    print(f"document lint: {lint_document_status}")

    # The label report (kaleidl/kaleidl-rs#136): the core's
    # `label_report` API through the probe equals the expected report.
    label_report_status = "identical"
    for profile, document, expected in LABEL_REPORT:
        want = json.loads(
            (VECTORS / "expected" / expected).read_text(encoding="utf-8")
        )
        try:
            actual = core_probe.label_report(
                core,
                VECTORS / "profiles" / profile,
                VECTORS / "documents" / document,
            )
        except core_probe.ProbeError as exc:
            label_report_status = "differs"
            failures.append(f"label report {expected}: {exc}")
            continue
        if actual != want:
            label_report_status = "differs"
            failures.append(f"label report {expected}: differs")
    report["label_report"] = {"status": label_report_status}
    print(f"label report: {label_report_status}")

    # The ISA-spelling profile: the golden tree labels identical.
    with tempfile.TemporaryDirectory() as scratch:
        out = Path(scratch) / "isa-golden-labels.json"
        result = run([
            str(bins / "gen_vectors"),
            str(VECTORS / "profiles" / "isa_syntax_label_style.lml"),
            str(VECTORS / "documents" / "golden-tree.json"),
            str(out),
        ])
        want = (VECTORS / "expected" / "golden-tree-labels.json").read_bytes()
        isa_status = "identical" if result.returncode == 0 and out.read_bytes() == want else "differs"
        if isa_status != "identical":
            failures.append("isa parity: differs")
        report["isa_parity"] = {"status": isa_status}
        print(f"isa parity: {isa_status}")

    report["overall"] = "pass" if not failures else "fail"
    if failures:
        report["failures"] = failures
        for line in failures:
            print(line, file=sys.stderr)
    if opts.json:
        out = Path(opts.json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(f"overall: {report['overall']}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
