#!/usr/bin/env python3
"""Deterministic fault injection and %target report cases for tools/fuzz.sh
(kaleidl/kaleidl-testsuite#142).

    python3 tools/fuzz_faults.py faults <tree.json> <out.json> --seed SEED
    python3 tools/fuzz_faults.py report <case-dir> --seed SEED \
      [--explicit-numbers] [--amended-sequences] [--catalog-messages]

`faults` reads a generated content-tree document (`tools/gen_fuzz_case.py`'s
`tree.json`) and writes its faulted copy: the same tree with the document
faults the `--lint-document` fuzz pass lints and the `--label-report` fuzz
pass labels in its faulted variant. The injection is a pure function of the
tree and SEED — no clock, no environment, no hash-order dependence — so a
failing seed reproduces byte-identically:

- `duplicate_element_id`: one element takes the id of another element, so
  two elements share a non-empty id (the later occurrence in depth-first
  pre-order is the finding).
- `missing_element_id`: an element with no `id` key at all and — when the
  tree holds enough elements — an element with an empty `id`. Which of the
  two forms comes first alternates with the seed.
- `self_target`: an element with an id targets itself.
- `dangling_target`: an element targets an id no element of the tree
  carries (`ghost`, or `ghost-x`, ... if the tree happened to use `ghost`).
- a valid target: an element targets an existing element id — preferably a
  later one (a forward reference that resolves) and never its own — which
  must report nothing.

The seeded shuffle (`random.Random(SEED)` over the pre-order element list)
decides which elements carry the faults, so different seeds fault different
elements; the duplicate pair, the missing forms, the self target, the valid
target and the dangling target go to different elements while the tree has
enough of them, and combine on one element (the duplicate + self target,
the missing element's dangling target) in the smallest generated trees. The
injected tree validates against the relaxed `lintDocument` definition of
`schemas/document.schema.json`.

`report` reads a generated case directory (profile.yaml + tree.json) and
writes its `%target` report variant: `profile-target.yaml` and
`tree-target.json`, the case the `--label-report` fuzz pass labels so its
report's `labels`, `anchors` AND `errors` are all non-empty:

- the generated profile with an anchor `anchor: "<type>-%n"` on every
  generated labeller, plus a `target` labeller (`%n` / `Target %n`, anchor
  `target-%n`) and a `reference` labeller (`%target` / `see %target`,
  anchor `ref-%target_h`) bound in `DocumentContext`;
- the generated tree, un-faulted, with four elements appended to the
  document root: a `reference` whose target is a later `target` element
  (forward and resolving: a label and an anchor, no error), a `reference`
  with no target (a `%target` template on an element without a target), and
  a `reference` naming an unknown target id (`ghost`) — the two errors of
  `vectors/expected/label-report.json`.

The case directory's profile.yaml and tree.json are checked against the
seed's regenerated case, so a mismatched seed or generator flag is refused
rather than silently comparing a different profile. Python 3 stdlib only.
"""

from __future__ import annotations

import argparse
import copy
import json
import random
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import gen_fuzz_case  # noqa: E402  (the seeded case generator of tools/fuzz.sh)

# The target and reference elements of the report case, appended to the
# generated tree's document root (whose generated ids are `e1`..`eN`, so
# these ids never collide).
TARGET_ELEMENT_ID = "tgt1"
REFERENCE_OK_ID = "ref_ok"
REFERENCE_NO_TARGET_ID = "ref_no_target"
REFERENCE_DANGLING_ID = "ref_dangling"
REFERENCE_DANGLING_TARGET = "ghost"
# The dangling target of a faulted tree: the first candidate not used by
# any element of the tree (`ghost`, else `ghost-x`, ...).
FAULT_DANGLING_TARGET = "ghost"

# The seed multiplier of the fault shuffle: a stream of its own, so the
# faults of a seed do not depend on the generator's draws.
FAULT_SEED_MULTIPLIER = 2654435761


class FaultCaseError(Exception):
    """A case directory does not match the seed it is asked to be."""


def preorder(root):
    """The tree's elements in depth-first pre-order (document order)."""
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.get("children") or []))


