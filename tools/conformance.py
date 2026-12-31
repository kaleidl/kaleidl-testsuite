#!/usr/bin/env python3
"""tools/conformance.py — the independent-implementer conformance kit.

Runs one runtime against the whole vector suite — every expected labels
map (element id -> `assignment` / `reference`), every expected label
manifest (the full record per element, in document order), every
expected JSON-LD label manifest (`kaleidl-label-manifest-jsonld/1`,
exact JSON equality with key order significant,
kaleidl/kaleidl-testsuite#151), every expected anchors map
(kaleidl/kaleidl-rs#136), the document-lint findings and the label
report — prints the machine-readable result (`kaleidl-conformance/1`),
optionally writes it and renders the deterministic SVG badge, and exits
0 when conformant, 1 when not, 2 on a usage error or an unavailable
runtime (kaleidl/kaleidl-testsuite#122, #123).

    python3 tools/conformance.py --runtime <rs|py|ts|ruby|pure|wasm> \\
        [--runtime-version X] [--json-out result.json] \\
        [--badge-out kaleidl-conformant.svg] [--suite-dir .] \\
        [--allow-missing-runtime]

    # an independent implementation drives its own runner (the same
    # interface tools/runners/ implements):
    python3 tools/conformance.py --runtime my-engine \\
        [--runner-command "python3 path/to/runner.py"] [--runner-dir DIR] \\
        [--runtime-version 1.2.3] ...

A runner is invoked in its checkout directory as

    <runner> [--manifest] <profile> <document> [catalog]
    <runner> --manifest-jsonld <profile> <document> [catalog]
    <runner> --lint-document <document>
    <runner> --label-report <profile> <document> [catalog]

with the profile as its LML realization (the SSOT), the content-tree
document and, for the `-fr` / CLDR / i18n vector runs, the host label
catalog; it prints one JSON object to stdout and exits 0. With
`--manifest` it prints the label manifest of the same run; with
`--manifest-jsonld` the JSON-LD label manifest envelope of the same run
(taken from the runtime's `manifest_jsonld` / `manifestJsonLdJson` /
`manifest_jsonld_json` export); with `--lint-document` the
document-lint findings array (no profile); with `--label-report` the
error-tolerant label report. A runner that does not implement a mode
exits 3 with the reason on stderr: the kit records that vector under
`skipped` (the `anchors` expected map is derived from the `--manifest`
run's non-null `anchor` members, so no mode of its own).

`--runtime` names the implementation: the six built-in names drive the
per-runtime runners under `tools/runners/` (checkouts are located as
`tools/fuzz.sh` and `tools/bench.sh` do — sibling checkouts of the suite
by default, or `KALEIDL_RS_DIR`, `KALEIDL_GEM_DIR`, `KALEIDL_PY_DIR`,
`KALEIDL_TS_DIR`, `KALEIDL_RUBY_DIR`, `KALEIDL_WASM_PKG`). Any other
name requires `--runner-command`. The vector set is the one
`tools/contract_matrix.py` enumerates (its GOLDEN list, plus the
collection, modules and anchors vector sets), with any further expected
maps under `vectors/expected/` discovered by their path and name
(`vectors/expected/<dir>/<name>-labels*.json` mirrors
`vectors/documents/<dir>/<name>-tree.json` and
`vectors/profiles/<dir>/<name>_label_style.lml`). The anchors,
document-lint and label-report vectors (kaleidl/kaleidl-rs#136) come
from the matrix's ANCHORS / DOCUMENT_LINT / LABEL_REPORT tables and
are checked by all six built-in runtimes. Every `*-manifest-jsonld.json`
projection is discovered by its sibling labels map (the matrix's JSONLD
table for the corpus) and checked through the runner's `--manifest-jsonld`
mode; today that is the `golden-tree` and `anchors-tree` runs, whose
fixtures are the JSON-LD projections of the manifest maps. The wasm
adapter loads the LML-module vector through the wasm package's
`compile_profile_with_imports` (kaleidl/kaleidl-rs#154; the runner
hands it the module directory's `.lml` files as an in-memory map) and
the engine-feature vectors through `lint_document_json` and
`label_report_json` (kaleidl/kaleidl-rs#148), so every built-in
runtime checks every vector with no skips.

The result JSON is written to stdout always (and to `--json-out` when
given); progress and skip notices go to stderr. No timestamps: the same
run produces the same bytes. `--allow-missing-runtime` turns an
unavailable runtime into `SKIP` on stderr and exit 0 without writing
the JSON or the badge (the CI posture for runtimes a job cannot build).

Schema: `schemas/conformance.schema.json` (`kaleidl-conformance/1`).
See `docs/conformance-kit.md`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import badge as badge_module  # noqa: E402  (sibling module under tools/)
import contract_matrix  # noqa: E402  (the GOLDEN vector table and SUITE root)
import core_probe  # noqa: E402  (the label-report probe against the core)

SCHEMA_ID = "kaleidl-conformance/1"
EXIT_CONFORMANT = 0
EXIT_NON_CONFORMANT = 1
EXIT_USAGE = 2
EXIT_UNSUPPORTED = 3
LABEL_FIELDS = ("assignment", "reference")
FINDING_FIELDS = ("code", "severity", "element", "message")
REPORT_ERROR_FIELDS = ("element", "code", "message")
REPORT_KEYS = ("labels", "anchors", "errors")
MANIFEST_FIELDS = (
    "assignment",
    "reference",
    "hierarchical",
    "sequence_value",
    "position",
    "labeller_id",
    # Optional in the record (kaleidl/kaleidl-rs#136): the reference core
    # emits it (null when the labeller declares no anchor pattern); an
    # older runtime omits it. Compared with .get, so absent == null.
    "anchor",
)
BUILTIN_RUNTIMES = ("rs", "py", "ts", "ruby", "pure", "wasm")
RUNTIME_ALIASES = {"gem": "pure"}

# The vector sets that are contract checks of their own rather than
# entries of contract_matrix.GOLDEN: the collection cross-references
# (kaleidl/kaleidl-rs#103), the LML modules (kaleidl/kaleidl-rs#87) and
# the anchors vector's labels map (kaleidl/kaleidl-rs#136).
EXTRA_VECTORS = [
    ("collection_label_style.lml", "collection-tree.json", "collection-tree-labels.json", None),
    ("modules/child.lml", "modules-tree.json", "modules-tree-labels.json", None),
] + [
    (profile, document, labels, None)
    for profile, document, labels, _manifest, _anchors in contract_matrix.ANCHORS
]

_LABELS_NAME = re.compile(r"^(?P<base>.+)-labels(?:-(?P<lang>[A-Za-z0-9]+))?$")
_ANCHORS_NAME = re.compile(r"^(?P<base>.+)-anchors$")


class SuiteError(Exception):
    """The suite directory cannot be checked as given (exit 2)."""


@dataclass(frozen=True)
class LabelCase:
    """One expected labels map: profile x document (x catalog) -> expected."""

    vector: str
    profile: Path
    document: Path
    catalog: Path | None
    expected: Path


@dataclass(frozen=True)
class ManifestCase:
    """One expected label manifest of the same profile x document run."""

    vector: str
    profile: Path
    document: Path
    catalog: Path | None
    expected: Path


@dataclass(frozen=True)
class JsonLdCase:
    """One expected JSON-LD label manifest of the same profile x document
    run (`*-manifest-jsonld.json`, `kaleidl-label-manifest-jsonld/1`)."""

    vector: str
    profile: Path
    document: Path
    catalog: Path | None
    expected: Path


@dataclass(frozen=True)
class AnchorsCase:
    """One expected anchors map of the same profile x document run."""

    vector: str
    profile: Path
    document: Path
    catalog: Path | None
    expected: Path


@dataclass(frozen=True)
class DocumentLintCase:
    """One expected document-lint findings array: document -> expected."""

    vector: str
    document: Path
    expected: Path


@dataclass(frozen=True)
class LabelReportCase:
    """One expected label report: profile x document (x catalog) -> expected."""

    vector: str
    profile: Path
    document: Path
    catalog: Path | None
    expected: Path


Case = LabelCase | ManifestCase | JsonLdCase | AnchorsCase | DocumentLintCase | LabelReportCase


@dataclass
class RunResult:
    """One runner invocation: the parsed JSON, the error text, or the
    reason a runner declared the mode unsupported (exit 3)."""

    data: dict | list | None
    error: str | None
    unsupported: str | None = None


@dataclass
class RuntimeAdapter:
    """A runtime the kit can drive: availability, version, one run.

    `run(mode, profile, document, catalog)` where mode is `labels`,
    `manifest`, `manifest-jsonld`, `document-lint` or `label-report`;
    `anchors` is derived from the `manifest` run. `unsupported(case,
    mode, expected)` names why a case cannot be checked by this runtime
    (recorded as skipped)."""

    name: str
    available: Callable[[], str | None]
    version: Callable[[], str]
    run: Callable[[str, Path | None, Path, Path | None], RunResult]
    unsupported: Callable[[Case, str, object], str | None] | None = None


# --------------------------------------------------------------------------
# The vector cases
# --------------------------------------------------------------------------


def _require_file(path: Path, what: str) -> None:
    if not path.is_file():
        raise SuiteError(f"missing {what}: {path}")


def _first_existing(paths: list[Path]) -> Path | None:
    for path in paths:
        if path.is_file():
            return path
    return None


def _heuristic_metadata(
    suite_dir: Path, rel_parent: Path, base: str, lang: str | None
) -> tuple[Path | None, Path | None, Path | None]:
    """Resolve (profile, document, catalog) for an expected map not in the table.

    The conventions follow the layout `vectors/expected/<dir>/<name>-labels*.json`
    <- `vectors/documents/<dir>/<name>-tree.json` <- `vectors/profiles/<name>_label_style.lml`
    (the LML SSOT), with `-labels-<lang>` naming `documents/labels-<lang>.json`
    and a CLDR/i18n run naming `documents/<doc-stem>-labels.json`.
    """
    vectors = suite_dir / "vectors"
    doc_stem = base[:-5] if base.endswith("-tree") else base
    document = _first_existing([
        vectors / "documents" / rel_parent / f"{base}-tree.json",
        vectors / "documents" / rel_parent / f"{base}.json",
        vectors / "documents" / f"{base}-tree.json",
        vectors / "documents" / f"{base}.json",
    ])
    if lang:
        catalog = _first_existing([
            vectors / "documents" / rel_parent / f"labels-{lang}.json",
            vectors / "documents" / f"labels-{lang}.json",
        ])
    else:
        catalog = _first_existing([
            vectors / "documents" / rel_parent / f"{doc_stem}-labels.json",
            vectors / "documents" / f"{doc_stem}-labels.json",
            vectors / "documents" / rel_parent / f"{base}-labels.json",
            vectors / "documents" / f"{base}-labels.json",
        ])
    profile_stem = doc_stem.replace("-", "_")
    profile = _first_existing([
        vectors / "profiles" / rel_parent / f"{profile_stem}_label_style.lml",
        vectors / "profiles" / f"{profile_stem}_label_style.lml",
        vectors / "profiles" / rel_parent / f"{profile_stem}.lml",
        vectors / "profiles" / f"{profile_stem}.lml",
    ])
    return profile, document, catalog


def _registry() -> dict[str, tuple[str, str, str | None]]:
    """The expected-map registry: relative expected path -> (profile, document, catalog)."""
    registry: dict[str, tuple[str, str, str | None]] = {}
    for profile, document, expected, catalog in list(contract_matrix.GOLDEN) + EXTRA_VECTORS:
        registry[Path(expected).as_posix()] = (profile, document, catalog)
    return registry


def _anchors_registry() -> dict[str, tuple[str, str, str | None]]:
    """Expected anchors map -> (profile, document, catalog)."""
    return {
        Path(expected).as_posix(): (profile, document, None)
        for profile, document, _labels, _manifest, expected in contract_matrix.ANCHORS
    }


def _document_lint_registry() -> dict[str, str]:
    """Expected document-lint findings -> document."""
    return {
        Path(expected).as_posix(): document
        for document, expected in contract_matrix.DOCUMENT_LINT
    }


def _label_report_registry() -> dict[str, tuple[str, str, str | None]]:
    """Expected label report -> (profile, document, catalog)."""
    return {
        Path(expected).as_posix(): (profile, document, None)
        for profile, document, expected in contract_matrix.LABEL_REPORT
    }


def _jsonld_registry() -> dict[str, tuple[str, str, str | None]]:
    """Expected JSON-LD label manifest -> (profile, document, catalog)."""
    return {
        Path(expected).as_posix(): (profile, document, None)
        for profile, document, expected in contract_matrix.JSONLD
    }


@dataclass
class CaseSet:
    """Every expected artifact of the suite, by vector category."""

    labels: list[LabelCase]
    manifests: list[ManifestCase]
    jsonld: list[JsonLdCase]
    anchors: list[AnchorsCase]
    document_lint: list[DocumentLintCase]
    label_reports: list[LabelReportCase]

    def all(self) -> list[Case]:
        return [
            *self.labels,
            *self.manifests,
            *self.jsonld,
            *self.anchors,
            *self.document_lint,
            *self.label_reports,
        ]


def _resolve_registered(
    suite_dir: Path,
    registered: tuple[str, str, str | None],
    rel_posix: str,
) -> tuple[Path, Path, Path | None]:
    vectors = suite_dir / "vectors"
    profile, document, catalog = registered
    profile_path = vectors / "profiles" / profile
    document_path = vectors / "documents" / document
    catalog_path = (vectors / "documents" / catalog) if catalog else None
    _require_file(profile_path, f"profile for the {rel_posix} vector")
    _require_file(document_path, f"document for the {rel_posix} vector")
    if catalog_path is not None:
        _require_file(catalog_path, f"catalog for the {rel_posix} vector")
    return profile_path, document_path, catalog_path


def discover_cases(suite_dir: Path) -> CaseSet:
    """Every expected labels map, manifest, JSON-LD manifest, anchors
    map, document-lint findings array and label report of the suite."""
    vectors = suite_dir / "vectors"
    if not vectors.is_dir():
        raise SuiteError(f"not a vector suite (no vectors/ under {suite_dir}): {vectors}")

    registry = _registry()
    expected_root = vectors / "expected"
    labels_cases: list[LabelCase] = []
    if expected_root.is_dir():
        for path in sorted(expected_root.rglob("*-labels*.json")):
            rel = path.relative_to(expected_root)
            rel_posix = rel.as_posix()
            registered = registry.get(rel_posix)
            if registered is not None:
                profile_path, document_path, catalog_path = _resolve_registered(
                    suite_dir, registered, rel_posix
                )
            else:
                match = _LABELS_NAME.match(path.stem)
                if match is None:
                    raise SuiteError(
                        f"cannot parse the expected map name vectors/expected/{rel_posix}"
                    )
                profile_path, document_path, catalog_path = _heuristic_metadata(
                    suite_dir, rel.parent, match.group("base"), match.group("lang")
                )
                if profile_path is None or document_path is None:
                    raise SuiteError(
                        f"cannot resolve a profile and document for vectors/expected/{rel_posix}"
                    )
            labels_cases.append(
                LabelCase(
                    vector=f"vectors/expected/{rel_posix}",
                    profile=profile_path,
                    document=document_path,
                    catalog=catalog_path,
                    expected=path,
                )
            )

    labels_by_expected = {case.expected.resolve(): case for case in labels_cases}
    manifest_cases: list[ManifestCase] = []
    if expected_root.is_dir():
        for path in sorted(expected_root.rglob("*-manifest.json")):
            rel = path.relative_to(expected_root)
            base = path.stem[: -len("-manifest")]
            sibling_labels = path.with_name(f"{base}-labels.json")
            source = labels_by_expected.get(sibling_labels.resolve())
            if source is not None:
                profile_path, document_path, catalog_path = (
                    source.profile,
                    source.document,
                    source.catalog,
                )
            else:
                profile_path, document_path, catalog_path = _heuristic_metadata(
                    suite_dir, rel.parent, base, None
                )
                if profile_path is None or document_path is None:
                    raise SuiteError(
                        "cannot resolve a profile and document for "
                        f"vectors/expected/{rel.as_posix()}"
                    )
            manifest_cases.append(
                ManifestCase(
                    vector=f"vectors/expected/{rel.as_posix()}",
                    profile=profile_path,
                    document=document_path,
                    catalog=catalog_path,
                    expected=path,
                )
            )

    jsonld_cases: list[JsonLdCase] = []
    if expected_root.is_dir():
        jsonld_registry = _jsonld_registry()
        for path in sorted(expected_root.rglob("*-manifest-jsonld.json")):
            rel = path.relative_to(expected_root)
            rel_posix = rel.as_posix()
            registered = jsonld_registry.get(rel_posix)
            if registered is not None:
                profile_path, document_path, catalog_path = _resolve_registered(
                    suite_dir, registered, rel_posix
                )
            else:
                base = path.stem[: -len("-manifest-jsonld")]
                sibling_labels = path.with_name(f"{base}-labels.json")
                source = labels_by_expected.get(sibling_labels.resolve())
                if source is not None:
                    profile_path, document_path, catalog_path = (
                        source.profile,
                        source.document,
                        source.catalog,
                    )
                else:
                    profile_path, document_path, catalog_path = _heuristic_metadata(
                        suite_dir, rel.parent, base, None
                    )
                    if profile_path is None or document_path is None:
                        raise SuiteError(
                            "cannot resolve a profile and document for "
                            f"vectors/expected/{rel_posix}"
                        )
            jsonld_cases.append(
                JsonLdCase(
                    vector=f"vectors/expected/{rel_posix}",
                    profile=profile_path,
                    document=document_path,
                    catalog=catalog_path,
                    expected=path,
                )
            )

    anchors_cases: list[AnchorsCase] = []
    if expected_root.is_dir():
        anchors_registry = _anchors_registry()
        for path in sorted(expected_root.rglob("*-anchors.json")):
            rel = path.relative_to(expected_root)
            rel_posix = rel.as_posix()
            registered = anchors_registry.get(rel_posix)
            if registered is not None:
                profile_path, document_path, catalog_path = _resolve_registered(
                    suite_dir, registered, rel_posix
                )
            else:
                match = _ANCHORS_NAME.match(path.stem)
                if match is None:
                    raise SuiteError(
                        f"cannot parse the expected anchors map name vectors/expected/{rel_posix}"
                    )
                base = match.group("base")
                sibling_labels = path.with_name(f"{base}-labels.json")
                source = labels_by_expected.get(sibling_labels.resolve())
                if source is not None:
                    profile_path, document_path, catalog_path = (
                        source.profile,
                        source.document,
                        source.catalog,
                    )
                else:
                    profile_path, document_path, catalog_path = _heuristic_metadata(
                        suite_dir, rel.parent, base, None
                    )
                    if profile_path is None or document_path is None:
                        raise SuiteError(
                            "cannot resolve a profile and document for "
                            f"vectors/expected/{rel_posix}"
                        )
            anchors_cases.append(
                AnchorsCase(
                    vector=f"vectors/expected/{rel_posix}",
                    profile=profile_path,
                    document=document_path,
                    catalog=catalog_path,
                    expected=path,
                )
            )

    document_lint_cases: list[DocumentLintCase] = []
    if expected_root.is_dir():
        lint_registry = _document_lint_registry()
        for path in sorted(expected_root.rglob("*-lint.json")):
            rel = path.relative_to(expected_root)
            rel_posix = rel.as_posix()
            registered = lint_registry.get(rel_posix)
            if registered is not None:
                document_path = vectors / "documents" / registered
            else:
                document_path = _first_existing([
                    vectors / "documents" / f"{path.stem}-tree.json",
                    vectors / "documents" / f"{path.stem}.json",
                ])
                if document_path is None:
                    raise SuiteError(
                        "cannot resolve a document for "
                        f"vectors/expected/{rel_posix}"
                    )
            _require_file(document_path, f"document for the {rel_posix} vector")
            document_lint_cases.append(
                DocumentLintCase(
                    vector=f"vectors/expected/{rel_posix}",
                    document=document_path,
                    expected=path,
                )
            )

    label_report_cases: list[LabelReportCase] = []
    if expected_root.is_dir():
        report_registry = _label_report_registry()
        for path in sorted(expected_root.rglob("*-report.json")):
            rel = path.relative_to(expected_root)
            rel_posix = rel.as_posix()
            registered = report_registry.get(rel_posix)
            if registered is not None:
                profile_path, document_path, catalog_path = _resolve_registered(
                    suite_dir, registered, rel_posix
                )
            else:
                report_base = (
                    path.stem[: -len("-report")]
                    if path.stem.endswith("-report")
                    else path.stem
                )
                document_path = _first_existing([
                    vectors / "documents" / f"{path.stem}-tree.json",
                    vectors / "documents" / f"{report_base}-tree.json",
                    vectors / "documents" / f"{path.stem}.json",
                    vectors / "documents" / f"{report_base}.json",
                ])
                base = report_base
                profile_path = _first_existing([
                    vectors / "profiles" / f"{base}_label_style.lml",
                    vectors / "profiles" / f"{base.replace('-', '_')}_label_style.lml",
                    vectors / "profiles" / f"{path.stem}_label_style.lml",
                ])
                catalog_path = None
                if profile_path is None or document_path is None:
                    raise SuiteError(
                        "cannot resolve a profile and document for "
                        f"vectors/expected/{rel_posix}"
                    )
            label_report_cases.append(
                LabelReportCase(
                    vector=f"vectors/expected/{rel_posix}",
                    profile=profile_path,
                    document=document_path,
                    catalog=catalog_path,
                    expected=path,
                )
            )

    return CaseSet(
        labels=labels_cases,
        manifests=manifest_cases,
        jsonld=jsonld_cases,
        anchors=anchors_cases,
        document_lint=document_lint_cases,
        label_reports=label_report_cases,
    )


def load_expected(cases: CaseSet) -> dict[str, dict | list]:
    """Parse every expected artifact up front: a broken suite is exit 2."""
    loaded: dict[str, dict | list] = {}
    for case in cases.all():
        try:
            parsed = json.loads(case.expected.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SuiteError(f"cannot read expected map {case.vector}: {exc}") from exc
        if isinstance(case, DocumentLintCase):
            if not isinstance(parsed, list):
                raise SuiteError(f"expected document-lint findings {case.vector} is not a JSON array")
        elif not isinstance(parsed, dict):
            raise SuiteError(f"expected map {case.vector} is not a JSON object")
        loaded[case.vector] = parsed
    return loaded


# --------------------------------------------------------------------------
# Comparison — the contract: exact parity
# --------------------------------------------------------------------------


def _failure(
    vector: str,
    element: str | None,
    field: str | None,
    expected: object,
    actual: object,
) -> dict:
    return {
        "vector": vector,
        "element": element,
        "field": field,
        "expected": expected,
        "actual": actual,
    }


def compare_labels(vector: str, expected: dict, actual: dict) -> list[dict]:
    """Every difference between an expected labels map and a runtime's map."""
    failures: list[dict] = []
    for element_id, expected_entry in expected.items():
        if element_id not in actual:
            failures.append(_failure(vector, element_id, None, expected_entry, None))
            continue
        actual_entry = actual[element_id]
        if not isinstance(actual_entry, dict):
            failures.append(_failure(vector, element_id, None, expected_entry, actual_entry))
            continue
        expected_forms = expected_entry if isinstance(expected_entry, dict) else {}
        for form in LABEL_FIELDS:
            exp = expected_forms.get(form)
            act = actual_entry.get(form)
            if exp != act:
                failures.append(_failure(vector, element_id, form, exp, act))
        for form in sorted(actual_entry):
            if form not in expected_forms:
                failures.append(_failure(vector, element_id, form, None, actual_entry[form]))
    for element_id in actual:
        if element_id not in expected:
            failures.append(_failure(vector, element_id, None, None, actual[element_id]))
    return failures


