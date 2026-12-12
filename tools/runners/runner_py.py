"""The fuzz runner of the Python port (kaleidl/kaleidl-py).

    python tools/runners/runner_py.py <profile.yaml> <tree.json> [labels.json]

Loads the profile, labels the document tree and writes the labels map
to stdout as JSON: element id -> {"assignment":, "reference":}, the two
forms of the suite's expected maps. Elements the engine labeled not at
all are absent, exactly as in the expected maps.

The optional labels JSON is the host label catalog of MN 112 "Label
catalog messages": message id -> Fluent pattern, the language selection
of the suite's `-fr` vector runs.

The backend is whatever the checkout serves: the PyO3 extension
(kaleidl._native) when it is built, the pure-Python engine otherwise.
KALEIDL_PURE=1 forces the pure engine, so tools/fuzz.sh runs this
runner twice — native and pure are two implementations of the same
contract and must agree with each other too.
"""

from __future__ import annotations

import json
import sys

import kaleidl


def build(node: dict) -> kaleidl.Element:
    return kaleidl.Element(
        type=node["type"],
        id=node["id"],
        context=node.get("context"),
        children=[build(child) for child in node.get("children", [])],
        definition=node.get("definition"),
        number=node.get("number"),
    )


def main(argv: list[str]) -> int:
    if len(argv) not in (3, 4):
        print(
            "usage: runner_py.py <profile.yaml> <tree.json> [labels.json]",
            file=sys.stderr,
        )
        return 2
    profile = kaleidl.load_profile(argv[1])
    with open(argv[2], encoding="utf-8") as handle:
        document = json.load(handle)
    catalog: dict[str, str] = {}
    if len(argv) == 4:
        with open(argv[3], encoding="utf-8") as handle:
            catalog = json.load(handle)
    engine = kaleidl.Engine(profile, catalog)
    engine.label(build(document["root"]))
    out = {
        element_id: {"assignment": label.value, "reference": label.global_value}
        for element_id, label in engine.result.labels_by_element_id().items()
    }
    sys.stdout.write(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
