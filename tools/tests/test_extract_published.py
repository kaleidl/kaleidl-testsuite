#!/usr/bin/env python3
"""Tests for tools/extract_published.rb (kaleidl/kaleidl-testsuite#84, #179).

    python3 -m unittest discover -s tools/tests -v
    python3 tools/tests/test_extract_published.py

`tools/extract_published.rb` turns a published Metanorma HTML document into
the `real/*-published.json` numbering fixture: numbered headings (clauses,
subclauses, annexes `Annex X` / `Annexe X`) and `Figure X` / `Table X` /
`Tableau X` captions, in document order. The tag-stripping step is a
left-to-right scan (`strip_tags`) rather than a regex substitution
(kaleidl/kaleidl-testsuite#179, CodeQL
rb/incomplete-multi-character-sanitization); these cases pin its output
semantics — nested tag-like text, character entities, no-break spaces and
a `<` with no closing `>`.

Python 3 stdlib only; the tool under test is Ruby (ruby on PATH).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
SUITE = TOOLS.parent
SCRIPT = TOOLS / "extract_published.rb"
RUBY = shutil.which("ruby")

SAMPLE_HTML = """<!DOCTYPE html>
<html><body>
<h1>Published sample</h1>
<h2>1 <span>Scope</span></h2>
<h2>1.1&nbsp;Normalization&#x20;scope</h2>
<h3>Bibliography</h3>
<h2>A.1 Annex clause</h2>
<h2>Annex A (normative) Title</h2>
<h2>Annexe B <em>Titre</em></h2>
<h2>2 <scr<script>ipt>alert(1)</script> Title</h2>
<h2>3 &lt;script&gt;alert(2)&lt;/script&gt; Title</h2>
<h2>4 1 &lt; 2 &amp; 3 &gt; 2</h2>
<h2><b>Foreword</b></h2>
<figure><img src="x.png"><figcaption>Figure 1 — Example</figcaption></figure>
<figure><img src="y.png"><figcaption>Figure A.2 — Annex figure</figcaption></figure>
<figure><img src="z.png"><figcaption>Figure without a number</figcaption></figure>
<table><caption>Table 2 — Values</caption></table>
<table><caption>Tableau 3 — Valeurs</caption></table>
<table><caption>Table B.1 — Annex table</caption></table>
</body></html>
"""


@unittest.skipIf(RUBY is None, "ruby is not installed")
class ExtractPublishedTests(unittest.TestCase):
    def run_tool(self, html_path: Path, *args: str):
        return subprocess.run(
            [RUBY, str(SCRIPT), str(html_path), *args],
            capture_output=True,
            text=True,
        )

    def test_extracts_numbered_headings_and_captions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = Path(tmp) / "published.html"
            html_path.write_text(SAMPLE_HTML, encoding="utf-8")
            proc = self.run_tool(
                html_path,
                "--language",
                "en",
                "--document",
                "Test doc",
                "--published-html",
                "https://example.test/doc.html",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
        self.assertEqual(
            data,
            {
                "language": "en",
                "document": "Test doc",
                "published_html": "https://example.test/doc.html",
                "sections": [
                    "1",
                    "1.1",
                    "A.1",
                    "Annex A",
                    "Annexe B",
                    "2",
                    "3",
                    "4",
                ],
                "figures": ["1", "A.2"],
                "tables": ["2", "3", "B.1"],
            },
        )

    def test_defaults_language_to_en_without_options(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = Path(tmp) / "published.html"
            html_path.write_text("<h2>1 Scope</h2>", encoding="utf-8")
            proc = self.run_tool(html_path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(
            json.loads(proc.stdout),
            {"language": "en", "sections": ["1"], "figures": [], "tables": []},
        )

    def test_unknown_option_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            html_path = Path(tmp) / "published.html"
            html_path.write_text("<h2>1 Scope</h2>", encoding="utf-8")
            proc = self.run_tool(html_path, "--bogus")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("unknown option --bogus", proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
