#!/usr/bin/env bash
# tools/check_version_available.sh <version>
#
# Before dispatching a fleet release wave, assert the target version is
# UNCLAIMED on every registry the fleet publishes to:
#
#   crates.io  (kaleidl)   PyPI (kaleidl)   npm (kaleidl)   RubyGems (kaleidl)
#
# Registry versions are forever — a version that exists cannot be
# published again. Prints one line per registry (claimed / free /
# error) and exits 1 when any registry already has the version, 2 on a
# registry error. The fleet uses patch versions: every release bumps the
# patch component on its own line (owner decision, 2026-12-26,
# kaleidl/kaleidl-rs#80).
set -u

if [ "$#" -ne 1 ] || [ -z "${1:-}" ]; then
  echo "usage: tools/check_version_available.sh <version>" >&2
  exit 2
fi
V=$1
UA="kaleidl-testsuite-version-check"

status=0

report() {
  printf '%-10s %-8s %s\n' "$1" "$2" "$3"
  case "$2" in
    claimed) status=1 ;;
    error) [ "$status" -eq 0 ] && status=2 ;;
  esac
}

fetch() {
  curl -fsSL --retry 3 --retry-delay 2 --max-time 30 -A "$UA" "$1" 2>/dev/null
}

# crates.io — the version list of the kaleidl crate.
if body=$(fetch "https://crates.io/api/v1/crates/kaleidl/versions"); then
  if printf '%s' "$body" | grep -q "\"num\":\"${V}\""; then
    report crates.io claimed "kaleidl ${V} already exists"
  else
    report crates.io free "kaleidl ${V} is unclaimed"
  fi
else
  report crates.io error "could not reach crates.io"
fi

# PyPI — the releases mapping of the kaleidl project.
if body=$(fetch "https://pypi.org/pypi/kaleidl/json"); then
  if printf '%s' "$body" | grep -q "\"${V}\":"; then
    report pypi claimed "kaleidl ${V} already exists"
  else
    report pypi free "kaleidl ${V} is unclaimed"
  fi
else
  report pypi error "could not reach pypi.org"
fi

# npm — the version document answers 200 when it exists, 404 when not.
code=$(curl -sSL --retry 3 --retry-delay 2 --max-time 30 -A "$UA" -o /dev/null -w '%{http_code}' "https://registry.npmjs.org/kaleidl/${V}" 2>/dev/null || echo 000)
case "$code" in
  200) report npm claimed "kaleidl@${V} already exists" ;;
  404) report npm free "kaleidl@${V} is unclaimed" ;;
  *) report npm error "http ${code} from registry.npmjs.org" ;;
esac

# RubyGems — the version list of the kaleidl gem record (shared by the
# pure-Ruby reference and the native runtime).
if body=$(fetch "https://rubygems.org/api/v1/versions/kaleidl.json"); then
  if printf '%s' "$body" | grep -q "\"number\":\"${V}\""; then
    report rubygems claimed "kaleidl ${V} already exists"
  else
    report rubygems free "kaleidl ${V} is unclaimed"
  fi
else
  report rubygems error "could not reach rubygems.org"
fi

exit "$status"
