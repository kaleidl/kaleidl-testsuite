#!/usr/bin/env python3
"""tools/build_jsonld_manifest.py — the JSON-LD label manifest fixtures.

Generates `vectors/expected/*-manifest-jsonld.json` (format
`kaleidl-label-manifest-jsonld/1`, kaleidl/kaleidl-testsuite#151) from
the existing label manifest maps `vectors/expected/*-manifest.json`: the
same entries, in the same order and under the same rules, projected into
the JSON-LD envelope with the fixed key order and pretty-printed JSON
(2-space indent) plus a trailing newline.

    python3 tools/build_jsonld_manifest.py                 # write both fixtures
    python3 tools/build_jsonld_manifest.py --check         # verify they are up to date
    python3 tools/build_jsonld_manifest.py <manifest.json> <out.json> [--check]

The transformation is deterministic and derived only — it adds no
labeling semantics: `labels` carries one `ElementLabel` per entry of the
manifest map, in the manifest's order (`element` is the manifest key;
`anchor` is always present, null when the manifest carries none). Keeping
the fixtures generated from the manifest maps keeps them in sync;
`--check` fails on any drift and the CI `schemas` job runs it. No
dependencies beyond the Python standard library.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SUITE = Path(__file__).resolve().parent.parent
EXPECTED = SUITE / "vectors" / "expected"

# The format identifier and the JSON-LD vocabulary the envelope declares.
SCHEMA = "kaleidl-label-manifest-jsonld/1"
VOCAB = "https://www.kaleidl.org/ns#"

# The manifest vectors that carry a JSON-LD projection: each
# `vectors/expected/<name>-manifest.json` pairs with
# `vectors/expected/<name>-manifest-jsonld.json`.
VECTORS = ("golden-tree", "anchors-tree")

# The manifest entry members every input record must carry, and the full
# set of members the manifest schema permits (`anchor` is optional in the
# map and always present in the JSON-LD entry).
REQUIRED = (
    "assignment",
    "reference",
    "hierarchical",
    "sequence_value",
    "position",
    "labeller_id",
)
OPTIONAL = ("anchor",)


def _check_entry(element_id: str, entry: object) -> None:
    """Refuse a manifest entry the projection cannot represent faithfully."""
    if not isinstance(element_id, str) or not element_id:
        raise SystemExit(
            f"invalid manifest: element id {element_id!r} is not a non-empty string"
        )
    if not isinstance(entry, dict):
        raise SystemExit(f"invalid manifest: {element_id} is not an object")
    missing = [key for key in REQUIRED if key not in entry]
    if missing:
        raise SystemExit(
            f"invalid manifest: {element_id} is missing {missing}"
        )
    unknown = sorted(set(entry) - set(REQUIRED) - set(OPTIONAL))
    if unknown:
        raise SystemExit(
            f"invalid manifest: {element_id} has unexpected members {unknown}"
        )
    for key in ("assignment", "reference"):
        if not isinstance(entry[key], str):
            raise SystemExit(
                f"invalid manifest: {element_id}.{key} is not a string"
            )
    for key in ("hierarchical", "sequence_value", "labeller_id"):
        if entry[key] is not None and not isinstance(entry[key], str):
            raise SystemExit(
                f"invalid manifest: {element_id}.{key} is not a string or null"
            )
    position = entry["position"]
    if position is not None:
        if isinstance(position, bool) or not isinstance(position, int) or position < 1:
            raise SystemExit(
                f"invalid manifest: {element_id}.position is not a positive integer or null"
            )
    anchor = entry.get("anchor")
    if anchor is not None and not isinstance(anchor, str):
        raise SystemExit(
            f"invalid manifest: {element_id}.anchor is not a string or null"
        )


def convert(manifest: object) -> dict:
    """Project a label manifest map into the JSON-LD envelope.

    The key order is fixed for byte-for-byte parity: top level
    `@context`, `@type`, `schema`, `labels`; each entry `@type`,
    `element`, then the manifest members in their order with `anchor`
    last (always present, null when the manifest carries none).
    """
    if not isinstance(manifest, dict):
        raise SystemExit("invalid manifest: expected a JSON object keyed by element id")
    labels = []
    for element_id, entry in manifest.items():
        _check_entry(element_id, entry)
        labels.append(
            {
                "@type": "ElementLabel",
                "element": element_id,
                "assignment": entry["assignment"],
                "reference": entry["reference"],
                "hierarchical": entry["hierarchical"],
                "sequence_value": entry["sequence_value"],
                "position": entry["position"],
                "labeller_id": entry["labeller_id"],
                "anchor": entry.get("anchor"),
            }
        )
    return {
        "@context": {
            "@vocab": VOCAB,
            "labels": {"@container": "@list"},
        },
        "@type": "LabelManifest",
        "schema": SCHEMA,
        "labels": labels,
    }


def serialize(envelope: dict) -> str:
    """The canonical serialization: pretty 2-space JSON + trailing newline."""
    return json.dumps(envelope, indent=2, ensure_ascii=False) + "\n"


def read_manifest(path: Path) -> object:
    if not path.is_file():
        raise SystemExit(f"missing label manifest: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{path} is not valid JSON: {exc}") from exc


def pairs(manifest_arg: str | None, output_arg: str | None) -> list[tuple[Path, Path]]:
    if manifest_arg is not None or output_arg is not None:
        if manifest_arg is None or output_arg is None:
            raise SystemExit(
                "usage: build_jsonld_manifest.py [<manifest.json> <out.json>] [--check]"
            )
        return [(Path(manifest_arg), Path(output_arg))]
    return [
        (EXPECTED / f"{name}-manifest.json", EXPECTED / f"{name}-manifest-jsonld.json")
        for name in VECTORS
    ]


def relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(SUITE))
    except ValueError:
        return str(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the JSON-LD fixtures match the label manifest maps",
    )
    parser.add_argument("manifest", nargs="?", help="a label manifest map JSON file")
    parser.add_argument("output", nargs="?", help="the JSON-LD envelope to write")
    opts = parser.parse_args()

    failed = False
    for manifest_path, output_path in pairs(opts.manifest, opts.output):
        envelope = convert(read_manifest(manifest_path))
        text = serialize(envelope)
        if opts.check:
            if not output_path.is_file():
                print(
                    f"{relative(output_path)} is missing: run tools/build_jsonld_manifest.py",
                    file=sys.stderr,
                )
                failed = True
                continue
            current_text = output_path.read_text(encoding="utf-8")
            if current_text != text:
                print(
                    f"{relative(output_path)} is out of date with "
                    f"{relative(manifest_path)}: run tools/build_jsonld_manifest.py",
                    file=sys.stderr,
                )
                failed = True
                continue
            print(
                f"PASS  {relative(output_path)} is up to date "
                f"({len(envelope['labels'])} labels)"
            )
        else:
            output_path.write_text(text, encoding="utf-8")
            print(
                f"wrote {relative(output_path)} ({len(envelope['labels'])} labels)"
            )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
