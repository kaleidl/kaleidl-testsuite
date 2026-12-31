#!/usr/bin/env bash
# tools/bench.sh — cross-runtime labeling benchmark over the testsuite
# vectors (kaleidl/kaleidl-rs#78).
#
#   tools/bench.sh [--rounds N] <kaleidl-gem> <kaleidl-py> <kaleidl-rs> \
#     <kaleidl-ts> <kaleidl-ruby>
#
# For each of the 21 vector sets (the pairing of the runtimes' golden
# tests) times one runtime invocation — the runtime's own runner in
# tools/runners/ loading the YAML profile, the document JSON and, when
# the set carries one, the label catalog, and printing the labels — as
# wall-clock milliseconds: process start-up + profile load + label.
# Reports the mean over --rounds (default 3) per runtime, over the 21
# sets. For in-process engine numbers (YAML load, LML load, engine +
# label, no process start-up) use the kaleidl-rs core:
#
#   cargo run --release --bin bench
#
# A missing toolchain reports SKIP with its reason (tools/fuzz.sh's
# discovery posture) and never affects the other rows. The native Ruby
# runtime row needs an already compiled extension, like the fuzzer's;
# the core's bins are built if they are not there yet.

set -u

ROUNDS=3
while [ "$#" -gt 0 ]; do
  case "${1:-}" in
    --rounds) ROUNDS=${2:?--rounds needs a value}; shift 2 ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
if [ "$#" -ne 5 ]; then
  echo "usage: tools/bench.sh [--rounds N] <kaleidl-gem> <kaleidl-py> <kaleidl-rs> <kaleidl-ts> <kaleidl-ruby>" >&2
  exit 2
fi

SUITE_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VECTORS="$SUITE_DIR/vectors"
RUNNERS="$SUITE_DIR/tools/runners"
abspath() { (CDPATH= cd -- "$1" 2>/dev/null && pwd) || printf '%s' "$1"; }
GEM_DIR=$(abspath "$1")
PY_DIR=$(abspath "$2")
RS_DIR=$(abspath "$3")
TS_DIR=$(abspath "$4")
RUBY_DIR=$(abspath "$5")
have() { command -v "$1" >/dev/null 2>&1; }

# The core's Fluent selectors resolve CLDR plural categories from the
# sealed rhoella-cldr data package through RHOELLA_CLDR_DATA; locate a
# sibling checkout when the caller did not point the variable at one
# (tools/parity.sh's discovery).
if [ -z "${RHOELLA_CLDR_DATA:-}" ]; then
  for candidate in \
    "$SUITE_DIR/../rhoella-cldr/data" \
    "$SUITE_DIR/../../rhoella/rhoella-cldr/data" \
    "$SUITE_DIR/../../rhoella-cldr/data"; do
    if [ -d "$candidate" ]; then export RHOELLA_CLDR_DATA="$candidate"; break; fi
  done
fi

# ---- toolchain discovery (tools/fuzz.sh's posture) --------------------------
SKIP_GEM=""; SKIP_PY=""; SKIP_PY_PURE=""; SKIP_RS=""; SKIP_TS=""; SKIP_RUBY=""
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
    PYCMD="$(command -v python3)"
  fi
  [ -n "$PYCMD" ] || SKIP_PY="no python imports kaleidl (no .venv, or not installed)"
fi
SKIP_PY_PURE=$SKIP_PY

[ -d "$RS_DIR" ] || SKIP_RS="checkout not found: $RS_DIR"
if [ -z "$SKIP_RS" ]; then
  if [ ! -x "$RS_DIR/target/release/gen_vectors" ]; then
    (cd "$RS_DIR" && cargo build --release --bins >/dev/null 2>&1) || \
      SKIP_RS="cargo build --release --bins failed"
  fi
  [ -n "$SKIP_RS" ] || [ -x "$RS_DIR/target/release/gen_vectors" ] || \
    SKIP_RS="no gen_vectors binary after the build"
fi

