#!/usr/bin/env python3
"""One seeded differential fuzz case for the kaleidl fleet.

    python3 tools/gen_fuzz_case.py SEED OUTDIR \
      [--explicit-numbers] [--amended-sequences] [--catalog-messages]

Writes `OUTDIR/profile.yaml` (an mn112/1 label style, YAML realization)
and `OUTDIR/tree.json` (a content tree document) — ONE case, derived
from SEED alone. Both files are schema-valid against `schemas/` and
shaped to be stressful: a context tree whose labellers bind at more
than one level, counter-restarting carriers, `%pn` chains, a
conditional note template pair, and — one labeller in three — a custom
sequence instance with a non-default `initial_value`/`increment`
(sometimes a `cycle_length`), two in five of them a
`CharacterSequence` declaration whose short character list exercises
one of the four expanding rules. The element-type to labeller bindings,
the template shapes and the tree grammar all vary per seed, so the case
space is far wider than the hand-written vector corpus.

Determinism is the contract: stdlib only, randomness exclusively
through `random.Random(SEED)`, no clock, no environment, no
hash-order dependence. The same seed writes byte-identical files on
every platform and Python version, which is what makes a failure
reproducible from its seed alone (`tools/fuzz.sh` saves the case under
`fuzz-failures/<seed>/` for exactly that).

`--explicit-numbers` adds the explicit `number` stress (~15% of
clauses carry one). It is opt-in because the pure-Ruby reference gem
(0.1.8, the frozen original implementation) does not implement
explicit element numbers — see `tools/fuzz.sh` for how that gap is
reported rather than hidden.

`--amended-sequences` draws the labellers' sequences from all
thirty-four MN 112 built-in default sequences — the published spec's
fifteen, the fifteen of its sequences amendment (metanorma/docs#16, the
enclosed numeral sequences, and #17, the extended built-in numeral
systems) and the four national-tradition character sequences (the
Japanese iroha and gojuon orderings, the Korean Hangul jamo and the
Arabic abjad) — instead of the four formats the default pool names.
Case N draws the run of `BUILTIN_SEQUENCES` that starts at index
`N % 34`, so a sweep of thirty-four consecutive seeds exercises every
built-in; a custom sequence instance reaches an amended built-in
through `base_sequence`, because the profile schema's `format` enum
names the published formats alone.
It is opt-in for the same reason as `--explicit-numbers`: the reference
gem carries the published fifteen alone, and `tools/fuzz.sh` drops that
runtime for the whole run rather than per case.

`--catalog-messages` writes a third file, `OUTDIR/labels.json` — a host
label catalog for MN 112 "Label catalog messages" (metanorma/docs#12)
— and points every labeller template at it with `{message-id}` tokens.
A catalog value is a Fluent message pattern: `{ $n }`, `{ $pn }`,
`{ $parent }` and `{ $self }` are placeables the engine binds from the
labeller bindings, and `{ other-message }` references another message
of the catalog, so a designation reaches its term word through a chain
of references. Each role's assignment form, reference form and
lone-element form are separate messages, and which shape a seed draws
varies per seed: the designation STRUCTURE is language data, which is
the clause's whole point. Every message a catalog value references
exists in the catalog. The catalog declares its locale — the reserved
`_locale` entry, drawn per seed from five languages — and the generator
reaches five deliberate edge cases: an unknown variable (`{ $fuzz_missing }`,
bound by no engine — every runtime must render the literal `{$fuzz_missing}`),
on every seventh seed a cyclic reference pair reached through the clause
designation (every runtime must refuse the case alike), one term message
in twelve a six-message chain that renders against the nesting bound and
on every ninth seed a seven-message chain past the bound (refused by
every runtime alike), and — one term message in twelve — a plural
selector, whose variant arms resolve through the CLDR cardinal plural
category of `$n` under the catalog's locale.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

# ---- the fixed scaffolding of every case -----------------------------------

# The context tree: instance name -> parent instance name (None for the
# root). The labeller bindings below pick from these, so every case has
# the same context tree and a different wiring into it.
CONTEXT_PARENT = {
    "DocumentContext": None,
    "ClauseContext": "DocumentContext",
    "SubclauseContext": "ClauseContext",
    "AnnexContext": "DocumentContext",
    "AnnexClauseContext": "AnnexContext",
    "FigureContext": "DocumentContext",
    "TableContext": "DocumentContext",
}
CONTEXT_DEFINITION = {
    "DocumentContext": "Top-level document context (fuzz)",
    "ClauseContext": "Context for clauses within the main document (fuzz)",
    "SubclauseContext": "Context for subclauses within clauses (fuzz)",
    "AnnexContext": "Context for annexes within the document (fuzz)",
    "AnnexClauseContext": "Context for clauses within annexes (fuzz)",
    "FigureContext": "Context for figures (fuzz)",
    "TableContext": "Context for tables (fuzz)",
}

# The element types the tree grammar draws from.
ELEMENT_TYPES = (
    "clause",
    "subclause",
    "annex",
    "figure",
    "table",
    "note",
    "example",
    "list_item_ordered_level1",
)

# The tree grammar: the element types a parent of the given type may
# carry, weighted by repetition. `annex_clause` is a pseudo-type: it
# emits a `clause` element and tends to declare AnnexClauseContext, so
# the same element type labels differently in an annex (the MN 112 point
# of contexts). Empty tuples are leaves.
CHILD_GRAMMAR = {
    "document": ("clause", "clause", "clause", "annex", "annex"),
    "clause": ("subclause", "subclause", "figure", "table", "note", "note",
               "example", "list_item_ordered_level1", "clause"),
    "subclause": ("subclause", "figure", "table", "note", "example",
                  "list_item_ordered_level1"),
    "annex": ("annex_clause", "annex_clause", "annex_clause", "figure",
              "table", "note", "example"),
    "annex_clause": ("subclause", "subclause", "figure", "table", "note",
                     "example"),
    "figure": ("note", "example"),
    "table": ("note", "example"),
    "note": (),
    "example": (),
    "list_item_ordered_level1": ("note", "example",
                                 "list_item_ordered_level1"),
}

# Which element type declares which context, and how often. The three
# optional declarations are raised for a seed whose labellers bind them
# (see `declaration_rates`), so a binding is always exercised.
DECLARED_CONTEXT = {
    "document": "DocumentContext",
    "clause": "ClauseContext",
    "subclause": "SubclauseContext",
    "annex": "AnnexContext",
    "annex_clause": "AnnexClauseContext",
    "figure": "FigureContext",
    "table": "TableContext",
}
DECLARATION_RATE = {
    "document": 1.0,
    "clause": 0.6,
    "subclause": 0.15,
    "annex": 0.85,
    "annex_clause": 0.15,
    "figure": 0.15,
    "table": 0.15,
}
# Raised to this when a labeller of that element type binds the context.
BOUND_DECLARATION_RATE = 0.8

# Explicit numbers, and the custom-sequence knobs. `initial_value` 0 is
# refused by schemas/profile.schema.json (minimum 1: the engine clamps
# values below 1), so the smallest stress value is 1 — the default.
EXPLICIT_NUMBERS = ("0", "5", "3bis", "12", "2a")
INITIAL_VALUES = (1, 2, 5, 10)
INCREMENTS = (1, 2, 3)
CYCLE_LENGTHS = (2, 3)
# The character sequences a custom instance may declare: a short list
# (so deep trees meet positions past its end) over several scripts, and
# the four expanding rules (the fifth, `none`, is the refusal the
# sequence-exhausted error covers). The prefix/suffix rules carry a
# single-character `expansion_prefix`.
CHARACTER_LISTS = (
    ("а", "б", "в", "г"),
    ("α", "β", "γ"),
    ("א", "ב", "ג"),
    ("一", "二", "三", "四"),
    ("a", "b", "c"),
)
CHARACTER_RULES = ("repeat_label", "prepend_prefix", "double_character",
                   "append_suffix")
EXPANSION_PREFIXES = ("·", "*", "§")

# The contexts a labeller of each role may bind. A binding decides which
# carrier element restarts that role's counter, so the choice is the
# stress: a note counter restarts per clause, per subclause, or runs
# through the whole document.
ROLE_CONTEXTS = {
    "clause": ("DocumentContext", "ClauseContext"),
    "figure": ("DocumentContext", "ClauseContext", "FigureContext",
               "SubclauseContext", "AnnexContext"),
    "table": ("DocumentContext", "ClauseContext", "TableContext",
              "SubclauseContext", "AnnexContext"),
    "example": ("DocumentContext", "ClauseContext", "SubclauseContext",
                "AnnexContext", "AnnexClauseContext"),
    "list_item_ordered_level1": ("ClauseContext", "SubclauseContext",
                                 "DocumentContext"),
}

# Template shapes a labeller may draw from. `{key}` tokens go through
# the Fluent message catalogs — a second rendering path, separately
# implemented per runtime, so it is fuzzed too.
LOCAL_PATTERNS = {
    "clause": ("%n", "{clause} %n"),
    "subclause": ("%pn.%n",),
    "annex": ("Annex %n", "{annex} %n"),
    "annex_clause": ("%pn.%n",),
    "figure": ("Figure %n", "{figure} %n"),
    "table": ("Table %n", "{table} %n"),
    "note": ("NOTE", "NOTE %n"),
    "example": ("EXAMPLE", "EXAMPLE %n"),
    "list_item_ordered_level1": ("%n)", "%n"),
}
GLOBAL_PATTERNS = {
    "clause": ("Clause %n", "{clause} %n"),
    "subclause": ("%pn.%n", "Clause %pn.%n"),
    "annex": ("Annex %n", "{annex} %n"),
    "annex_clause": ("%pn.%n", "Clause %pn.%n"),
    "figure": ("Figure %n", "{figure} %n"),
    "table": ("Table %n", "{table} %n"),
    "note": ("NOTE", "%parent, NOTE"),
    "example": ("EXAMPLE", "%parent, EXAMPLE"),
    "list_item_ordered_level1": ("%n)", "Item %n"),
}

# ---- the label catalog (--catalog-messages) --------------------------------
# MN 112 "Label catalog messages" (metanorma/docs#12): a catalog value is a
# Fluent message pattern. `{ $n }`, `{ $pn }`, `{ $parent }` and
# `{ $self }` are placeables the engine binds from the labeller bindings
# (the value at this position, the parent labeller value, the rendered
# reference label of the parent context element, the element's own
# rendered assignment), and `{ message-id }` references another message
# of the catalog. Under --catalog-messages the case carries such a host
# catalog (labels.json) and every template references its messages by
# `{key}` token, so a designation's structure is language data.
#
# A role's messages, keyed `<role>`, `<role>_xref`, `<role>_lone` and
# `<role>_lone_xref` (the assignment form, the reference form, and the
# lone-element forms the conditional template pairs select between), plus
# `<role>_term` — the term word the designations above reach through a
# `{ message }` reference, as the clause's worked example does.
CATALOG_LOCAL_SHAPES = {
    "clause": ("{fuzz_term_clause} { $n }", "{ $n }"),
    "subclause": ("{ $pn }.{ $n }",),
    "annex": ("{fuzz_term_annex} { $n }",),
    "annex_clause": ("{ $pn }.{ $n }",),
    "figure": ("{fuzz_term_figure} { $n }",),
    "table": ("{fuzz_term_table} { $n }",),
    "note": ("{fuzz_term_note} { $n }",),
    "example": ("{fuzz_term_example} { $n }",),
    "list_item_ordered_level1": ("{ $n})",),
}
# The reference form is where `{ $parent }` and `{ $self }` live: the
# parent context element's reference label, and the element's own
# assignment, which does not exist yet when the assignment form renders
# — so `{ $self }` appears on the reference form alone.
CATALOG_GLOBAL_SHAPES = {
    "clause": ("{fuzz_term_clause} { $n }",),
    "subclause": ("{ $pn }.{ $n }",
                  "{fuzz_term_subclause} { $pn }.{ $n }"),
    "annex": ("{fuzz_term_annex} { $n }",),
    "annex_clause": ("{ $pn }.{ $n }", "{fuzz_term_annex_clause} { $pn }.{ $n }"),
    "figure": ("{fuzz_term_figure} { $n }", "{fuzz_term_figure} { $self }"),
    "table": ("{fuzz_term_table} { $n }", "{fuzz_term_table} { $parent } { $n }"),
    "note": ("{ $parent }, {fuzz_term_note} { $n }", "{fuzz_term_note} { $n }"),
    "example": ("{ $parent }, {fuzz_term_example} { $n }",
                "{fuzz_term_example} { $self }"),
    "list_item_ordered_level1": ("{ $n})", "{fuzz_term_list_item_ordered_level1} { $n }"),
}
# The lone-element designations of the conditional roles: the same term
# word with no number, which is the ISO note shape ("NOTE" alone in a
# clause holding one note, "NOTE 1" once it holds more).
CATALOG_LONE_SHAPES = {
    "note": ("{fuzz_term_note}",),
    "example": ("{fuzz_term_example}",),
}
CATALOG_LONE_XREF_SHAPES = {
    "note": ("{fuzz_term_note}", "{ $parent }, {fuzz_term_note}"),
    "example": ("{fuzz_term_example}", "{ $parent }, {fuzz_term_example}"),
}

# The term words a role's `<role>_term` message may carry. One in three
# is French or German: language selection is catalog selection, and the
# non-ASCII words keep the UTF-8 path of every runtime in the sweep.
CATALOG_TERM_WORDS = {
    "clause": ("Clause", "Article", "Klausel"),
    "subclause": ("Clause", "Paragraphe", "Unterabschnitt"),
    "annex": ("Annex", "Annexe", "Anhang"),
    "annex_clause": ("Clause", "Article", "Klausel"),
    "figure": ("Figure", "Illustration", "Abbildung"),
    "table": ("Table", "Tableau", "Tabelle"),
    "note": ("NOTE", "Note", "Note à l'entrée"),
    "example": ("EXAMPLE", "Exemple", "Beispiel"),
    "list_item_ordered_level1": ("Item", "Article", "Punkt"),
}
# How deep a term word may reference another: a designation reaches its
# word through at most this many `{ message }` links, well under the
# engine's nesting bound of five, so a chain resolves rather than
# tripping the bound (which every runtime refuses unanimously).
TERM_CHAIN_DEPTH = 3

# The locales the catalog's reserved `_locale` entry may declare (one
# draw per case): language selection is catalog selection, and the
# plural-category table a selector resolves through is the locale's.
# The five cover the English default, the Russian one/few/many split,
# the French one/other with its 1er ordinal, the Arabic six-category
# table (zero through other) and the Polish one/few/many.
CATALOG_LOCALES = ("en", "ru", "fr", "ar", "pl")
# The plural-selector term of the CLDR edge (one term message in
# twelve): a single shared pattern whose noun's form follows the CLDR
# cardinal category of `$n` under the catalog's `_locale` — the German
# Punkt/Punkte/Punkten one/few/many split a Russian-style rule table
# stresses with three distinct arms and a default.
CATALOG_PLURAL_TERM = "{ $n -> [one] Punkt [few] Punkte *[many] Punkten }"

# The registry sequences a labeller may use instead of a custom
# instance (the built-in MN 112 default sequences).
REGISTRY_SEQUENCES = {
    "decimal": "DecimalNumericSequence",
    "alpha_upper": "AlphaUpperNumericSequence",
    "alpha_lower": "AlphaLowerNumericSequence",
    "roman_lower": "RomanLowerNumericSequence",
}

# All thirty MN 112 built-in default sequences by registry instance
# name, in the registry's own order: the fifteen the published spec
# enumerates, then the fifteen its sequences amendment adds. The value
# is the labeling format a custom NumericSequence instance renders
# through — None wherever `format:` cannot name the sequence: the five
# character sequences (their positions are a fixed character list, not a
# number) and the fifteen amended built-ins (schemas/profile.schema.json
# enumerates the published formats alone). A None entry is reached
# through `base_sequence`, which composes the same values and stays
# schema-valid. Drawn from under --amended-sequences only.
BUILTIN_SEQUENCES = {
    "DecimalNumericSequence": "decimal",
    "ArabicNumericSequence": "arabic_indic",
    "ArabicIndicNumericSequence": "arabic_indic",
    "RomanUpperNumericSequence": "roman_upper",
    "RomanLowerNumericSequence": "roman_lower",
    "AlphaUpperNumericSequence": "alpha_upper",
    "AlphaLowerNumericSequence": "alpha_lower",
    "ChineseNumericSequence": "chinese",
    "JapaneseNumericSequence": "japanese",
    "KoreanNumericSequence": "korean",
    "CyrillicUpperCharacterSequence": None,
    "CyrillicLowerCharacterSequence": None,
    "GreekUpperCharacterSequence": None,
    "GreekLowerCharacterSequence": None,
    "HebrewNumericSequence": None,
    # The sequences amendment: MN 112 "Enclosed sequences".
    "CircledNumericSequence": None,
    "ParenthesizedNumericSequence": None,
    "CJKCircledNumericSequence": None,
    # MN 112 "Positional numeral systems (extended)".
    "ThaiNumericSequence": None,
    "DevanagariNumericSequence": None,
    "BengaliNumericSequence": None,
    "KhmerNumericSequence": None,
    "LaoNumericSequence": None,
    "MyanmarNumericSequence": None,
    "ExtendedArabicNumericSequence": None,
    # MN 112 "Letter-numeral traditions".
    "ArmenianNumericSequence": None,
    "GeorgianNumericSequence": None,
    "EthiopicNumericSequence": None,
    # MN 112 "Ledger numerals": the counter form, then the
    # financial-instrument form of the same numerals.
    "ChineseLedgerNumericSequence": None,
    "ChineseLedgerFinancialNumericSequence": None,
    # MN 112 "Character sequences": the national-tradition orderings —
    # the Japanese iroha and gojuon syllabaries, the Korean Hangul jamo
    # and the Arabic abjad (a right-to-left sequence).
    "KatakanaIrohaCharacterSequence": None,
    "KatakanaCharacterSequence": None,
    "HangulCharacterSequence": None,
    "ArabicAbjadCharacterSequence": None,
}

MAX_ELEMENTS = 96
# The branching draw: 0 to 4 children, weighted toward a full tree.
BRANCHING = (0, 1, 2, 2, 3, 3, 4, 4)
# The depth draw: 1 to 5, weighted deep — a two-element case compares
# almost nothing, and the interesting counters only appear in a tree.
DEPTHS = (1, 2, 3, 3, 4, 4, 5, 5)


# ---- deterministic YAML realization ----------------------------------------

def scalar(value):
    """A YAML scalar, quoted whenever it is a string: patterns carry `%`
    and explicit numbers carry leading zeros, so nothing may be left to
    the parser's implicit typing."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    text = str(value)
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def emit_dict(out, indent, data, item=False):
    base = indent + 2 if item else indent
    first = True
    for key, value in data.items():
        lead = (" " * indent + "- ") if item and first else " " * base
        first = False
        if isinstance(value, dict):
            out.append(f"{lead}{key}:")
            emit_dict(out, base + 2, value)
        elif isinstance(value, list):
            out.append(f"{lead}{key}:")
            emit_list(out, base, value)
        else:
            out.append(f"{lead}{key}: {scalar(value)}")


