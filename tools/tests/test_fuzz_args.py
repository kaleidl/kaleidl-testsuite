#!/usr/bin/env python3
"""Tests for the fuzz runner's argument handling (kaleidl/kaleidl-testsuite#149,
kaleidl/kaleidl-testsuite#157).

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

A follow-up pass is also gated by a step `if:` condition. After #149 the
conditions read `inputs.<name> != false`; on a `schedule` trigger
`inputs.*` is null, and GitHub's loose equality makes `null != false`
false, so the nightly run skipped all six follow-up passes
(kaleidl/kaleidl-testsuite#157). The conditions now run on any
non-dispatch trigger and on dispatch unless the input is false.

The tests pin the fixes:

* `tools/fuzz.sh` rejects a `--cases` or `--seed` value that is not a
  positive integer — including the flag-looking `--cases --manifest`
  form — with a usage error (exit 2), and never reports `overall: OK`
  over zero cases;
* the workflow's own run scripts round-trip the whole argument list
  from the base pass to every follow-up pass, so each pass receives the
  configured `--cases` (or `--seed`) and variant flags, and the
  schedule defaults fall back to 25 and 36 cases;
* the six follow-up `if:` conditions evaluate true on a schedule (null
  inputs) and still allow a dispatch to disable each pass with `false`.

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
FOLLOW_UP_INPUTS = {
    "Run the differential fuzzer (label manifests)": "manifest",
    "Run the differential fuzzer (incremental relabel)": "relabel",
    "Run the differential fuzzer (LML modules)": "modules",
    "Run the differential fuzzer (Metanorma flavor profiles)": "flavors",
    "Run the differential fuzzer (document lint)": "lint_document",
    "Run the differential fuzzer (label report)": "label_report",
}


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


def workflow_step_condition(step_name):
    """The `if:` expression of the workflow step named <step_name>, with
    its `${{ ... }}` wrapper removed; None when the step has no `if:`."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    marker = f"- name: {step_name}"
    start = next((index for index, line in enumerate(lines)
                  if line.strip() == marker), None)
    if start is None:
        raise AssertionError(f"no workflow step named {step_name!r}")
    for line in lines[start + 1:]:
        if line.startswith("      - "):
            break
        if line.strip().startswith("if:"):
            value = line.strip()[len("if:"):].strip()
            if value.startswith('"${{') and value.endswith('}}"'):
                value = value[len('"${{'):-len('}}"')].strip()
            return value
    return None


def run_workflow_step(step_name, args_file, env=None):
    """Execute a workflow step's run script against a stub tools/fuzz.sh
    that records its argv; return the argv list."""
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
        if completed.returncode != 0:
            raise AssertionError(
                f"step {step_name!r} failed: {completed.stderr}")
        return record.read_text(encoding="utf-8").splitlines()


def github_number(value):
    """GitHub Actions' numeric coercion for loose equality."""
    if value is None or value is False:
        return 0
    if value is True:
        return 1
    if isinstance(value, str):
        if value.strip() == "":
            return 0
        try:
            return float(value)
        except ValueError:
            return None
    return None


def github_equal(left, right):
    if type(left) is type(right):
        return left == right
    a = github_number(left)
    b = github_number(right)
    if a is None or b is None:
        return False
    return a == b


def github_truthy(value):
    if value is None or value is False:
        return False
    if value is True:
        return True
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value != ""
    return bool(value)


def github_operand(token, event_name, inputs):
    token = token.strip()
    if len(token) >= 2 and token.startswith("'") and token.endswith("'"):
        return token[1:-1]
    if token == "true":
        return True
    if token == "false":
        return False
    if token == "null":
        return None
    if token == "github.event_name":
        return event_name
    if token.startswith("inputs."):
        return inputs.get(token[len("inputs."):])
    raise AssertionError(f"unhandled GitHub expression operand: {token!r}")