def compare_manifest(vector: str, expected: dict, actual: dict) -> list[dict]:
    """Every difference between an expected label manifest and a runtime's manifest.

    The manifest is ordered: the key order is the document order of the
    elements, so a reordered manifest is a failure (`field: "order"`).
    """
    failures: list[dict] = []
    expected_keys = list(expected.keys())
    actual_keys = list(actual.keys())
    for element_id in expected_keys:
        if element_id not in actual:
            failures.append(_failure(vector, element_id, None, expected[element_id], None))
    for element_id in actual_keys:
        if element_id not in expected:
            failures.append(_failure(vector, element_id, None, None, actual[element_id]))
    shared_expected = [key for key in expected_keys if key in actual]
    shared_actual = [key for key in actual_keys if key in expected]
    if shared_expected != shared_actual:
        for element_id in shared_expected:
            expected_position = shared_expected.index(element_id)
            actual_position = shared_actual.index(element_id)
            if expected_position != actual_position:
                failures.append(
                    _failure(vector, element_id, "order", expected_position, actual_position)
                )
                break
    for element_id in expected_keys:
        if element_id not in actual:
            continue
        expected_entry = expected[element_id]
        actual_entry = actual[element_id]
        if not isinstance(expected_entry, dict) or not isinstance(actual_entry, dict):
            failures.append(_failure(vector, element_id, None, expected_entry, actual_entry))
            continue
        for field_name in MANIFEST_FIELDS:
            exp = expected_entry.get(field_name)
            act = actual_entry.get(field_name)
            if exp != act:
                failures.append(_failure(vector, element_id, field_name, exp, act))
        # A member beyond the manifest fields (or one the expected entry
        # does not carry) is drift. An absent `anchor` is not: the field
        # loop above already compared it as null.
        for field_name in sorted(actual_entry):
            if field_name not in expected_entry:
                failures.append(_failure(vector, element_id, field_name, None, actual_entry[field_name]))
    return failures


