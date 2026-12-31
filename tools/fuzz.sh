#!/usr/bin/env bash
# tools/fuzz.sh — the seeded differential fuzzer across the kaleidl fleet.
#
#   tools/fuzz.sh [--cases N] [--seed N] [--explicit-numbers] \
#     [--amended-sequences] [--catalog-messages] [--manifest] [--relabel] \
#     [--modules] [--flavors] [--lint-document] [--label-report] \
#     [--report FILE] \
#     <kaleidl-gem> <kaleidl-py> <kaleidl-rs> <kaleidl-ts> <kaleidl-ruby>
#
# --report writes the run's summary as JSON (kaleidl/kaleidl-testsuite#96,
# the live conformance status): the case count, identical / refused /
# divergent, the rows that ran, the modes — the fuzz workflow publishes it
# to the `conformance-fuzz` branch, where the site's conformance page
# reads it.
#
# Five implementations across seven runtime rows — the pure-Ruby
# reference, the Python port (native and pure), the Rust core (native
# and the kaleidl-wasm package in node), the TypeScript port and the
# native Ruby runtime — differentially tested
# on generated inputs. For every seed 1..N the generator
# (tools/gen_fuzz_case.py) derives ONE case — an mn112/1 profile plus a
# content tree — and each runtime labels it through its own runner
# (tools/runners/). The label maps (element id -> {assignment,
# reference}) are normalized identically and diffed pairwise: the same
# input must produce the same labels everywhere.
#
# On a divergence the case and every runtime's output are saved under
# fuzz-failures/<seed>/ and the run FAILs, naming the seed and the
# differing pair. Reproduce it with:
#
#   python3 tools/gen_fuzz_case.py <seed> /tmp/case     # same bytes, always
#   tools/fuzz.sh --seed <seed> <kaleidl> <kaleidl-py> <kaleidl-rs> \
#     <kaleidl-ts> <kaleidl-ruby>
#
# A case every runtime refuses (an unresolvable profile, a `%pn` with no
# parent in scope) is agreement, not a divergence: the seed is reported
# as REFUSED and counts as identical. A case only some runtimes refuse,
# or label differently, is a divergence.
#
# The Python port is fuzzed twice: its PyO3 extension (the Rust core)
# and, with KALEIDL_PURE=1, its pure-Python engine — two implementations
# of the same contract in one repository.
#
# A missing toolchain reports SKIP with the reason and never affects the
# verdict (parity.sh's discovery posture): bundle for the reference gem,
# a python that imports kaleidl for the port, cargo for the core, node
# with tsx for the TypeScript port, and — for the native Ruby runtime —
# an ALREADY compiled extension (this fuzzer builds the core's bins and
# never a gem's extension).
#
# --explicit-numbers adds explicit element numbers to the trees. Every
# runtime — the pure-Ruby reference included — uses the number verbatim
# as the element's sequence value and moves the counter for all-digit
# numbers, so a binding that drops the field shows up as divergence.
#
# --amended-sequences draws the labellers' sequences from all thirty-four
# MN 112 built-ins — the published fifteen, the sequences amendment's
# fifteen (the enclosed, positional, letter-numeral and ledger families)
# and the four national-tradition character sequences (iroha, gojuon,
# Hangul, abjad).
# Every runtime — the pure-Ruby reference included — resolves all
# thirty-four from the shared builtins.json definitions.
#
# --catalog-messages adds a host label catalog to every case
# (labels.json, MN 112 "Label catalog messages"): Fluent message
# patterns with `{ $n }`, `{ $pn }`, `{ $parent }` and `{ $self }`
# placeables and `{ message }` references, which the labeller templates
# reach through `{key}` tokens. Every runtime takes the catalog as an
# extra argument, so the designation structure a language chooses is
# diffed like the numbering scheme: all six runtimes implement the
# clause, the reference included.
#
# --relabel diffs the incremental relabel (kaleidl/kaleidl-rs#91) against
# the fleet: every runtime labels the case, then replaces one subtree —
# the root's first child (or the root when it has none) by itself plus one
# appended copy of its first child, the copy's id suffixed `--added` — and
# re-labels ONLY that subtree through its `relabel` (the core through its
# `relabel` bin, which also checks itself against a full label). The pure
# Ruby reference has no relabel: its row labels the EDITED tree in full —
# the oracle every relabeling row is diffed against. The labels of the
# edited tree must be identical everywhere, so a relabel that drifts from
# a full walk shows up as a divergence like any other. Combines with
# --manifest (the manifests of the edited trees).
#
# --manifest compares the label manifests (kaleidl/kaleidl-rs#85)
# instead of the two-form label maps: every runner prints the full
# record per element (assignment, reference, hierarchical,
# sequence_value, position, labeller_id) in document order — the core
# through its `manifest` bin, the runtimes through their runners'
# `--manifest` mode — and the order-preserving diff holds all seven rows
# to the same provenance, not just the same two strings.
#
# --modules labels every case from an LML module (kaleidl/kaleidl-rs#87):
# tools/gen_fuzz_module.py writes the case's profile as its LML
# realization (base.lml) and a child module — `import "base.lml"` plus a
# whole-instance `override` whose definition text changed — and every
# runtime loads child.lml instead of profile.yaml. The core's
# gen_vectors on the flat profile is the oracle: the composed module must
# label the tree exactly as the profile it was composed from. The wasm
# row reads the module directory's `.lml` files into an in-memory map
# and compiles the child through the package's
# `compile_profile_with_imports` (kaleidl/kaleidl-rs#154), so it runs
# the module pass like every other row. Combines only with the
# case-variant flags.
#
# --flavors swaps the synthetic generator for the flavor corpus
# (kaleidl/kaleidl-testsuite#134): tools/gen_flavor_fuzz_case.py draws
# one of the 36 vendored Metanorma flavor profiles per seed — seed N
# takes flavor (N - 1) % 36 of docs/flavors.md, so 36 consecutive seeds
# sweep the whole corpus — and builds the content tree over that
# profile's declared contexts and labellers (clauses, subclauses,
# annexes with annex clauses, notes and examples in single and repeated
# groups, figures with subfigures, tables, formulas and lists). The
# case carries the flavor's profile.yaml/profile.lml byte-for-byte; the
# runtime rows, normalization and pairwise diff are the same as the
# normal fuzz. A divergence is saved under fuzz-failures/<seed>/ with
# the flavor id (flavor.txt) and the profile files. Combines with
# --explicit-numbers, --manifest and --relabel; --amended-sequences,
# --catalog-messages and --modules need the synthetic generator.
#
# --lint-document diffs the document lint (kaleidl/kaleidl-rs#136) over
# faulted generated trees: tools/fuzz_faults.py faults applies
# deterministic document faults to the case's tree.json (writing
# faulted-tree.json) — two elements sharing a non-empty id
# (duplicate_element_id), elements with no id key and with an empty id
# (missing_element_id), an element targeting itself (self_target), an
# element targeting an id no element carries (dangling_target), and an
# element targeting an existing id (a valid target, which must report
# nothing) — and every runtime's runner lints the faulted tree
# (`--lint-document <document>`, no profile; the core through its
# `kaleidl lint-document --format json` CLI). The findings arrays — the
# codes, severities, element ids, messages and their order — must be
# identical everywhere.
#
# --label-report diffs the error-tolerant labeling report
# (kaleidl/kaleidl-rs#136) of every runtime's `--label-report`:
#
#   * the generated profile over the faulted tree (the faulted report);
#   * the %target report: tools/fuzz_faults.py report writes
#     profile-target.yaml — the generated profile with an anchor on every
#     labeller plus `%target` / `see %target` reference labellers and the
#     `target-%n` / `ref-%target_h` anchors — and tree-target.json, the
#     un-faulted generated tree with a target element, a forward reference
#     that resolves, a reference with no target and one naming an unknown
#     target id, so the report's `labels`, `anchors` AND `errors` are all
#     non-empty.
#
# Both are compared as parsed JSON, keys sorted (the labels and anchors
# maps by element id, the errors array in document/plan order — the same
# comparison the conformance kit makes for the label-report vector), the
# core's report through the tools/core_probe.py probe binary. Combines
# with the generator variant flags (--explicit-numbers,
# --amended-sequences, --catalog-messages).
#
# --lint-document and --label-report reject --flavors (they need the
# synthetic generator), --manifest, --relabel and --modules (they compare
# their own output instead of the label maps), and each other. A runner
# that answers exit 3 — the runner interface's unsupported-mode signal,
# e.g. a kaleidl-wasm package that predates kaleidl/kaleidl-rs#148 — is
# skipped for the rest of the pass with its reason, like a missing
# toolchain. A fault-injection or target-case failure is reported like a
# generator failure.
#
# --cases and --seed take positive base-10 integers; any other value —
# including a flag such as the `--cases --manifest` an argument list
# truncated to its first element produces (kaleidl/kaleidl-testsuite#149)
# — is a usage error (exit 2). A run that would check no case fails
# instead of reporting overall: OK.
set -u

