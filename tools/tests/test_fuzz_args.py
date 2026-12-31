#!/usr/bin/env python3
"""Tests for the fuzz runner's argument handling (kaleidl/kaleidl-testsuite#149).

    python3 -m unittest discover -s tools/tests -v
    python3 tools/tests/test_fuzz_args.py

The nightly `fuzz` workflow builds the base pass's arguments as a bash
array, writes them to /tmp/fuzz-args and lets every follow-up pass
(label manifests, incremental relabel, LML modules, document lint, label
report) read them back. Writing the array as `echo "$args"` expanded
only its first element (`--cases`), so every follow-up pass ran
`tools/fuzz.sh --cases --manifest ...`: the seed loop compared
`--manifest` as an integer, checked zero cases and still printed
`overall: OK` with exit 0.

The tests pin both sides of the fix:

* `tools/fuzz.sh` rejects a `--cases` or `--seed` value that is not a
  positive integer — including the flag-looking `--cases --manifest`
  form — with a usage error (exit 2), and never reports `overall: OK`
  over zero cases;
* the workflow's own run scripts round-trip the whole argument list
  from the base pass to every follow-up pass, so each pass receives the
  configured `--cases` (or `--seed`) and variant flags.

Python 3 stdlib only.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
SUITE = TOOLS.parent
WORKFLOW = SUITE / ".github" / "workflows" / "fuzz.yml"

RUNTIMES = ["a", "b", "c", "d", "e"]
CHECKOUTS = [
    "runtimes/kaleidl",
    "runtimes/kaleidl-py",
    "runtimes/kaleidl-rs",
    "runtimes/kaleidl-ts",
    "runtimes/kaleidl-ruby",
]
FOLLOW_UP_STEPS = [
    ("Run the differential fuzzer (label manifests)", ["--manifest"]),
    ("Run the differential fuzzer (incremental relabel)",
     ["--relabel", "--manifest"]),
    ("Run the differential fuzzer (LML modules)", ["--modules"]),
    ("Run the differential fuzzer (document lint)", ["--lint-document"]),
    ("Run the differential fuzzer (label report)", ["--label-report"]),
]


def workflow_run_block(step_name):
    """The `run: |` script of the workflow step named <step_name>."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    marker = f"- name: {step_name}"
    start = next((index for index, line in enumerate(lines)
                  if line.strip() == marker), None)
    if start is None:
        raise AssertionError(f"no workflow step named {step_name!r}")
    run = next((index for index in range(start, len(lines))
                if lines[index].strip() == "run: |"), None)
    if run is None:
        raise AssertionError(f"step {step_name!r} has no `run: |` script")
    indent = len(lines[run]) - len(lines[run].lstrip())
    block_indent = " " * (indent + 2)
    body = []
    for line in lines[run + 1:]:
        if not line.strip():
            body.append("")
            continue
        if not line.startswith(block_indent):
            break
        body.append(line[len(block_indent):])
    return "\n".join(body).rstrip("\n") + "\n"


class FuzzArgumentValidationTest(unittest.TestCase):
    def run_fuzz(self, *flags):
        return subprocess.run(
            ["bash", str(TOOLS / "fuzz.sh"), *flags],
            capture_output=True, text=True,
        )

    def assert_usage_error(self, result, message):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertNotIn("overall: OK", result.stdout)
        self.assertNotIn("overall: OK", result.stderr)
        self.assertNotIn("identical", result.stdout)
        self.assertNotIn("integer expected", result.stderr)

    def test_flag_looking_cases_value_is_rejected(self):
        # The incident form: an argument list truncated to its first
        # element leaves --cases holding the next flag.
        for flags in ([], ["--manifest"], ["--relabel", "--manifest"],
                      ["--modules"], ["--lint-document"], ["--label-report"]):
            result = self.run_fuzz("--cases", "--manifest", *flags, *RUNTIMES)
            self.assert_usage_error(result, "--cases needs a positive integer")
            self.assertIn("'--manifest'", result.stderr)

    def test_invalid_cases_values_are_rejected(self):
        for value in ("0", "00", "-1", "abc", "2.5", "01", "", " 5", "+5"):
            result = self.run_fuzz("--cases", value, *RUNTIMES)
            self.assert_usage_error(result, "--cases needs a positive integer")
            self.assertIn(f"'{value}'", result.stderr)

    def test_missing_cases_value_is_a_usage_error(self):
        result = self.run_fuzz("--cases")
        self.assert_usage_error(result, "--cases needs a value")

    def test_invalid_seed_values_are_rejected(self):
        for value in ("--manifest", "0", "-1", "abc", "1.5", "01", ""):
            result = self.run_fuzz("--seed", value, *RUNTIMES)
            self.assert_usage_error(result, "--seed needs a positive integer")
            self.assertIn(f"'{value}'", result.stderr)

    def test_missing_seed_value_is_a_usage_error(self):
        result = self.run_fuzz("--seed")
        self.assert_usage_error(result, "--seed needs a value")