def inject_document_faults(document: dict, seed: int) -> dict:
    """The generated tree document with the deterministic document faults
    (see the module docstring): duplicate id, missing ids, a self target,
    a dangling target, and a valid target that must report nothing."""
    out = copy.deepcopy(document)
    nodes = list(preorder(out["root"]))
    rng = random.Random(seed * FAULT_SEED_MULTIPLIER + 17)
    pool = list(nodes)
    rng.shuffle(pool)

    ids = {node["id"] for node in nodes
           if isinstance(node.get("id"), str) and node["id"]}
    unknown = FAULT_DANGLING_TARGET
    while unknown in ids:
        unknown = f"{unknown}-x"

    position = {id(node): index for index, node in enumerate(nodes)}
    used = set()

    def free(predicate=lambda node: True):
        """The first unused element of the shuffled pool matching predicate."""
        for node in pool:
            if id(node) in used or not predicate(node):
                continue
            return node
        return None

    def existing_ids():
        return [node for node in nodes
                if isinstance(node.get("id"), str) and node["id"]]

    # 1. duplicate_element_id: the second element of the pair takes the
    #    first's id, so the pair shares a non-empty id.
    if len(pool) >= 2:
        source, duplicate = pool[0], pool[1]
        duplicate["id"] = source["id"]
        used.update({id(source), id(duplicate)})
    else:
        duplicate = pool[0]
        used.add(id(duplicate))

    # 2. missing_element_id: both forms — an absent `id` key and an empty
    #    id — while elements remain outside the duplicate pair (the form
    #    order alternates with the seed; a one-element remainder takes
    #    one form).
    forms = ("absent", "empty") if rng.random() < 0.5 else ("empty", "absent")
    for form in forms:
        node = free()
        if node is None:
            break
        if form == "absent":
            node.pop("id", None)
        else:
            node["id"] = ""
        used.add(id(node))

    # 3. self_target: an element with an id targets itself. With every
    #    element already carrying a fault the duplicate occurrence is the
    #    compound finding of vectors/documents/document-lint-tree.json.
    node = free()
    if node is None:
        node = duplicate
    node["target"] = node["id"]
    used.add(id(node))

    # 4. A valid target: an element points at an existing element id,
    #    preferring a forward reference (a later element) and never its
    #    own id. Nothing may be reported for it.
    def pick_valid_target(targeter):
        own = targeter.get("id") if isinstance(targeter.get("id"), str) else None
        choices = [node for node in existing_ids() if node["id"] != own]
        later = [node for node in choices
                 if position[id(node)] > position[id(targeter)]]
        return (later or choices or [None])[0]

    node = free()
    if node is not None:
        target = pick_valid_target(node)
        if target is not None:
            node["target"] = target["id"]
            used.add(id(node))
    else:
        # Every element carries a fault already: an element without a
        # target (a missing-id element first — it has no id of its own)
        # takes it.
        targeter = None
        for candidate in pool:
            if "target" in candidate:
                continue
            if not candidate.get("id") and pick_valid_target(candidate):
                targeter = candidate
                break
        if targeter is None:
            for candidate in pool:
                if "target" not in candidate and pick_valid_target(candidate):
                    targeter = candidate
                    break
        if targeter is not None:
            targeter["target"] = pick_valid_target(targeter)["id"]
            used.add(id(targeter))

    # 5. dangling_target: an element targets an id no element carries.
    node = free(lambda candidate: "target" not in candidate)
    if node is None:
        for candidate in pool:
            if "target" not in candidate:
                node = candidate
                break
    if node is not None:
        node["target"] = unknown

    return out


def _target_profile_instances(case) -> list:
    """The generated case's instances with anchors on every labeller and
    the target/reference labellers of the %target report case."""
    instances = copy.deepcopy(case.instances)
    for instance in instances:
        if instance["type"] == "Labeller":
            element_type = instance["properties"]["type"]
            instance["properties"]["anchor"] = f"{element_type}-%n"
    instances.extend([
        {"name": "FuzzTargetTemplate_local", "type": "LabelTemplate",
         "properties": {
             "pattern": "%n",
             "definition": "The target element's label value (fuzz report)",
         }},
        {"name": "FuzzTargetTemplate_global", "type": "LabelTemplate",
         "properties": {
             "pattern": "Target %n",
             "definition": "The target element's reference form (fuzz report)",
         }},
        {"name": "FuzzReferenceTemplate_local", "type": "LabelTemplate",
         "properties": {
             "pattern": "%target",
             "definition": "A reference renders its target's reference form "
                           "(fuzz report)",
         }},
        {"name": "FuzzReferenceTemplate_global", "type": "LabelTemplate",
         "properties": {
             "pattern": "see %target",
             "definition": "A reference's reference form names its target "
                           "(fuzz report)",
         }},
        {"name": "FuzzTargetLabeller", "type": "Labeller",
         "properties": {
             "id": "target_labeller",
             "type": "target",
             "context": {"ref": "DocumentContext"},
             "sequence": {"ref": "DecimalNumericSequence"},
             "template": {"ref": "FuzzTargetTemplate_local"},
             "global_template": {"ref": "FuzzTargetTemplate_global"},
             "anchor": "target-%n",
             "definition": "The report case's reference target (fuzz)",
         }},
        {"name": "FuzzReferenceLabeller", "type": "Labeller",
         "properties": {
             "id": "reference_labeller",
             "type": "reference",
             "context": {"ref": "DocumentContext"},
             "sequence": {"ref": "DecimalNumericSequence"},
             "template": {"ref": "FuzzReferenceTemplate_local"},
             "global_template": {"ref": "FuzzReferenceTemplate_global"},
             "anchor": "ref-%target_h",
             "definition": "A %target reference: renders the target's "
                           "reference form and anchors from its hierarchical "
                           "path (fuzz)",
         }},
    ])
    style = next(instance for instance in instances
                 if instance["type"] == "LabelStyle")
    properties = style["properties"]
    properties["labellers"].extend(["id:target_labeller",
                                    "id:reference_labeller"])
    properties["templates"].extend({"ref": name} for name in (
        "FuzzTargetTemplate_local",
        "FuzzTargetTemplate_global",
        "FuzzReferenceTemplate_local",
        "FuzzReferenceTemplate_global",
    ))
    if not any(sequence.get("ref") == "DecimalNumericSequence"
               for sequence in properties["sequences"]):
        properties["sequences"].append({"ref": "DecimalNumericSequence"})
    return instances


