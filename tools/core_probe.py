#!/usr/bin/env python3
"""tools/core_probe.py — the expected label-report check against the core.

The reference core exposes `Engine::label_report` (kaleidl/kaleidl-rs#136)
as a library API, and also ships it as the `kaleidl label-report`
subcommand (kaleidl/kaleidl-rs#156). To keep
`vectors/expected/label-report.json` generated and checked by the core
itself over the library API, this module compiles `tools/core_probe.rs`
as a tiny Cargo package with a path dependency on the core checkout —
reusing the core's built `target/` directory and its `Cargo.lock`,
offline — and runs it over the vector.

Both `tools/contract_matrix.py` and `tools/conformance.py --runtime rs`
drive the same probe, so the expected file and the reference check
agree.

    from core_probe import label_report
    report = label_report(Path("kaleidl-rs"), profile, document, catalog)

The probe binary is `<core>/target/release/kaleidl-vector-probe`; cargo
(offline, reusing the core's `target/` and `Cargo.lock`) rebuilds it on
each call, so a checkout built at a different revision never reuses a
stale binary. The core must already be built
(`cargo build --release --bins`), as for every other core bin the tools
drive.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
SOURCE = TOOLS / "core_probe.rs"
BIN_NAME = "kaleidl-vector-probe"

CARGO_TOML = """\
[package]
name = "{name}"
version = "0.0.0"
edition = "2021"

[dependencies]
kaleidl = {{ path = "{core}" }}
serde_json = {{ version = "1", features = ["preserve_order"] }}
"""


class ProbeError(Exception):
    """The probe could not be built or run."""


def probe_binary(core: Path) -> Path:
    return core / "target" / "release" / BIN_NAME


def ensure_probe(core: Path) -> Path:
    """The built probe binary for `core`, (re)built by cargo when stale."""
    core = core.resolve()
    binary = probe_binary(core)
    if shutil.which("cargo") is None:
        # A prebuilt binary can still be used where no cargo is present.
        if binary.is_file():
            return binary
        raise ProbeError("cargo is not on PATH (needed to build the label-report probe)")
    if not SOURCE.is_file():
        raise ProbeError(f"probe source not found: {SOURCE}")
    if not (core / "Cargo.toml").is_file():
        raise ProbeError(f"not a kaleidl-rs checkout (no Cargo.toml): {core}")
    with tempfile.TemporaryDirectory(prefix="kaleidl-vector-probe-") as scratch:
        crate = Path(scratch)
        (crate / "src").mkdir()
        (crate / "src" / "main.rs").write_bytes(SOURCE.read_bytes())
        (crate / "Cargo.toml").write_text(
            CARGO_TOML.format(name=BIN_NAME, core=core.as_posix()), encoding="utf-8"
        )
        # The core's lockfile pins the dependency set its target/ was
        # built with, so the probe reuses those artifacts (and resolves
        # offline); cargo adds the probe root package to the lock.
        lock = core / "Cargo.lock"
        if lock.is_file():
            shutil.copyfile(lock, crate / "Cargo.lock")
        command = [
            "cargo",
            "build",
            "--offline",
            "--release",
            "--manifest-path",
            str(crate / "Cargo.toml"),
            "--target-dir",
            str(core / "target"),
        ]
        proc = subprocess.run(command, capture_output=True, text=True)
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip().splitlines()
            raise ProbeError(
                "building the label-report probe failed: " + " | ".join(detail[-4:])
            )
    if not binary.is_file():
        raise ProbeError(f"the probe build produced no binary at {binary}")
    return binary


def label_report(
    core: Path, profile: Path, document: Path, catalog: Path | None = None
) -> object:
    """Run the core's `label_report` over the vector; return the parsed JSON."""
    binary = ensure_probe(core)
    argv = [str(binary), str(profile), str(document)]
    if catalog is not None:
        argv.append(str(catalog))
    proc = subprocess.run(argv, capture_output=True, text=True)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise ProbeError("label-report probe failed: " + " | ".join(detail[-3:]))
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise ProbeError(f"label-report probe output is not JSON ({exc})") from exc


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", required=True)
    parser.add_argument("profile")
    parser.add_argument("document")
    parser.add_argument("catalog", nargs="?")
    options = parser.parse_args()
    result = label_report(
        Path(options.core),
        Path(options.profile),
        Path(options.document),
        Path(options.catalog) if options.catalog else None,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