def _entry_element(entry: object) -> str | None:
    """The `element` id of a JSON-LD ElementLabel entry, when it has one."""
    if isinstance(entry, dict):
        element = entry.get("element")
        if isinstance(element, str):
            return element
    return None


def _ordered_equal(expected: object, actual: object) -> bool:
    """Exact JSON equality with object key order significant.

    Python dicts compare equal regardless of insertion order, but the
    JSON-LD manifest format fixes its key order for byte-for-byte parity:
    two objects with the same members in a different order are not equal.
    `True`/`False` never equal `1`/`0` here (JSON booleans are not
    numbers)."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            return False
        if list(expected.keys()) != list(actual.keys()):
            return False
        return all(_ordered_equal(expected[key], actual[key]) for key in expected)
    if isinstance(expected, list):
        if not isinstance(actual, list):
            return False
        return len(expected) == len(actual) and all(
            _ordered_equal(exp, act) for exp, act in zip(expected, actual)
        )
    if isinstance(expected, bool) or isinstance(actual, bool):
        return isinstance(expected, bool) and isinstance(actual, bool) and expected == actual
    return expected == actual


def _compare_json_members(
    vector: str,
    element: str | None,
    expected: dict,
    actual: dict,
    skip_values: tuple[str, ...] = (),
) -> list[dict]:
    """Every difference between two JSON objects (the envelope or one
    ElementLabel entry): a missing or unexpected member, a differing
    member order (the same members in a different order is a failure on
    `field: "order"`, expected/actual the key lists), or a differing
    member value compared with key order significant. Members named in
    `skip_values` are still checked for presence and position, but their
    value is compared by the caller."""
    failures: list[dict] = []
    expected_keys = list(expected)
    actual_keys = list(actual)
    for key in expected_keys:
        if key not in actual:
            failures.append(_failure(vector, element, key, expected[key], None))
    for key in actual_keys:
        if key not in expected:
            failures.append(_failure(vector, element, key, None, actual[key]))
    shared_expected = [key for key in expected_keys if key in actual]
    shared_actual = [key for key in actual_keys if key in expected]
    if shared_expected != shared_actual:
        failures.append(_failure(vector, element, "order", shared_expected, shared_actual))
    for key in expected_keys:
        if key not in actual or key in skip_values:
            continue
        exp, act = expected[key], actual[key]
        if not _ordered_equal(exp, act):
            failures.append(_failure(vector, element, key, exp, act))
    return failures


def compare_jsonld(vector: str, expected: object, actual: object) -> list[dict]:
    """Every difference between an expected JSON-LD label manifest and a
    runtime's output: exact JSON equality with key order significant.

    The envelope (`@context`, `@type`, `schema`, `labels`) and every
    `ElementLabel` entry are compared member by member in the format's
    fixed key order. A missing or unexpected member is a failure on that
    member; a differing member order is a failure on `field: "order"`
    with the two key lists; a differing value is a failure on that
    member with the expected and actual values. Entry failures carry the
    entry's `element` id; envelope failures carry null. A missing or
    unexpected `labels` entry is a whole-entry failure (`field` null).
    """
    if not isinstance(expected, dict) or not isinstance(actual, dict):
        return [_failure(vector, None, None, expected, actual)]
    failures = _compare_json_members(vector, None, expected, actual, skip_values=("labels",))
    if "labels" not in actual:
        return failures
    expected_labels = expected.get("labels")
    actual_labels = actual["labels"]
    if not isinstance(expected_labels, list) or not isinstance(actual_labels, list):
        failures.append(_failure(vector, None, "labels", expected_labels, actual_labels))
        return failures
    for index in range(max(len(expected_labels), len(actual_labels))):
        if index >= len(actual_labels):
            entry = expected_labels[index]
            failures.append(_failure(vector, _entry_element(entry), None, entry, None))
            continue
        if index >= len(expected_labels):
            entry = actual_labels[index]
            failures.append(_failure(vector, _entry_element(entry), None, None, entry))
            continue
        exp, act = expected_labels[index], actual_labels[index]
        element = _entry_element(exp) or _entry_element(act)
        if not isinstance(exp, dict) or not isinstance(act, dict):
            if not _ordered_equal(exp, act):
                failures.append(_failure(vector, element, None, exp, act))
            continue
        failures.extend(_compare_json_members(vector, element, exp, act))
    return failures


def compare_anchors(vector: str, expected: dict, actual: dict) -> list[dict]:
    """Every difference between an expected anchors map and a runtime's
    anchors map (element id -> anchor string)."""
    failures: list[dict] = []
    if not isinstance(actual, dict):
        return [_failure(vector, None, "anchor", expected, actual)]
    for element_id, expected_anchor in expected.items():
        if element_id not in actual:
            failures.append(_failure(vector, element_id, "anchor", expected_anchor, None))
        elif actual[element_id] != expected_anchor:
            failures.append(
                _failure(vector, element_id, "anchor", expected_anchor, actual[element_id])
            )
    for element_id in actual:
        if element_id not in expected:
            failures.append(_failure(vector, element_id, "anchor", None, actual[element_id]))
    return failures


def _compare_ordered_records(
    vector: str,
    expected: list,
    actual: list,
    fields: tuple[str, ...],
) -> list[dict]:
    """Compare ordered lists of records (findings, report errors) field
    by field: a missing or extra record is a whole-entry difference;
    a differing record names its differing fields, with `element` the
    record's element id when it has one. Order is significant."""
    failures: list[dict] = []
    for index in range(max(len(expected), len(actual))):
        if index >= len(actual):
            failures.append(_failure(vector, None, None, expected[index], None))
            continue
        if index >= len(expected):
            failures.append(_failure(vector, None, None, None, actual[index]))
            continue
        exp, act = expected[index], actual[index]
        if not isinstance(exp, dict) or not isinstance(act, dict):
            if exp != act:
                failures.append(_failure(vector, None, None, exp, act))
            continue
        element = act.get("element")
        if not isinstance(element, str):
            element = exp.get("element") if isinstance(exp.get("element"), str) else None
        for field_name in fields:
            if exp.get(field_name) != act.get(field_name):
                failures.append(
                    _failure(vector, element, field_name, exp.get(field_name), act.get(field_name))
                )
        for field_name in sorted(set(exp) | set(act)):
            if field_name not in fields and exp.get(field_name) != act.get(field_name):
                failures.append(
                    _failure(vector, element, field_name, exp.get(field_name), act.get(field_name))
                )
    return failures


