#!/usr/bin/env python3
"""Atheris coverage-guided fuzz target for the suite's Python LML parsers
(kaleidl/kaleidl-testsuite#187).

    python3 tools/fuzz_atheris.py [-max_total_time=60] tools/fuzz_corpus

Arbitrary bytes are decoded as UTF-8 (invalid sequences replaced) and
driven through the two hand-written LML text parsers of `tools/`:

- `tools/build_flavors_json.py`: `parse_label_style` (the brace, string
  and `//`-comment scanner plus the `definition` extractor),
  `parse_upstream_header` (the `// Vendored from ...` provenance header)
  and `derive_home` (the upstream repo / path classifier). Malformed
  input is rejected with `SystemExit`; returning means the scanner found
  a balanced, named LabelStyle and a definition.
- `tools/gen_flavor_fuzz_case.py`: `Profile` parses the LabelContext,
  LabelTemplate and Labeller instances of a flavor profile and checks
  every labeller binds a declared context and a type, with no duplicate
  `(context, type)` bindings. Malformed input is rejected with
  `ValueError`; returning means the declarations are consistent.

Only those documented error channels are rescued: any other exception
(or a post-condition violated by a successful parse) escapes
`TestOneInput` and is a finding. The seed corpus lives in
`tools/fuzz_corpus/` (one valid profile plus malformed inputs);
`-artifact_prefix=fuzz-failures/atheris/` saves a crashing input.
Local usage is documented in `tools/fuzz_atheris.md`.

Python 3 stdlib plus atheris only.
"""

from __future__ import annotations

import sys
from pathlib import Path

import atheris

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

with atheris.instrument_imports():
    import build_flavors_json  # noqa: E402
    import gen_flavor_fuzz_case  # noqa: E402

# A synthetic filename for the parsers' error messages (they only format
# it; nothing is read from disk).
WHERE = Path("fuzz-input.lml")

# Cap the input: the profile parser's `instance ... { ... ^}` regex scans
# forward from every line, so unbounded inputs would only burn the time
# budget on quadratic matching instead of exploring new syntax.
MAX_INPUT_BYTES = 4096


def _exercise_profile(text: str) -> None:
    """`gen_flavor_fuzz_case.Profile` over arbitrary LML text.

    `ValueError` is its declared validation failure (undeclared context,
    missing labeller type, duplicate binding); a successful parse must
    yield a consistent profile."""
    try:
        profile = gen_flavor_fuzz_case.Profile("fuzz", text)
    except ValueError:
        return
    root = profile.root_context()
    if root is not None and root not in profile.contexts:
        raise AssertionError(f"root_context() returned undeclared {root!r}")
    for (context, element_type), labeller in profile.labellers.items():
        if labeller["context"] != context or labeller["type"] != element_type:
            raise AssertionError(
                f"labeller {labeller['name']!r} keyed under "
                f"{(context, element_type)!r}"
            )
    expected_types = tuple(sorted({element_type for _, element_type in profile.labellers}))
    if profile.types != expected_types:
        raise AssertionError(f"profile.types {profile.types!r} is inconsistent")


def _exercise_label_style(text: str) -> None:
    """`build_flavors_json.parse_label_style` over arbitrary LML text.

    `SystemExit` is its declared parse failure (no or several LabelStyle
    instances, unbalanced braces, missing name or definition); a
    successful parse must return a stripped non-empty name and a string
    definition."""
    try:
        name, definition = build_flavors_json.parse_label_style(WHERE, text)
    except SystemExit:
        return
    if not isinstance(name, str) or not name or name != name.strip():
        raise AssertionError(f"parse_label_style returned name {name!r}")
    if not isinstance(definition, str):
        raise AssertionError(
            f"parse_label_style returned definition {type(definition).__name__}"
        )


def _exercise_upstream_header(text: str) -> None:
    """`build_flavors_json.parse_upstream_header` and `derive_home`.

    Both reject malformed input with `SystemExit`; a successful
    classification must name one of the catalogue's homes."""
    try:
        repo, commit, path, date = build_flavors_json.parse_upstream_header(WHERE, text)
    except SystemExit:
        return
    if not all(isinstance(part, str) and part for part in (repo, commit, path, date)):
        raise AssertionError("parse_upstream_header returned an empty field")
    if not build_flavors_json.DATE_RE.fullmatch(date):
        raise AssertionError(f"parse_upstream_header returned date {date!r}")
    try:
        home = build_flavors_json.derive_home(WHERE, repo, path)
    except SystemExit:
        return
    if home not in build_flavors_json.HOMES_SET:
        raise AssertionError(f"derive_home returned unknown home {home!r}")


def TestOneInput(data: bytes) -> None:
    if len(data) > MAX_INPUT_BYTES:
        return
    text = data.decode("utf-8", errors="replace")
    _exercise_profile(text)
    _exercise_label_style(text)
    _exercise_upstream_header(text)


if __name__ == "__main__":
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()
