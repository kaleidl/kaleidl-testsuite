#!/usr/bin/env python3
"""Tests for the Atheris fuzz target's harness logic
(kaleidl/kaleidl-testsuite#187).

    python3 -m unittest discover -s tools/tests -v
    python3 tools/tests/test_fuzz_atheris.py

tools/fuzz_atheris.py is the coverage-guided target for the Python LML
parsers: every seed in tools/fuzz_corpus/ must run through TestOneInput
without escaping an exception, the valid seed must parse through the
LabelStyle scanner, the provenance helpers and the Profile parser, the
malformed seeds must be rejected by their documented error channels
(SystemExit / ValueError), and arbitrary or truncated bytes must never
escape the harness. The test stubs the Atheris module when it is not
installed, so the suite stays stdlib-only.

Python 3 stdlib only.
"""

from __future__ import annotations

import contextlib
import sys
import types
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))


def _install_atheris_stub() -> None:
    """Let the target import when Atheris is not installed."""
    if "atheris" in sys.modules:
        return
    try:
        import atheris  # noqa: F401
    except ImportError:
        stub = types.ModuleType("atheris")
        stub.instrument_imports = contextlib.nullcontext
        stub.instrument_func = lambda func: func
        stub.instrument_all = lambda: None
        stub.Setup = lambda argv, func: None
        stub.Fuzz = lambda: None
        sys.modules["atheris"] = stub


_install_atheris_stub()
import build_flavors_json  # noqa: E402
import fuzz_atheris  # noqa: E402
import gen_flavor_fuzz_case  # noqa: E402

CORPUS = TOOLS / "fuzz_corpus"


class FuzzAtherisHarnessTest(unittest.TestCase):
    def test_seed_corpus_runs_cleanly(self):
        seeds = sorted(CORPUS.glob("*.lml"))
        self.assertGreaterEqual(len(seeds), 5)
        self.assertIn(CORPUS / "valid_profile.lml", seeds)
        for seed in seeds:
            with self.subTest(seed=seed.name):
                fuzz_atheris.TestOneInput(seed.read_bytes())

    def test_valid_seed_exercises_every_parser(self):
        text = (CORPUS / "valid_profile.lml").read_text(encoding="utf-8")
        profile = gen_flavor_fuzz_case.Profile("fuzz", text)
        self.assertEqual(
            sorted(profile.labellers), [("ClauseContext", "clause")]
        )
        self.assertEqual(profile.labellers[("ClauseContext", "clause")]["type"], "clause")
        self.assertEqual(profile.root_context(), "DocumentContext")
        name, definition = build_flavors_json.parse_label_style(
            fuzz_atheris.WHERE, text
        )
        self.assertEqual(name, "Fuzz Label Style")
        self.assertIn('"a quoted } brace"', definition)
        self.assertEqual(
            build_flavors_json.parse_upstream_header(fuzz_atheris.WHERE, text),
            (
                "metanorma/metanorma-iso",
                "98d6bc3c",
                "lib/metanorma/iso/label_style.lml",
                "2026-12-14",
            ),
        )
        self.assertEqual(
            build_flavors_json.derive_home(
                fuzz_atheris.WHERE, "metanorma/metanorma-iso", "lib/metanorma/iso/label_style.lml"
            ),
            "flavor gem",
        )

    def test_malformed_seeds_hit_documented_errors(self):
        for name in (
            "malformed_unbalanced.lml",
            "malformed_unterminated_definition.lml",
            "malformed_two_label_styles.lml",
        ):
            text = (CORPUS / name).read_text(encoding="utf-8")
            with self.subTest(seed=name), self.assertRaises(SystemExit):
                build_flavors_json.parse_label_style(fuzz_atheris.WHERE, text)
        text = (CORPUS / "malformed_undeclared_context.lml").read_text(
            encoding="utf-8"
        )
        with self.assertRaises(ValueError):
            gen_flavor_fuzz_case.Profile("fuzz", text)

    def test_arbitrary_bytes_do_not_escape(self):
        valid = (CORPUS / "valid_profile.lml").read_bytes()
        inputs = [
            b"",
            bytes(range(256)),
            valid[: len(valid) // 2],
            valid[:-1],
            b"instance A <Local {" * 100,
            b"// Vendored from a@b (c, 2026-01-01) for the\n" + b"}" * 50,
            b'instance X <LabelStyle { name = "x" definition { "\\',
        ]
        for data in inputs:
            with self.subTest(length=len(data), head=data[:16]):
                fuzz_atheris.TestOneInput(data)

    def test_oversized_input_is_skipped(self):
        fuzz_atheris.TestOneInput(b"x" * (fuzz_atheris.MAX_INPUT_BYTES + 1))


if __name__ == "__main__":
    unittest.main()