def compare_document_lint(vector: str, expected: list, actual: object) -> list[dict]:
    """Every difference between an expected document-lint findings array
    and a runtime's findings array (order included)."""
    if not isinstance(actual, list):
        return [_failure(vector, None, None, expected, actual)]
    return _compare_ordered_records(vector, expected, actual, FINDING_FIELDS)


def compare_label_report(vector: str, expected: dict, actual: object) -> list[dict]:
    """Every difference between an expected label report and a runtime's
    report: its `labels` map, its `anchors` map and its ordered `errors`."""
    if not isinstance(actual, dict):
        return [_failure(vector, None, None, expected, actual)]
    failures: list[dict] = []
    for key in REPORT_KEYS:
        if key not in actual:
            failures.append(_failure(vector, None, key, expected.get(key), None))
            continue
        exp = expected.get(key)
        act = actual[key]
        if key == "labels":
            if not isinstance(act, dict):
                failures.append(_failure(vector, None, key, exp, act))
            else:
                failures.extend(compare_labels(vector, exp if isinstance(exp, dict) else {}, act))
        elif key == "anchors":
            if not isinstance(act, dict):
                failures.append(_failure(vector, None, key, exp, act))
            else:
                failures.extend(compare_anchors(vector, exp if isinstance(exp, dict) else {}, act))
        else:
            if not isinstance(act, list):
                failures.append(_failure(vector, None, key, exp, act))
            else:
                failures.extend(
                    _compare_ordered_records(
                        vector, exp if isinstance(exp, list) else [], act, REPORT_ERROR_FIELDS
                    )
                )
    for key in sorted(actual):
        if key not in REPORT_KEYS:
            failures.append(_failure(vector, None, key, None, actual[key]))
    return failures


