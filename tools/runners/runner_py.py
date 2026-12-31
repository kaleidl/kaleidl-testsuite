"""The fuzz and conformance runner of the Python port (kaleidl/kaleidl-py).

    python tools/runners/runner_py.py [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]
    python tools/runners/runner_py.py --manifest-jsonld <profile.yaml> <tree.json> [labels.json]
    python tools/runners/runner_py.py --lint-document <tree.json>
    python tools/runners/runner_py.py --label-report <profile.yaml> <tree.json> [labels.json]

Loads the profile, labels the document tree and writes the labels map
to stdout as JSON: element id -> {"assignment":, "reference":}, the two
forms of the suite's expected maps. Elements the engine labeled not at
all are absent, exactly as in the expected maps.

With --manifest it writes the label manifest instead
(kaleidl/kaleidl-rs#85): every labeled element's full record
(assignment, reference, hierarchical, sequence_value, position,
labeller_id, anchor) keyed by element id in document order —
`Result.manifest_json()`, the same text the core's `manifest` bin prints.

With --manifest-jsonld it writes the JSON-LD label manifest
(kaleidl-label-manifest-jsonld/1, docs/jsonld.md) instead:
`Result.manifest_jsonld_json()` — the `LabelManifest` envelope
(`@context`, `@type`, `schema`, `labels`) with one `ElementLabel` per
manifest entry, in document order, pretty-printed with a trailing
newline; the fixtures `vectors/expected/*-manifest-jsonld.json` are the
exact output the conformance kit compares.

With --relabel the run is the incremental relabel (kaleidl/kaleidl-rs#91):
the tree is labeled, the fuzzer's deterministic edit is applied (the
root's first child, or the root, plus one appended copy of its first
child, its id suffixed `--added`) and only that subtree is re-labeled
through `Engine.relabel`; the output is the edited tree's labels. The
same edit on every runtime, so tools/fuzz.sh --relabel diffs the
relabels against each other and against the reference's full label.

With --lint-document it writes the document-lint findings array
(kaleidl/kaleidl-rs#136) of the document — no profile is loaded:
`[ { "code", "severity", "element", "message" } ]` in depth-first
pre-order, per element in the fixed rule order.

With --label-report it writes the error-tolerant label report
(kaleidl/kaleidl-rs#136): `{ "labels", "anchors", "errors" }` —
`Engine.label_report`'s partial result (`labels` and `anchors` keyed by
element id in document order) and its ordered per-element errors
(`{ "element", "code", "message" }`).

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

USAGE = (
    "usage: runner_py.py [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]\n"
    "       runner_py.py --manifest-jsonld <profile.yaml> <tree.json> [labels.json]\n"
    "       runner_py.py --lint-document <tree.json>\n"
    "       runner_py.py --label-report <profile.yaml> <tree.json> [labels.json]"
)
FLAGS = ("--manifest", "--manifest-jsonld", "--relabel", "--lint-document", "--label-report")


def build(node: dict) -> kaleidl.Element:
    return kaleidl.Element(
        type=node["type"],
        id=node.get("id"),
        context=node.get("context"),
        children=[build(child) for child in node.get("children", [])],
        definition=node.get("definition"),
        number=node.get("number"),
        target=node.get("target"),
    )


def load_json(path: str):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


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
    manifest_jsonld = "--manifest-jsonld" in argv
    relabel = "--relabel" in argv
    lint_document = "--lint-document" in argv
    label_report = "--label-report" in argv
    args = [arg for arg in argv if arg not in FLAGS]

    if lint_document:
        if len(args) != 1:
            print(USAGE, file=sys.stderr)
            return 2
        document = load_json(args[0])
        findings = kaleidl.lint_document(build(document["root"]))
        sys.stdout.write(json.dumps([finding.to_dict() for finding in findings]))
        return 0

    if len(args) not in (2, 3):
        print(USAGE, file=sys.stderr)
        return 2
    profile = kaleidl.load_profile(args[0])
    document = load_json(args[1])
    catalog: dict[str, str] = load_json(args[2]) if len(args) == 3 else {}
    engine = kaleidl.Engine(profile, catalog)
    if label_report:
        report = engine.label_report(build(document["root"]))
        out = {
            "labels": {
                element_id: {
                    "assignment": label.value,
                    "reference": label.reference,
                }
                for element_id, label in report.result.labels_by_element_id().items()
            },
            "anchors": report.result.anchors_by_element_id(),
            "errors": [error.to_dict() for error in report.errors],
        }
        sys.stdout.write(json.dumps(out))
        return 0
    engine.label(build(document["root"]))
    if relabel:
        path, replacement = fuzz_edit(document["root"])
        engine.relabel(path, build(replacement))
    if manifest_jsonld:
        sys.stdout.write(engine.result.manifest_jsonld_json())
        return 0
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
    sys.exit(main(sys.argv[1:]))
