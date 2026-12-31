#!/usr/bin/env python3
"""tools/build_flavors_json.py — the Metanorma flavor profile catalogue.

Generates `data/flavors.json` (schema `kaleidl-flavors/1`) from the 36
Metanorma flavor profiles in `vectors/profiles/` and the provenance
table in `docs/flavors.md` (kaleidl/kaleidl-testsuite#133): each entry
carries the flavor id, the profile's LabelStyle title and definition,
the upstream source, the canonical home and the full LML and YAML
sources of its profile, in the stable id order below.

    python3 tools/build_flavors_json.py            # write data/flavors.json
    python3 tools/build_flavors_json.py --check    # verify it is up to date

The build validates the catalogue — schema, all 36 ids in stable id
order, no duplicates, files present, lml/yaml byte-identical to
`vectors/profiles/`, and provenance matching the docs/flavors.md table
and each profile's header comment — and `--check` fails on any drift.
The CI `schemas` job runs `--check`, so a profile edit without the
regenerated catalogue fails before it can be published. No dependencies
beyond the Python standard library.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SUITE = Path(__file__).resolve().parent.parent
PROFILES = SUITE / "vectors" / "profiles"
DOCS = SUITE / "docs" / "flavors.md"
OUTPUT = SUITE / "data" / "flavors.json"
SCHEMA = "kaleidl-flavors/1"
HOMES = ("flavor gem", "flavor gem data", "taste data", "staging repo")

# The 36 Metanorma flavor profiles in stable id order: (id, profile
# stem, home, upstream repo, upstream path, commit, date). Transcribes
# the provenance table in docs/flavors.md; the vendored profile files
# are `vectors/profiles/<stem>.lml` and `.yaml`, and the vector ids are
# the flavor name with `_` written as `-` (`iala-guideline`,
# `oiml-cs`).
FLAVORS = [
    ("bipm", "bipm_label_style", "staging repo", "metanorma/ladl-profiles", "bipm_label_style.lml", "a33446b", "2026-11-26"),
    ("bsh", "bsh_label_style", "flavor gem", "metanorma/metanorma-bsh", "lib/metanorma/bsh/label_style.lml", "3908965", "2026-12-16"),
    ("bsi", "bsi_label_style", "flavor gem", "metanorma/metanorma-bsi", "lib/metanorma/bsi/label_style.lml", "137ddb8", "2026-11-30"),
    ("cc", "cc_label_style", "flavor gem", "metanorma/metanorma-cc", "lib/metanorma/cc/label_style.lml", "09a5628", "2026-11-30"),
    ("cie", "cie_label_style", "flavor gem", "metanorma/metanorma-cie", "lib/metanorma/cie/label_style.lml", "ac38a19", "2026-12-16"),
    ("csa", "csa_label_style", "taste data", "metanorma/metanorma-taste", "data/csa/csa_label_style.lml", "05f3ec1", "2026-11-30"),
    ("dsa", "dsa_label_style", "taste data", "metanorma/metanorma-taste", "data/dsa/dsa_label_style.lml", "05f3ec1", "2026-11-30"),
    ("elf", "elf_label_style", "taste data", "metanorma/metanorma-taste", "data/elf/elf_label_style.lml", "05f3ec1", "2026-11-30"),
    ("enosema", "enosema_label_style", "taste data", "metanorma/metanorma-taste", "data/enosema/enosema_label_style.lml", "05f3ec1", "2026-11-30"),
    ("evs", "evs_label_style", "flavor gem", "metanorma/metanorma-evs", "lib/metanorma/evs/label_style.lml", "1504e92", "2026-12-15"),
    ("gb", "gb_label_style", "flavor gem", "metanorma/metanorma-gb", "lib/metanorma/gb/label_style.lml", "6ef0b0e", "2026-11-30"),
    ("generic", "generic_label_style", "flavor gem", "metanorma/metanorma-standoc", "lib/metanorma/generic/label_style.lml", "7a13af552", "2026-12-10"),
    ("iala", "iala_label_style", "flavor gem", "metanorma/metanorma-iala", "lib/metanorma/iala/label_style.lml", "a7c2ecb", "2026-12-28"),
    ("iala-guideline", "iala_guideline_label_style", "flavor gem data", "metanorma/metanorma-iala", "data/iala/iala_guideline_label_style.lml", "a7c2ecb", "2026-12-28"),
    ("iala-standard", "iala_standard_label_style", "flavor gem data", "metanorma/metanorma-iala", "data/iala/iala_standard_label_style.lml", "a7c2ecb", "2026-12-28"),
    ("icc", "icc_label_style", "taste data", "metanorma/metanorma-taste", "data/icc/icc_label_style.lml", "1f4e9f6", "2026-11-30"),
    ("iec", "iec_label_style", "flavor gem", "metanorma/metanorma-iec", "lib/metanorma/iec/label_style.lml", "6fd2fc4c", "2026-11-30"),
    ("ieee", "ieee_label_style", "staging repo", "metanorma/ladl-profiles", "ieee_label_style.lml", "a33446b", "2026-11-26"),
    ("ietf", "ietf_label_style", "flavor gem", "metanorma/metanorma-ietf", "lib/metanorma/ietf/label_style.lml", "c0bdf9e", "2026-11-26"),
    ("iho", "iho_label_style", "staging repo", "metanorma/ladl-profiles", "iho_label_style.lml", "a33446b", "2026-11-26"),
    ("iso", "iso_label_style", "flavor gem", "metanorma/metanorma-iso", "lib/metanorma/iso/label_style.lml", "98d6bc3c", "2026-12-14"),
    ("itu", "itu_label_style", "flavor gem", "metanorma/metanorma-itu", "lib/metanorma/itu/label_style.lml", "192cd119", "2026-11-30"),
    ("jcgm", "jcgm_label_style", "taste data", "metanorma/metanorma-taste", "data/jcgm/jcgm_label_style.lml", "7df1e59", "2026-12-10"),
    ("jis", "jis_label_style", "staging repo", "metanorma/ladl-profiles", "jis_label_style.lml", "a33446b", "2026-11-26"),
    ("m3aawg", "m3aawg_label_style", "staging repo", "metanorma/ladl-profiles", "m3aawg_label_style.lml", "e1008d4", "2026-11-30"),
    ("mbxif", "mbxif_label_style", "taste data", "metanorma/metanorma-taste", "data/mbxif/mbxif_label_style.lml", "7df1e59", "2026-12-10"),
    ("nist", "nist_label_style", "flavor gem", "metanorma/metanorma-nist", "lib/metanorma/nist/label_style.lml", "51551b2", "2026-11-30"),
    ("ogc", "ogc_label_style", "flavor gem", "metanorma/metanorma-ogc", "lib/metanorma/ogc/label_style.lml", "1ffd44f", "2026-11-30"),
    ("oiml", "oiml_label_style", "taste data", "metanorma/metanorma-taste", "data/oiml/oiml_label_style.lml", "1f4e9f6", "2026-11-30"),
    ("oiml-cs", "oiml_cs_label_style", "taste data", "metanorma/metanorma-taste", "data/oiml-cs/oiml_cs_label_style.lml", "1f4e9f6", "2026-11-30"),
    ("pdfa", "pdfa_label_style", "flavor gem", "metanorma/metanorma-pdfa", "lib/metanorma/pdfa/label_style.lml", "4789c9a", "2026-12-18"),
    ("plateau", "plateau_label_style", "flavor gem", "metanorma/metanorma-plateau", "lib/metanorma/plateau/label_style.lml", "47d0cb5", "2026-12-15"),
    ("ribose", "ribose_label_style", "staging repo", "metanorma/ladl-profiles", "ribose_label_style.lml", "a33446b", "2026-11-26"),
    ("swf", "swf_label_style", "taste data", "metanorma/metanorma-taste", "data/swf/swf_label_style.lml", "05f3ec1", "2026-11-30"),
    ("un", "un_label_style", "flavor gem", "metanorma/metanorma-un", "lib/metanorma/un/label_style.lml", "4498488", "2026-11-30"),
    ("wmo", "wmo_label_style", "taste data", "metanorma/metanorma-taste", "data/wmo/wmo_label_style.lml", "31d80ac", "2026-12-10"),
]

ENTRY_KEYS = ("id", "title", "description", "upstream", "home", "lml", "yaml")
UPSTREAM_KEYS = ("repo", "path", "commit", "date")
HOMES_SET = set(HOMES)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

VENDORED_RE = re.compile(
    r"^// Vendored from (\S+)@(\S+) \((\S+), (\d{4}-\d{2}-\d{2})\) for the\n"
)
LABEL_STYLE_RE = re.compile(r"^instance\s+\S+\s*<\s*LabelStyle\s*\{", re.M)
NAME_RE = re.compile(r'^[ \t]*name\s*=\s*"([^"]*)"', re.M)
DEFINITION_RE = re.compile(r"^[ \t]*definition[ \t]*", re.M)
DOC_ROW_RE = re.compile(
    r"^\| `(?P<flavor>[^`]+)` \| (?P<title>[^|]+?) \| "
    r"`(?P<repo>[^`@]+)@(?P<commit>[^`]+)` \(`(?P<path>[^`]+)`, (?P<date>\d{4}-\d{2}-\d{2})\) \| "
    r"`(?P<stem>[^`]+)` \| `(?P<tree>[^`]+)` \|$",
    re.M,
)


def _braced_block(text: str, open_index: int, where: Path) -> str:
    """Return the body of the `{ ... }` block starting at open_index."""
    depth = 0
    in_string = False
    escaped = False
    index = open_index
    length = len(text)
    while index < length:
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == "/" and index + 1 < length and text[index + 1] == "/":
            newline = text.find("\n", index)
            if newline == -1:
                break
            index = newline + 1
            continue
        elif char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[open_index + 1 : index]
        index += 1
    raise SystemExit(f"{where}: unbalanced '{{' at offset {open_index}")


def _dedent_definition(block: str) -> str:
    lines = block.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    indent = min(
        (len(line) - len(line.lstrip()) for line in lines if line.strip()),
        default=0,
    )
    return "\n".join(line[indent:] if line.strip() else "" for line in lines)


def _definition(body: str, where: Path) -> str:
    for match in DEFINITION_RE.finditer(body):
        rest = body[match.end() :]
        if rest.startswith("{"):
            return _dedent_definition(_braced_block(body, match.end(), where))
        if rest.startswith('"'):
            end = match.end() + 1
            chars = []
            while end < len(body):
                char = body[end]
                if char == "\\" and end + 1 < len(body):
                    chars.append(body[end + 1])
                    end += 2
                    continue
                if char == '"':
                    return "".join(chars).strip()
                chars.append(char)
                end += 1
    raise SystemExit(f"{where}: LabelStyle definition not found")


def parse_label_style(where: Path, lml: str) -> tuple[str, str]:
    """Return the LabelStyle instance's (name, definition)."""
    matches = list(LABEL_STYLE_RE.finditer(lml))
    if len(matches) != 1:
        raise SystemExit(f"{where}: expected one LabelStyle instance, found {len(matches)}")
    body = _braced_block(lml, matches[0].end() - 1, where)
    name_match = NAME_RE.search(body)
    if not name_match or not name_match.group(1).strip():
        raise SystemExit(f"{where}: LabelStyle name not found")
    return name_match.group(1).strip(), _definition(body, where)