CASES=25
SEED=""
SEED_SET=0
EXPLICIT=0
AMENDED=0
CATALOG=0
MANIFEST=0
RELABEL=0
MODULES=0
FLAVORS=0
LINT_DOCUMENT=0
LABEL_REPORT=0
REPORT=""
while [ "$#" -gt 0 ]; do
  case "${1:-}" in
    --cases)
      if [ "$#" -lt 2 ]; then echo "--cases needs a value" >&2; exit 2; fi
      CASES=$2; shift 2 ;;
    --seed)
      if [ "$#" -lt 2 ]; then echo "--seed needs a value" >&2; exit 2; fi
      SEED=$2; SEED_SET=1; shift 2 ;;
    --explicit-numbers) EXPLICIT=1; shift ;;
    --amended-sequences) AMENDED=1; shift ;;
    --catalog-messages) CATALOG=1; shift ;;
    --manifest) MANIFEST=1; shift ;;
    --relabel) RELABEL=1; shift ;;
    --modules) MODULES=1; shift ;;
    --flavors) FLAVORS=1; shift ;;
    --lint-document) LINT_DOCUMENT=1; shift ;;
    --label-report) LABEL_REPORT=1; shift ;;
    --report) REPORT=${2:?--report needs a value}; shift 2 ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
# --cases and --seed are the bounds of the seed loop: a non-numeric
# value would make `[ "$seed" -le "$LAST_SEED" ]` fail, run the loop
# zero times and still report overall: OK (kaleidl/kaleidl-testsuite#149).
# Accept a positive base-10 integer without leading zeros only.
positive_int() {
  case "$1" in
    ''|0|[!1-9]*|*[!0-9]*) return 1 ;;
    *) return 0 ;;
  esac
}
if ! positive_int "$CASES"; then
  echo "--cases needs a positive integer: got '$CASES'" >&2
  exit 2
fi
if [ "$SEED_SET" -eq 1 ] && ! positive_int "$SEED"; then
  echo "--seed needs a positive integer: got '$SEED'" >&2
  exit 2
fi
if [ "$LINT_DOCUMENT" -eq 1 ] && [ "$LABEL_REPORT" -eq 1 ]; then
  echo "--lint-document and --label-report are separate passes: run them one at a time" >&2
  exit 2
fi
if [ "$FLAVORS" -eq 1 ]; then
  if [ "$MODULES" -eq 1 ] || [ "$CATALOG" -eq 1 ] || [ "$AMENDED" -eq 1 ]; then
    echo "--flavors combines only with --explicit-numbers, --manifest and --relabel (not --modules/--catalog-messages/--amended-sequences): the flavor profiles are fixed" >&2
    exit 2
  fi
  if [ "$LINT_DOCUMENT" -eq 1 ] || [ "$LABEL_REPORT" -eq 1 ]; then
    echo "--lint-document and --label-report need the synthetic generator: --flavors swaps it for the fixed flavor corpus" >&2
    exit 2
  fi
fi
if [ "$LINT_DOCUMENT" -eq 1 ] || [ "$LABEL_REPORT" -eq 1 ]; then
  if [ "$MODULES" -eq 1 ] || [ "$MANIFEST" -eq 1 ] || [ "$RELABEL" -eq 1 ]; then
    echo "--lint-document/--label-report compare the lint findings / label report; they combine with the generator variant flags only (not --manifest/--relabel/--modules)" >&2
    exit 2
  fi
fi
if [ "$#" -ne 5 ]; then
  echo "usage: tools/fuzz.sh [--cases N] [--seed N] [--explicit-numbers]" \
       "[--amended-sequences] [--catalog-messages] [--manifest] [--relabel]" \
       "[--modules] [--flavors] [--lint-document] [--label-report]" \
       "[--report FILE]" \
       "<kaleidl-gem> <kaleidl-py> <kaleidl-rs> <kaleidl-ts> <kaleidl-ruby>" >&2
  exit 2
fi
# The runners cd into the runtime checkout and then use these paths
# again (PYCMD, RUBYLIB, KALEIDL_TS_DIR), so a relative checkout path
# would stop resolving after the cd — canonicalize them up front.
abspath() { (CDPATH= cd -- "$1" 2>/dev/null && pwd) || printf '%s' "$1"; }
GEM_DIR=$(abspath "$1")
PY_DIR=$(abspath "$2")
RS_DIR=$(abspath "$3")
TS_DIR=$(abspath "$4")
RUBY_DIR=$(abspath "$5")

