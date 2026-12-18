#!/usr/bin/env bash
# tools/parity.sh — the mutual-parity runner (kaleidl/kaleidl#28 item 3):
# vector consistency plus the golden parity suite for the Ruby reference,
# the three ports and (optionally) the native Ruby runtime, in one command.
#
#   tools/parity.sh [--strict] <kaleidl-gem> <kaleidl-py> <kaleidl-rs> <kaleidl-ts> [<kaleidl-ruby>]
#
# Verdict: a failing test suite in a non-skipped runtime fails the run
# (exit 1), always. A byte-different vendored vectors/ tree is DIFF in
# the matrix but only a WARN (exit 0): ports vendor at pinned v-tags and
# are expected to sit one tag behind until their TESTSUITE_REF moves;
# pass --strict to turn drift into failure (release-gate posture). A
# missing toolchain (no bundle/cargo/npm, no venv with pytest, no
# prebuilt kaleidl-ruby extension) reports SKIP with the reason and does
# not affect the verdict. The gem is the generating reference: it has no
# vendored copy (n/a). Commands run in the given checkouts and write only
# their own build artifacts.
set -u

if [ "${1:-}" = "--strict" ]; then STRICT=1; shift; else STRICT=0; fi
if [ "$#" -lt 4 ] || [ "$#" -gt 5 ]; then
  echo "usage: tools/parity.sh [--strict] <kaleidl-gem> <kaleidl-py> <kaleidl-rs> <kaleidl-ts> [<kaleidl-ruby>]" >&2
  exit 2
fi
GEM_DIR=$1
PY_DIR=$2
RS_DIR=$3
TS_DIR=$4
RUBY_DIR=${5:-}
SUITE_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
WORKDIR=$(mktemp -d) || exit 2
trap 'rm -rf "$WORKDIR"' EXIT HUP INT TERM
FAILURES=0
DRIFT=0
have() { command -v "$1" >/dev/null 2>&1; }

# The native runtime's CLDR plural specs read the sealed rhoella-cldr
# data package through RHOELLA_CLDR_DATA; locate a sibling checkout when
# the caller did not point the variable at one.
if [ -z "${RHOELLA_CLDR_DATA:-}" ]; then
  for candidate in \
    "$SUITE_DIR/../rhoella-cldr/data" \
    "$SUITE_DIR/../../rhoella/rhoella-cldr/data" \
    "$SUITE_DIR/../../rhoella-cldr/data"; do
    if [ -d "$candidate" ]; then export RHOELLA_CLDR_DATA="$candidate"; break; fi
  done
fi

# check_vectors <name> <dir> — diff a vendored vectors/ tree against this
# checkout; prints the matrix verdict. (Runs in a command-substitution
# subshell: drift is flagged through $WORKDIR/drift, not a variable.)
check_vectors() {
  if [ ! -d "$2" ]; then printf 'NO CHECKOUT'
  elif [ ! -d "$2/vectors" ]; then printf 'NO-VENDORED-COPY'
  elif diff -rq "$SUITE_DIR/vectors" "$2/vectors" >"$WORKDIR/$1.vecdiff" 2>&1; then printf 'MATCH'
  else
    : >"$WORKDIR/drift"
    printf 'DIFF (%s entries; other tag?)' "$(grep -c . "$WORKDIR/$1.vecdiff")"
  fi
}

# run_or_skip <name> <dir> <skip-reason> <cmd...> — run a runtime's test
# command with cwd set to the port, or record SKIP; sets VERDICT/NOTE.
run_or_skip() {
  _name=$1; _dir=$2; _reason=$3; shift 3
  if [ -n "$_reason" ]; then VERDICT=SKIP; NOTE=$_reason; return 0; fi
  if (cd "$_dir" && "$@") >"$WORKDIR/$_name.log" 2>&1; then
    VERDICT=PASS; NOTE=""
  else
    VERDICT=FAIL; NOTE="output below"; FAILURES=$((FAILURES + 1))
    printf -- '--- %s output (last 20 lines) ---\n' "$_name"
    tail -n 20 "$WORKDIR/$_name.log"
    echo '---'
  fi
  return 0
}

# ---- gem (the Ruby reference) ------------------------------------------------
VEC_GEM="n/a (reference)"
R=""
[ -d "$GEM_DIR" ] || R="checkout not found: $GEM_DIR"
[ -n "$R" ] || have bundle || R="bundle not on PATH"
[ -n "$R" ] || [ -f "$GEM_DIR/Gemfile" ] || R="no Gemfile in $GEM_DIR"
run_or_skip gem "$GEM_DIR" "$R" bundle exec rspec
GEM_V=$VERDICT; GEM_NOTE=$NOTE