def parse_upstream_header(where: Path, lml: str) -> tuple[str, str, str, str]:
    """Return (repo, commit, path, date) from the vendored header comment."""
    match = VENDORED_RE.match(lml)
    if not match:
        raise SystemExit(f"{where}: missing '// Vendored from ...' provenance header")
    repo, commit, path, date = match.groups()
    return repo, commit, path, date


def derive_home(where: Path, repo: str, path: str) -> str:
    """Classify the profile's canonical home from its upstream repo and path."""
    if repo == "metanorma/ladl-profiles":
        return "staging repo"
    if repo == "metanorma/metanorma-taste":
        return "taste data"
    if path.startswith("data/"):
        return "flavor gem data"
    if path.startswith("lib/metanorma/"):
        return "flavor gem"
    raise SystemExit(f"{where}: cannot derive a home for {repo} {path}")


def expected_ids() -> list[str]:
    ids = [flavor[0] for flavor in FLAVORS]
    if len(set(ids)) != len(ids):
        duplicates = sorted({flavor_id for flavor_id in ids if ids.count(flavor_id) > 1})
        raise SystemExit(f"FLAVORS table has duplicate ids: {duplicates}")
    if ids != sorted(ids):
        raise SystemExit("FLAVORS table is not in stable id order")
    return ids


