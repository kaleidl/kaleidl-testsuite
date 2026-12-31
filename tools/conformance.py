#!/usr/bin/env python3
"""tools/conformance.py — the independent-implementer conformance kit.

Runs one runtime against the whole vector suite — every expected labels
map (element id -> `assignment` / `reference`) and every expected label
manifest (the full record per element, in document order) — prints the
machine-readable result (`kaleidl-conformance/1`), optionally writes it
and renders the deterministic SVG badge, and exits 0 when conformant,
1 when not, 2 on a usage error or an unavailable runtime
(kaleidl/kaleidl-testsuite#122).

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

with the profile as its LML realization (the SSOT), the content-tree
document and, for the `-fr` / CLDR / i18n vector runs, the host label
catalog; it prints one JSON object to stdout and exits 0. With
`--manifest` it prints the label manifest of the same run instead.

`--runtime` names the implementation: the six built-in names drive the
per-runtime runners under `tools/runners/` (checkouts are located as
`tools/fuzz.sh` and `tools/bench.sh` do — sibling checkouts of the suite
by default, or `KALEIDL_RS_DIR`, `KALEIDL_GEM_DIR`, `KALEIDL_PY_DIR`,
`KALEIDL_TS_DIR`, `KALEIDL_RUBY_DIR`, `KALEIDL_WASM_PKG`). Any other
name requires `--runner-command`. The vector set is the one
`tools/contract_matrix.py` enumerates (its GOLDEN list, plus the
collection and modules vector sets), with any further expected maps
under `vectors/expected/` discovered by their path and name
(`vectors/expected/<dir>/<name>-labels*.json` mirrors
`vectors/documents/<dir>/<name>-tree.json` and
`vectors/profiles/<dir>/<name>_label_style.lml`).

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

SCHEMA_ID = "kaleidl-conformance/1"
EXIT_CONFORMANT = 0
EXIT_NON_CONFORMANT = 1
EXIT_USAGE = 2
LABEL_FIELDS = ("assignment", "reference")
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
# (kaleidl/kaleidl-rs#103) and the LML modules (kaleidl/kaleidl-rs#87).
EXTRA_VECTORS = [
    ("collection_label_style.lml", "collection-tree.json", "collection-tree-labels.json", None),
    ("modules/child.lml", "modules-tree.json", "modules-tree-labels.json", None),
]

_LABELS_NAME = re.compile(r"^(?P<base>.+)-labels(?:-(?P<lang>[A-Za-z0-9]+))?$")

MODULE_IMPORT_RE = re.compile(r'^\s*import\s+["\']')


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


@dataclass
class RunResult:
    """One runner invocation: the parsed JSON object, or the error text."""

    data: dict | None
    error: str | None


@dataclass
class RuntimeAdapter:
    """A runtime the kit can drive: availability, version, one run."""

    name: str
    available: Callable[[], str | None]
    version: Callable[[], str]
    run: Callable[[Path, Path, Path | None, bool], RunResult]
    unsupported: Callable[[LabelCase | ManifestCase], str | None] | None = None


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


def discover_cases(suite_dir: Path) -> tuple[list[LabelCase], list[ManifestCase]]:
    """Every expected labels map and expected label manifest of the suite."""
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
                profile, document, catalog = registered
                profile_path = vectors / "profiles" / profile
                document_path = vectors / "documents" / document
                catalog_path = (vectors / "documents" / catalog) if catalog else None
                _require_file(profile_path, f"profile for the {rel_posix} vector")
                _require_file(document_path, f"document for the {rel_posix} vector")
                if catalog_path is not None:
                    _require_file(catalog_path, f"catalog for the {rel_posix} vector")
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

    return labels_cases, manifest_cases


def load_expected(cases: list, manifests: list) -> dict[str, dict]:
    """Parse every expected artifact up front: a broken suite is exit 2."""
    loaded: dict[str, dict] = {}
    for case in [*cases, *manifests]:
        try:
            parsed = json.loads(case.expected.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SuiteError(f"cannot read expected map {case.vector}: {exc}") from exc
        if not isinstance(parsed, dict):
            raise SuiteError(f"expected map {case.vector} is not a JSON object")
        loaded[case.vector] = parsed
    return loaded


def requires_module_loader(case: LabelCase | ManifestCase) -> bool:
    """Whether the profile is an LML module (`import "..."` at top level)."""
    try:
        text = case.profile.read_text(encoding="utf-8")
    except OSError:
        return False
    return any(MODULE_IMPORT_RE.match(line) for line in text.splitlines())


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
    if proc.returncode != 0:
        return RunResult(None, _error_summary(proc))
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return RunResult(None, f"runner output is not JSON ({exc})")
    if not isinstance(data, dict):
        return RunResult(None, "runner output is not a JSON object")
    return RunResult(data, None)


def _stdout_runner(
    argv_builder: Callable[[], list[str]],
    cwd: Path | None,
    env_builder: Callable[[], dict | None] | None = None,
) -> Callable[[Path, Path, Path | None, bool], RunResult]:
    """The tools/runners/ interface: `[--manifest] <profile> <document> [catalog]` -> JSON."""

    def run(profile: Path, document: Path, catalog: Path | None, manifest: bool) -> RunResult:
        argv = list(argv_builder())
        if manifest:
            argv.append("--manifest")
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


def _no_unsupported(case: LabelCase | ManifestCase) -> str | None:
    return None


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
    """The Rust core (kaleidl/kaleidl-rs): the `gen_vectors` and `manifest` bins."""
    rs_dir = _checkout(suite_dir, "KALEIDL_RS_DIR", "kaleidl-rs")
    bins = rs_dir / "target" / "release"
    gen_vectors = bins / "gen_vectors"
    manifest_bin = bins / "manifest"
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

    def run(profile: Path, document: Path, catalog: Path | None, manifest: bool) -> RunResult:
        if manifest:
            argv = [str(manifest_bin), str(profile), str(document)]
            if catalog is not None:
                argv.append(str(catalog))
            return _parse_json_stdout(_run(argv, cwd=rs_dir))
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

    def unsupported(case: LabelCase | ManifestCase) -> str | None:
        if requires_module_loader(case):
            return (
                "the wasm runner takes profile text; LML module imports resolve from "
                "the filesystem (tools/fuzz.sh skips the wasm row for --modules)"
            )
        return None

    return RuntimeAdapter(
        name="wasm",
        available=lambda: probe().get("reason"),
        version=lambda: probe().get("version") or "unknown",
        run=_stdout_runner(
            lambda: ["node", str(runner)],
            cwd=suite_dir,
            env_builder=wasm_env,
        ),
        unsupported=unsupported,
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
    cases, manifests = discover_cases(suite_dir)
    expected_maps = load_expected(cases, manifests)
    failures: list[dict] = []
    skipped: list[dict] = []
    profiles: set[str] = set()
    documents: set[str] = set()
    expected_count = 0

    def check(case: LabelCase | ManifestCase, manifest: bool) -> None:
        nonlocal expected_count
        reason = adapter.unsupported(case) if adapter.unsupported is not None else None
        if reason:
            skipped.append({"vector": case.vector, "reason": reason})
            return
        expected_count += 1
        profiles.add(case.profile.relative_to(suite_dir).as_posix())
        documents.add(case.document.relative_to(suite_dir).as_posix())
        result = adapter.run(case.profile, case.document, case.catalog, manifest)
        if result.error is not None:
            failures.append(
                _failure(case.vector, None, None, None, result.error)
            )
            return
        expected = expected_maps[case.vector]
        if manifest:
            failures.extend(compare_manifest(case.vector, expected, result.data))
        else:
            failures.extend(compare_labels(case.vector, expected, result.data))

    for case in cases:
        check(case, manifest=False)
    for manifest_case in manifests:
        check(manifest_case, manifest=True)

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
            "[--manifest] <profile> <document> [catalog] and printing JSON to stdout"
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