SUITE_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
FAILURES_DIR="$SUITE_DIR/fuzz-failures"
WORKDIR=$(mktemp -d) || exit 2
trap 'rm -rf "$WORKDIR"' EXIT HUP INT TERM
have() { command -v "$1" >/dev/null 2>&1; }
PY=""

# ---- toolchain discovery ----------------------------------------------------
# Each probe leaves SKIP_<name> empty when the runtime can run, or sets
# it to the reason it cannot.
SKIP_GEM=""; SKIP_PY=""; SKIP_PY_PURE=""; SKIP_RS=""; SKIP_TS=""; SKIP_RUBY=""; SKIP_WASM=""
PYCMD=""

[ -d "$GEM_DIR" ] || SKIP_GEM="checkout not found: $GEM_DIR"
[ -n "$SKIP_GEM" ] || have bundle || SKIP_GEM="bundle not on PATH"
[ -n "$SKIP_GEM" ] || [ -f "$GEM_DIR/Gemfile" ] || SKIP_GEM="no Gemfile in $GEM_DIR"

[ -d "$PY_DIR" ] || SKIP_PY="checkout not found: $PY_DIR"
if [ -z "$SKIP_PY" ]; then
  if [ -x "$PY_DIR/.venv/bin/python" ] && \
    "$PY_DIR/.venv/bin/python" -c "import kaleidl" >/dev/null 2>&1; then
    PYCMD="$PY_DIR/.venv/bin/python"
  elif have python3 && python3 -c "import kaleidl" >/dev/null 2>&1; then
    PYCMD=python3
  fi
  [ -n "$PYCMD" ] || SKIP_PY="no python imports kaleidl (no .venv, or not installed)"
fi
SKIP_PY_PURE=$SKIP_PY

[ -d "$RS_DIR" ] || SKIP_RS="checkout not found: $RS_DIR"
[ -n "$SKIP_RS" ] || have cargo || SKIP_RS="cargo not on PATH"

[ -d "$TS_DIR" ] || SKIP_TS="checkout not found: $TS_DIR"
[ -n "$SKIP_TS" ] || have node || SKIP_TS="node not on PATH"
[ -n "$SKIP_TS" ] || [ -d "$TS_DIR/node_modules/tsx" ] || \
  SKIP_TS="node_modules missing (run npm install in $TS_DIR)"

[ -d "$RUBY_DIR" ] || SKIP_RUBY="checkout not found: $RUBY_DIR"
[ -n "$SKIP_RUBY" ] || have ruby || SKIP_RUBY="ruby not on PATH"
if [ -z "$SKIP_RUBY" ]; then
  # The native runtime IS the compiled extension — no pure fallback — and
  # this fuzzer never builds it. The file is looked for in the CHECKOUT:
  # an installed kaleidl gem would satisfy `require "kaleidl"` through the
  # fallback require, and a run against a published gem is not a run
  # against the checkout (its lib and the gem's extension are two
  # versions stitched together).
  abi=$(ruby -e 'print RUBY_VERSION.split(".").take(2).join(".")')
  if ! { ls "$RUBY_DIR"/lib/kaleidl/"$abi"/kaleidl_ruby.* >/dev/null 2>&1 || \
         ls "$RUBY_DIR"/lib/kaleidl/kaleidl_ruby.* >/dev/null 2>&1; }; then
    SKIP_RUBY="extension not built in $RUBY_DIR (lib/kaleidl/kaleidl_ruby)"
  elif ! (RUBYLIB="$RUBY_DIR/lib" ruby -e 'require "kaleidl"' >/dev/null 2>&1); then
    SKIP_RUBY="the extension in $RUBY_DIR does not load (Ruby $abi)"
  fi
fi

# The generator: a python3 with nothing but the stdlib (it is
# stdlib-only by contract).
if [ -n "$PYCMD" ]; then PY=$PYCMD
elif have python3; then PY=python3
else echo "no python3 on PATH: the case generator needs it" >&2; exit 2
fi

if [ "$MODULES" -eq 1 ]; then
  if [ "$RELABEL" -eq 1 ] || [ "$MANIFEST" -eq 1 ]; then
    echo "--modules combines only with the case-variant flags (not --manifest/--relabel)" >&2
    exit 2
  fi
  if [ -z "$PYCMD" ]; then
    echo "--modules needs the Python port (it writes the module's LML): no python imports kaleidl" >&2
    exit 2
  fi
fi

# The wasm row (kaleidl/kaleidl.github.io#115): the kaleidl-wasm package
# of the core — its JS glue and .wasm, built from the kaleidl-rs
# checkout's wasm/ crate. KALEIDL_WASM_PKG names the directory; the
# build itself is never done here. The runner installs the CLDR package
# from memory out of RHOELLA_CLDR_DATA when the package carries the
# loader (kaleidl/kaleidl-rs#102), so plural-selector cases label through
# the core like every other row.
WASM_PKG=${KALEIDL_WASM_PKG:-$RS_DIR/wasm/pkg}
if [ ! -f "$WASM_PKG/kaleidl_wasm.js" ] || [ ! -f "$WASM_PKG/kaleidl_wasm_bg.wasm" ]; then
  SKIP_WASM="no wasm pkg at $WASM_PKG (build kaleidl-rs wasm/pkg, or set KALEIDL_WASM_PKG)"
elif ! have node; then
  SKIP_WASM="node not on PATH"
fi

# The core's bins: built once, used per case. Everything else is taken
# as found.
if [ -z "$SKIP_RS" ]; then
  if ! (cd "$RS_DIR" && cargo build --release --bins) >"$WORKDIR/rs-build.log" 2>&1; then
    SKIP_RS="cargo build --release --bins failed"
    tail -n 20 "$WORKDIR/rs-build.log" >&2
  elif [ ! -x "$RS_DIR/target/release/gen_vectors" ]; then
    SKIP_RS="no gen_vectors binary after the build"
  elif [ "$MANIFEST" -eq 1 ] && [ ! -x "$RS_DIR/target/release/manifest" ]; then
    SKIP_RS="no manifest binary in $RS_DIR (the core's manifest bin, kaleidl/kaleidl-rs#85)"
  elif [ "$RELABEL" -eq 1 ] && [ ! -x "$RS_DIR/target/release/relabel" ]; then
    SKIP_RS="no relabel binary in $RS_DIR (the core's relabel bin, kaleidl/kaleidl-rs#91)"
  elif [ "$LINT_DOCUMENT" -eq 1 ] && [ ! -x "$RS_DIR/target/release/kaleidl" ]; then
    SKIP_RS="no kaleidl CLI binary in $RS_DIR (the core's lint-document CLI, kaleidl/kaleidl-rs#136)"
  fi
fi

