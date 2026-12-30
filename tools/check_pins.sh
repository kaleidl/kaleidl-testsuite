#!/usr/bin/env bash
# tools/check_pins.sh <kaleidl-ruby-dir> <kaleidl-py-dir> <kaleidl-ts-dir> [<testsuite-dir>]
#
# The fleet pins the conformance core (kaleidl-rs) in five places: the
# Ruby and Python extension manifests (`rev = "…"` in Cargo.toml), the
# TypeScript wasm build (WASM_CORE_REF in ci.yml), the TypeScript
# release workflow's wasm core build (WASM_CORE_REF in release.yml,
# kaleidl/kaleidl-rs#128) and this suite's contract workflow
# (KALEIDL_RS_REF in contract.yml). A wave moves them
# together (kaleidl/kaleidl-testsuite#90). This script reads every pin
# and exits 1 when they differ. The site's vendored wasm
# (kaleidl.github.io src/lib/VENDORED.json) is a BUILT artifact
# re-vendored separately and is not compared here.
set -u

if [ "$#" -lt 3 ] || [ "$#" -gt 4 ]; then
  echo "usage: tools/check_pins.sh <kaleidl-ruby-dir> <kaleidl-py-dir> <kaleidl-ts-dir> [<testsuite-dir>]" >&2
  exit 2
fi

SUITE=${4:-$(cd "$(dirname "$0")/.." && pwd)}

pin() {
  # pin <label> <file> <regex>
  local value
  value=$(grep -o "$3" "$2" 2>/dev/null | head -1 | sed 's/.*"\([0-9a-f]*\)".*/\1/')
  if [ -z "$value" ]; then
    printf '%-18s %-8s %s\n' "$1" missing "$2"
    MISSING=1
  else
    printf '%-18s %-8s %s\n' "$1" pinned "$value"
    PINS="$PINS$value"$'\n'
  fi
}

MISSING=0
PINS=""
pin kaleidl-ruby       "$1/ext/kaleidl/Cargo.toml"           'rev = "[0-9a-f]*"'
pin kaleidl-py         "$2/Cargo.toml"                       'rev = "[0-9a-f]*"'
pin kaleidl-ts         "$3/.github/workflows/ci.yml"         'WASM_CORE_REF: "[0-9a-f]*"'
pin kaleidl-ts-release "$3/.github/workflows/release.yml"    'WASM_CORE_REF: "[0-9a-f]*"'
pin testsuite          "$SUITE/.github/workflows/contract.yml" 'KALEIDL_RS_REF: "[0-9a-f]*"'

distinct=$(printf '%s' "$PINS" | sort -u | grep -c .)
if [ "$MISSING" -ne 0 ] || [ "$distinct" -ne 1 ]; then
  echo "pin drift: $distinct distinct core revisions across the fleet (expected 1)"
  exit 1
fi
echo "pins agree on one core revision"
