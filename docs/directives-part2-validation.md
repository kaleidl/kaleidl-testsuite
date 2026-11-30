# ISO/IEC Directives Part 2 validation — the ISO/IEC LADL profile

Validated against the ISO/IEC Directives, Part 2: 2021 (ninth edition),
"Principles and rules for the structure and drafting of ISO and IEC
documents", online edition:
https://www.iso.org/sites/directives/current/part2/index.xhtml

Scope: every labeling rule in the Directives that a MN 112 labeling
profile is responsible for, checked against the `iso_iec_label_style`
profile (the testsuite ISO/IEC style) with the `mn112a-label-style`
worked profile (the MN 112-A ISA-syntax fixture) as the comparison
point. Evidence is either a committed vector set (`vectors/expected/`)
or a probe run of the reference engine (`tools/gen_vectors.rb`).

## Conformance matrix

| # | Directives rule | Profile mechanism | Evidence | Verdict |
|---|---|---|---|---|
| 1 | 22.3.1 — clauses numbered with Arabic numerals starting with 1 (the Scope), continuous up to but excluding annexes | `ClauseLabeller`, decimal sequence, document-scoped carrier; annex clauses are separate labellers with per-annex carriers, so the body counter never sees them | golden-tree (`1`, `2`, …) | CONFORMING |
| 2 | 22.3.2 — subclauses numbered by dotted extension, up to the fifth level | `SubclauseLabeller` `%pn.%n`; `%pn` resolves through the labeller ancestor chain, so each deeper level extends its parent's number and the counter keys on the parent hierarchy | golden-tree (`1.1`); mechanism supports depth 5 (vectors cover depth 2) | CONFORMING |
| 3 | 20.4 — each annex designated by "Annex" + capital letter starting with A | `AnnexLabeller`, `alpha_upper` bijective sequence: A, B, … Z, AA, AB | golden-tree (`Annex A`); bijective behavior proven by the engine specs | CONFORMING |
| 4 | 20.4 — annex clause/table/figure/formula numbers preceded by the annex letter + full stop, numbering restarts afresh with each annex | `AnnexClauseLabeller` etc. `%pn.%n` with the annex as carrier: A.1, B.1, Figure A.1, Table A.1, Formula (A.1) | multi-annex-tree (`A.1`, `B.1`, `Figure A.1`, `Figure B.1`, `Table A.1`, `Table B.1`, `(A.1)`, `(B.1)`) | CONFORMING |
| 5 | 28.3.1 — figures numbered with Arabic numerals beginning with 1, continuous and independent of clauses and tables; a single figure is "Figure 1" | `FigureLabeller`, document-scoped carrier, unconditional `{figure} %n` | golden-tree (`Figure 1`), multi-annex-tree | CONFORMING |
| 6 | 28.3.1 — annex figures restart, preceded by the annex letter | `AnnexFigureLabeller` `{figure} %pn.%n`, per-annex carrier | multi-annex-tree (`Figure A.1`, `Figure B.1`) | CONFORMING |
| 7 | 28.3.2 — subfigures identified by lowercase letters, one level only | `SubfigureLabeller`, `alpha_lower`, template `%n)` → `a)`, `b)`; the subfigure type does not nest, so the one-level limit is structural | golden-tree, multi-annex-tree (`Figure A.1 a)`, `Figure A.1 b)`) | CONFORMING |
| 8 | 29.3 — tables numbered continuously, independent of clauses and figures; annex tables restart with the annex letter | `TableLabeller` / `AnnexTableLabeller`, same carrier model as figures | golden-tree (`Table 1`), multi-annex-tree (`Table A.1`, `Table B.1`) | CONFORMING |
| 9 | 27.3 — formulae numbered with Arabic numbers in parentheses starting with 1, continuous, independent of clauses/tables/figures; no subdivision such as (2a) permitted | `FormulaLabeller` `(%n)`; the profile declares no lettered-subdivision template | golden-tree (`(1)`), multi-annex-tree | CONFORMING |
| 10 | 27.3 — annex formulae restart, preceded by the annex letter | `AnnexFormulaLabeller` `(%pn.%n)` | multi-annex-tree (`(A.1)`, `(B.1)`); the reference form `Formula (A.5)` matches 27.4's own example | CONFORMING |
| 11 | 24.3 + Table 8 — notes: numbered if more than one (`NOTE 1`, `NOTE 2`), a single note unnumbered (`NOTE`) | conditional templates: `NOTE %n` when count > 1, unconditional `NOTE` fallback | multi-annex-tree (`NOTE 1`, `NOTE 2` under one clause; bare `NOTE` elsewhere) | CONFORMING (templates); see D1 for restart scope |
| 12 | 25.3 — examples: same counting rules as notes (`EXAMPLE 1`, `EXAMPLE 2`; single unnumbered) | conditional templates, same mechanism | multi-annex-tree (`EXAMPLE 1`, `EXAMPLE 2`) | CONFORMING (templates); see D1 |
| 13 | 23.3/23.4 — numbered lists restart at each new clause or subclause; list item identifiers unique within the subdivision | ordered list item labellers per level, counters keyed on the parent item/list | list-levels-tree (`a)`, `1)`, `i)`, `a)` with restart per parent item) | CONFORMING |
| 14 | 23.3 — unnumbered lists use the dash | unordered item template `—` | list-levels-tree (em-dash bullets) | CONFORMING |
| 15 | 22.4/27.4/28.4/29.4 — reference forms: "Clause 4", "4.1.1", "Clause B.2", "Figure A.6", "Table B.1", "Formula (A.5)" — the term word appears on first-level references only | the assignment/reference split: global templates carry `{term}` only where the Directives show the word (`Clause 1`, `Clause A.1`), bare numbers below (`1.1`, `A.1.1`) | every expected map carries both forms; the ISO reference rule is part of all vector sets | CONFORMING — matches the Directives' own usage verbatim |
| 16 | 27.3 (9th ed. change) — an alternative clause-prefixed numbering system is permitted for formulae, figures and tables, provided it is consistent | the profile implements the default continuous system; the alternative is expressible as a profile variant (%pn with a clause carrier) but is not declared | n/a | N/A — permission, not requirement |