def emit_list(out, indent, items):
    for item in items:
        if isinstance(item, dict):
            emit_dict(out, indent, item, item=True)
        else:
            out.append(" " * indent + "- " + scalar(item))


def to_yaml(data):
    out: list[str] = []
    emit_dict(out, 0, data)
    return "\n".join(out) + "\n"


# ---- the profile -----------------------------------------------------------

class Case:
    """One fuzz case, built from a single seeded generator."""

    def __init__(self, seed: int, explicit_numbers: bool = False,
                 amended_sequences: bool = False,
                 catalog_messages: bool = False):
        self.rng = random.Random(seed)
        # The catalog-edge draws (unknown variables, reference cycles)
        # ride their own stream so the main draw sequence — and every
        # pre-existing seed's byte output — stays unchanged.
        self.edge_rng = random.Random(seed * 7919 + 13)
        self.seed = seed
        self.explicit_numbers = explicit_numbers
        self.amended_sequences = amended_sequences
        self.catalog_messages = catalog_messages
        # The host label catalog under --catalog-messages: message id ->
        # Fluent pattern, the labels.json of the case.
        self.catalog: dict[str, str] = {}
        # message id -> how many `{ message }` links its value sits above
        # a plain term word, so a chain stays under TERM_CHAIN_DEPTH.
        self.catalog_depth: dict[str, int] = {}
        self.instances: list[dict] = []
        self.declared: set[str] = set()
        # How many labellers have drawn a sequence under
        # --amended-sequences: the cursor into the built-in run.
        self.sequence_draws = 0
        # (context, element type) -> labeller instance name: the resolver
        # indexes labellers by that pair, so a duplicate would silently
        # shadow. Never generated.
        self.claimed: set[tuple[str, str]] = set()

    # -- instance helpers ----------------------------------------------------

    def add(self, name, instance_type, properties):
        if name in self.declared:
            raise AssertionError(f"duplicate instance name {name}")
        self.declared.add(name)
        self.instances.append(
            {"name": name, "type": instance_type, "properties": properties})

    def ref(self, name):
        return {"ref": name}

    # -- contexts ------------------------------------------------------------

    def build_contexts(self):
        for name, parent in CONTEXT_PARENT.items():
            properties = {"name": name, "definition": CONTEXT_DEFINITION[name]}
            if parent:
                properties["parent"] = self.ref(parent)
            self.add(name, "LabelContext", properties)

    # -- templates -----------------------------------------------------------

    def add_template(self, name, pattern, condition=None):
        properties = {"pattern": pattern,
                      "definition": f"Template {name} (fuzz)"}
        if condition:
            properties["condition"] = condition
        self.add(name, "LabelTemplate", properties)

    # -- the label catalog ---------------------------------------------------

    def term_message(self, role):
        """The role's term word: a plain word, or — one term in three — a
        `{ message }` reference to a term already in the catalog, so a
        designation reaches its word through a chain of references. The
        chain only ever points at an existing message of known depth, so
        it cannot close into a cycle and stays under TERM_CHAIN_DEPTH."""
        shallow = [name for name, depth in sorted(self.catalog_depth.items())
                   if depth < TERM_CHAIN_DEPTH]
        if shallow and self.rng.random() < 1 / 3:
            name = self.rng.choice(shallow)
            self.catalog_depth[f"fuzz_term_{role}"] = self.catalog_depth[name] + 1
            return "{" + name + "}"
        self.catalog_depth[f"fuzz_term_{role}"] = 1
        return self.rng.choice(CATALOG_TERM_WORDS[role])

    def build_catalog(self):
        """The host label catalog, one message per designation the case's
        templates reference. Built before the labellers, and for every
        role: a message no labeller of this seed draws is still a message
        a host catalog may carry. The edge draws ride their own RNG so
        the main draw sequence (and every pre-existing seed's bytes)
        stays untouched: one term in eight becomes an unknown-variable
        reference — the catalog carries `{ $fuzz_missing }`, a variable
        no engine binds, so every runtime must render the literal
        `{$fuzz_missing}` (the spec's Fluent soft fallback) — and one
        seed in seven reaches a cyclic reference pair through the clause
        designation, which every runtime must refuse. After those, the
        locale and plural draws ride the same stream: the catalog
        declares its locale (the reserved `_locale` entry, never a
        message), and one term message in twelve becomes a plural
        selector whose arms resolve through the CLDR cardinal category
        of `$n` under that locale."""
        for role in CATALOG_LOCAL_SHAPES:
            self.catalog[f"fuzz_term_{role}"] = self.term_message(role)
            self.catalog[f"fuzz_{role}"] = self.rng.choice(
                CATALOG_LOCAL_SHAPES[role])
            self.catalog[f"fuzz_{role}_xref"] = self.rng.choice(
                CATALOG_GLOBAL_SHAPES[role])
            if role in CATALOG_LONE_SHAPES:
                self.catalog[f"fuzz_{role}_lone"] = self.rng.choice(
                    CATALOG_LONE_SHAPES[role])
                self.catalog[f"fuzz_{role}_lone_xref"] = self.rng.choice(
                    CATALOG_LONE_XREF_SHAPES[role])
            if self.edge_rng.random() < 1 / 8:
                self.catalog[f"fuzz_term_{role}"] = "{fuzz_unknown_var}"
                self.catalog_depth[f"fuzz_term_{role}"] = 1
        self.catalog["fuzz_unknown_var"] = "Term { $fuzz_missing }"
        # The resolution-depth boundary, locked differentially: a
        # six-message chain renders in every runtime (the nesting bound
        # is five); a seven-message chain — drawn on every ninth seed,
        # reached through the clause designation — is refused by every
        # runtime alike.
        for i in range(1, 7):
            self.catalog[f"fuzz_deep_m{i}"] = (
                "deep" if i == 6 else f"{{fuzz_deep_m{i + 1}}}")
        self.catalog_depth["fuzz_deep_m1"] = 6
        if self.edge_rng.random() < 1 / 12:
            self.catalog[f"fuzz_term_{self.rng.choice(list(CATALOG_LOCAL_SHAPES))}"] = "{fuzz_deep_m1}"
        for i in range(1, 8):
            self.catalog[f"fuzz_over_m{i}"] = (
                "over" if i == 7 else f"{{fuzz_over_m{i + 1}}}")
        if self.edge_rng.random() < 1 / 9:
            self.catalog["fuzz_clause"] = "{fuzz_over_m1}"
        if self.edge_rng.random() < 1 / 7:
            self.catalog["fuzz_cycle_a"] = "{fuzz_cycle_b}"
            self.catalog["fuzz_cycle_b"] = "{fuzz_cycle_a}"
            self.catalog["fuzz_clause"] = "{fuzz_cycle_a}"
            self.catalog_depth["fuzz_clause"] = 1
        # The CLDR plural edge, drawn after every edge above so their
        # outcomes (and every prior seed's bytes) are unchanged: the
        # catalog declares its locale, and one term message in twelve
        # becomes a plural selector — superseding whatever the earlier
        # term edges drew for that role (an unknown-variable term or a
        # deep-chain link), each of which stays a carried message even
        # when unreached.
        self.catalog["_locale"] = self.edge_rng.choice(CATALOG_LOCALES)
        for role in CATALOG_LOCAL_SHAPES:
            if self.edge_rng.random() < 1 / 12:
                self.catalog[f"fuzz_term_{role}"] = CATALOG_PLURAL_TERM
                self.catalog_depth[f"fuzz_term_{role}"] = 1
        self.check_catalog()

    def check_catalog(self):
        """The generator's own contract: every `{ message }` a catalog
        value references is a message the catalog carries, so a case is a
        VALID catalog and what it probes is the clause's resolution, not
        an unresolvable reference (which the runtimes refuse alike).
        A reference cycle cannot arise: a term only ever points at a
        message drawn before it. A plural selector is walked no deeper:
        its `{ $n -> ... }` group is a select expression, its arms
        variant keys — neither is a `{ message }` reference."""
        for key, value in self.catalog.items():
            if "->" in value:
                continue
            for inner in re.findall(r"\{([^}]*)\}", value):
                # `{ $n }` and friends are placeables, not references.
                reference = inner.strip()
                if reference.startswith("$"):
                    assert reference[1:].strip() in ("n", "pn", "parent",
                                                     "self", "fuzz_missing"), (
                        f"seed {self.seed}: catalog message {key} carries "
                        f"the placeable {reference}, which MN 112 does not "
                        "bind")
                    continue
                assert reference in self.catalog, (
                    f"seed {self.seed}: catalog message {key} references "
                    f"{reference}, which the catalog does not carry")

    def catalog_document(self):
        """The catalog as the runtimes take it: a flat message id ->
        Fluent pattern mapping, the shape of the suite's labels-fr.json.
        Keys are sorted, so the file a seed writes does not depend on the
        order the messages were drawn in."""
        return dict(sorted(self.catalog.items()))

    # -- sequences -----------------------------------------------------------

    def next_builtin(self):
        """The next built-in of the thirty-four, under --amended-sequences:
        case N draws the run of `BUILTIN_SEQUENCES` starting at index
        `N % 34`, so a sweep of thirty-four consecutive seeds exercises
        every built-in, whatever the per-seed labeller count. Consumes no
        randomness — the sequence under test is the one the seed says,
        not one the draw happens to pick."""
        names = list(BUILTIN_SEQUENCES)
        name = names[(self.seed + self.sequence_draws) % len(names)]
        self.sequence_draws += 1
        return name

    def sequence_for(self, role, format_name, builtin=None):
        """The labeller's sequence: one case in three declares a custom
        sequence instance with non-default knobs, the rest use the
        built-in registry sequence. `builtin` names that sequence when
        --amended-sequences draws it; `format_name` is then the format
        of the role the default pool would have drawn, kept for the
        custom instance's definition. Of the custom instances, some are
        CharacterSequence declarations — a short fixed character list
        with one of the four expanding rules — so the expansion behavior
        is differentially fuzzed, not only covered by the static vectors
        (a list of three or four characters meets positions well past
        its end in every deep tree)."""
        if self.rng.random() < 1 / 3:
            name = f"FuzzSequence_{role}"
            properties = {
                "definition": f"Custom {format_name} sequence (fuzz)",
                "initial_value": self.rng.choice(INITIAL_VALUES),
                "increment": self.rng.choice(INCREMENTS),
            }
            # A published format renders through `format:`; an amended
            # built-in or a character sequence cannot be named that way —
            # the schema's `format` enum covers the published formats
            # alone — so the instance composes through `base_sequence`.
            fmt = BUILTIN_SEQUENCES.get(builtin, format_name)
            if fmt is None:
                properties["base_sequence"] = self.ref(builtin)
            else:
                properties["format"] = fmt
            # `cycle_length` renders each digit of the value separately;
            # the alphabetic formats have no digit 0, so it is only
            # combined with the decimal format.
            if fmt == "decimal" and self.rng.random() < 0.4:
                properties["cycle_length"] = self.rng.choice(CYCLE_LENGTHS)
            self.add(name, "NumericSequence", properties)
            if self.rng.random() < 0.4:
                return self.character_sequence(role)
            return self.ref(name)
        return self.ref(builtin or REGISTRY_SEQUENCES[format_name])

    def character_sequence(self, role):
        """A profile-declared CharacterSequence: three or four fixed
        characters and one of the four expanding rules (MN 112
        "Character sequences"), the prefix- and suffix-composing rules
        carrying their `expansion_prefix`."""
        rule = self.rng.choice(CHARACTER_RULES)
        name = f"FuzzCharacters_{role}"
        properties = {
            "characters": list(self.rng.choice(CHARACTER_LISTS)),
            "expansion_rule": rule,
            "definition": "Custom character sequence (fuzz)",
        }
        if rule in ("prepend_prefix", "append_suffix"):
            properties["expansion_prefix"] = [self.rng.choice(EXPANSION_PREFIXES)]
        self.add(name, "CharacterSequence", properties)
        return self.ref(name)

    # -- labellers -----------------------------------------------------------

    def add_labeller(self, role, element_type, context, sequence_format,
                     parent=None, conditional=False):
        """One labeller, with its local and global template pair. The
        element type and the context it binds vary per seed: the same
        type labels differently under different contexts, and the
        context a labeller binds decides which carrier element restarts
        its counter."""
        if (context, element_type) in self.claimed:
            return None
        self.claimed.add((context, element_type))

        if self.catalog_messages:
            # The designation lives in the catalog: the template carries
            # the message id, and which placeables the message binds is
            # the catalog's per-seed draw (see build_catalog).
            local = f"{{fuzz_{role}}}"
            glob = f"{{fuzz_{role}_xref}}"
            lone_local = f"{{fuzz_{role}_lone}}"
            lone_global = f"{{fuzz_{role}_lone_xref}}"
        else:
            local = self.rng.choice(LOCAL_PATTERNS[role])
            glob = self.rng.choice(GLOBAL_PATTERNS[role])
            lone_local = lone_global = None

        name = f"FuzzLabeller_{role}"
        instance = f"{role}_labeller"
        local_name = f"FuzzTemplate_{role}_local"
        global_name = f"FuzzTemplate_{role}_global"
        # Under --amended-sequences the sequence comes from the thirty
        # built-ins, in the seed's run; the role's own format is kept as
        # the custom instance's definition. The draw is taken here, after
        # the `claimed` check, so a labeller the case does not build
        # does not advance the run.
        builtin = self.next_builtin() if self.amended_sequences else None
        properties = {
            "id": instance,
            "type": element_type,
            "context": self.ref(context),
            "sequence": self.sequence_for(role, sequence_format, builtin),
            "definition": f"Labeller for {element_type} in {context} (fuzz)",
        }
        if parent:
            properties["parent"] = self.ref(parent)

        if conditional:
            # The conditional pair: an unnumbered label when the context
            # holds a lone element, a numbered one once it holds more
            # than the threshold (1, the ISO note shape; 2 in one case in
            # four, so the count the condition sees is probed too). Which
            # of the two templates comes first varies: selection is "the
            # first condition that holds, else the first unconditional",
            # so the order is part of the probe.
            threshold = 1 if self.rng.random() < 0.75 else 2
            if self.catalog_messages:
                # The lone and numbered designations are two catalog
                # messages, so the distinction the condition draws is
                # language data too.
                single, multi = lone_local, local
                single_glob, multi_glob = lone_global, glob
            else:
                numbered = f"{local} %n" if "%" not in local else local
                single, multi = local, numbered
                single_glob = glob
                multi_glob = numbered if "%" not in glob else glob
            single_name = f"FuzzTemplate_{role}_single"
            multi_name = f"FuzzTemplate_{role}_multiple"
            single_global = f"FuzzTemplate_{role}_single_global"
            multi_global = f"FuzzTemplate_{role}_multiple_global"
            self.add_template(single_name, single)
            self.add_template(multi_name, multi,
                              {"type": "element_count_gt", "threshold": threshold})
            self.add_template(single_global, single_glob)
            self.add_template(multi_global, multi_glob,
                              {"type": "element_count_gt", "threshold": threshold})
            if self.rng.random() < 0.5:
                properties["template"] = [self.ref(multi_name),
                                           self.ref(single_name)]
                properties["global_template"] = [self.ref(multi_global),
                                                 self.ref(single_global)]
            else:
                properties["template"] = [self.ref(single_name),
                                           self.ref(multi_name)]
                properties["global_template"] = [self.ref(single_global),
                                                 self.ref(multi_global)]
        else:
            self.add_template(local_name, local)
            self.add_template(global_name, glob)
            properties["template"] = self.ref(local_name)
            properties["global_template"] = self.ref(global_name)

        self.add(name, "Labeller", properties)
        return name

    def build_labellers(self):
        """The labellers of the case, with per-seed bindings.

        The clause / subclause / annex / annex-clause four form the
        labeller tree (`%pn` chains through `parent`); note, example,
        figure, table and the list item bind a context that decides
        which carrier restarts them. Two labellers of one element type
        must bind different contexts, so an annex's clauses and the
        document's clauses never collide.
        """
        rng = self.rng
        self.claimed = set()

        # clause: labeled from the document or from its own clause scope.
        clause_context = rng.choice(["DocumentContext", "ClauseContext"])
        self.add_labeller("clause", "clause", clause_context, "decimal")

        # subclause: `%pn` chains to the clause labeller.
        subclause_context = "SubclauseContext" if rng.random() < 0.4 \
            else "ClauseContext"
        self.add_labeller("subclause", "subclause", subclause_context,
                          "decimal", parent="FuzzLabeller_clause")

        # annex, and the clauses inside it (a different context, so the
        # same element type labels differently under an annex).
        annex_format = "alpha_upper" if rng.random() < 0.7 else "decimal"
        self.add_labeller("annex", "annex", "DocumentContext", annex_format)
        annex_clause_context = rng.choice(["AnnexContext", "AnnexClauseContext"])
        self.add_labeller("annex_clause", "clause", annex_clause_context,
                          "decimal", parent="FuzzLabeller_annex")

        # The note: always the conditional pair, and always a decimal
        # counter. Its context is the interesting part — a note counter
        # restarts per clause, per subclause, or runs through the whole
        # document.
        note_context = rng.choice(ROLE_CONTEXTS["example"])
        self.add_labeller("note", "note", note_context, "decimal",
                          conditional=True)

        # figure / table / example: their own contexts when the seed says
        # so, else the clause or document scope.
        for role in ("figure", "table", "example"):
            context = rng.choice(ROLE_CONTEXTS[role])
            self.add_labeller(role, role, context, "decimal",
                              conditional=(role == "example"
                                           and rng.random() < 0.5))

        # The ordered list item: bound in most cases, so some cases leave
        # the type unlabeled (an element with no labeller in scope must
        # simply carry no label, in every runtime).
        if rng.random() < 0.75:
            self.add_labeller(
                "list_item_ordered_level1", "list_item_ordered_level1",
                rng.choice(ROLE_CONTEXTS["list_item_ordered_level1"]),
                rng.choice(["decimal", "alpha_lower"]))

    # -- the label style -----------------------------------------------------

    def build_style(self):
        # The style's collections: labellers by their `id:` (the schema's
        # `nameOrReferenceList`), everything else as a `ref` mapping
        # (`referenceList`), matching the vector corpus.
        labellers, contexts, sequences, templates = [], [], [], []
        for instance in self.instances:
            name = instance["name"]
            kind = instance["type"]
            if kind == "Labeller":
                labellers.append("id:" + instance["properties"]["id"])
            elif kind == "LabelContext":
                contexts.append(self.ref(name))
            elif kind == "NumericSequence":
                sequences.append(self.ref(name))
            elif kind == "LabelTemplate":
                templates.append(self.ref(name))
        # The style also lists the built-in registry sequences its
        # labellers draw from, so its collections describe the case.
        for instance in self.instances:
            if instance["type"] != "Labeller":
                continue
            ref = instance["properties"]["sequence"]["ref"]
            if ref not in self.declared:
                sequences.append(self.ref(ref))
        properties = {
            "name": f"Fuzz label style {self.seed}",
            "definition": "A generated label style: one context tree, "
                          "labellers bound at several levels, conditional "
                          "note and example templates, and custom "
                          "sequence instances.",
            "labellers": labellers,
            "contexts": contexts,
            "sequences": sequences,
            "templates": templates,
        }
        self.instances.insert(0, {
            "name": "FuzzLabelStyle", "type": "LabelStyle",
            "properties": properties})

    # -- the content tree ----------------------------------------------------

    def declaration_rates(self):
        """Per-seed declaration probabilities: a context some labeller
        binds is declared often, so the binding is exercised."""
        rates = dict(DECLARATION_RATE)
        bound = {instance["properties"]["context"]["ref"]
                 for instance in self.instances
                 if instance["type"] == "Labeller"}
        for role, context in DECLARED_CONTEXT.items():
            if context in bound:
                rates[role] = max(rates[role], BOUND_DECLARATION_RATE)
        # An annex's clauses reach an AnnexContext-bound clause labeller
        # through the annex, so that declaration carries the case too.
        if "AnnexContext" in bound:
            rates["annex"] = max(rates["annex"], BOUND_DECLARATION_RATE)
        return rates

    def labelled_roles(self):
        """The tree roles this case can label: a role with no labeller is
        still generated (an element with no labeller in scope must carry
        no label, in every runtime), but rarely — a case of nothing but
        unlabeled elements compares nothing."""
        labelled = set()
        for instance in self.instances:
            if instance["type"] != "Labeller":
                continue
            element_type = instance["properties"]["type"]
            context = instance["properties"]["context"]["ref"]
            # A `clause` labeller bound inside an annex labels the annex's
            # clauses — the grammar's `annex_clause` role.
            if element_type == "clause" and context in ("AnnexContext",
                                                        "AnnexClauseContext"):
                labelled.add("annex_clause")
            else:
                labelled.add(element_type)
        return labelled

    def build_tree(self):
        rates = self.declaration_rates()
        labelled = self.labelled_roles()
        budget = [MAX_ELEMENTS]
        counter = [0]
        max_depth = self.rng.choice(DEPTHS)

        def element(role, depth, fan_out=None):
            counter[0] += 1
            node = {"type": "clause" if role == "annex_clause" else role,
                    "id": f"e{counter[0]}"}
            context = DECLARED_CONTEXT.get(role)
            if context and self.rng.random() < rates.get(role, 0.0):
                node["context"] = context
            if (self.explicit_numbers and role == "clause"
                    and self.rng.random() < 0.15):
                node["number"] = self.rng.choice(EXPLICIT_NUMBERS)
            node["children"] = children(role, depth + 1, fan_out)
            return node

        def pick_role(grammar):
            # One child in twelve breaks the grammar entirely — any type,
            # anywhere. Of the rest, a role no labeller of this case
            # labels is redrawn 85% of the time, so unlabeled elements
            # appear without eating the case.
            if self.rng.random() < 0.08:
                return self.rng.choice(ELEMENT_TYPES)
            role = self.rng.choice(grammar)
            if role not in labelled and self.rng.random() < 0.85:
                return self.rng.choice(grammar)
            return role

        def children(role, depth, fan_out=None):
            out = []
            if depth > max_depth:
                return out
            grammar = CHILD_GRAMMAR[role]
            if not grammar:
                return out
            count = self.rng.choice(BRANCHING) if fan_out is None else fan_out
            for _ in range(count):
                if budget[0] <= 0:
                    break
                budget[0] -= 1
                out.append(element(pick_role(grammar), depth))
            return out

        budget[0] -= 1
        # The spine: the document root always carries 2 to 4 children, so
        # even a depth-1 draw is a document with something to label.
        root = element("document", 0, fan_out=self.rng.choice((2, 3, 4)))
        return root
    # -- the case ------------------------------------------------------------

    def build(self):
        self.build_contexts()
        # The catalog before the labellers that reference it, so a
        # template's `{message-id}` token always names a message the case
        # carries.
        if self.catalog_messages:
            self.build_catalog()
        self.build_labellers()
        self.build_style()
        self.root = self.build_tree()
        return self

    def profile_document(self):
        return {"schema": "mn112/1", "instances": self.instances}

    def tree_document(self):
        return {
            "name": f"fuzz-tree-{self.seed}",
            "description": f"The seeded fuzz case {self.seed}: a random "
                           "content tree over a generated label style.",
            "root": self.root,
        }