# The core's label report is checked through the library API
# (kaleidl/kaleidl-rs#136; the core also ships the `kaleidl label-report`
# command, kaleidl/kaleidl-rs#156): the core probe (tools/core_probe.py)
# compiles against the core checkout. Built once here and run per case; a
# probe build failure skips the rs row only.
PROBE_BIN=""
if [ "$LABEL_REPORT" -eq 1 ] && [ -z "$SKIP_RS" ]; then
  if ! PROBE_BIN=$("$PY" -c '
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import core_probe
print(core_probe.ensure_probe(Path(sys.argv[2])))
' "$SUITE_DIR/tools" "$RS_DIR" 2>"$WORKDIR/probe-build.log"); then
    SKIP_RS="the core label-report probe could not be built: $(tail -n 1 "$WORKDIR/probe-build.log")"
    PROBE_BIN=""
  fi
fi

# skip_reason <name> — why a runtime cannot run, or nothing.
skip_reason() {
  case "$1" in
    gem) printf '%s' "$SKIP_GEM" ;;
    py) printf '%s' "$SKIP_PY" ;;
    py-pure) printf '%s' "$SKIP_PY_PURE" ;;
    rs) printf '%s' "$SKIP_RS" ;;
    ts) printf '%s' "$SKIP_TS" ;;
    ruby) printf '%s' "$SKIP_RUBY" ;;
    wasm) printf '%s' "$SKIP_WASM" ;;
  esac
}

# active_for <case-dir> — the runtimes of THIS case, printed
# space-separated.
active_for() {
  for name in $ACTIVE; do
    printf '%s ' "$name"
  done
}

# run_runtime <name> <case-dir> <outfile> [pass] — one runtime's output
# into <outfile>, from the case's profile.yaml and tree.json plus its
# labels.json host catalog when it carries one (--catalog-messages): the
# runners write it to stdout, the core's bin writes the file it is given.
# The catalog path expands to nothing when the case has none, so every
# runtime is invoked with the same argument list either way. In
# --manifest mode every runner is asked for the label manifest instead
# (`--manifest`), and the core's manifest bin stands in for gen_vectors;
# in --relabel mode every runner relabels the fuzzer's edit (`--relabel`,
# the reference gem labeling the edited tree in full), and the core's
# relabel bin stands in.
#
# The pass names the output the other fuzz modes ask for:
#   lint-document  the document-lint findings of the faulted tree
#                  (`--lint-document <document>`, no profile; the core
#                  through its `kaleidl lint-document --format json` CLI);
#   report-faulted the error-tolerant label report of the generated
#                  profile over the faulted tree (`--label-report`);
#   report-target  the report of the %target case (profile-target.yaml
#                  over tree-target.json);
# the core's report is the probe binary (PROBE_BIN, tools/core_probe.py).
run_runtime() {
  local name="$1" case_dir="$2" out="$3" pass="${4:-default}"
  local profile="$case_dir/profile.yaml"
  local tree="$case_dir/tree.json"
  local labels=""
  [ -f "$case_dir/labels.json" ] && labels="$case_dir/labels.json"
  case "$pass" in
    lint-document)
      local document="$case_dir/faulted-tree.json"
      case "$name" in
        gem)
          (cd "$GEM_DIR" && bundle exec ruby "$SUITE_DIR/tools/runners/runner_gem.rb" \
            --lint-document "$document") >"$out" ;;
        py)
          (cd "$PY_DIR" && "$PYCMD" "$SUITE_DIR/tools/runners/runner_py.py" \
            --lint-document "$document") >"$out" ;;
        py-pure)
          (cd "$PY_DIR" && KALEIDL_PURE=1 "$PYCMD" \
            "$SUITE_DIR/tools/runners/runner_py.py" --lint-document \
            "$document") >"$out" ;;
        rs)
          "$RS_DIR/target/release/kaleidl" lint-document --format json \
            "$document" >"$out" ;;
        ts)
          (cd "$TS_DIR" && KALEIDL_TS_DIR="$TS_DIR" node --experimental-strip-types \
            --import tsx "$SUITE_DIR/tools/runners/runner_ts.mts" \
            --lint-document "$document") >"$out" ;;
        ruby)
          (cd "$RUBY_DIR" && RUBYLIB="$RUBY_DIR/lib" ruby \
            "$SUITE_DIR/tools/runners/runner_ruby.rb" --lint-document \
            "$document") >"$out" ;;
        wasm)
          KALEIDL_WASM_PKG="$WASM_PKG" node "$SUITE_DIR/tools/runners/runner_wasm.mjs" \
            --lint-document "$document" >"$out" ;;
      esac
      return ;;
    report-faulted|report-target)
      if [ "$pass" = "report-faulted" ]; then
        tree="$case_dir/faulted-tree.json"
      else
        profile="$case_dir/profile-target.yaml"
        tree="$case_dir/tree-target.json"
      fi
      case "$name" in
        gem)
          (cd "$GEM_DIR" && bundle exec ruby "$SUITE_DIR/tools/runners/runner_gem.rb" \
            --label-report "$profile" "$tree" $labels) >"$out" ;;
        py)
          (cd "$PY_DIR" && "$PYCMD" "$SUITE_DIR/tools/runners/runner_py.py" \
            --label-report "$profile" "$tree" $labels) >"$out" ;;
        py-pure)
          (cd "$PY_DIR" && KALEIDL_PURE=1 "$PYCMD" \
            "$SUITE_DIR/tools/runners/runner_py.py" --label-report "$profile" \
            "$tree" $labels) >"$out" ;;
        rs)
          "$PROBE_BIN" "$profile" "$tree" $labels >"$out" ;;
        ts)
          (cd "$TS_DIR" && KALEIDL_TS_DIR="$TS_DIR" node --experimental-strip-types \
            --import tsx "$SUITE_DIR/tools/runners/runner_ts.mts" \
            --label-report "$profile" "$tree" $labels) >"$out" ;;
        ruby)
          (cd "$RUBY_DIR" && RUBYLIB="$RUBY_DIR/lib" ruby \
            "$SUITE_DIR/tools/runners/runner_ruby.rb" --label-report "$profile" \
            "$tree" $labels) >"$out" ;;
        wasm)
          KALEIDL_WASM_PKG="$WASM_PKG" node "$SUITE_DIR/tools/runners/runner_wasm.mjs" \
            --label-report "$profile" "$tree" $labels >"$out" ;;
      esac
      return ;;
  esac
  [ "$MODULES" -eq 1 ] && profile="$case_dir/module/child.lml"
  local flag=""
  [ "$MANIFEST" -eq 1 ] && flag="--manifest"
  [ "$RELABEL" -eq 1 ] && flag="$flag --relabel"
  # The core's bins take --manifest only: the relabel bin relabels by
  # its nature.
  local bin_flag=""
  [ "$MANIFEST" -eq 1 ] && bin_flag="--manifest"
  case "$name" in
    gem)
      (cd "$GEM_DIR" && bundle exec ruby "$SUITE_DIR/tools/runners/runner_gem.rb" \
        $flag "$profile" "$tree" $labels) >"$out" ;;
    py)
      (cd "$PY_DIR" && "$PYCMD" "$SUITE_DIR/tools/runners/runner_py.py" \
        $flag "$profile" "$tree" $labels) >"$out" ;;
    py-pure)
      (cd "$PY_DIR" && KALEIDL_PURE=1 "$PYCMD" \
        "$SUITE_DIR/tools/runners/runner_py.py" $flag "$profile" "$tree" \
        $labels) >"$out" ;;
    rs)
      if [ "$RELABEL" -eq 1 ]; then
        "$RS_DIR/target/release/relabel" $bin_flag "$profile" "$tree" $labels >"$out"
      elif [ "$MANIFEST" -eq 1 ]; then
        "$RS_DIR/target/release/manifest" "$profile" "$tree" $labels >"$out"
      else
        "$RS_DIR/target/release/gen_vectors" "$profile" "$tree" "$out" $labels \
          >/dev/null
      fi ;;
    ts)
      (cd "$TS_DIR" && KALEIDL_TS_DIR="$TS_DIR" node --experimental-strip-types \
        --import tsx "$SUITE_DIR/tools/runners/runner_ts.mts" \
        $flag "$profile" "$tree" $labels) >"$out" ;;
    ruby)
      (cd "$RUBY_DIR" && RUBYLIB="$RUBY_DIR/lib" ruby \
        "$SUITE_DIR/tools/runners/runner_ruby.rb" $flag "$profile" "$tree" \
        $labels) >"$out" ;;
    wasm)
      KALEIDL_WASM_PKG="$WASM_PKG" node "$SUITE_DIR/tools/runners/runner_wasm.mjs" \
        $flag "$profile" "$tree" $labels >"$out" ;;
  esac
}