def validate(catalogue: dict) -> None:
    if not isinstance(catalogue, dict) or catalogue.get("schema") != SCHEMA:
        raise SystemExit(f"invalid catalogue: schema must be {SCHEMA!r}")
    unexpected = sorted(set(catalogue) - {"schema", "flavors"})
    if unexpected:
        raise SystemExit(f"invalid catalogue: unexpected top-level keys {unexpected}")
    flavors = catalogue.get("flavors")
    if not isinstance(flavors, list):
        raise SystemExit("invalid catalogue: 'flavors' must be a list")

    expected = expected_ids()
    if len(flavors) != len(expected):
        raise SystemExit(
            f"invalid catalogue: expected {len(expected)} flavors, found {len(flavors)}"
        )
    ids = []
    for entry in flavors:
        if not isinstance(entry, dict):
            raise SystemExit("invalid catalogue: every flavor must be an object")
        ids.append(entry.get("id"))
    if len(set(ids)) != len(ids):
        duplicates = sorted({flavor_id for flavor_id in ids if ids.count(flavor_id) > 1})
        raise SystemExit(f"invalid catalogue: duplicate ids {duplicates}")
    if ids != sorted(ids):
        raise SystemExit("invalid catalogue: flavors are not in stable id order")
    if ids != expected:
        missing = sorted(set(expected) - set(ids))
        unknown = sorted(set(ids) - set(expected))
        raise SystemExit(
            f"invalid catalogue: ids differ from the flavor table "
            f"(missing {missing}, unknown {unknown})"
        )

    for entry, (flavor_id, stem, home, repo, path, commit, date) in zip(flavors, FLAVORS):
        if set(entry) != set(ENTRY_KEYS):
            raise SystemExit(
                f"invalid catalogue: {flavor_id} keys {sorted(entry)} != {sorted(ENTRY_KEYS)}"
            )
        if not isinstance(entry["title"], str) or not entry["title"].strip():
            raise SystemExit(f"invalid catalogue: {flavor_id} title is empty")
        if not isinstance(entry["description"], str) or not entry["description"].strip():
            raise SystemExit(f"invalid catalogue: {flavor_id} description is empty")
        if entry["home"] not in HOMES_SET:
            raise SystemExit(
                f"invalid catalogue: {flavor_id} home {entry['home']!r} is not one of {list(HOMES)}"
            )
        upstream = entry["upstream"]
        if not isinstance(upstream, dict) or set(upstream) != set(UPSTREAM_KEYS):
            raise SystemExit(
                f"invalid catalogue: {flavor_id} upstream keys must be {list(UPSTREAM_KEYS)}"
            )
        expected_upstream = {"repo": repo, "path": path, "commit": commit, "date": date}
        if upstream != expected_upstream:
            raise SystemExit(
                f"invalid catalogue: {flavor_id} upstream {upstream} != {expected_upstream}"
            )
        if not DATE_RE.match(upstream["date"]):
            raise SystemExit(
                f"invalid catalogue: {flavor_id} date {upstream['date']!r} is not YYYY-MM-DD"
            )

        lml_path = PROFILES / f"{stem}.lml"
        yaml_path = PROFILES / f"{stem}.yaml"
        for source in (lml_path, yaml_path):
            if not source.is_file():
                raise SystemExit(f"missing flavor profile: {source}")
        lml = lml_path.read_text(encoding="utf-8")
        yaml_text = yaml_path.read_text(encoding="utf-8")
        if not lml.strip() or not yaml_text.strip():
            raise SystemExit(f"empty flavor profile: {lml_path}")
        if entry["lml"] != lml:
            raise SystemExit(
                f"invalid catalogue: {flavor_id} lml differs from "
                f"{lml_path.relative_to(SUITE)}"
            )
        if entry["yaml"] != yaml_text:
            raise SystemExit(
                f"invalid catalogue: {flavor_id} yaml differs from "
                f"{yaml_path.relative_to(SUITE)}"
            )

        title, description = parse_label_style(lml_path, lml)
        if entry["title"] != title:
            raise SystemExit(
                f"invalid catalogue: {flavor_id} title {entry['title']!r} != "
                f"LabelStyle name {title!r}"
            )
        if entry["description"] != description:
            raise SystemExit(
                f"invalid catalogue: {flavor_id} description differs from the "
                "LabelStyle definition"
            )
        header = parse_upstream_header(lml_path, lml)
        if header != (repo, commit, path, date):
            raise SystemExit(
                f"{lml_path.relative_to(SUITE)}: provenance header {header} != "
                f"{(repo, commit, path, date)} in the flavor table"
            )
        derived = derive_home(lml_path, repo, path)
        if home != derived:
            raise SystemExit(
                f"invalid catalogue: {flavor_id} home {home!r} != {derived!r} "
                f"for {repo} {path}"
            )


