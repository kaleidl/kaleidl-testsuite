#!/usr/bin/env python3
"""One seeded flavor-corpus differential fuzz case for the kaleidl fleet.

    python3 tools/gen_flavor_fuzz_case.py SEED OUTDIR [--explicit-numbers]

Writes `OUTDIR/profile.yaml` (the YAML realization of the seed's
Metanorma flavor profile, copied byte-for-byte from
`vectors/profiles/<flavor>_label_style.yaml`), `OUTDIR/profile.lml` (the
LML SSOT of the same profile), `OUTDIR/flavor.txt` (the flavor id and
its vendored profile path), and `OUTDIR/tree.json` (a content tree
document) — ONE case, derived from SEED alone
(kaleidl/kaleidl-testsuite#134).

The flavor id is a pure function of the seed: seed N draws flavor
`(N - 1) % 36` of the 36 Metanorma flavor profiles of `docs/flavors.md`
(the same order as `tools/contract_matrix.py`'s `FLAVORS` table and
`data/flavors.json`), so a sweep of 36 consecutive seeds exercises every
flavor exactly once. The profile files are named by the flavor's
underscore stem (`vectors/profiles/iala_guideline_label_style.*`); the
canonical flavor id — the hyphenated form of `docs/flavors.md` and
`data/flavors.json` (`iala-guideline`, `oiml-cs`) — is what
`flavor.txt`, the case name and the generator summary report.

The generator reads the chosen profile's LML realization (the SSOT) to
learn the profile's real declarations — its `LabelContext` instances and
their parents, its `Labeller` instances (`type`, `context`, `parent`,
`template`) and the `LabelTemplate` conditions — and builds the tree
over them:

- the context tree is the profile's: `DocumentContext` on the
  document, `ClauseContext` on body clauses, `SubclauseContext` on
  subclauses, `AnnexContext` on annexes, `AnnexClauseContext` on annex
  clauses, `ListContext` on lists, and `TableContext` on tables when
  the profile declares it (the PLATEAU table example labeller) — a
  context name the profile does not declare is never written;
- an element type the profile does not declare, or that no labeller in
  the element's declared-context chain labels, is never emitted, so
  every generated document is valid for the profile;
- the grammar draws from the profile's actual element types: clauses,
  subclauses, annexes with annex clauses and annex subclauses, notes
  and examples in single-element and repeated groups (the
  `element_count_gt` conditional template pair), figures with
  subfigures, tables (with TableContext examples where the profile
  binds one), formulas and lists (unordered items and the four nested
  ordered levels where the profile declares them).

Determinism is the contract: stdlib only, randomness exclusively
through `random.Random(SEED)`, no clock, no environment, no
hash-order dependence. The same seed writes byte-identical files on
every platform and Python version, which is what makes a failure
reproducible from its seed alone (`tools/fuzz.sh --flavors` saves the
case under `fuzz-failures/<seed>/` for exactly that).

`--explicit-numbers` adds the explicit `number` stress (~15% of body
clauses carry one), like `tools/gen_fuzz_case.py --explicit-numbers`.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

SUITE_DIR = Path(__file__).resolve().parents[1]
PROFILES_DIR = SUITE_DIR / "vectors" / "profiles"

# The 36 Metanorma flavor profiles (docs/flavors.md), ordered by flavor
# id — the same order as tools/contract_matrix.py's FLAVORS table.
FLAVORS = (
    "bipm",
    "bsh",
    "bsi",
    "cc",
    "cie",
    "csa",
    "dsa",
    "elf",
    "enosema",
    "evs",
    "gb",
    "generic",
    "iala",
    "iala_guideline",
    "iala_standard",
    "icc",
    "iec",
    "ieee",
    "ietf",
    "iho",
    "iso",
    "itu",
    "jcgm",
    "jis",
    "m3aawg",
    "mbxif",
    "nist",
    "ogc",
    "oiml",
    "oiml_cs",
    "pdfa",
    "plateau",
    "ribose",
    "swf",
    "un",
    "wmo",
)

# Explicit numbers, the same stress pool as tools/gen_fuzz_case.py.
EXPLICIT_NUMBERS = ("0", "5", "3bis", "12", "2a")

# The element role -> the profile LabelContext instance the canonical
# flavor probe trees declare on it. Only applied when the chosen profile
# declares that context instance: no context the profile lacks is ever
# written into a tree, and an element without one inherits its
# ancestor's declared context, exactly as the probe trees do.
ROLE_CONTEXT = {
    "document": "DocumentContext",
    "clause": "ClauseContext",
    "subclause": "SubclauseContext",
    "annex": "AnnexContext",
    "annex_clause": "AnnexClauseContext",
    "list": "ListContext",
}
# The table context of the PLATEAU flavor: tables that declare it carry
# the profile's TableContext-bound example labeller.
TABLE_CONTEXT = "TableContext"

# The branching draws: 0 to 3 children, weighted toward a full tree.
SUBCLAUSE_COUNTS = (1, 2, 2, 3)
NESTED_SUBCLAUSE_COUNTS = (0, 1, 1, 2)
NOTE_COUNTS = (1, 1, 2, 2, 3)
ANNEX_CLAUSE_COUNTS = (1, 1, 2)
SUBFEATURE_COUNTS = (1, 1, 2)
ORDERED_ITEM_COUNTS = (1, 1, 2, 2, 3)
UNORDERED_ITEM_COUNTS = (0, 1, 1, 2)
MAX_ELEMENTS = 120
# The subclause nesting draw: 1 to 3 levels below a clause, weighted to 2.
MAX_SUBCLAUSE_DEPTHS = (1, 2, 2, 3)

INSTANCE_BLOCK = re.compile(
    r"^instance\s+([A-Za-z_][A-Za-z0-9_]*)\s*<\s*([A-Za-z_][A-Za-z0-9_]*)"
    r"\s*\{(.*?)^\}",
    re.S | re.M,
)


def _field(body: str, key: str) -> str | None:
    match = re.search(r"^\s*" + re.escape(key) + r"\s*=\s*(.+)$", body, re.M)
    return match.group(1).strip() if match else None


def _unquote(token: str | None) -> str | None:
    if token is None:
        return None
    token = token.strip()
    if len(token) >= 2 and token[0] == '"' and token[-1] == '"':
        return token[1:-1]
    return token


def _reference(token: str | None) -> str | None:
    """A reference property: `Name`, `ref:(Name)` or the quoted form."""
    token = _unquote(token)
    if token is None:
        return None
    match = re.fullmatch(r"ref:\(\s*([^)\s]+)\s*\)", token)
    return match.group(1) if match else token


def _reference_list(token: str | None) -> tuple[str, ...]:
    """A `template = X` or `template = [X, Y]` property as a tuple of names."""
    token = (token or "").strip()
    if token.startswith("[") and token.endswith("]"):
        token = token[1:-1]
    return tuple(
        name for name in (_unquote(part.strip()) for part in token.split(",")) if name
    )


class Profile:
    """The declarations of one vendored Metanorma flavor profile."""

    def __init__(self, flavor: str, lml_text: str):
        self.flavor = flavor
        self.contexts: dict[str, str | None] = {}
        self.templates: dict[str, dict] = {}
        self.labellers: dict[tuple[str, str], dict] = {}
        self._parse(lml_text)
        self.types = tuple(sorted({element_type for _, element_type in self.labellers}))

    def _parse(self, text: str) -> None:
        raw_labellers: list[dict] = []
        for name, kind, body in INSTANCE_BLOCK.findall(text):
            if kind == "LabelStyle":
                continue
            if kind == "LabelContext":
                parent = _reference(_field(body, "parent"))
                self.contexts[name] = parent
            elif kind == "LabelTemplate":
                pattern = _field(body, "pattern")
                self.templates[name] = {
                    "pattern": _unquote(pattern),
                    "conditional": re.search(r"^\s*condition\s*=", body, re.M)
                    is not None,
                }
            elif kind == "Labeller":
                template_refs = _reference_list(_field(body, "template"))
                global_refs = _reference_list(_field(body, "global_template"))
                raw_labellers.append(
                    {
                        "name": name,
                        "id": _unquote(_field(body, "id")),
                        "type": _unquote(_field(body, "type")),
                        "context": _reference(_field(body, "context")),
                        "parent": _reference(_field(body, "parent")),
                        "templates": template_refs + global_refs,
                    }
                )
        for labeller in raw_labellers:
            context = labeller["context"]
            element_type = labeller["type"]
            if not context or context not in self.contexts:
                raise ValueError(
                    f"{self.flavor}: labeller {labeller['name']} references "
                    f"undeclared context {context!r}"
                )
            if not element_type:
                raise ValueError(
                    f"{self.flavor}: labeller {labeller['name']} declares no type"
                )
            key = (context, element_type)
            if key in self.labellers:
                raise ValueError(
                    f"{self.flavor}: two labellers bind {key!r}: "
                    f"{self.labellers[key]['name']} and {labeller['name']}"
                )
            labeller["conditional"] = any(
                self.templates.get(ref, {}).get("conditional", False)
                for ref in labeller["templates"]
            )
            self.labellers[key] = labeller

    def root_context(self) -> str | None:
        if "DocumentContext" in self.contexts:
            return "DocumentContext"
        roots = sorted(name for name, parent in self.contexts.items() if parent is None)
        return roots[0] if roots else None

    def labelable(self, chain: list[str] | tuple[str, ...], element_type: str) -> bool:
        """True when a labeller for `element_type` is bound to at least one
        context of the declared-context chain (nearest first) — the engine's
        own-label resolution: the element's own declared context, then its
        ancestor elements' declared contexts."""
        return any((context, element_type) in self.labellers for context in chain)