[ -d "$TS_DIR" ] || SKIP_TS="checkout not found: $TS_DIR"
[ -n "$SKIP_TS" ] || have node || SKIP_TS="node not on PATH"
[ -n "$SKIP_TS" ] || [ -d "$TS_DIR/node_modules/tsx" ] || \
  SKIP_TS="node_modules missing (run npm install in $TS_DIR)"

[ -d "$RUBY_DIR" ] || SKIP_RUBY="checkout not found: $RUBY_DIR"
[ -n "$SKIP_RUBY" ] || have ruby || SKIP_RUBY="ruby not on PATH"
if [ -z "$SKIP_RUBY" ]; then
  abi=$(ruby -e 'print RUBY_VERSION.split(".").take(2).join(".")')
  if ! { ls "$RUBY_DIR"/lib/kaleidl/"$abi"/kaleidl_ruby.* >/dev/null 2>&1 || \
         ls "$RUBY_DIR"/lib/kaleidl/kaleidl_ruby.* >/dev/null 2>&1; }; then
    SKIP_RUBY="extension not built in $RUBY_DIR (lib/kaleidl/kaleidl_ruby)"
  elif ! (RUBYLIB="$RUBY_DIR/lib" ruby -e 'require "kaleidl"' >/dev/null 2>&1); then
    SKIP_RUBY="the extension in $RUBY_DIR does not load (Ruby $abi)"
  fi
fi

# ---- the 21 vector sets (the runtimes' golden pairing) -----------------------
SETS=(
  "iso_iec_label_style.yaml golden-tree.json -"
  "iso_iec_label_style.yaml multi-annex-tree.json -"
  "iso_iec_label_style.yaml list-levels-tree.json -"
  "iso_iec_label_style.yaml directives-rules-tree.json -"
  "iso_iec_clause_prefixed_label_style.yaml clause-prefixed-tree.json -"
  "vocab-label-style.yaml vocab-tree.json -"
  "vocab-label-style.yaml vocab-tree.json labels-fr.json"
  "mn112a-label-style.yaml mn112a-tree.json -"
  "mn112a-label-style.yaml mn112a-tree.json labels-fr.json"
  "mn112-sequences.yaml sequences-tree.json -"
  "sequence_zoo_label_style.yaml zoo-tree.json -"
  "gb_2020_label_style.yaml gb-tree.json -"
  "gb_2020_label_style.yaml gb-terms-tree.json -"
  "jis_2019_label_style.yaml jis-tree.json -"
  "iso_iec_label_style.yaml explicit-number-tree.json -"
  "numerals_2_label_style.yaml numerals-2-tree.json -"
  "chinese_ledger_financial_label_style.yaml ledger-financial-tree.json -"
  "i18n_sota_label_style.yaml i18n-sota-tree.json i18n-sota-labels.json"
  "cldr_plurals_label_style.yaml cldr-plurals-tree.json cldr-plurals-labels.json"
  "mixed_join_label_style.yaml mixed-join-tree.json -"
  "parent_separator_label_style.yaml parent-separator-tree.json -"
)

WORKDIR=$(mktemp -d) || exit 2
trap 'rm -rf "$WORKDIR"' EXIT HUP INT TERM

# time_cmd <cwd> <cmd...> — milliseconds of one subprocess run, printed.
time_cmd() {
  python3 - "$@" <<'PY'
import subprocess, sys, time
cwd, cmd = sys.argv[1], sys.argv[2:]
start = time.perf_counter()
result = subprocess.run(cmd, cwd=cwd, capture_output=True)
elapsed = (time.perf_counter() - start) * 1000.0
if result.returncode != 0:
    sys.stderr.write(result.stderr.decode("utf-8", "replace")[-300:])
sys.stdout.write(f"{elapsed:.2f}")
sys.exit(result.returncode)
PY
}