# normalize <infile> <outfile> — the one comparison shape: parsed JSON,
# keys sorted, so the labels decide and not a runtime's layout. In
# --manifest mode the key order IS part of the contract (document
# order), so the keys are kept as printed. The findings array of
# --lint-document and the errors array of --label-report are JSON
# arrays, so their order is compared whichever way the keys are sorted.
normalize() {
  if [ "$MANIFEST" -eq 1 ]; then
    "$PY" -c '
import json, sys
with open(sys.argv[1], encoding="utf-8") as handle:
    data = json.load(handle)
with open(sys.argv[2], "w", encoding="utf-8") as out:
    json.dump(data, out, indent=1, ensure_ascii=False)
    out.write("\n")
' "$1" "$2"
    return
  fi
  "$PY" -c '
import json, sys
with open(sys.argv[1], encoding="utf-8") as handle:
    data = json.load(handle)
with open(sys.argv[2], "w", encoding="utf-8") as out:
    json.dump(data, out, sort_keys=True, indent=1, ensure_ascii=False)
    out.write("\n")
' "$1" "$2"
}

# normalize_report <name> — the comparison shape of --label-report: the
# runtime's faulted report and %target report under one JSON object,
# keys sorted (the labels and anchors maps compared by element id, as
# the conformance kit compares them; the errors array keeps its order).
normalize_report() {
  "$PY" - "$SEED_WORK/$1-faulted.json" "$SEED_WORK/$1-target.json" \
    "$SEED_WORK/$1.norm" <<'PY_REPORT_NORM'
import json, sys
with open(sys.argv[1], encoding="utf-8") as handle:
    faulted = json.load(handle)
with open(sys.argv[2], encoding="utf-8") as handle:
    target = json.load(handle)
with open(sys.argv[3], "w", encoding="utf-8") as out:
    json.dump({"faulted": faulted, "target": target}, out,
              sort_keys=True, indent=1, ensure_ascii=False)
    out.write("\n")
PY_REPORT_NORM
}

report_matrix() {
  for name in gem py py-pure rs ts ruby wasm; do
    reason=$(skip_reason "$name")
    if [ -n "$reason" ]; then printf '%-9s SKIP  %s\n' "$name" "$reason"
    else printf '%-9s RUN\n' "$name"; fi
  done
}

# refusal <log> — the line that says why a runtime refused a case.
refusal() {
  grep -m1 -iE "error|failed|refus" "$1" 2>/dev/null || tail -n 1 "$1"
}

# run_row <name> — one runtime's output for the mode of this run,
# normalized into $SEED_WORK/<name>.norm. Returns the runner's exit
# status (3 is the runner interface's unsupported-mode signal); a
# normalization failure is 1. For --label-report the runtime runs twice
# (the faulted report and the %target report) and its failing log is
# copied to $SEED_WORK/<name>.log, the refusal log's name.
run_row() {
  local name="$1" rc
  case "$FUZZ_MODE" in
    lint-document)
      run_runtime "$name" "$CASE_DIR" "$SEED_WORK/$name.json" lint-document \
        >"$SEED_WORK/$name.log" 2>&1
      rc=$?
      [ "$rc" -eq 0 ] || return "$rc"
      normalize "$SEED_WORK/$name.json" "$SEED_WORK/$name.norm" || return 1 ;;
    label-report)
      run_runtime "$name" "$CASE_DIR" "$SEED_WORK/$name-faulted.json" report-faulted \
        >"$SEED_WORK/$name-faulted.log" 2>&1
      rc=$?
      if [ "$rc" -ne 0 ]; then
        cp "$SEED_WORK/$name-faulted.log" "$SEED_WORK/$name.log"
        return "$rc"
      fi
      run_runtime "$name" "$CASE_DIR" "$SEED_WORK/$name-target.json" report-target \
        >"$SEED_WORK/$name-target.log" 2>&1
      rc=$?
      if [ "$rc" -ne 0 ]; then
        cp "$SEED_WORK/$name-target.log" "$SEED_WORK/$name.log"
        return "$rc"
      fi
      if ! normalize_report "$name"; then
        echo "the report output is not valid JSON" >"$SEED_WORK/$name.log"
        return 1
      fi ;;
    *)
      run_runtime "$name" "$CASE_DIR" "$SEED_WORK/$name.json" default \
        >"$SEED_WORK/$name.log" 2>&1
      rc=$?
      [ "$rc" -eq 0 ] || return "$rc"
      normalize "$SEED_WORK/$name.json" "$SEED_WORK/$name.norm" || return 1 ;;
  esac
  return 0
}

# mark_unsupported <name> <log> — record a runtime that answered exit 3
# (the runner interface's unsupported-mode signal) for this run's mode:
# it is skipped for the rest of the run and reported once, with its
# reason, like a missing toolchain.
mark_unsupported() {
  case " $UNSUPPORTED " in *" $1 "*) return ;; esac
  UNSUPPORTED="$UNSUPPORTED $1"
  echo "$1 SKIP  $FUZZ_MODE unsupported: $(refusal "$2")"
}