## Deviations (resolved in metanorma/ladl#19 and this changeset)

### D1 — note and example counters do not restart per subclause (24.3, Table 8)

The Directives: "Within a given clause or subclause, notes shall be
numbered sequentially. The numbering restarts at each new subdivision."
(Table 8: "numbering restarts for each new clause or subclause".)

The ISO/IEC style as it stood bound the note and example labellers at
the clause context only. A note inside a subclause walked up to the
clause frame and joined the clause-level counter, so notes in sibling
subclauses continued counting instead of restarting:

```
ISO/IEC style : c1_s1 note -> "NOTE 1", c1_s2 note -> "NOTE 2"   (wrong)
MN 112-A      : c1_s1 note -> "NOTE",   c1_s2 note -> "NOTE"     (right)
```

The reference fixture (the MN 112-A worked profile) already declared
the correct labellers (`SubclauseNoteLabeller` /
`SubclauseExampleLabeller` bound to the subclause context). This
changeset aligns the testsuite ISO/IEC style with it: the probe
document now labels `NOTE`, `NOTE` under the ISO style too, and
`directives-rules-tree` pins the behavior (`c1_s1_n1` → `NOTE` with
reference `1.1, NOTE`; `c1_s2_n1` → `NOTE` with reference `1.2, NOTE`).

### D2 — notes and examples inside annexes were unlabeled (20.4, 24.3)

Annex clauses are subdivisions of the document exactly like body
clauses, so the note and example rules apply inside them unchanged.
The ISO/IEC style as it stood bound no note or example labeller at the
annex clause context, so such notes resolved no labeller and stayed
unlabeled. This changeset adds the annex note/example labellers to the
testsuite style: multi-annex-tree's `ax_a_n1` now labels
(`NOTE` / `Clause A.1, NOTE`), and directives-rules-tree pins the
per-annex restart (`ax_a_c1_n1` → `Clause A.1, NOTE`; `ax_b_c1_n1` →
`Clause B.1, NOTE`).

Both deviations shared one root cause: the testsuite ISO/IEC style
predates the subclause/annex note-example labellers that the reference
fixture (MN 112-A) models. With the alignment, the ISO/IEC style and
the MN 112-A worked profile agree on note/example scoping.