# bench_row <name> <skip-reason> <invoke-function>: runs the 21 sets ×
# ROUNDS and prints one Markdown table row (mean ms per set).
run_row() {
  local name=$1 skip=$2 invoke=$3
  if [ -n "$skip" ]; then
    printf '| %s | SKIP — %s | |\n' "$name" "$skip"
    return
  fi
  local sum=0 count=0
  local round
  for ((round = 1; round <= ROUNDS; round++)); do
    local set profile document labels
    for set in "${SETS[@]}"; do
      read -r profile document labels <<< "$set"
      local profile_path="$VECTORS/profiles/$profile"
      local tree_path="$VECTORS/documents/$document"
      local labels_path=""
      [ "$labels" != "-" ] && labels_path="$VECTORS/documents/$labels"
      local ms
      if ! ms=$( "$invoke" "$profile_path" "$tree_path" "$labels_path" 2>"$WORKDIR/err" ); then
        printf '| %s | ERROR — %s | |\n' "$name" "$(tail -c 200 "$WORKDIR/err" | tr '\n' ' ')"
        return
      fi
      sum=$(python3 -c "print($sum + $ms)")
      count=$((count + 1))
    done
  done
  local mean total
  mean=$(python3 -c "print(f'{${sum} / ${count}:.1f}')")
  total=$(python3 -c "print(f'{${sum}:.0f}')")
  printf '| %s | %s | %s |\n' "$name" "$mean" "$total"
}

invoke_gem() {
  local extra=(); [ -n "$3" ] && extra=("$3")
  time_cmd "$GEM_DIR" bundle exec ruby "$RUNNERS/runner_gem.rb" "$1" "$2" ${extra[@]+"${extra[@]}"}
}
invoke_py() {
  local extra=(); [ -n "$3" ] && extra=("$3")
  time_cmd "$PY_DIR" "$PYCMD" "$RUNNERS/runner_py.py" "$1" "$2" ${extra[@]+"${extra[@]}"}
}
invoke_py_pure() {
  local extra=(); [ -n "$3" ] && extra=("$3")
  time_cmd "$PY_DIR" env KALEIDL_PURE=1 "$PYCMD" "$RUNNERS/runner_py.py" "$1" "$2" ${extra[@]+"${extra[@]}"}
}
invoke_rs() {
  local out="$WORKDIR/out.json" extra=()
  [ -n "$3" ] && extra=("$3")
  time_cmd "$RS_DIR" "$RS_DIR/target/release/gen_vectors" "$1" "$2" "$out" ${extra[@]+"${extra[@]}"}
}
invoke_ts() {
  local extra=(); [ -n "$3" ] && extra=("$3")
  time_cmd "$TS_DIR" env KALEIDL_TS_DIR="$TS_DIR" node --experimental-strip-types \
    --import tsx "$RUNNERS/runner_ts.mts" "$1" "$2" ${extra[@]+"${extra[@]}"}
}
invoke_ruby() {
  local extra=(); [ -n "$3" ] && extra=("$3")
  time_cmd "$RUBY_DIR" env RUBYLIB="$RUBY_DIR/lib" ruby "$RUNNERS/runner_ruby.rb" "$1" "$2" ${extra[@]+"${extra[@]}"}
}

echo "=== kaleidl cross-runtime benchmark: 21 vector sets × ${ROUNDS} rounds, wall-clock ms per invocation (start-up + load + label) ==="
echo
echo "| runtime | mean ms per vector | total ms (21 vectors) |"
echo "| --- | ---: | ---: |"
run_row "ruby reference (pure)" "$SKIP_GEM" invoke_gem
run_row "python native (PyO3)" "$SKIP_PY" invoke_py
run_row "python pure" "$SKIP_PY_PURE" invoke_py_pure
run_row "rust core (gen_vectors)" "$SKIP_RS" invoke_rs
run_row "typescript" "$SKIP_TS" invoke_ts
run_row "ruby runtime (native)" "$SKIP_RUBY" invoke_ruby
echo
echo "In-process core numbers (no process start-up): cargo run --release --bin bench (kaleidl-rs)."