# --------------------------------------------------------------------------
# Runtime adapters
# --------------------------------------------------------------------------


def _run(argv: list[str], cwd: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        argv,
        cwd=str(cwd) if cwd is not None else None,
        env=env,
        capture_output=True,
        text=True,
    )


def _env_with(**updates: str) -> dict[str, str]:
    env = dict(os.environ)
    env.update(updates)
    return env


def _error_summary(proc: subprocess.CompletedProcess) -> str:
    text = (proc.stderr or "").strip() or (proc.stdout or "").strip()
    lines = [line for line in text.splitlines() if line.strip()]
    summary = " | ".join(lines[-3:]) if lines else ""
    if len(summary) > 500:
        summary = summary[:500]
    if summary:
        return f"runner exited {proc.returncode}: {summary}"
    return f"runner exited {proc.returncode}"


def _parse_json_stdout(proc: subprocess.CompletedProcess) -> RunResult:
    if proc.returncode == EXIT_UNSUPPORTED:
        reason = (proc.stderr or proc.stdout or "").strip() or (
            "the runner does not support this mode"
        )
        return RunResult(None, None, reason)
    if proc.returncode != 0:
        return RunResult(None, _error_summary(proc))
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return RunResult(None, f"runner output is not JSON ({exc})")
    if not isinstance(data, (dict, list)):
        return RunResult(None, "runner output is not a JSON object or array")
    return RunResult(data, None)


# The runner mode flags; `labels` is the bare `<profile> <document>` form
# and `anchors` is not a runner mode at all (the kit derives the anchors
# map from the `--manifest` output's non-null `anchor` members).
RUNNER_MODE_FLAGS = {
    "labels": [],
    "manifest": ["--manifest"],
    "manifest-jsonld": ["--manifest-jsonld"],
    "label-report": ["--label-report"],
    "document-lint": ["--lint-document"],
}


def _stdout_runner(
    argv_builder: Callable[[], list[str]],
    cwd: Path | None,
    env_builder: Callable[[], dict | None] | None = None,
) -> Callable[[str, Path | None, Path, Path | None], RunResult]:
    """The tools/runners/ interface:

    `<runner> [--manifest] <profile> <document> [catalog]`
    `<runner> --manifest-jsonld <profile> <document> [catalog]`
    `<runner> --lint-document <document>`
    `<runner> --label-report <profile> <document> [catalog]`
    """

    def run(mode: str, profile: Path | None, document: Path, catalog: Path | None) -> RunResult:
        argv = list(argv_builder())
        argv.extend(RUNNER_MODE_FLAGS[mode])
        if mode == "document-lint":
            argv.append(str(document))
        else:
            argv.extend([str(profile), str(document)])
            if catalog is not None:
                argv.append(str(catalog))
        env = env_builder() if env_builder is not None else None
        return _parse_json_stdout(_run(argv, cwd=cwd, env=env))

    return run


