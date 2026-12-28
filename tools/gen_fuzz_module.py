#!/usr/bin/env python3
"""Turn a generated fuzz case's YAML profile into an LML module pair.

    gen_fuzz_module.py <case-dir>

Writes <case-dir>/module/base.lml — the case's profile as its canonical
LML realization — and <case-dir>/module/child.lml: `import "base.lml"`
plus one whole-instance `override`, a copy of the case's first instance
whose `definition` text changed (a property no label reads). The
composed module must label the case's tree exactly as the profile it was
composed from (kaleidl/kaleidl-rs#87).

Runs against the Python port's public API (kaleidl.load_profile,
profile_to_lml, Profile, Instance).
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import kaleidl


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: gen_fuzz_module.py <case-dir>", file=sys.stderr)
        return 2
    case = Path(argv[1])
    profile = kaleidl.load_profile(case / "profile.yaml")
    out = case / "module"
    out.mkdir(exist_ok=True)
    (out / "base.lml").write_text(
        kaleidl.profile_to_lml(profile), encoding="utf-8"
    )

    names = list(profile.instances)
    target_name = names[0]
    overridden = copy.deepcopy(profile.instances[target_name])
    overridden.properties["definition"] = "overridden by the module fuzz"
    one = kaleidl.Profile(instances={overridden.name: overridden})
    body = kaleidl.profile_to_lml(one).lstrip("\n")
    child = 'import "base.lml"\n\noverride ' + body
    (out / "child.lml").write_text(child, encoding="utf-8")
    print(
        f"module: base.lml ({len(names)} instances), "
        f"child.lml overrides {target_name}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