class Case:
    """One flavor-corpus fuzz case, built from a single seeded generator."""

    def __init__(self, seed: int, explicit_numbers: bool = False):
        self.seed = seed
        self.explicit_numbers = explicit_numbers
        self.rng = random.Random(seed)
        self.flavor = FLAVORS[(seed - 1) % len(FLAVORS)]
        # The canonical flavor id (docs/flavors.md, data/flavors.json):
        # the profile stem with `-` for `_`.
        self.flavor_id = self.flavor.replace("_", "-")
        self.lml_path = PROFILES_DIR / f"{self.flavor}_label_style.lml"
        self.yaml_path = PROFILES_DIR / f"{self.flavor}_label_style.yaml"
        if not self.lml_path.is_file() or not self.yaml_path.is_file():
            raise ValueError(
                f"missing flavor profile files for {self.flavor}: "
                f"{self.lml_path.name} / {self.yaml_path.name}"
            )
        self.profile = Profile(self.flavor, self.lml_path.read_text(encoding="utf-8"))
        self.root_context = self.profile.root_context()
        self.ids = 0
        self.budget = MAX_ELEMENTS
        self.max_depth = self.rng.choice(MAX_SUBCLAUSE_DEPTHS)

    # -- node helpers --------------------------------------------------------

    def fresh_id(self) -> str:
        self.ids += 1
        return f"e{self.ids}"

    def fresh_node(self, element_type: str) -> dict:
        return {"type": element_type, "id": self.fresh_id()}

    def make(self, element_type: str, context: str | None = None,
             number: str | None = None) -> dict:
        if self.budget <= 0:
            raise AssertionError(f"seed {self.seed}: element budget exhausted")
        self.budget -= 1
        node = {"type": element_type, "id": self.fresh_id()}
        if context:
            node["context"] = context
        if number is not None:
            node["number"] = number
        return node

    def context_for(self, role: str) -> str | None:
        name = ROLE_CONTEXT.get(role)
        return name if name in self.profile.contexts else None

    def labelable(self, chain, element_type: str) -> bool:
        return self.profile.labelable(chain, element_type)

    # -- element blocks ------------------------------------------------------

    def group(self, element_type: str, count: int) -> list[dict]:
        out = []
        for _ in range(count):
            if self.budget <= 0:
                break
            out.append(self.make(element_type))
        return out

    def figure(self, chain) -> dict:
        node = self.make("figure")
        if self.labelable(chain, "subfigure") and self.rng.random() < 0.6:
            kids = []
            for _ in range(self.rng.choice((1, 1, 2, 2, 3))):
                if self.budget <= 0:
                    break
                kids.append(self.make("subfigure"))
            if kids:
                node["children"] = kids
        return node

    def table(self, chain) -> dict:
        node = self.make("table")
        if (
            TABLE_CONTEXT in self.profile.contexts
            and self.labelable([TABLE_CONTEXT] + list(chain), "example")
            and self.rng.random() < 0.75
        ):
            node["context"] = TABLE_CONTEXT
            table_chain = [TABLE_CONTEXT] + list(chain)
            if self.labelable(table_chain, "example") and self.rng.random() < 0.85:
                kids = self.group("example", self.rng.choice(NOTE_COUNTS))
                if kids:
                    node["children"] = kids
        return node

    def ordered_item(self, chain, level: int) -> dict:
        node = self.make(f"list_item_ordered_level{level}")
        next_level = level + 1
        if (
            next_level <= 4
            and self.budget > 0
            and self.labelable(chain, f"list_item_ordered_level{next_level}")
            and self.rng.random() < 0.55
        ):
            kids = []
            for _ in range(self.rng.choice((1, 1, 2, 2))):
                if self.budget <= 0:
                    break
                kids.append(self.ordered_item(chain, next_level))
            if kids:
                node["children"] = kids
        return node

    def list_block(self, chain) -> dict:
        context = self.context_for("list")
        node = self.make("list", context)
        list_chain = ([context] if context else []) + list(chain)
        kids = []
        if self.labelable(list_chain, "list_item_unordered"):
            for _ in range(self.rng.choice(UNORDERED_ITEM_COUNTS)):
                if self.budget <= 0:
                    break
                kids.append(self.make("list_item_unordered"))
        if self.labelable(list_chain, "list_item_ordered_level1"):
            for _ in range(self.rng.choice(ORDERED_ITEM_COUNTS)):
                if self.budget <= 0:
                    break
                kids.append(self.ordered_item(list_chain, 1))
        if kids:
            node["children"] = kids
        return node

    def add_extras(self, blocks: list, chain) -> None:
        """The figure / table / formula / list blocks a clause-shaped
        parent may carry, gated on the profile's labellers in its chain."""
        if self.budget <= 0:
            return
        if self.labelable(chain, "figure") and self.rng.random() < 0.6:
            figures = []
            for _ in range(self.rng.choice(SUBFEATURE_COUNTS)):
                if self.budget <= 0:
                    break
                figures.append(self.figure(chain))
            if figures:
                blocks.append(figures)
        if self.labelable(chain, "table") and self.rng.random() < 0.55:
            tables = []
            for _ in range(self.rng.choice(SUBFEATURE_COUNTS)):
                if self.budget <= 0:
                    break
                tables.append(self.table(chain))
            if tables:
                blocks.append(tables)
        if self.labelable(chain, "formula") and self.rng.random() < 0.45:
            formulas = []
            for _ in range(self.rng.choice(SUBFEATURE_COUNTS)):
                if self.budget <= 0:
                    break
                formulas.append(self.make("formula"))
            if formulas:
                blocks.append(formulas)
        if self.labelable(chain, "list") and self.rng.random() < 0.55:
            lists = []
            for _ in range(self.rng.choice(SUBFEATURE_COUNTS)):
                if self.budget <= 0:
                    break
                lists.append(self.list_block(chain))
            if lists:
                blocks.append(lists)

    def subclause(self, chain, depth: int, annex: bool = False) -> dict:
        # An annex subclause declares no context of its own: it inherits
        # AnnexClauseContext from its annex clause, as the probe trees do.
        context = None if annex else self.context_for("subclause")
        node = self.make("subclause", context)
        chain = ([context] if context else []) + list(chain)
        blocks = []
        if (
            depth < self.max_depth
            and self.budget > 0
            and self.labelable(chain, "subclause")
        ):
            nested = []
            for _ in range(self.rng.choice(NESTED_SUBCLAUSE_COUNTS)):
                if self.budget <= 0:
                    break
                nested.append(self.subclause(chain, depth + 1))
            if nested:
                blocks.append(nested)
        for kind in ("note", "example"):
            if not self.labelable(chain, kind):
                continue
            chance = 0.75 if kind == "note" else 0.6
            if self.rng.random() < chance:
                group = self.group(kind, self.rng.choice(NOTE_COUNTS))
                if group:
                    blocks.append(group)
        self.add_extras(blocks, chain)
        self.rng.shuffle(blocks)
        kids = [node_ for block in blocks for node_ in block]
        if kids:
            node["children"] = kids
        return node

    def clause(self, chain) -> dict:
        context = self.context_for("clause")
        number = None
        if self.explicit_numbers and self.rng.random() < 0.15:
            number = self.rng.choice(EXPLICIT_NUMBERS)
        node = self.make("clause", context, number)
        chain = ([context] if context else []) + list(chain)
        blocks = []
        if self.budget > 0 and self.labelable(chain, "subclause"):
            subs = []
            for _ in range(self.rng.choice(SUBCLAUSE_COUNTS)):
                if self.budget <= 0:
                    break
                subs.append(self.subclause(chain, 1))
            if subs:
                blocks.append(subs)
        for kind in ("note", "example"):
            if not self.labelable(chain, kind):
                continue
            chance = 0.8 if kind == "note" else 0.65
            if self.rng.random() < chance:
                group = self.group(kind, self.rng.choice(NOTE_COUNTS))
                if group:
                    blocks.append(group)
        self.add_extras(blocks, chain)
        self.rng.shuffle(blocks)
        kids = [node_ for block in blocks for node_ in block]
        if kids:
            node["children"] = kids
        return node

    def annex_clause(self, chain) -> dict:
        context = self.context_for("annex_clause")
        node = self.make("clause", context)
        chain = ([context] if context else []) + list(chain)
        blocks = []
        if self.budget > 0 and self.labelable(chain, "subclause"):
            subs = []
            for _ in range(self.rng.choice(ANNEX_CLAUSE_COUNTS)):
                if self.budget <= 0:
                    break
                subs.append(self.subclause(chain, self.max_depth, annex=True))
            if subs:
                blocks.append(subs)
        for kind in ("note", "example"):
            if not self.labelable(chain, kind):
                continue
            chance = 0.85 if kind == "note" else 0.7
            if self.rng.random() < chance:
                group = self.group(kind, self.rng.choice(NOTE_COUNTS))
                if group:
                    blocks.append(group)
        if self.rng.random() < 0.4:
            self.add_extras(blocks, chain)
        self.rng.shuffle(blocks)
        kids = [node_ for block in blocks for node_ in block]
        if kids:
            node["children"] = kids
        return node

    def annex(self, chain) -> dict:
        context = self.context_for("annex")
        node = self.make("annex", context)
        chain = ([context] if context else []) + list(chain)
        blocks = []
        if self.budget > 0 and self.labelable(chain, "clause"):
            clauses = []
            for _ in range(self.rng.choice(ANNEX_CLAUSE_COUNTS)):
                if self.budget <= 0:
                    break
                clauses.append(self.annex_clause(chain))
            if clauses:
                blocks.append(clauses)
        self.add_extras(blocks, chain)
        self.rng.shuffle(blocks)
        kids = [node_ for block in blocks for node_ in block]
        if kids:
            node["children"] = kids
        return node

    # -- the tree ------------------------------------------------------------

    def walk(self, node: dict, parent_chain: list[str]):
        context = node.get("context")
        chain = ([context] if context else []) + parent_chain
        yield node, chain
        for child in node.get("children", []):
            yield from self.walk(child, chain)

    def spend(self, share: int, build) -> dict:
        """Build one top-level block within its share of the remaining
        element budget, so the blocks after it keep their own share and no
        clause or annex starves the rest of the document."""
        outer = self.budget
        self.budget = min(outer, share)
        if self.budget <= 0:
            raise AssertionError(f"seed {self.seed}: no budget for a top-level block")
        node = build()
        used = min(outer, share) - self.budget
        self.budget = outer - used
        return node

    def build_tree(self) -> dict:
        root_context = self.root_context
        root_chain = [root_context] if root_context else []
        root = self.make("document", root_context)
        n_clauses = self.rng.choice((1, 2, 2, 3))
        n_annexes = self.rng.choice((1, 1, 2))
        while n_clauses + n_annexes > 4:
            if n_clauses > n_annexes:
                n_clauses -= 1
            else:
                n_annexes -= 1
        plan = ["clause"] * n_clauses + ["annex"] * n_annexes
        blocks = []
        for index, kind in enumerate(plan):
            remaining = self.budget
            blocks_left = len(plan) - index
            share = remaining // blocks_left
            builder = (
                (lambda: self.clause(root_chain))
                if kind == "clause"
                else (lambda: self.annex(root_chain))
            )
            blocks.append(self.spend(share, builder))
        root["children"] = blocks
        self.root = root
        self.ensure_group_counts()
        self.validate()
        return root

    def ensure_group_counts(self) -> None:
        """Guarantee the single-element and repeated groups the conditional
        template pair distinguishes: every tree carrying notes (and examples,
        where the profile declares the type) holds at least one parent with
        exactly one such child and one parent with at least two."""
        for kind in ("note", "example"):
            if kind not in self.profile.types:
                continue
            nodes = [
                node
                for node, chain in self.walk(self.root, [])
                if self.labelable(chain, kind)
            ]
            if not nodes:
                continue

            def count(node: dict) -> int:
                return sum(1 for c in node.get("children", []) if c.get("type") == kind)

            def add_children(node: dict, number: int) -> None:
                node.setdefault("children", []).extend(
                    self.fresh_node(kind) for _ in range(number)
                )

            def trim_to_one(node: dict) -> None:
                kept = []
                seen = 0
                for child in node.get("children", []):
                    if child.get("type") == kind:
                        seen += 1
                        if seen > 1:
                            continue
                    kept.append(child)
                node["children"] = kept

            single = next((node for node in nodes if count(node) == 1), None)
            multi = next((node for node in nodes if count(node) >= 2), None)
            if single is not None and multi is not None:
                continue
            if single is None and multi is None:
                single = nodes[0]
                add_children(single, 1)
                peer = next((node for node in nodes if node is not single), None)
                if peer is None:
                    add_children(single, 1)
                else:
                    add_children(peer, 2)
                continue
            if multi is None:
                # A single group exists; place the repeated group on another
                # host so both shapes stay in the tree.
                target = next((node for node in nodes if count(node) == 0), None)
                if target is None:
                    target = next((node for node in nodes if node is not single), single)
                    if target is single:
                        peer = next((node for node in nodes if node is not single), None)
                        if peer is not None:
                            target = peer
                add_children(target, max(0, 2 - count(target)))
                continue
            # A repeated group exists but no single one: make one host single,
            # keeping a repeated group on another host when there is one.
            multis = [node for node in nodes if count(node) >= 2]
            if len(multis) >= 2:
                trim_to_one(multis[-1])
                continue
            peer = next(
                (node for node in nodes if node is not multi and count(node) == 0),
                None,
            )
            if peer is not None:
                add_children(peer, 1)
                continue
            trim_to_one(multi)
            peer = next((node for node in nodes if node is not multi), None)
            if peer is not None:
                add_children(peer, 2)

    def validate(self) -> None:
        """The generator's own contract: unique ids, profile-declared
        contexts only, and every element labelable in its declared-context
        chain (so every generated document is valid for the profile)."""
        seen: set[str] = set()
        for node, chain in self.walk(self.root, []):
            element_id = node.get("id")
            if not isinstance(element_id, str) or not element_id:
                raise AssertionError(f"seed {self.seed}: node without id")
            if element_id in seen:
                raise AssertionError(f"seed {self.seed}: duplicate id {element_id}")
            seen.add(element_id)
            element_type = node.get("type")
            if not isinstance(element_type, str) or not element_type:
                raise AssertionError(f"seed {self.seed}: node {element_id} without type")
            context = node.get("context")
            if context is not None and context not in self.profile.contexts:
                raise AssertionError(
                    f"seed {self.seed}: context {context!r} is not declared by "
                    f"the {self.flavor} profile"
                )
            if element_type != "document" and not self.labelable(chain, element_type):
                raise AssertionError(
                    f"seed {self.seed}: {element_type} under {chain!r} has no "
                    f"labeller in the {self.flavor} profile"
                )

    def build(self) -> "Case":
        self.root = self.build_tree()
        return self

    # -- the case ------------------------------------------------------------

    def tree_document(self) -> dict:
        return {
            "name": f"flavor-fuzz-{self.flavor_id}-{self.seed}",
            "description": f"The seeded flavor-corpus fuzz case {self.seed}: "
            f"a random content tree over the {self.flavor_id} Metanorma "
            "flavor profile.",
            "root": self.root,
        }

    def element_count(self) -> int:
        total = 0
        stack = [self.root]
        while stack:
            node = stack.pop()
            total += 1
            stack.extend(node.get("children", []))
        return total


def write_case(seed: int, outdir, explicit_numbers: bool = False) -> Case:
    case = Case(seed, explicit_numbers).build()
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "profile.yaml").write_bytes(case.yaml_path.read_bytes())
    (outdir / "profile.lml").write_bytes(case.lml_path.read_bytes())
    (outdir / "flavor.txt").write_text(
        f"flavor: {case.flavor_id}\n"
        f"profile: vectors/profiles/{case.flavor}_label_style.lml\n",
        encoding="utf-8",
    )
    (outdir / "tree.json").write_text(
        json.dumps(case.tree_document(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return case


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Generate one seeded flavor-corpus differential fuzz case."
    )
    parser.add_argument("seed", type=int, help="the case seed")
    parser.add_argument(
        "outdir",
        help="where to write profile.yaml, profile.lml, flavor.txt and tree.json",
    )
    parser.add_argument(
        "--explicit-numbers",
        action="store_true",
        help="add explicit element numbers to the trees",
    )
    args = parser.parse_args(argv)
    case = write_case(args.seed, args.outdir, args.explicit_numbers)
    print(
        f"seed {args.seed}: flavor {case.flavor_id} "
        f"({len(case.profile.labellers)} labellers), "
        f"{case.element_count()} elements"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