## Gaps — now closed (metanorma/ladl#19)

The six labeling categories the Directives specify that no profile
modeled are now declared in the reference fixture and in both
testsuite profiles, each binding to its own element context:

| Directives rule | Labeller | Vector evidence (directives-rules-tree) |
|---|---|---|
| 28.5.4 — notes to figures | `FigureNoteLabeller`, restart per figure, single unnumbered | `Figure 1` → `NOTE 1`, `NOTE 2`; `Figure 2` → bare `NOTE` |
| 29.5.1 — notes to tables | `TableNoteLabeller`, restart per table | `Table 1` → `NOTE 1`, `NOTE 2` |
| 16.5.9 — notes to entry | `NoteToEntryLabeller`, always numbered, restart per entry | `2.1` → `Note 1 to entry`; `2.2` → `Note 1 to entry`, `Note 2 to entry` |
| 26.3 — footnotes | `FootnoteLabeller`, sequential throughout the document | clauses 2 and 3 → `1`, `2` |
| 21.4 — bibliography entries | `BibliographyItemLabeller`, bracketed numbers | `[1]`, `[2]` |
| 13.4 — Introduction subclauses | `IntroductionSubclauseLabeller`, `0.n` under the unnumbered Introduction | `0.1`, `0.2` |

The note-to-entry term word is its own vocabulary key
(`note_to_entry` → "Note"), distinct from the text note `NOTE`, so
host i18n tables can translate the Directives designation; the
mn112a-tree French run resolves `{figure}` to "Illustration" while
`note_to_entry` falls back to the English default.

## Location numbering versus reference style

The Directives describe both faces of every location number: the
numbering as assigned on the element (clause heading "4", note line
"NOTE 1", formula tag "(1)") and the reference style used when the
element is cited in text ("in accordance with Clause 4", "details as
given in 4.1.1", "see 10.1, Formula (3)", "See Figure 6 b)"). ladl
supports both as first-class data: every labeller declares a
`template` (the assignment form) and a `global_template` (the
reference form), and every vector expected map pins both faces as the
`assignment` and `reference` keys. The ISO/IEC profile's reference
forms reproduce the Directives' own usage: the term word appears on
first-level references only (`Clause 4` but bare `4.1`; `Clause B.2`
but bare `B.2.1`), figures and tables always carry their term word
(`Figure A.6`, `Table B.1`), formulae carry "Formula" plus the
parenthesised number (`Formula (3)`, `Formula (A.5)`), and notes and
examples reference through the parent (`7.1, Note 2`, `Clause A.1,
NOTE`).

## Bilingual designations: English and French practice

The Directives mandate the French designation terms for divisions:
Table 1 gives Part/Partie, Clause/Article, Subclause/Paragraphe,
Paragraph/Alinéa and Annex/Annexe. The numbering rules themselves are
language-neutral — restart scopes, conditional counting, annex
prefixes and the reference structure do not vary by language; only
the term words do. In ladl, term words are `{key}` tokens resolved
through the host document's i18n table with the English default
vocabulary as fallback, so French practice is a host-data concern and
the mechanism is already vector-proven: `vocab-tree-labels-fr` and
`mn112a-tree-labels-fr` run the same documents through the French
label table and reproduce French designations end to end.

The French label table (`documents/labels-fr.json`) carries the
Directives' Table 1 division terms — Article (clause), Paragraphe
(subclause), Annexe (annex) — plus the French publishing terms Figure,
Tableau, Formule and EXEMPLE (practice-sourced; the English-language
online edition fetched for this validation does not print French
terms for figure, table, formula and example). With that table the
French run renders `Article 1`, bare `1.1`, `Annexe A`, `Tableau 1`,
`Formule (1)` and `1.1, EXEMPLE` — the term-word-on-first-level
reference rule holds unchanged in French.

Two findings from the French validation:

1. The original French table used in the vector runs predated this
   validation and carried an invented `Illustration` term and no
   `Paragraphe`; both are corrected in this changeset.