# check_invariants <norm> — the fuzz pass's own contract on the
# normalized output of the first runtime that ran: --lint-document must
# carry a finding of every lint rule, and the %target report of
# --label-report must have non-empty labels, anchors and errors (the
# fault injection and the target case exist to make them so). Prints a
# message and fails when the contract is broken.
check_invariants() {
  "$PY" - "$1" "$FUZZ_MODE" <<'PY_INVARIANTS'
import json, sys

with open(sys.argv[1], encoding="utf-8") as handle:
    data = json.load(handle)
mode = sys.argv[2]
if mode == "lint-document":
    codes = {finding.get("code") for finding in data}
    missing = sorted({"duplicate_element_id", "missing_element_id",
                      "self_target", "dangling_target"} - codes)
    if missing:
        print("no finding for: " + ", ".join(missing))
        sys.exit(1)
elif mode == "label-report":
    target = data["target"]
    empty = [key for key in ("labels", "anchors", "errors") if not target[key]]
    if empty:
        print("the %target report has no " + ", ".join(empty))
        sys.exit(1)
PY_INVARIANTS
}

# refusal_lines <names> — one line per refused runtime, its refusal.
refusal_lines() {
  local name
  for name in $1; do
    [ -f "$SEED_WORK/$name.log" ] && echo "  $name: $(refusal "$SEED_WORK/$name.log")"
  done
}

ACTIVE=""
for name in gem py py-pure rs ts ruby wasm; do
  reason=$(skip_reason "$name")
  [ -n "$reason" ] && continue
  ACTIVE="$ACTIVE $name"
done

if [ -z "$ACTIVE" ]; then
  echo "no runtime can run:" >&2
  report_matrix >&2
  exit 2
fi

echo "=== kaleidl differential fuzzer ($([ -n "$SEED" ] && echo "seed $SEED" || echo "$CASES cases"), explicit numbers: $([ "$EXPLICIT" -eq 1 ] && echo on || echo off), amended sequences: $([ "$AMENDED" -eq 1 ] && echo on || echo off), catalog messages: $([ "$CATALOG" -eq 1 ] && echo on || echo off), manifest: $([ "$MANIFEST" -eq 1 ] && echo on || echo off), relabel: $([ "$RELABEL" -eq 1 ] && echo on || echo off), modules: $([ "$MODULES" -eq 1 ] && echo on || echo off), flavors: $([ "$FLAVORS" -eq 1 ] && echo on || echo off), lint document: $([ "$LINT_DOCUMENT" -eq 1 ] && echo on || echo off), label report: $([ "$LABEL_REPORT" -eq 1 ] && echo on || echo off)) ==="
report_matrix
echo

# ---- the run ---------------------------------------------------------------
IDENTICAL=0
REFUSED=0
DIVERGENT=0
FIRST_SEED=${SEED:-1}
LAST_SEED=${SEED:-$CASES}
if [ "$FIRST_SEED" -gt "$LAST_SEED" ]; then
  echo "the seed range is empty: first seed $FIRST_SEED > last seed $LAST_SEED" >&2
  exit 2
fi
GEN_SCRIPT="$SUITE_DIR/tools/gen_fuzz_case.py"
MODE_FLAG=""
if [ "$FLAVORS" -eq 1 ]; then
  GEN_SCRIPT="$SUITE_DIR/tools/gen_flavor_fuzz_case.py"
  MODE_FLAG="--flavors "
fi
FUZZ_MODE="default"
if [ "$LINT_DOCUMENT" -eq 1 ]; then
  FUZZ_MODE="lint-document"; MODE_FLAG="--lint-document "
elif [ "$LABEL_REPORT" -eq 1 ]; then
  FUZZ_MODE="label-report"; MODE_FLAG="--label-report "
fi
# The rows that answered exit 3 (unsupported mode) in this run.
UNSUPPORTED=""
GEN_ARGS=""
[ "$EXPLICIT" -eq 1 ] && GEN_ARGS="--explicit-numbers"
[ "$AMENDED" -eq 1 ] && GEN_ARGS="$GEN_ARGS --amended-sequences"
[ "$CATALOG" -eq 1 ] && GEN_ARGS="$GEN_ARGS --catalog-messages"

