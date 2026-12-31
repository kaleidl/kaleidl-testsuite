"""The fuzz runner of the Python port (kaleidl/kaleidl-py).

    python tools/runners/runner_py.py [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]

Loads the profile, labels the document tree and writes the labels map
to stdout as JSON: element id -> {"assignment":, "reference":}, the two
forms of the suite's expected maps. Elements the engine labeled not at
all are absent, exactly as in the expected maps.

With --manifest it writes the label manifest instead
(kaleidl/kaleidl-rs#85): every labeled element's full record
(assignment, reference, hierarchical, sequence_value, position,
labeller_id) keyed by element id in document order —
`Result.manifest_json()`, the same text the core's `manifest` bin prints.

With --relabel the run is the incremental relabel (kaleidl/kaleidl-rs#91):
the tree is labeled, the fuzzer's deterministic edit is applied (the
root's first child, or the root, plus one appended copy of its first
child, its id suffixed `--added`) and only that subtree is re-labeled
through `Engine.relabel`; the output is the edited tree's labels. The
same edit on every runtime, so tools/fuzz.sh --relabel diffs the
relabels against each other and against the reference's full label.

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

import copy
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
        target=node.get("target"),
    )


def fuzz_edit(root: dict):
    """The fuzzer's deterministic edit (tools/fuzz.sh --relabel): the
    root's first child (or the root when it has none) with one appended
    copy of its first child, the copy's id suffixed `--added`. Returns
    the replaced node's path and its replacement."""
    children = root.get("children") or []
    has_children = bool(children)
    path = [0] if has_children else []
    node = children[0] if has_children else root
    replacement = copy.deepcopy(node)
    node_children = replacement.get("children") or []
    if node_children:
        template = node_children[0]
    else:
        template = copy.deepcopy(replacement)
        template["children"] = []
    added = copy.deepcopy(template)
    added["id"] = f"{template.get('id') or ''}--added"
    added["children"] = []
    replacement["children"] = [*node_children, added]
    return path, replacement


def main(argv: list[str]) -> int:
    manifest = "--manifest" in argv
    relabel = "--relabel" in argv
    args = [arg for arg in argv if arg not in ("--manifest", "--relabel")]
    if len(args) not in (3, 4):
        print(
            "usage: runner_py.py [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]",
            file=sys.stderr,
        )
        return 2
    profile = kaleidl.load_profile(args[1])
    with open(args[2], encoding="utf-8") as handle:
        document = json.load(handle)
    catalog: dict[str, str] = {}
    if len(args) == 4:
        with open(args[3], encoding="utf-8") as handle:
            catalog = json.load(handle)
    engine = kaleidl.Engine(profile, catalog)
    engine.label(build(document["root"]))
    if relabel:
        path, replacement = fuzz_edit(document["root"])
        engine.relabel(path, build(replacement))
    if manifest:
        sys.stdout.write(engine.result.manifest_json())
        return 0
    out = {
        element_id: {"assignment": label.value, "reference": label.global_value}
        for element_id, label in engine.result.labels_by_element_id().items()
    }
    sys.stdout.write(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
