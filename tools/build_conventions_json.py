#!/usr/bin/env python3
"""tools/build_conventions_json.py — the convention profile catalogue.

Generates `data/conventions.json` (schema `kaleidl-conventions/1`) from
the convention profiles in `vectors/profiles/` (kaleidl/kaleidl-testsuite#121):
each entry carries the convention id, title, description and the full
LML and YAML sources of its profile, in the stable order below.

    python3 tools/build_conventions_json.py            # write data/conventions.json
    python3 tools/build_conventions_json.py --check    # verify it is up to date

The CI `schemas` job runs `--check`, so a profile edit without the
regenerated catalogue fails before it can be published. No dependencies
beyond the Python standard library.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SUITE = Path(__file__).resolve().parent.parent
PROFILES = SUITE / "vectors" / "profiles"
OUTPUT = SUITE / "data" / "conventions.json"

# The convention library in catalogue order: (id, profile stem, title,
# description). The profile files are `vectors/profiles/<stem>.lml` and
# `.yaml`; the vectors live at `vectors/documents/conventions/<id>-tree.json`
# and `vectors/expected/conventions/<id>-labels.json`.
CONVENTIONS = [
    (
        "ietf-rfc",
        "ietf_rfc_label_style",
        "IETF RFC",
        "IETF RFC numbering: decimal sections (1, 1.1, 1.1.1), lettered "
        "appendices (Appendix A, A.1), continuous figures and tables, and "
        "Section/Appendix references.",
    ),
    (
        "ieee-sa",
        "ieee_sa_label_style",
        "IEEE-SA",
        "IEEE-SA numbering: clauses (1, 1.1, 1.1.1), lettered annexes "
        "(Annex A, A.1), figures and tables, parenthesized equations (1) "
        "with Equation (1) references, and unnumbered notes.",
    ),
    (
        "legal",
        "legal_label_style",
        "Legal",
        "Legal/regulatory hierarchy: Title (Roman) -> Chapter -> Part -> "
        "Section (§ N) -> (a) -> (1) -> (i), with section-style references.",
    ),
    (
        "patents",
        "patents_label_style",
        "Patents",
        "Patent application numbering: numbered claims (claim 1), "
        "dependent-claim cross-references (according to claim 1), FIG. "
        "drawings, tables, embodiments, examples and reference signs.",
    ),
    (
        "academic",
        "academic_label_style",
        "Academic",
        "Academic article numbering: sections (1, 1.1), numbered "
        "Theorem/Lemma/Definition/Proposition environments, equations (1) "
        "with Equation (1) references, figures, tables and cross-references.",
    ),
    (
        "book",
        "book_label_style",
        "Book",
        "Book numbering: Roman parts (Part I), chapters (Chapter 1), "
        "chapter-scoped sections (Section 1.1), figures and tables, "
        "per-chapter footnotes and numbered list items.",
    ),
    (
        "markdown-docs",
        "markdown_docs_label_style",
        "Markdown documentation",
        "Markdown/technical documentation numbering: four heading levels "
        "(1, 1.1, 1.1.1, 1.1.1.1), figures, tables, code listings "
        "(Listing 1), equations (1) and cross-references.",
    ),
]


def build() -> dict:
    conventions = []
    for convention_id, stem, title, description in CONVENTIONS:
        lml_path = PROFILES / f"{stem}.lml"
        yaml_path = PROFILES / f"{stem}.yaml"
        for path in (lml_path, yaml_path):
            if not path.is_file():
                raise SystemExit(f"missing convention profile: {path}")
        conventions.append(
            {
                "id": convention_id,
                "title": title,
                "description": description,
                "lml": lml_path.read_text(encoding="utf-8"),
                "yaml": yaml_path.read_text(encoding="utf-8"),
            }
        )
    return {"schema": "kaleidl-conventions/1", "conventions": conventions}


def serialize(catalogue: dict) -> str:
    return json.dumps(catalogue, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify data/conventions.json matches the profile sources",
    )
    opts = parser.parse_args()

    text = serialize(build())
    if opts.check:
        if not OUTPUT.is_file():
            print(f"{OUTPUT} is missing: run tools/build_conventions_json.py", file=sys.stderr)
            return 1
        current = OUTPUT.read_text(encoding="utf-8")
        if current != text:
            print(
                f"{OUTPUT} is out of date with vectors/profiles/: "
                "run tools/build_conventions_json.py",
                file=sys.stderr,
            )
            return 1
        print(f"PASS  data/conventions.json is up to date ({len(build()['conventions'])} conventions)")
        return 0

    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(SUITE)} ({len(build()['conventions'])} conventions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