def evaluate_condition(expression, event_name, inputs):
    """Evaluate the restricted GitHub Actions expression subset used by
    the fuzz workflow's step `if:` conditions: `||`, `==` and `!=` over
    `github.event_name`, `inputs.<name>` and literals."""
    text = expression.strip()
    if text.startswith("${{") and text.endswith("}}"):
        text = text[3:-3].strip()
    for clause in text.split("||"):
        clause = clause.strip()
        if "!=" in clause:
            left, right = clause.split("!=", 1)
            result = not github_equal(
                github_operand(left, event_name, inputs),
                github_operand(right, event_name, inputs),
            )
        elif "==" in clause:
            left, right = clause.split("==", 1)
            result = github_equal(
                github_operand(left, event_name, inputs),
                github_operand(right, event_name, inputs),
            )
        else:
            result = github_operand(clause, event_name, inputs)
        if github_truthy(result):
            return True
    return False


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
        return run_workflow_step(step_name, args_file, env=env)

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


class FuzzWorkflowScheduleConditionTest(unittest.TestCase):
    """The six follow-up passes execute on the nightly schedule
    (kaleidl/kaleidl-testsuite#157)."""

    def test_follow_up_passes_run_on_a_scheduled_run(self):
        # On a schedule there are no dispatch inputs: inputs.* is null,
        # and GitHub's loose equality makes `null != false` false.
        for step in FOLLOW_UP_INPUTS:
            condition = workflow_step_condition(step)
            self.assertIsNotNone(condition, f"{step}: no if: condition")
            self.assertTrue(
                evaluate_condition(condition, "schedule", {}),
                f"{step} is skipped on schedule: {condition}",
            )

    def test_dispatch_can_still_disable_each_follow_up_pass(self):
        for step, name in FOLLOW_UP_INPUTS.items():
            condition = workflow_step_condition(step)
            self.assertIsNotNone(condition, f"{step}: no if: condition")
            self.assertTrue(
                evaluate_condition(
                    condition, "workflow_dispatch", {name: True}),
                f"{step} is skipped on dispatch with {name}=true: "
                f"{condition}",
            )
            self.assertFalse(
                evaluate_condition(
                    condition, "workflow_dispatch", {name: False}),
                f"{step} runs on dispatch with {name}=false: {condition}",
            )

    def test_evaluator_reproduces_the_skipped_schedule(self):
        # The pre-fix condition alone skipped every follow-up pass on a
        # schedule: null == false under GitHub's loose equality.
        for name in FOLLOW_UP_INPUTS.values():
            old = f"${{{{ inputs.{name} != false }}}}"
            self.assertFalse(
                evaluate_condition(old, "schedule", {}),
                f"old condition unexpectedly runs {name} on schedule",
            )
            self.assertFalse(
                evaluate_condition(old, "workflow_dispatch", {name: False}))
            self.assertTrue(
                evaluate_condition(old, "workflow_dispatch", {name: True}))

    def test_schedule_falls_back_to_the_default_case_counts(self):
        # On a schedule `${{ inputs.x }}` of null arrives as an empty
        # string: the base pass falls back to 25 cases and the flavor
        # sweep to 36.
        schedule_env = {
            "IN_CASES": "",
            "IN_SEED": "",
            "IN_EXPLICIT": "",
            "IN_AMENDED": "",
            "IN_CATALOG": "",
            "IN_FLAVOR_CASES": "",
        }
        with tempfile.TemporaryDirectory() as tmp:
            args_file = Path(tmp) / "fuzz-args"
            base = run_workflow_step(
                "Run the differential fuzzer", args_file, env=schedule_env)
            self.assertEqual(
                base,
                ["--cases", "25", "--report", "conformance/fuzz.json",
                 *CHECKOUTS],
            )
            flavor = run_workflow_step(
                "Run the differential fuzzer (Metanorma flavor profiles)",
                args_file, env=schedule_env)
            self.assertEqual(
                flavor, ["--flavors", "--cases", "36", *CHECKOUTS])


if __name__ == "__main__":
    unittest.main()