def write_case(seed, outdir, explicit_numbers=False, amended_sequences=False,
               catalog_messages=False):
    case = Case(seed, explicit_numbers, amended_sequences,
                catalog_messages).build()
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "profile.yaml").write_text(to_yaml(case.profile_document()),
                                         encoding="utf-8")
    (outdir / "tree.json").write_text(
        json.dumps(case.tree_document(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")
    if catalog_messages:
        (outdir / "labels.json").write_text(
            json.dumps(case.catalog_document(), indent=2, ensure_ascii=False,
                       sort_keys=True) + "\n",
            encoding="utf-8")
    return case


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Generate one seeded differential fuzz case.")
    parser.add_argument("seed", type=int, help="the case seed")
    parser.add_argument("outdir",
                        help="where to write profile.yaml, tree.json and "
                             "(under --catalog-messages) labels.json")
    parser.add_argument("--explicit-numbers", action="store_true",
                        help="add explicit element numbers (the reference "
                             "gem 0.1.8 does not implement them)")
    parser.add_argument("--amended-sequences", action="store_true",
                        help="draw the sequences from all thirty MN 112 "
                             "built-ins (the reference gem carries the "
                             "published fifteen alone)")
    parser.add_argument("--catalog-messages", action="store_true",
                        help="add a host label catalog (labels.json) of "
                             "Fluent message patterns — { $n }, { $pn }, "
                             "{ $parent } and { $self } placeables, and "
                             "{ message } references — and reference its "
                             "messages from every template")
    args = parser.parse_args(argv)
    case = write_case(args.seed, args.outdir, args.explicit_numbers,
                      args.amended_sequences, args.catalog_messages)
    root = case.tree_document()["root"]
    total = 0
    stack = [root]
    while stack:
        node = stack.pop()
        total += 1
        stack.extend(node.get("children", []))
    print(f"seed {args.seed}: {len(case.instances)} instances, "
          f"{total} elements"
          + (f", {len(case.catalog)} catalog messages"
             if args.catalog_messages else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