# ---- py ----------------------------------------------------------------------
VEC_PY=$(check_vectors py "$PY_DIR")
R=""
PYCMD=""
[ -d "$PY_DIR" ] || R="checkout not found: $PY_DIR"
if [ -z "$R" ] && [ -x "$PY_DIR/.venv/bin/python" ] && \
  "$PY_DIR/.venv/bin/python" -c "import pytest" >/dev/null 2>&1; then
  PYCMD="$PY_DIR/.venv/bin/python"
fi
if [ -z "$R" ] && [ -z "$PYCMD" ] && have python3 && \
  python3 -c "import pytest" >/dev/null 2>&1; then
  PYCMD=python3
fi
[ -n "$R" ] || [ -n "$PYCMD" ] || R="no pytest: no .venv and python3 lacks the pytest module"
run_or_skip py "$PY_DIR" "$R" "$PYCMD" -m pytest -q
PY_V=$VERDICT; PY_NOTE=$NOTE

# ---- rs ----------------------------------------------------------------------
VEC_RS=$(check_vectors rs "$RS_DIR")
R=""
[ -d "$RS_DIR" ] || R="checkout not found: $RS_DIR"
[ -n "$R" ] || have cargo || R="cargo not on PATH"
run_or_skip rs "$RS_DIR" "$R" cargo test
RS_V=$VERDICT; RS_NOTE=$NOTE

# ---- ts ----------------------------------------------------------------------
VEC_TS=$(check_vectors ts "$TS_DIR")
R=""
[ -d "$TS_DIR" ] || R="checkout not found: $TS_DIR"
[ -n "$R" ] || [ -d "$TS_DIR/node_modules" ] || R="node_modules missing (run npm install in $TS_DIR)"
[ -n "$R" ] || have npm || R="npm not on PATH"
run_or_skip ts "$TS_DIR" "$R" npm test
TS_V=$VERDICT; TS_NOTE=$NOTE

# ---- ruby (the native runtime gem) -------------------------------------------
# The native runtime needs its compiled magnus extension — the runner
# never builds it (bundle exec rake compile builds it in the checkout).
if [ -z "$RUBY_DIR" ]; then
  VEC_RUBY="-"
  RUBY_V=SKIP; RUBY_NOTE="checkout not given (optional fifth argument)"
else
  VEC_RUBY=$(check_vectors ruby "$RUBY_DIR")
  R=""
  [ -d "$RUBY_DIR" ] || R="checkout not found: $RUBY_DIR"
  [ -n "$R" ] || have bundle || R="bundle not on PATH"
  if [ -z "$R" ]; then
    abi=$(ruby -e 'print RUBY_VERSION.split(".").take(2).join(".")' 2>/dev/null || true)
    if ! { ls "$RUBY_DIR"/lib/kaleidl/"$abi"/kaleidl_ruby.* >/dev/null 2>&1 || \
           ls "$RUBY_DIR"/lib/kaleidl/kaleidl_ruby.* >/dev/null 2>&1; }; then
      R="extension not built in $RUBY_DIR (run bundle exec rake compile)"
    fi
  fi
  run_or_skip ruby "$RUBY_DIR" "$R" bundle exec rspec
  RUBY_V=$VERDICT; RUBY_NOTE=$NOTE
fi

# ---- matrix ------------------------------------------------------------------
[ -e "$WORKDIR/drift" ] && DRIFT=1
echo
echo "=== kaleidl mutual-parity matrix (vectors: $SUITE_DIR/vectors) ==="
printf '%-8s %-34s %-6s %s\n' RUNTIME VECTORS TESTS NOTE
printf '%-8s %-34s %-6s %s\n' gem "$VEC_GEM" "$GEM_V" "$GEM_NOTE"
printf '%-8s %-34s %-6s %s\n' py "$VEC_PY" "$PY_V" "$PY_NOTE"
printf '%-8s %-34s %-6s %s\n' rs "$VEC_RS" "$RS_V" "$RS_NOTE"
printf '%-8s %-34s %-6s %s\n' ts "$VEC_TS" "$TS_V" "$TS_NOTE"
printf '%-8s %-34s %-6s %s\n' ruby "$VEC_RUBY" "$RUBY_V" "$RUBY_NOTE"

if [ "$FAILURES" -gt 0 ]; then
  echo "overall: FAIL ($FAILURES failing suite(s))"
  exit 1
fi
if [ "$DRIFT" -eq 1 ]; then
  if [ "$STRICT" -eq 1 ]; then
    echo "overall: FAIL (vector drift, --strict)"
    exit 1
  fi
  echo "overall: WARN (vector drift; re-sync the vendored copy or bump its TESTSUITE_REF; --strict makes this fail)"
  exit 0
fi
echo "overall: OK"
exit 0