seed=$FIRST_SEED
while [ "$seed" -le "$LAST_SEED" ]; do
  CASE_DIR="$WORKDIR/case-$seed"
  # The seed's own scratch: per-row outputs, logs, normalizations and
  # diffs live here, so a failure bundle is this directory's files and
  # nothing from another seed can leak into it.
  SEED_WORK="$WORKDIR/seed-$seed"
  mkdir -p "$SEED_WORK"
  if ! "$PY" "$GEN_SCRIPT" "$seed" "$CASE_DIR" \
      $GEN_ARGS >"$WORKDIR/gen.log" 2>&1; then
    echo "seed $seed: GENERATOR FAILED"
    tail -n 20 "$WORKDIR/gen.log"
    mkdir -p "$FAILURES_DIR/$seed"
    cp "$WORKDIR/gen.log" "$FAILURES_DIR/$seed/generator.log"
    DIVERGENT=$((DIVERGENT + 1))
    seed=$((seed + 1))
    continue
  fi
  summary=$(sed 's/^seed [0-9]*: //; s/ -> .*//' "$WORKDIR/gen.log")

  if [ "$MODULES" -eq 1 ]; then
    if ! "$PYCMD" "$SUITE_DIR/tools/gen_fuzz_module.py" "$CASE_DIR" \
        >"$WORKDIR/module.log" 2>&1; then
      echo "seed $seed: MODULE GENERATION FAILED"
      tail -n 20 "$WORKDIR/module.log"
      mkdir -p "$FAILURES_DIR/$seed"
      cp "$WORKDIR/module.log" "$FAILURES_DIR/$seed/module.log"
      DIVERGENT=$((DIVERGENT + 1))
      seed=$((seed + 1))
      continue
    fi
  fi

  # The faulted tree of --lint-document and --label-report, and the
  # %target report case of --label-report (tools/fuzz_faults.py).
  if [ "$LINT_DOCUMENT" -eq 1 ] || [ "$LABEL_REPORT" -eq 1 ]; then
    if ! "$PY" "$SUITE_DIR/tools/fuzz_faults.py" faults \
        "$CASE_DIR/tree.json" "$CASE_DIR/faulted-tree.json" \
        --seed "$seed" >"$WORKDIR/faults.log" 2>&1; then
      echo "seed $seed: FAULT INJECTION FAILED"
      tail -n 20 "$WORKDIR/faults.log"
      mkdir -p "$FAILURES_DIR/$seed"
      cp "$WORKDIR/faults.log" "$FAILURES_DIR/$seed/fault-injection.log"
      DIVERGENT=$((DIVERGENT + 1))
      seed=$((seed + 1))
      continue
    fi
  fi
  if [ "$LABEL_REPORT" -eq 1 ]; then
    if ! "$PY" "$SUITE_DIR/tools/fuzz_faults.py" report \
        "$CASE_DIR" --seed "$seed" $GEN_ARGS \
        >"$WORKDIR/target.log" 2>&1; then
      echo "seed $seed: TARGET CASE GENERATION FAILED"
      tail -n 20 "$WORKDIR/target.log"
      mkdir -p "$FAILURES_DIR/$seed"
      cp "$WORKDIR/target.log" "$FAILURES_DIR/$seed/target-case.log"
      DIVERGENT=$((DIVERGENT + 1))
      seed=$((seed + 1))
      continue
    fi
  fi

  ACTIVE_CASE=$(active_for "$CASE_DIR")
  OKAY=0; FAILED_NAMES=""; RAN_ROWS=0
  for name in $ACTIVE_CASE; do
    case " $UNSUPPORTED " in *" $name "*) continue ;; esac
    run_row "$name"
    rc=$?
    RAN_ROWS=$((RAN_ROWS + 1))
    if [ "$rc" -eq 0 ]; then
      OKAY=$((OKAY + 1))
    elif [ "$rc" -eq 3 ] && [ "$FUZZ_MODE" != "default" ]; then
      mark_unsupported "$name" "$SEED_WORK/$name.log"
    else
      FAILED_NAMES="$FAILED_NAMES $name"
    fi
  done
  if [ "$RAN_ROWS" -eq 0 ]; then
    echo "seed $seed: no runtime supports $FUZZ_MODE (every active row answered exit 3)" >&2
    exit 2
  fi

  if [ "$OKAY" -eq 0 ]; then
    # Every runtime refused the case: agreement, and no labels to diff.
    echo "seed $seed: REFUSED by all — $summary"
    refusal_lines "$FAILED_NAMES"
    REFUSED=$((REFUSED + 1))
    seed=$((seed + 1))
    continue
  fi

  first=""
  for name in $ACTIVE_CASE; do
    if [ -f "$SEED_WORK/$name.norm" ]; then first="$name"; break; fi
  done

  # The new passes verify their own contract: the faulted tree carries
  # every lint rule's finding, the %target report has labels, anchors
  # and errors.
  if [ "$FUZZ_MODE" != "default" ]; then
    if ! INVARIANT=$(check_invariants "$SEED_WORK/$first.norm" 2>&1); then
      echo "seed $seed: FUZZ INVARIANT FAILED: $INVARIANT — $summary"
      mkdir -p "$FAILURES_DIR/$seed"
      cp "$CASE_DIR/profile.yaml" "$CASE_DIR/tree.json" "$FAILURES_DIR/$seed/"
      for f in faulted-tree.json profile-target.yaml tree-target.json labels.json; do
        [ -f "$CASE_DIR/$f" ] && cp "$CASE_DIR/$f" "$FAILURES_DIR/$seed/"
      done
      cp "$SEED_WORK/$first.norm" "$FAILURES_DIR/$seed/"
      DIVERGENT=$((DIVERGENT + 1))
      seed=$((seed + 1))
      continue
    fi
  fi

  ORACLE_DIVERGED=""
  if [ "$MODULES" -eq 1 ] && [ -f "$CASE_DIR/module/child.lml" ] && \
     [ -x "$RS_DIR/target/release/gen_vectors" ]; then
    oracle_labels=""
    [ -f "$CASE_DIR/labels.json" ] && oracle_labels="$CASE_DIR/labels.json"
    if "$RS_DIR/target/release/gen_vectors" "$CASE_DIR/profile.yaml" \
        "$CASE_DIR/tree.json" "$SEED_WORK/oracle.json" $oracle_labels >/dev/null 2>&1; then
      normalize "$SEED_WORK/oracle.json" "$SEED_WORK/oracle.norm" || true
      for name in $ACTIVE_CASE; do
        [ -f "$SEED_WORK/$name.norm" ] || continue
        if ! diff -u "$SEED_WORK/$name.norm" "$SEED_WORK/oracle.norm" \
            >"$SEED_WORK/$name-vs-oracle.diff"; then
          ORACLE_DIVERGED="$ORACLE_DIVERGED $name:oracle"
        fi
      done
    fi
  fi

  DIVERGED="$ORACLE_DIVERGED"
  for left in $ACTIVE_CASE; do
    [ -f "$SEED_WORK/$left.norm" ] || continue
    for right in $ACTIVE_CASE; do
      [ "$left" = "$right" ] && continue
      [ -f "$SEED_WORK/$right.norm" ] || continue
      case " $DIVERGED " in *" $left:$right "*|*" $right:$left "*) continue ;; esac
      if ! diff -u "$SEED_WORK/$left.norm" "$SEED_WORK/$right.norm" \
          >"$SEED_WORK/$left-vs-$right.diff"; then
        DIVERGED="$DIVERGED $left:$right"
      fi
    done
  done

  if [ -n "$DIVERGED" ] || [ -n "$FAILED_NAMES" ]; then
    echo "seed $seed: DIVERGENCE$DIVERGED${FAILED_NAMES:+  refused:$FAILED_NAMES} — $summary"
    mkdir -p "$FAILURES_DIR/$seed"
    cp "$CASE_DIR/profile.yaml" "$CASE_DIR/tree.json" "$FAILURES_DIR/$seed/"
    # The flavor-corpus case travels with its flavor id and profile
    # source: the LML SSOT and the flavor.txt naming the corpus entry.
    [ -f "$CASE_DIR/flavor.txt" ] && \
      cp "$CASE_DIR/flavor.txt" "$FAILURES_DIR/$seed/"
    [ -f "$CASE_DIR/profile.lml" ] && \
      cp "$CASE_DIR/profile.lml" "$FAILURES_DIR/$seed/"
    # The host catalog of a --catalog-messages case travels with the case:
    # the designations under test are language data in labels.json.
    [ -f "$CASE_DIR/labels.json" ] && \
      cp "$CASE_DIR/labels.json" "$FAILURES_DIR/$seed/"
    # The faulted tree and the %target case of --lint-document and
    # --label-report travel with the case.
    for f in faulted-tree.json profile-target.yaml tree-target.json labels.json; do
      [ -f "$CASE_DIR/$f" ] && cp "$CASE_DIR/$f" "$FAILURES_DIR/$seed/"
    done
    [ -d "$CASE_DIR/module" ] && cp -R "$CASE_DIR/module" "$FAILURES_DIR/$seed/"
    FLAVOR_ID=""
    [ -f "$CASE_DIR/flavor.txt" ] && \
      FLAVOR_ID=$(sed -n 's/^flavor: //p' "$CASE_DIR/flavor.txt")
    {
      echo "seed $seed — $summary"
      [ -n "$FLAVOR_ID" ] && echo "flavor: $FLAVOR_ID"
      echo "explicit numbers: $([ "$EXPLICIT" -eq 1 ] && echo on || echo off)"
      echo "amended sequences: $([ "$AMENDED" -eq 1 ] && echo on || echo off)"
      echo "catalog messages: $([ "$CATALOG" -eq 1 ] && echo on || echo off)"
      echo "manifest: $([ "$MANIFEST" -eq 1 ] && echo on || echo off)"
      echo "relabel: $([ "$RELABEL" -eq 1 ] && echo on || echo off)"
      echo "modules: $([ "$MODULES" -eq 1 ] && echo on || echo off)"
      echo "flavors: $([ "$FLAVORS" -eq 1 ] && echo on || echo off)"
      echo "lint document: $([ "$LINT_DOCUMENT" -eq 1 ] && echo on || echo off)"
      echo "label report: $([ "$LABEL_REPORT" -eq 1 ] && echo on || echo off)"
      echo "divergent pairs:$DIVERGED"
      [ -n "$FAILED_NAMES" ] && echo "refused by:$FAILED_NAMES"
      echo
      echo "reproduce:"
      echo "  python3 tools/$(basename "$GEN_SCRIPT") $seed /tmp/case $GEN_ARGS"
      if [ "$LINT_DOCUMENT" -eq 1 ] || [ "$LABEL_REPORT" -eq 1 ]; then
        echo "  python3 tools/fuzz_faults.py faults /tmp/case/tree.json /tmp/case/faulted-tree.json --seed $seed"
      fi
      if [ "$LABEL_REPORT" -eq 1 ]; then
        echo "  python3 tools/fuzz_faults.py report /tmp/case --seed $seed $GEN_ARGS"
      fi
      echo "  tools/fuzz.sh ${MODE_FLAG}--seed $seed ${GEN_ARGS:-<none>} <the five checkouts>"
    } >"$FAILURES_DIR/$seed/DIVERGENCE.txt"
    for name in $ACTIVE_CASE; do
      for prefix in "$name" "$name-faulted" "$name-target"; do
        [ -f "$SEED_WORK/$prefix.json" ] && cp "$SEED_WORK/$prefix.json" "$FAILURES_DIR/$seed/"
        [ -f "$SEED_WORK/$prefix.log" ] && cp "$SEED_WORK/$prefix.log" "$FAILURES_DIR/$seed/"
      done
      [ -f "$SEED_WORK/$name.norm" ] && cp "$SEED_WORK/$name.norm" "$FAILURES_DIR/$seed/"
    done
    for pair in $DIVERGED; do
      left=${pair%%:*}; right=${pair##*:}
      cp "$SEED_WORK/$left-vs-$right.diff" "$FAILURES_DIR/$seed/"
      echo "--- $left vs $right (first 20 diff lines) ---"
      head -n 20 "$SEED_WORK/$left-vs-$right.diff"
    done
    for name in $FAILED_NAMES; do
      echo "--- $name output (last 5 lines) ---"
      tail -n 5 "$SEED_WORK/$name.log"
    done
    DIVERGENT=$((DIVERGENT + 1))
  else
    LABELED=$(grep -c '"assignment"' "$SEED_WORK/$first.norm")
    case "$FUZZ_MODE" in
      lint-document)
        NOTE="$(grep -c '"code"' "$SEED_WORK/$first.norm") findings" ;;
      label-report)
        NOTE="$LABELED labels, $(grep -c '"code"' "$SEED_WORK/$first.norm") errors" ;;
      *)
        NOTE="$LABELED labels" ;;
    esac
    echo "seed $seed: identical ($NOTE, $OKAY runtimes) — $summary"
    IDENTICAL=$((IDENTICAL + 1))
  fi
  seed=$((seed + 1))