def check_docs_table(catalogue: dict) -> None:
    """Cross-check the flavor table against docs/flavors.md's provenance table."""
    if not DOCS.is_file():
        raise SystemExit(f"missing provenance table: {DOCS}")
    rows = {}
    for match in DOC_ROW_RE.finditer(DOCS.read_text(encoding="utf-8")):
        flavor_id = match.group("flavor").replace("_", "-")
        if flavor_id in rows:
            raise SystemExit(f"{DOCS}: duplicate provenance row for {flavor_id}")
        rows[flavor_id] = {
            "title": match.group("title").strip(),
            "upstream": {
                "repo": match.group("repo"),
                "path": match.group("path"),
                "commit": match.group("commit"),
                "date": match.group("date"),
            },
            "stem": match.group("stem"),
            "tree": match.group("tree"),
        }

    expected = {entry["id"]: entry for entry in catalogue["flavors"]}
    if set(rows) != set(expected):
        missing = sorted(set(expected) - set(rows))
        unknown = sorted(set(rows) - set(expected))
        raise SystemExit(
            f"{DOCS}: provenance table differs from the catalogue "
            f"(missing {missing}, unknown {unknown})"
        )
    stems = {flavor[0]: flavor[1] for flavor in FLAVORS}
    for flavor_id, entry in expected.items():
        row = rows[flavor_id]
        if row["title"] != entry["title"]:
            raise SystemExit(
                f"{DOCS}: {flavor_id} profile name {row['title']!r} != {entry['title']!r}"
            )
        if row["upstream"] != entry["upstream"]:
            raise SystemExit(
                f"{DOCS}: {flavor_id} upstream {row['upstream']} != {entry['upstream']}"
            )
        if row["stem"] != stems[flavor_id]:
            raise SystemExit(
                f"{DOCS}: {flavor_id} profile stem {row['stem']!r} != {stems[flavor_id]!r}"
            )
        expected_tree = f"flavors/{flavor_id}-tree.json"
        if row["tree"] != expected_tree:
            raise SystemExit(
                f"{DOCS}: {flavor_id} probe tree {row['tree']!r} != {expected_tree!r}"
            )