def _target_tree_document(case, tree_document: dict) -> dict:
    """The generated (un-faulted) tree document with the %target report
    case's target and reference elements appended to the document root."""
    document = copy.deepcopy(tree_document)
    document["name"] = f"fuzz-label-report-tree-{case.seed}"
    document["description"] = (
        f"The label-report fuzz case {case.seed}: the seeded tree, "
        "un-faulted, under a profile with %target placeholders and anchors — "
        "a target element, a forward reference that resolves, a reference "
        "with no target and one naming an unknown target id."
    )
    root = document["root"]
    root.setdefault("children", []).extend([
        {"type": "reference", "id": REFERENCE_OK_ID,
         "target": TARGET_ELEMENT_ID},
        {"type": "target", "id": TARGET_ELEMENT_ID},
        {"type": "reference", "id": REFERENCE_NO_TARGET_ID},
        {"type": "reference", "id": REFERENCE_DANGLING_ID,
         "target": REFERENCE_DANGLING_TARGET},
    ])
    return document


def write_faults(tree_path, out_path, seed: int) -> dict:
    """Write the faulted copy of the tree document at `tree_path`."""
    document = json.loads(Path(tree_path).read_text(encoding="utf-8"))
    faulted = inject_document_faults(document, seed)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(faulted, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    return faulted


def write_report_case(case_dir, seed: int, explicit_numbers: bool = False,
                      amended_sequences: bool = False,
                      catalog_messages: bool = False) -> None:
    """Write profile-target.yaml and tree-target.json into `case_dir`."""
    case_dir = Path(case_dir)
    profile_text = (case_dir / "profile.yaml").read_text(encoding="utf-8")
    tree_text = (case_dir / "tree.json").read_text(encoding="utf-8")
    case = gen_fuzz_case.Case(seed, explicit_numbers, amended_sequences,
                              catalog_messages).build()
    if gen_fuzz_case.to_yaml(case.profile_document()) != profile_text:
        raise FaultCaseError(
            f"{case_dir / 'profile.yaml'} is not the seed {seed} profile: "
            "regenerate the case with the seed and the same generator flags")
    if json.dumps(case.tree_document(), indent=2, ensure_ascii=False) + "\n" \
            != tree_text:
        raise FaultCaseError(
            f"{case_dir / 'tree.json'} is not the seed {seed} tree: "
            "regenerate the case with the seed and the same generator flags")
    profile = {"schema": "mn112/1",
               "instances": _target_profile_instances(case)}
    (case_dir / "profile-target.yaml").write_text(
        gen_fuzz_case.to_yaml(profile), encoding="utf-8")
    (case_dir / "tree-target.json").write_text(
        json.dumps(_target_tree_document(case, json.loads(tree_text)),
                   indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic fault injection and %target report cases "
                    "for tools/fuzz.sh.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    faults = subparsers.add_parser(
        "faults", help="write the faulted copy of a generated tree document")
    faults.add_argument("tree", help="the generated tree.json")
    faults.add_argument("out", help="where to write the faulted tree")
    faults.add_argument("--seed", type=int, required=True, help="the case seed")
    report = subparsers.add_parser(
        "report", help="write the %%target report case into a case directory")
    report.add_argument("case_dir",
                        help="the generated case directory (profile.yaml, "
                             "tree.json)")
    report.add_argument("--seed", type=int, required=True, help="the case seed")
    report.add_argument("--explicit-numbers", action="store_true")
    report.add_argument("--amended-sequences", action="store_true")
    report.add_argument("--catalog-messages", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "faults":
        write_faults(args.tree, args.out, args.seed)
        print(f"seed {args.seed}: faulted tree written to {args.out}")
        return 0
    try:
        write_report_case(args.case_dir, args.seed, args.explicit_numbers,
                          args.amended_sequences, args.catalog_messages)
    except FaultCaseError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"seed {args.seed}: target report case written to {args.case_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