done

# ---- verdict ----------------------------------------------------------------
# Never report OK over zero cases: the seed loop is guarded above, and
# this check keeps any path that checks nothing from printing
# `overall: OK` (kaleidl/kaleidl-testsuite#149).
CHECKED=$((IDENTICAL + REFUSED + DIVERGENT))
if [ "$CHECKED" -eq 0 ]; then
  echo "no cases were checked (seeds $FIRST_SEED..$LAST_SEED): refusing to report OK" >&2
  exit 2
fi
if [ -n "$REPORT" ]; then
  # The rows that could run this pass: a runtime that answered exit 3
  # (unsupported mode) is not a row of the pass.
  REPORT_ACTIVE=""
  for name in $ACTIVE; do
    case " $UNSUPPORTED " in *" $name "*) continue ;; esac
    REPORT_ACTIVE="$REPORT_ACTIVE $name"
  done
  "$PY" - "$REPORT" "$IDENTICAL" "$REFUSED" "$DIVERGENT" \
    "$((LAST_SEED - FIRST_SEED + 1))" "$REPORT_ACTIVE" "${SEED:-}" \
    "$EXPLICIT" "$AMENDED" "$CATALOG" "$MANIFEST" "$RELABEL" "$MODULES" \
    "$FLAVORS" "$LINT_DOCUMENT" "$LABEL_REPORT" <<'PY_REPORT'
import datetime, json, os, sys

(out, identical, refused, divergent, cases, active, seed,
 explicit, amended, catalog, manifest, relabel, modules,
 flavors, lint_document, label_report) = sys.argv[1:17]
report = {
    "schema": "kaleidl-fuzz-status/1",
    "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "suite_commit": os.environ.get("GITHUB_SHA"),
    "cases": int(cases),
    "seed": int(seed) if seed else None,
    "identical": int(identical),
    "refused_by_all": int(refused),
    "divergent": int(divergent),
    "runtimes": sorted(active.split()),
    "modes": {
        "explicit_numbers": explicit == "1",
        "amended_sequences": amended == "1",
        "catalog_messages": catalog == "1",
        "manifest": manifest == "1",
        "relabel": relabel == "1",
        "modules": modules == "1",
        "flavors": flavors == "1",
        "lint_document": lint_document == "1",
        "label_report": label_report == "1",
    },
}
report["overall"] = "pass" if report["divergent"] == 0 else "fail"
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
with open(out, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=1)
    handle.write("\n")
PY_REPORT
fi
echo
echo "=== fuzz matrix ==="
report_matrix
echo "$IDENTICAL identical, $REFUSED refused by all, $DIVERGENT divergent"
if [ "$DIVERGENT" -gt 0 ]; then
  echo "overall: FAIL (divergence saved under fuzz-failures/<seed>/)"
  exit 1
fi
echo "overall: OK"