def build() -> dict:
    flavors = []
    for flavor_id, stem, home, repo, path, commit, date in FLAVORS:
        lml_path = PROFILES / f"{stem}.lml"
        yaml_path = PROFILES / f"{stem}.yaml"
        for source in (lml_path, yaml_path):
            if not source.is_file():
                raise SystemExit(f"missing flavor profile: {source}")
        lml = lml_path.read_text(encoding="utf-8")
        yaml_text = yaml_path.read_text(encoding="utf-8")
        title, description = parse_label_style(lml_path, lml)
        flavors.append(
            {
                "id": flavor_id,
                "title": title,
                "description": description,
                "upstream": {
                    "repo": repo,
                    "path": path,
                    "commit": commit,
                    "date": date,
                },
                "home": home,
                "lml": lml,
                "yaml": yaml_text,
            }
        )
    catalogue = {"schema": SCHEMA, "flavors": flavors}
    validate(catalogue)
    check_docs_table(catalogue)
    return catalogue


def serialize(catalogue: dict) -> str:
    return json.dumps(catalogue, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify data/flavors.json matches the profile sources",
    )
    opts = parser.parse_args()

    catalogue = build()
    text = serialize(catalogue)
    if opts.check:
        if not OUTPUT.is_file():
            print(
                f"{OUTPUT} is missing: run tools/build_flavors_json.py",
                file=sys.stderr,
            )
            return 1
        current_text = OUTPUT.read_text(encoding="utf-8")
        try:
            current = json.loads(current_text)
        except json.JSONDecodeError as exc:
            print(f"{OUTPUT} is not valid JSON: {exc}", file=sys.stderr)
            return 1
        try:
            validate(current)
        except SystemExit as exc:
            print(f"{OUTPUT}: {exc}", file=sys.stderr)
            return 1
        if current_text != text:
            print(
                f"{OUTPUT} is out of date with vectors/profiles/: "
                "run tools/build_flavors_json.py",
                file=sys.stderr,
            )
            return 1
        print(
            f"PASS  data/flavors.json is up to date "
            f"({len(catalogue['flavors'])} flavors)"
        )
        return 0

    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(SUITE)} ({len(catalogue['flavors'])} flavors)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
