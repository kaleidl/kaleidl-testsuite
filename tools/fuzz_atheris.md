# Atheris fuzz target for the Python LML parsers

`tools/fuzz_atheris.py` is a coverage-guided [Atheris](https://github.com/google/atheris)
fuzz target for the suite's pure-stdlib Python LML text parsers
(kaleidl/kaleidl-testsuite#187). It feeds arbitrary bytes (decoded as
UTF-8 with invalid sequences replaced) to:

- `tools/build_flavors_json.py` — `parse_label_style` (the brace, string
  and `//`-comment scanner and `definition` extractor),
  `parse_upstream_header` (the `// Vendored from ...` provenance header)
  and `derive_home` (the upstream repo / path classifier). Malformed
  input is rejected with `SystemExit`; a successful parse must return a
  stripped non-empty name, a string definition, and a catalogue home.
- `tools/gen_flavor_fuzz_case.py` — `Profile`, which parses the
  LabelContext, LabelTemplate and Labeller instances of a flavor profile
  and validates that every labeller binds a declared context and a type
  with no duplicate `(context, type)` binding. Malformed input is
  rejected with `ValueError`; a successful parse must yield a consistent
  profile.

Only those documented error channels are rescued: any other exception
(or a violated post-condition) escapes `TestOneInput` and counts as a
finding. Inputs over 4096 bytes are skipped.

## Seed corpus

`tools/fuzz_corpus/` seeds the target with one valid profile
(`valid_profile.lml`, which exercises the provenance header, the
LabelStyle scanner and the profile parser together) and malformed inputs:
an unbalanced brace block, an unterminated quoted definition, two
LabelStyle instances, and a labeller bound to an undeclared context.

## Running locally

Atheris 3.1.0 publishes `cp312`–`cp314` manylinux x86_64 wheels;
`tools/fuzz-requirements.txt` pins them by hash. On Linux x86_64 with
Python 3.12:

```sh
python3 -m venv .venv-fuzz
.venv-fuzz/bin/pip install --require-hashes -r tools/fuzz-requirements.txt
mkdir -p fuzz-failures/atheris
.venv-fuzz/bin/python tools/fuzz_atheris.py \
  -max_total_time=60 -rss_limit_mb=2048 \
  -artifact_prefix=fuzz-failures/atheris/ tools/fuzz_corpus
```

A short smoke run is `-max_total_time=5` (or `-runs=200`). A crashing
input is written as `fuzz-failures/atheris/crash-<sha1>`; reproduce it by
passing that single file instead of the corpus directory:

```sh
.venv-fuzz/bin/python tools/fuzz_atheris.py fuzz-failures/atheris/crash-<sha1>
```

On platforms without an Atheris 3.1.0 wheel (for example macOS arm64),
run the target in a Linux x86_64 container, or install an Atheris build
for your interpreter and run the same command.

## CI

`.github/workflows/fuzz-atheris.yml` installs the hash-pinned
requirements on Python 3.12, runs the target for 60 seconds against
`tools/fuzz_corpus/` nightly (and on `workflow_dispatch`), and uploads
`fuzz-failures/atheris/` as an artifact when the run fails.