2. The notes-to-entry designation was English-structured: the template
   pattern hardcoded the literal ` to entry` after the term word, and
   French practice renders the whole designation differently
   ("Note 1 à l'article 3.1" — the qualifier references the parent
   article). RESOLVED by Fluent label catalogs: catalog values are
   Fluent message patterns resolved by the rhoella engine
   (metanorma/docs#12, metanorma/ladl#22), so the designation
   structure itself is language data — the French catalog carries
   "Note { $n } à l'article" and the reference form "Note { $n } à
   l'article { $parent }", embedding the parent where English reads
   "Note 1 to entry". One profile serves every language; language
   selection is catalog selection.

## Location numbering versus reference style

The Directives describe both faces of every location number: the
numbering as assigned on the element (clause heading "4", note line
"NOTE 1", formula tag "(1)") and the reference style used when the
element is cited in text ("in accordance with Clause 4", "details as
given in 4.1.1", "see 10.1, Formula (3)", "See Figure 6 b)"). ladl
supports both as first-class data: every labeller declares a
`template` (the assignment form) and a `global_template` (the
reference form), and every vector expected map pins both faces as the
`assignment` and `reference` keys. The ISO/IEC profile's reference
forms reproduce the Directives' own usage: the term word appears on
first-level references only (`Clause 4` but bare `4.1`; `Clause B.2`
but bare `B.2.1`), figures and tables always carry their term word
(`Figure A.6`, `Table B.1`), formulae carry "Formula" plus the
parenthesised number (`Formula (3)`, `Formula (A.5)`), and notes and
examples reference through the parent (`7.1, Note 2`, `Clause A.1,
NOTE`).

## Bilingual designations: English and French practice

The Directives mandate the French designation terms for divisions:
Table 1 gives Part/Partie, Clause/Article, Subclause/Paragraphe,
Paragraph/Alinéa and Annex/Annexe. The numbering rules themselves are
language-neutral — restart scopes, conditional counting, annex
prefixes and the reference structure do not vary by language; only
the term words do. In ladl, term words are `{key}` tokens resolved
through the host document's i18n table with the English default
vocabulary as fallback, so French practice is a host-data concern and
the mechanism is already vector-proven: `vocab-tree-labels-fr` and
`mn112a-tree-labels-fr` run the same documents through the French
label table and reproduce French designations end to end.

The French label table (`documents/labels-fr.json`) carries the
Directives' Table 1 division terms — Article (clause), Paragraphe
(subclause), Annexe (annex) — plus the French publishing terms Figure,
Tableau, Formule and EXEMPLE (practice-sourced; the English-language
online edition fetched for this validation does not print French
terms for figure, table, formula and example). With that table the
French run renders `Article 1`, bare `1.1`, `Annexe A`, `Tableau 1`,
`Formule (1)` and `1.1, EXEMPLE` — the term-word-on-first-level
reference rule holds unchanged in French.

Two findings from the French validation:

1. The original French table used in the vector runs predated this
   validation and carried an invented `Illustration` term and no
   `Paragraphe`; both are corrected in this changeset.
2. The notes-to-entry designation is English-structured: the template
   pattern hardcodes the literal ` to entry` after the term word, and
   French practice renders the whole designation differently
   ("Note 1 à l'article 3.1" — the qualifier embeds the parent
   reference rather than a fixed phrase). A term-word key alone
   cannot express that structure; resolving it needs a ruling on the
   mechanism (a full-designation vocabulary key, or per-language
   template variants). Until then, the French run keeps the English
   notes-to-entry designation.

## Conclusion

On every structural numbering rule — clauses, subclauses, annexes and
their letter designations, per-annex restart, figures, subfigures,
tables, formulae, list item ladders and dash bullets, and the reference
forms — the ISO/IEC LADL profile conforms to the Directives, with
vector-set evidence for each verdict. The two note/example scoping
deviations (D1, D2) and the six unmodeled labeling categories are
resolved: metanorma/ladl#19 declares the six gap labellers in the
SSOT fixture, and this changeset aligns the testsuite profiles and
pins every resolved behavior in the vector sets. The ISO/IEC LADL
profile set now covers every labeling rule in the ISO/IEC Directives,
Part 2 that a MN 112 labeling engine is responsible for.