class FuzzZeroCaseGuardTest(unittest.TestCase):
    def test_valid_cases_checks_a_case_instead_of_reporting_zero(self):
        # A fake `bundle` makes the only runnable row refuse the case,
        # so the seed loop runs and the run accounts for one checked
        # case without touching a real runtime.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gem = root / "gem"
            gem.mkdir()
            (gem / "Gemfile").write_text("", encoding="utf-8")
            bin_dir = root / "bin"
            bin_dir.mkdir()
            bundle = bin_dir / "bundle"
            bundle.write_text(
                "#!/usr/bin/env bash\n"
                'echo "fake bundle: deliberate refusal" >&2\n'
                "exit 1\n",
                encoding="utf-8",
            )
            bundle.chmod(0o755)
            result = subprocess.run(
                ["bash", str(TOOLS / "fuzz.sh"), "--cases", "1",
                 str(gem), str(root / "py"), str(root / "rs"),
                 str(root / "ts"), str(root / "ruby")],
                capture_output=True, text=True,
                env={**os.environ,
                     "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}"},
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("1 cases", result.stdout)
            self.assertIn("seed 1:", result.stdout)
            self.assertIn("1 refused by all", result.stdout)
            self.assertNotIn("0 identical, 0 refused by all", result.stdout)
            self.assertNotIn("integer expected", result.stderr)
            self.assertIn("overall: OK", result.stdout)


class FuzzWorkflowArgsTest(unittest.TestCase):
    def run_step(self, step_name, args_file, env=None):
        """Execute a workflow step's run script against a stub
        tools/fuzz.sh that records its argv; return the argv list."""
        script = workflow_run_block(step_name)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = root / "argv.txt"
            stub = root / "fuzz.sh"
            stub.write_text(
                "#!/usr/bin/env bash\n"
                'printf "%s\\n" "$@" > "$FUZZ_STUB_ARGV"\n',
                encoding="utf-8",
            )
            stub.chmod(0o755)
            script = script.replace("tools/fuzz.sh", str(stub))
            script = script.replace("/tmp/fuzz-args", str(args_file))
            run_env = {
                **os.environ,
                "FUZZ_STUB_ARGV": str(record),
                "IN_CASES": "25",
                "IN_SEED": "",
                "IN_EXPLICIT": "false",
                "IN_AMENDED": "false",
                "IN_CATALOG": "false",
            }
            run_env.update(env or {})
            completed = subprocess.run(
                ["bash", "-c", script], cwd=root, env=run_env,
                capture_output=True, text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            return record.read_text(encoding="utf-8").splitlines()

    def test_every_follow_up_pass_gets_the_configured_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            args_file = Path(tmp) / "fuzz-args"
            base = self.run_step("Run the differential fuzzer", args_file)
            self.assertEqual(
                base,
                ["--cases", "25", "--report", "conformance/fuzz.json",
                 *CHECKOUTS],
            )
            self.assertEqual(
                args_file.read_text(encoding="utf-8").splitlines(),
                ["--cases", "25"],
            )
            for step, flags in FOLLOW_UP_STEPS:
                argv = self.run_step(step, args_file)
                self.assertEqual(
                    argv, ["--cases", "25", *flags, *CHECKOUTS], step)

    def test_seed_and_variant_flags_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            args_file = Path(tmp) / "fuzz-args"
            base = self.run_step(
                "Run the differential fuzzer", args_file,
                env={
                    "IN_SEED": "7",
                    "IN_CASES": "25",
                    "IN_EXPLICIT": "true",
                    "IN_AMENDED": "true",
                    "IN_CATALOG": "true",
                },
            )
            expected = [
                "--seed", "7", "--explicit-numbers",
                "--amended-sequences", "--catalog-messages",
            ]
            self.assertEqual(
                base,
                [*expected, "--report", "conformance/fuzz.json",
                 *CHECKOUTS],
            )
            argv = self.run_step(
                "Run the differential fuzzer (label manifests)", args_file)
            self.assertEqual(argv, [*expected, "--manifest", *CHECKOUTS])

    def test_workflow_never_expands_only_the_first_argument(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn('echo "$args" > /tmp/fuzz-args', text)
        self.assertNotIn("$(cat /tmp/fuzz-args)", text)
        self.assertIn('printf \'%s\\n\' "${args[@]}" > /tmp/fuzz-args', text)


if __name__ == "__main__":
    unittest.main()