def _checkout(suite_dir: Path, env_name: str, default_name: str) -> Path:
    raw = os.environ.get(env_name)
    if raw:
        return Path(raw).expanduser().resolve()
    return (suite_dir.parent / default_name).resolve()


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _read_toml_version(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(r'(?m)^version\s*=\s*"([^"]+)"', text)
    return match.group(1) if match else None


def _pure_runtime(suite_dir: Path) -> RuntimeAdapter:
    """The pure-Ruby reference implementation (kaleidl/kaleidl)."""
    gem_dir = _checkout(suite_dir, "KALEIDL_GEM_DIR", "kaleidl")
    runner = suite_dir / "tools" / "runners" / "runner_gem.rb"
    state: dict[str, str] = {}

    def probe() -> dict[str, str]:
        if state:
            return state
        if not gem_dir.is_dir():
            state["reason"] = f"checkout not found: {gem_dir}"
        elif shutil.which("bundle") is None:
            state["reason"] = "bundle not on PATH"
        elif not (gem_dir / "Gemfile").is_file():
            state["reason"] = f"no Gemfile in {gem_dir}"
        else:
            proc = _run(
                ["bundle", "exec", "ruby", "-e", 'require "kaleidl"; print Kaleidl::VERSION'],
                cwd=gem_dir,
            )
            if proc.returncode != 0:
                state["reason"] = "the gem does not load under bundle exec: " + _error_summary(proc)
            else:
                state["version"] = proc.stdout.strip() or "unknown"
        return state

    return RuntimeAdapter(
        name="pure",
        available=lambda: probe().get("reason"),
        version=lambda: probe().get("version") or "unknown",
        run=_stdout_runner(
            lambda: ["bundle", "exec", "ruby", str(runner)],
            cwd=gem_dir,
        ),
    )


def _ruby_runtime(suite_dir: Path) -> RuntimeAdapter:
    """The native Ruby runtime (kaleidl/kaleidl-ruby, magnus extension)."""
    ruby_dir = _checkout(suite_dir, "KALEIDL_RUBY_DIR", "kaleidl-ruby")
    runner = suite_dir / "tools" / "runners" / "runner_ruby.rb"
    state: dict[str, str] = {}

    def ruby_env() -> dict[str, str]:
        return _env_with(RUBYLIB=str(ruby_dir / "lib"))

    def probe() -> dict[str, str]:
        if state:
            return state
        if not ruby_dir.is_dir():
            state["reason"] = f"checkout not found: {ruby_dir}"
        elif shutil.which("ruby") is None:
            state["reason"] = "ruby not on PATH"
        else:
            abi_proc = _run(["ruby", "-e", 'print RUBY_VERSION.split(".").take(2).join(".")'])
            abi = abi_proc.stdout.strip() if abi_proc.returncode == 0 else ""
            extension = []
            if abi:
                extension = list((ruby_dir / "lib" / "kaleidl" / abi).glob("kaleidl_ruby.*"))
            if not extension:
                extension = list((ruby_dir / "lib" / "kaleidl").glob("kaleidl_ruby.*"))
            if not extension:
                state["reason"] = (
                    f"extension not built in {ruby_dir} (lib/kaleidl/kaleidl_ruby; "
                    "run bundle exec rake compile)"
                )
            else:
                proc = _run(
                    ["ruby", "-e", 'require "kaleidl"; print Kaleidl::VERSION'],
                    cwd=ruby_dir,
                    env=ruby_env(),
                )
                if proc.returncode != 0:
                    state["reason"] = (
                        f"the extension in {ruby_dir} does not load (Ruby {abi}): "
                        + _error_summary(proc)
                    )
                else:
                    state["version"] = proc.stdout.strip() or "unknown"
        return state

    return RuntimeAdapter(
        name="ruby",
        available=lambda: probe().get("reason"),
        version=lambda: probe().get("version") or "unknown",
        run=_stdout_runner(
            lambda: ["ruby", str(runner)],
            cwd=ruby_dir,
            env_builder=ruby_env,
        ),
    )


def _py_runtime(suite_dir: Path) -> RuntimeAdapter:
    """The Python port (kaleidl/kaleidl-py: PyO3 extension or pure engine)."""
    py_dir = _checkout(suite_dir, "KALEIDL_PY_DIR", "kaleidl-py")
    runner = suite_dir / "tools" / "runners" / "runner_py.py"
    state: dict[str, str] = {}

    def find_python() -> str | None:
        candidates: list[Path] = [py_dir / ".venv" / "bin" / "python"]
        python3 = shutil.which("python3")
        if python3:
            candidates.append(Path(python3))
        for candidate in candidates:
            if candidate.is_file():
                proc = _run([str(candidate), "-c", "import kaleidl"], cwd=py_dir)
                if proc.returncode == 0:
                    return str(candidate)
        return None

    def probe() -> dict[str, str]:
        if state:
            return state
        if not py_dir.is_dir():
            state["reason"] = f"checkout not found: {py_dir}"
            return state
        python = find_python()
        if python is None:
            state["reason"] = "no python imports kaleidl (no .venv, or not installed)"
            return state
        state["python"] = python
        proc = _run(
            [python, "-c", "import importlib.metadata as m; print(m.version('kaleidl'))"],
            cwd=py_dir,
        )
        version = proc.stdout.strip() if proc.returncode == 0 else ""
        if not version:
            version = _read_toml_version(py_dir / "pyproject.toml") or "unknown"
        state["version"] = version
        return state

    return RuntimeAdapter(
        name="py",
        available=lambda: probe().get("reason"),
        version=lambda: probe().get("version") or "unknown",
        run=_stdout_runner(
            lambda: [probe().get("python", "python3"), str(runner)],
            cwd=py_dir,
        ),
    )


def _ts_runtime(suite_dir: Path) -> RuntimeAdapter:
    """The TypeScript port (kaleidl/kaleidl-ts, source via tsx)."""
    ts_dir = _checkout(suite_dir, "KALEIDL_TS_DIR", "kaleidl-ts")
    runner = suite_dir / "tools" / "runners" / "runner_ts.mts"
    state: dict[str, str] = {}

    def ts_env() -> dict[str, str]:
        return _env_with(KALEIDL_TS_DIR=str(ts_dir))

    def probe() -> dict[str, str]:
        if state:
            return state
        if not ts_dir.is_dir():
            state["reason"] = f"checkout not found: {ts_dir}"
        elif shutil.which("node") is None:
            state["reason"] = "node not on PATH"
        elif not (ts_dir / "node_modules" / "tsx").is_dir():
            state["reason"] = f"node_modules missing (run npm install in {ts_dir})"
        else:
            proc = _run(
                ["node", "--experimental-strip-types", "--import", "tsx", "-e", "0"],
                cwd=ts_dir,
                env=ts_env(),
            )
            if proc.returncode != 0:
                state["reason"] = (
                    "node cannot run the TypeScript runner (Node >= 22): " + _error_summary(proc)
                )
            else:
                package = _read_json(ts_dir / "package.json") or {}
                state["version"] = str(package.get("version") or "unknown")
        return state

    return RuntimeAdapter(
        name="ts",
        available=lambda: probe().get("reason"),
        version=lambda: probe().get("version") or "unknown",
        run=_stdout_runner(
            lambda: ["node", "--experimental-strip-types", "--import", "tsx", str(runner)],
            cwd=ts_dir,
            env_builder=ts_env,
        ),
    )


def _rs_runtime(suite_dir: Path) -> RuntimeAdapter:
    """The Rust core (kaleidl/kaleidl-rs): the `gen_vectors` / `manifest`
    bins, the `kaleidl` CLI (`lint-document`, `manifest --format jsonld`)
    and the core probe (`tools/core_probe.py`) for the `label_report` API
    (the core also ships `kaleidl label-report`, kaleidl/kaleidl-rs#156)."""
    rs_dir = _checkout(suite_dir, "KALEIDL_RS_DIR", "kaleidl-rs")
    bins = rs_dir / "target" / "release"
    gen_vectors = bins / "gen_vectors"
    manifest_bin = bins / "manifest"
    cli_bin = bins / "kaleidl"
    state: dict[str, str] = {}

    def probe() -> dict[str, str]:
        if state:
            return state
        if not rs_dir.is_dir():
            state["reason"] = f"checkout not found: {rs_dir}"
        elif not os.access(gen_vectors, os.X_OK):
            state["reason"] = (
                f"gen_vectors bin not built in {bins} (cargo build --release --bins)"
            )
        elif not os.access(manifest_bin, os.X_OK):
            state["reason"] = (
                f"manifest bin not built in {bins} (cargo build --release --bins)"
            )
        else:
            state["version"] = _read_toml_version(rs_dir / "Cargo.toml") or "unknown"
        return state

    def run(mode: str, profile: Path | None, document: Path, catalog: Path | None) -> RunResult:
        if mode == "manifest":
            argv = [str(manifest_bin), str(profile), str(document)]
            if catalog is not None:
                argv.append(str(catalog))
            return _parse_json_stdout(_run(argv, cwd=rs_dir))
        if mode == "manifest-jsonld":
            # The core's JSON-LD export is the unified `kaleidl` CLI's
            # `manifest --format jsonld` (kaleidl/kaleidl-rs#161); the
            # standalone `manifest` bin prints the manifest map only.
            if not os.access(cli_bin, os.X_OK):
                return RunResult(
                    None,
                    f"kaleidl bin not built in {bins} (cargo build --release --bins)",
                )
            argv = [str(cli_bin), "manifest", "--format", "jsonld"]
            if catalog is not None:
                argv.extend(["--catalog", str(catalog)])
            argv.extend([str(profile), str(document)])
            return _parse_json_stdout(_run(argv, cwd=rs_dir))
        if mode == "document-lint":
            if not os.access(cli_bin, os.X_OK):
                return RunResult(
                    None,
                    f"kaleidl bin not built in {bins} (cargo build --release --bins)",
                )
            proc = _run(
                [str(cli_bin), "lint-document", "--format", "json", str(document)],
                cwd=rs_dir,
            )
            return _parse_json_stdout(proc)
        if mode == "label-report":
            if profile is None:
                return RunResult(None, "the label-report mode needs a profile")
            try:
                data = core_probe.label_report(rs_dir, profile, document, catalog)
            except core_probe.ProbeError as exc:
                return RunResult(None, str(exc))
            if not isinstance(data, dict):
                return RunResult(None, "label-report probe output is not a JSON object")
            return RunResult(data, None)
        if mode == "labels":
            with tempfile.TemporaryDirectory() as scratch:
                out = Path(scratch) / "labels.json"
                argv = [str(gen_vectors), str(profile), str(document), str(out)]
                if catalog is not None:
                    argv.append(str(catalog))
                proc = _run(argv, cwd=rs_dir)
                if proc.returncode != 0:
                    return RunResult(None, _error_summary(proc))
                try:
                    text = out.read_text(encoding="utf-8")
                except OSError as exc:
                    return RunResult(None, f"gen_vectors wrote no output ({exc})")
                try:
                    data = json.loads(text)
                except json.JSONDecodeError as exc:
                    return RunResult(None, f"gen_vectors output is not JSON ({exc})")
                if not isinstance(data, dict):
                    return RunResult(None, "gen_vectors output is not a JSON object")
                return RunResult(data, None)
        return RunResult(None, f"unsupported runner mode {mode!r}")

    return RuntimeAdapter(
        name="rs",
        available=lambda: probe().get("reason"),
        version=lambda: probe().get("version") or "unknown",
        run=run,
    )


def _wasm_runtime(suite_dir: Path) -> RuntimeAdapter:
    """The kaleidl-wasm package in node (kaleidl/kaleidl-rs wasm/pkg)."""
    rs_dir = _checkout(suite_dir, "KALEIDL_RS_DIR", "kaleidl-rs")
    raw_pkg = os.environ.get("KALEIDL_WASM_PKG")
    if raw_pkg:
        pkg_dir = Path(raw_pkg).expanduser().resolve()
    else:
        pkg_dir = (rs_dir / "wasm" / "pkg").resolve()
    runner = suite_dir / "tools" / "runners" / "runner_wasm.mjs"
    state: dict[str, str] = {}

    def wasm_env() -> dict[str, str]:
        return _env_with(KALEIDL_WASM_PKG=str(pkg_dir))

    def probe() -> dict[str, str]:
        if state:
            return state
        if not (pkg_dir / "kaleidl_wasm.js").is_file() or not (
            pkg_dir / "kaleidl_wasm_bg.wasm"
        ).is_file():
            state["reason"] = (
                f"no wasm pkg at {pkg_dir} (build kaleidl-rs wasm/pkg, or set KALEIDL_WASM_PKG)"
            )
        elif shutil.which("node") is None:
            state["reason"] = "node not on PATH"
        else:
            package = _read_json(pkg_dir / "package.json") or {}
            version = str(package.get("version") or "")
            if not version:
                # wasm-bindgen emits no package.json at every reference rev;
                # the crate's Cargo.toml carries the version then.
                version = _read_toml_version(rs_dir / "wasm" / "Cargo.toml") or "unknown"
            state["version"] = version
        return state

    return RuntimeAdapter(
        name="wasm",
        available=lambda: probe().get("reason"),
        version=lambda: probe().get("version") or "unknown",
        run=_stdout_runner(
            lambda: ["node", str(runner)],
            cwd=suite_dir,
            env_builder=wasm_env,
        ),
    )


_BUILDERS = {
    "pure": _pure_runtime,
    "ruby": _ruby_runtime,
    "py": _py_runtime,
    "ts": _ts_runtime,
    "rs": _rs_runtime,
    "wasm": _wasm_runtime,
}


def build_runtime(name: str, suite_dir: Path) -> RuntimeAdapter | None:
    canonical = RUNTIME_ALIASES.get(name, name)
    builder = _BUILDERS.get(canonical)
    if builder is None:
        return None
    adapter = builder(suite_dir)
    adapter.name = name
    return adapter


def custom_runtime(
    name: str, runner_command: str, runner_dir: str | None
) -> RuntimeAdapter:
    argv = shlex.split(runner_command)
    if not argv:
        raise SuiteError("--runner-command is empty")
    cwd = Path(runner_dir).expanduser().resolve() if runner_dir else None
    state: dict[str, str] = {}

    def probe() -> dict[str, str]:
        if state:
            return state
        if cwd is not None and not cwd.is_dir():
            state["reason"] = f"runner directory not found: {cwd}"
        elif os.sep in argv[0]:
            candidate = Path(argv[0]).expanduser()
            if not candidate.is_absolute() and cwd is not None:
                candidate = cwd / candidate
            if not candidate.is_file():
                state["reason"] = f"runner command not found: {argv[0]}"
        elif shutil.which(argv[0]) is None:
            state["reason"] = f"runner command not found: {argv[0]}"
        return state

    return RuntimeAdapter(
        name=name,
        available=lambda: probe().get("reason"),
        version=lambda: "unknown",
        run=_stdout_runner(lambda: list(argv), cwd=cwd),
    )


def discover_cldr(suite_dir: Path) -> None:
    """Locate a sibling rhoella-cldr data package, as tools/parity.sh does."""
    if os.environ.get("RHOELLA_CLDR_DATA"):
        return
    candidates = [
        suite_dir.parent / "rhoella-cldr" / "data",
        suite_dir.parent.parent / "rhoella" / "rhoella-cldr" / "data",
        suite_dir.parent.parent / "rhoella-cldr" / "data",
    ]
    for candidate in candidates:
        if candidate.is_dir():
            os.environ["RHOELLA_CLDR_DATA"] = str(candidate)
            return


# --------------------------------------------------------------------------
# The run
# --------------------------------------------------------------------------


def suite_version(suite_dir: Path) -> str:
    try:
        text = (suite_dir / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"
    return text or "unknown"


def evaluate(
    suite_dir: Path, adapter: RuntimeAdapter, runtime_version: str | None
) -> dict:
    """Run every case through the adapter and build the result object."""
    cases = discover_cases(suite_dir)
    expected_maps = load_expected(cases)
    failures: list[dict] = []
    skipped: list[dict] = []
    profiles: set[str] = set()
    documents: set[str] = set()
    expected_count = 0
    jsonld_checked = 0
    jsonld_skipped = 0
    jsonld_failures = 0
    jsonld_runs: list[dict] = []

    def check(case: Case, mode: str) -> None:
        nonlocal expected_count, jsonld_checked, jsonld_skipped, jsonld_failures
        is_jsonld = mode == "manifest-jsonld"
        expected = expected_maps[case.vector]

        def record_jsonld_skip() -> None:
            nonlocal jsonld_skipped
            jsonld_skipped += 1
            jsonld_runs.append({"vector": case.vector, "status": "skipped"})

        reason = (
            adapter.unsupported(case, mode, expected)
            if adapter.unsupported is not None
            else None
        )
        if reason:
            skipped.append({"vector": case.vector, "reason": reason})
            if is_jsonld:
                record_jsonld_skip()
            return
        profile = getattr(case, "profile", None)
        catalog = getattr(case, "catalog", None)
        # The anchors map is not a runner mode: it is derived from the
        # manifest output's non-null `anchor` members.
        run_mode = "manifest" if mode == "anchors" else mode
        result = adapter.run(run_mode, profile, case.document, catalog)
        if result.unsupported is not None:
            skipped.append({"vector": case.vector, "reason": result.unsupported})
            if is_jsonld:
                record_jsonld_skip()
            return
        expected_count += 1
        if profile is not None:
            profiles.add(profile.relative_to(suite_dir).as_posix())
        documents.add(case.document.relative_to(suite_dir).as_posix())
        if is_jsonld:
            jsonld_checked += 1
            before = len(failures)
            if result.error is not None:
                failures.append(_failure(case.vector, None, None, None, result.error))
            elif not isinstance(result.data, dict):
                failures.append(
                    _failure(case.vector, None, None, None, "runner output is not a JSON object")
                )
            else:
                failures.extend(compare_jsonld(case.vector, expected, result.data))
            run_failures = len(failures) - before
            jsonld_failures += run_failures
            jsonld_runs.append({
                "vector": case.vector,
                "status": "identical" if run_failures == 0 else "differs",
            })
            return
        if result.error is not None:
            failures.append(_failure(case.vector, None, None, None, result.error))
            return
        if mode == "labels":
            if not isinstance(result.data, dict):
                failures.append(
                    _failure(case.vector, None, None, None, "runner output is not a JSON object")
                )
                return
            failures.extend(compare_labels(case.vector, expected, result.data))
        elif mode == "manifest":
            if not isinstance(result.data, dict):
                failures.append(
                    _failure(case.vector, None, None, None, "runner output is not a JSON object")
                )
                return
            failures.extend(compare_manifest(case.vector, expected, result.data))
        elif mode == "anchors":
            manifest = result.data
            if not isinstance(manifest, dict):
                failures.append(
                    _failure(case.vector, None, None, None, "manifest output is not a JSON object")
                )
                return
            derived = {
                element_id: entry.get("anchor")
                for element_id, entry in manifest.items()
                if isinstance(entry, dict) and entry.get("anchor") is not None
            }
            failures.extend(compare_anchors(case.vector, expected, derived))
        elif mode == "document-lint":
            failures.extend(compare_document_lint(case.vector, expected, result.data))
        elif mode == "label-report":
            failures.extend(compare_label_report(case.vector, expected, result.data))

    for case in cases.labels:
        check(case, "labels")
    for case in cases.manifests:
        check(case, "manifest")
    for case in cases.jsonld:
        check(case, "manifest-jsonld")
    for case in cases.anchors:
        check(case, "anchors")
    for case in cases.document_lint:
        check(case, "document-lint")
    for case in cases.label_reports:
        check(case, "label-report")

    version = runtime_version or adapter.version() or "unknown"
    result: dict = {
        "schema": SCHEMA_ID,
        "suite_version": suite_version(suite_dir),
        "runtime": {"name": adapter.name, "version": version},
        "conformant": not failures,
        "checked": {
            "profiles": len(profiles),
            "documents": len(documents),
            "expected": expected_count,
        },
        "failures": failures,
        "jsonld": {
            "checked": jsonld_checked,
            "skipped": jsonld_skipped,
            "failures": jsonld_failures,
            "runs": jsonld_runs,
        },
    }
    if skipped:
        result["skipped"] = skipped
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run a runtime against the whole kaleidl conformance vector suite and "
            "print the kaleidl-conformance/1 result JSON."
        ),
        epilog=(
            "Exit codes: 0 conformant, 1 non-conformant, 2 usage error or "
            "unavailable runtime (unless --allow-missing-runtime, which skips "
            "with exit 0)."
        ),
    )
    parser.add_argument(
        "--runtime",
        required=True,
        help=(
            "the runtime to check: rs, py, ts, ruby, pure, wasm (built-in "
            "runners), or any name with --runner-command"
        ),
    )
    parser.add_argument(
        "--runtime-version",
        help="the runtime version to report (overrides the probed version)",
    )
    parser.add_argument("--json-out", help="also write the result JSON here")
    parser.add_argument("--badge-out", help="write the SVG badge here")
    parser.add_argument(
        "--suite-dir",
        default=str(contract_matrix.SUITE),
        help="the vector suite root (default: this repository)",
    )
    parser.add_argument(
        "--allow-missing-runtime",
        action="store_true",
        help="skip an unavailable runtime with exit 0 instead of exit 2",
    )
    parser.add_argument(
        "--runner-command",
        help=(
            "an independent implementation's runner command: invoked with "
            "[--manifest|--manifest-jsonld] <profile> <document> [catalog], "
            "--lint-document <document> or --label-report <profile> <document> "
            "[catalog] and printing JSON to stdout"
        ),
    )
    parser.add_argument(
        "--runner-dir",
        help="working directory for --runner-command (default: the current directory)",
    )
    opts = parser.parse_args(argv)

    suite_dir = Path(opts.suite_dir).expanduser().resolve()
    if not (suite_dir / "vectors").is_dir():
        print(f"not a vector suite (no vectors/ under {suite_dir})", file=sys.stderr)
        return EXIT_USAGE
    discover_cldr(suite_dir)

    try:
        if opts.runner_command:
            adapter = custom_runtime(opts.runtime, opts.runner_command, opts.runner_dir)
        else:
            adapter = build_runtime(opts.runtime, suite_dir)
            if adapter is None:
                print(
                    f"unknown runtime {opts.runtime!r}: choose one of "
                    f"{', '.join(BUILTIN_RUNTIMES)}, or pass --runner-command",
                    file=sys.stderr,
                )
                return EXIT_USAGE
    except SuiteError as exc:
        print(f"usage error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    reason = adapter.available()
    if reason:
        if opts.allow_missing_runtime:
            print(f"SKIP runtime {opts.runtime}: {reason}", file=sys.stderr)
            return EXIT_CONFORMANT
        print(f"runtime {opts.runtime} unavailable: {reason}", file=sys.stderr)
        return EXIT_USAGE

    try:
        result = evaluate(suite_dir, adapter, opts.runtime_version)
    except SuiteError as exc:
        print(f"suite error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    sys.stdout.write(text)

    if opts.json_out:
        out = Path(opts.json_out).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    if opts.badge_out:
        badge_path = Path(opts.badge_out).expanduser()
        badge_path.parent.mkdir(parents=True, exist_ok=True)
        badge_path.write_text(
            badge_module.conformance_badge(result["conformant"]), encoding="utf-8"
        )

    skipped_count = len(result.get("skipped", []))
    verdict = "conformant" if result["conformant"] else "non-conformant"
    print(
        f"conformance {opts.runtime} {result['runtime']['version']}: {verdict} — "
        f"{result['checked']['expected']} expected artifacts checked, "
        f"{len(result['failures'])} failure(s), {skipped_count} skipped",
        file=sys.stderr,
    )
    return EXIT_CONFORMANT if result["conformant"] else EXIT_NON_CONFORMANT


if __name__ == "__main__":
    raise SystemExit(main())
