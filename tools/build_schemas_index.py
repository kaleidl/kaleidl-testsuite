#!/usr/bin/env python3
"""tools/build_schemas_index.py — the schema catalogue (schemas/index.json).

Generates `schemas/index.json` (`kaleidl-schemas/1`) from the JSON Schema
artifacts in `schemas/` (kaleidl/kaleidl-testsuite#164): one entry per
`schemas/*.schema.json` file, in the stable order below, carrying the
schema's `name`, `file`, canonical `id`, `title`, `description` and the
`applies_to` vector patterns it validates.

    python3 tools/build_schemas_index.py                 # write schemas/index.json
    python3 tools/build_schemas_index.py --check         # verify it is up to date

The title, description and `$id` are read from the schema file itself, so
an edited schema cannot drift from its catalogue entry unnoticed: `--check`
fails on any drift and the CI `schemas` job runs it. Every schema must
declare `$id` equal to `https://www.kaleidl.org/schemas/<file>` (the URL
the site serves the file at, kaleidl/kaleidl.github.io), and every
`schemas/*.schema.json` file on disk must be listed here in order — a new
schema fails the build until it is registered. The output is
deterministic: fixed key order, pretty-printed JSON (2-space indent, UTF-8,
raw non-ASCII) plus a trailing newline. No dependencies beyond the Python
standard library.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SUITE = Path(__file__).resolve().parent.parent
SCHEMAS = SUITE / "schemas"
OUTPUT = SCHEMAS / "index.json"

# The catalogue format identifier and the canonical URL space the schemas'
# `$id`s live under (the site hosts schemas/ byte-for-byte at this path).
SCHEMA = "kaleidl-schemas/1"
BASE_URL = "https://www.kaleidl.org/schemas/"

# The schema catalogue in `schemas/index.json` order: (name, file,
# applies_to). `applies_to` is the list of vector patterns (repo-relative
# globs, matching the file classes of `tools/validate_schemas.rb`) the
# schema validates.
CATALOGUE = (
    ("profile", "profile.schema.json", ("vectors/profiles/*.yaml",)),
    (
        "compiled-profile",
        "compiled-profile.schema.json",
        ("tools/tests/fixtures/compiled/*-compiled.json",),
    ),
    (
        "document",
        "document.schema.json",
        (
            "vectors/documents/**/*-tree.json",
            "vectors/documents/labels-*.json",
        ),
    ),
    ("expected", "expected.schema.json", ("vectors/expected/**/*-labels*.json",)),
    ("manifest", "manifest.schema.json", ("vectors/expected/*-manifest.json",)),
    (
        "label-manifest-jsonld",
        "label-manifest-jsonld.schema.json",
        ("vectors/expected/*-manifest-jsonld.json",),
    ),
    ("anchors", "anchors.schema.json", ("vectors/expected/**/*-anchors.json",)),
    (
        "document-lint",
        "document-lint.schema.json",
        ("vectors/expected/document-lint.json",),
    ),
    ("label-report", "label-report.schema.json", ("vectors/expected/*-report.json",)),
    (
        "conformance",
        "conformance.schema.json",
        ("tools/tests/fixtures/conformance-result.json",),
    ),
)

# The exact members of a catalogue entry, in serialization order.
ENTRY_KEYS = ("name", "file", "id", "title", "description", "applies_to")


def schema_id(file_name: str) -> str:
    """The canonical `$id` of a schema file: the URL the site serves it at."""
    return BASE_URL + file_name


def _read_schema(file_name: str) -> dict:
    path = SCHEMAS / file_name
    if not path.is_file():
        raise SystemExit(f"missing schema: schemas/{file_name}")
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"schemas/{file_name} is not valid JSON: {exc}") from exc
    if not isinstance(schema, dict):
        raise SystemExit(f"schemas/{file_name} is not a JSON object")
    return schema


def _entry(name: str, file_name: str, applies_to: tuple[str, ...]) -> dict:
    """One catalogue entry, with title, description and `$id` from the schema."""
    schema = _read_schema(file_name)
    expected_id = schema_id(file_name)
    if schema.get("$id") != expected_id:
        raise SystemExit(
            f"schemas/{file_name} declares $id {schema.get('$id')!r}, "
            f"expected {expected_id!r}"
        )
    title = schema.get("title")
    description = schema.get("description")
    for member, value in (("title", title), ("description", description)):
        if not isinstance(value, str) or not value:
            raise SystemExit(f"schemas/{file_name} has no {member}")
    if not applies_to or not all(isinstance(pattern, str) and pattern for pattern in applies_to):
        raise SystemExit(f"schema {name} needs a non-empty applies_to list")
    for pattern in applies_to:
        if not any(SUITE.glob(pattern)):
            raise SystemExit(
                f"schema {name} applies_to {pattern!r} matches no file in the suite"
            )
    return {
        "name": name,
        "file": file_name,
        "id": expected_id,
        "title": title,
        "description": description,
        "applies_to": list(applies_to),
    }


def build() -> dict:
    """The schema catalogue: fixed key order, every schemas/*.schema.json once."""
    entries = [_entry(name, file_name, applies_to) for name, file_name, applies_to in CATALOGUE]
    registered = [entry["file"] for entry in entries]
    duplicates = sorted({file for file in registered if registered.count(file) > 1})
    if duplicates:
        raise SystemExit(f"duplicate schema entries in the catalogue: {duplicates}")
    on_disk = sorted(path.name for path in SCHEMAS.glob("*.schema.json"))
    missing = [file for file in on_disk if file not in registered]
    if missing:
        raise SystemExit(
            f"unregistered schema files (add them to CATALOGUE): {missing}"
        )
    absent = [file for file in registered if file not in on_disk]
    if absent:
        raise SystemExit(f"catalogued schema files are missing: {absent}")
    return {"schema": SCHEMA, "schemas": entries}


def serialize(index: dict) -> str:
    """The canonical serialization: pretty 2-space JSON + trailing newline."""
    return json.dumps(index, indent=2, ensure_ascii=False) + "\n"


def relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(SUITE))
    except ValueError:
        return str(path)


def check(index_path: Path) -> list[str]:
    """The problems of the index at `index_path` against the schemas, if any."""
    text = serialize(build())
    if not index_path.is_file():
        return [
            f"{relative(index_path)} is missing: run tools/build_schemas_index.py"
        ]
    current_text = index_path.read_text(encoding="utf-8")
    if current_text != text:
        return [
            f"{relative(index_path)} is out of date with schemas/*.schema.json: "
            "run tools/build_schemas_index.py"
        ]
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify schemas/index.json matches the schema artifacts",
    )
    opts = parser.parse_args(argv)

    index = build()
    text = serialize(index)
    if opts.check:
        problems = check(OUTPUT)
        if problems:
            for problem in problems:
                print(problem, file=sys.stderr)
            return 1
        print(
            f"PASS  {relative(OUTPUT)} is up to date "
            f"({len(index['schemas'])} schemas)"
        )
        return 0

    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {relative(OUTPUT)} ({len(index['schemas'])} schemas)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
