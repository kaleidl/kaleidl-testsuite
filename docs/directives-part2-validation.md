# ISO/IEC Directives Part 2 validation — the ISO/IEC LADL profile

Validated against the ISO/IEC Directives, Part 2: 2021 (ninth edition),
"Principles and rules for the structure and drafting of ISO and IEC
documents", online edition:
https://www.iso.org/sites/directives/current/part2/index.xhtml
(IEC edition page: https://www.iec.ch/standards-development/isoiec-directives-part-2).

## Edition status (2026)

- **Part 2:2021 (ninth edition)** remains the base text, as amended.
- **Amendment 1 to Part 2:2021 (2026)** — "Management system standards" —
  replaces Clause 35 with the harmonized approach for management system
  standards (35.1 Harmonized structure, 35.2 Application of the
  harmonized structure by different types of MSS, 35.3 Using the
  Harmonized structure) and adds the Clause 3 terms (harmonized approach
  for MSS, discipline-specific, deviation). It does **not** change the
  numbering rules of Part 2:2021 (27.3 formulae, 28.3.1 figures, 29.3
  tables). It was published with the aligned Part 1 on 2026-07-01 and
  is active from 2026-10-05 until the 2027 edition of Part 2 is
  released. Sources: JSA copy of the Amendment:
  https://webdesk.jsa.or.jp/pdf/dev/md_7008.pdf ; ISO/JTCG advice note
  "HA? HS? What's the difference?" (2026-11-08):
  https://committee.iso.org/files/live/sites/jtcg/files/Advice/HA_HS-Difference-20261108.pdf
- **Part 1:2026** is the single aligned edition of the ISO/IEC
  Directives, Part 1 (published 2026-07-01, in force 2026-10-05),
  replacing the 2024 Part 1 and the separate ISO, IEC and JTC 1
  supplements; a new Part 2 edition is expected in 2027. Source: JSA
  notice "Upcoming publication of a single aligned edition of the
  ISO/IEC Directives Part 1":
  https://webdesk.jsa.or.jp/pdf/dev/md_6913.pdf
- **IEC Academy webinar Q&A on Part 2:2021** (guidance on implementing
  the 2021 changes):
  https://iec.ch/system/files/2021-07/directivespart2_qa_2021.pdf
- The 2021 text of 27.3, 28.3.1 and 29.3 is also reproduced in the ISO
  and IEC slide deck "Significant changes to ISO/IEC Directives Part 2
  (2021 edition)" (2021-05-01):
  https://ecia.memberclicks.net/assets/docs/EIAStandards/iso_iec_dir_part2_2021_main_changes%20%282%29.pdf

Scope: every labeling rule in the Directives that a MN 112 labeling
profile is responsible for, checked against the `iso_iec_label_style`
profile (the testsuite ISO/IEC style) — and, for the alternative
clause-prefixed numbering system that rule 16 below permits, against
the `iso_iec_clause_prefixed_label_style` variant — with the
`mn112a-label-style` worked profile (the MN 112-A ISA-syntax fixture)
as the comparison point. Evidence is either a committed vector set
(`vectors/expected/`) or a probe run of the reference engine
(`tools/gen_vectors.rb`, or the core's `gen_vectors` bin).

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
| 16 | 27.3/28.3.1/29.3 (9th ed. change) — an alternative clause-prefixed numbering system is permitted for formulae, figures and tables, provided it is consistent | `iso_iec_clause_prefixed_label_style` (variant profile): body-clause `FigureLabeller`/`TableLabeller`/`FormulaLabeller` bound to `ClauseContext` with `ClauseLabeller` as `parent` and hyphenated templates (`Figure %pn-%n`, `Table %pn-%n`, `(%pn-%n)`, `Formula (%pn-%n)`); annex labellers unchanged | clause-prefixed-tree (`Figure 1-1`, `Figure 1-2`, `Table 1-1`, `(1-1)` / `Formula (1-1)`; restart per clause: `Figure 2-1`; subclause figure `Figure 3-1`, `Figure 3-1, NOTE`, `Figure 3-1 a)`; annex `Figure A.1`, `Table A.1`, `(A.1)`); IEC Q&A: "The separator used shall be the hyphen" | CONFORMING (variant profile); continuation forms not modelled — see below |

## Rule 16 — the alternative clause-prefixed numbering

### The permission

ISO/IEC Directives, Part 2:2021 introduced an alternative numbering
system in three clauses, each with the same "may" construction and the
same consistency requirement:

- **27.3 (formulae):** "By default, the numbering shall be continuous
  and independent of the numbering of clauses, tables and figures.
  However, mathematical formulae may be numbered with a prefix and a
  number, where the prefix denotes the clause number, and the second
  number denotes the sequence of the formulae in the clause. The
  numbering system chosen shall be consistent within any given series.
  Subdivision of mathematical formulae [e.g. (2a), (2b), …] is not
  permitted." Annex formulae restart and are preceded by the annex
  letter (e.g. `(A.1)`).
- **28.3.1 (figures):** "By default, figures are numbered with Arabic
  numerals, beginning with 1, and the numbering shall be continuous and
  independent of the numbering of the clauses and of any tables. A
  single figure shall be designated 'Figure 1'. However, figures may be
  numbered with a prefix, where the prefix denotes the clause number,
  and the second number denotes the sequence of figures in the clause.
  The numbering system chosen shall be consistent within any given
  series." "In annexes, the figure numbering restarts and the number is
  preceded by the annex letter (e.g. Figure A.1, Figure A.2, …)."
- **29.3 (tables):** "By default, tables are numbered with Arabic
  numerals, beginning with 1, and the numbering shall be continuous and
  independent of the numbering of the clauses and of any figures. A
  single table shall be designated 'Table 1'. However, tables may be
  numbered with a prefix where the prefix denotes the clause number,
  and the second number denotes the sequence of tables in the clause.
  The numbering system chosen shall be consistent within any given
  series." Annex tables restart and are preceded by the annex letter
  (e.g. `Table A.1`).

The 2021 text is quoted from the online edition
(https://www.iso.org/sites/directives/current/part2/index.xhtml; IEC
page: https://www.iec.ch/standards-development/isoiec-directives-part-2)
as reproduced in the ISO/IEC slide deck "Significant changes to ISO/IEC
Directives Part 2 (2021 edition)"
(https://ecia.memberclicks.net/assets/docs/EIAStandards/iso_iec_dir_part2_2021_main_changes%20%282%29.pdf).

### The separator: hyphen

The IEC Academy webinar Q&A for Part 2:2021 answers the separator
question directly, twice
(https://iec.ch/system/files/2021-07/directivespart2_qa_2021.pdf):

- Q: "For the alternative numbering system of figures, tables and
  formulae, what is the recommended separator between the prefix and
  the number? Is it a period or a hyphen, or can it be both?"
  A: **"The separator used shall be the hyphen."**
- Q: "So is 'Figure 6.1' acceptable or does it have to be 'Figure
  6-1'?" A: **"The separator used shall be the hyphen."**

The forms are therefore `Figure 6-1`, `Table 6-1` and `Formula (6-1)`
(clause number, hyphen, sequence in the clause). Secondary write-ups
sometimes illustrate the alternative with a period (for example a
dotted "Figure 6.1" form); the IEC Q&A is explicit that the separator
is the hyphen, and the profile implements the hyphen. The same Q&A
requires the chosen system to be used consistently throughout the
document (it answers "No" to using the default system in the body and
the alternative in an annex: "the same system has to be used
consistently throughout the document").

### The profile variant

`vectors/profiles/iso_iec_clause_prefixed_label_style.{lml,yaml}` is
the clause-prefixed variant of `iso_iec_label_style` (the default
profile is unchanged, for backward compatibility). It differs from
`iso_iec_label_style` in three labellers and their templates:

| Labeller | `iso_iec_label_style` | `iso_iec_clause_prefixed_label_style` |
|---|---|---|
| `FigureLabeller` | `DocumentContext` carrier, `Figure %n` | `ClauseContext` carrier, `parent` `ClauseLabeller`, `Figure %pn-%n` |
| `TableLabeller` | `DocumentContext` carrier, `Table %n` | `ClauseContext` carrier, `parent` `ClauseLabeller`, `Table %pn-%n` |
| `FormulaLabeller` | `DocumentContext` carrier, `(%n)` / `Formula (%n)` | `ClauseContext` carrier, `parent` `ClauseLabeller`, `(%pn-%n)` / `Formula (%pn-%n)` |

Each also declares `parent_separator = "-"` so its hierarchical path
matches its rendered label (`3-1`, not `3.1`); the subfigure template
`Figure %pn %n)` reads that path, so a subfigure of `Figure 3-1`
renders `Figure 3-1 a)`. Everything else — clauses, subclauses,
annexes and annex clauses, notes, examples, lists, footnotes,
bibliography, subfigures, and the annex figure/table/formula labellers
(`Figure A.1`, `Table A.1`, `Formula (A.1)`) — is unchanged from
`iso_iec_label_style`. The LML and YAML realizations are
machine-verified equivalent (`check_realization`).

### Vector evidence (`clause-prefixed-tree`)

`vectors/documents/clause-prefixed-tree.json` →
`vectors/expected/clause-prefixed-tree-labels.json`, generated by the
core's `gen_vectors` bin and registered in `tools/contract_matrix.py`
(`GOLDEN`):

| Element | Assignment | Reference | Pins |
|---|---|---|---|
| `c1_f1`, `c1_f2` | `Figure 1-1`, `Figure 1-2` | same | several figures in one clause count within the clause |
| `c1_t1`, `c1_t2` | `Table 1-1`, `Table 1-2` | same | several tables in one clause |
| `c1_eq1`, `c1_eq2` | `(1-1)`, `(1-2)` | `Formula (1-1)`, `Formula (1-2)` | several formulae in one clause; parenthesised prefix |
| `c2_f1` | `Figure 2-1` | `Figure 2-1` | a single-figure clause restarts at one with its own clause prefix |
| `c3_s1_f1` | `Figure 3-1` | `Figure 3-1` | a figure in a subclause takes the enclosing clause's prefix and sequence |
| `c3_s1_f1_n1` | `NOTE` | `Figure 3-1, NOTE` | a note inside the figure binds the figure context and cites the clause-prefixed figure |
| `c3_s1_f1_a` | `Figure 3-1 a)` | `Figure 3-1 a)` | subfigures inherit the clause-prefixed figure number |
| `c3_t1`, `c3_eq1` | `Table 3-1`, `(3-1)` | `Table 3-1`, `Formula (3-1)` | clause 3's table and formula restart after clause 1's |
| `ax_a_f1`, `ax_a_t1`, `ax_a_eq1` | `Figure A.1`, `Table A.1`, `(A.1)` | `Figure A.1`, `Table A.1`, `Formula (A.1)` | annex numbering unchanged |

### Interpretations and non-modelled forms

1. **Annexes keep the annex-letter numbering.** 28.3.1, 29.3 and 27.3
   each state the annex rule as a separate sentence (numbering restarts
   and is preceded by the annex letter: `Figure A.1`, `Table A.1`,
   `(A.1)`), and the Q&A forbids mixing the default system in the body
   with the alternative in an annex ("No, the same system has to be
   used consistently throughout the document"). No public source gives
   a hyphenated annex form such as `Figure A.1-1`; the conservative
   reading implemented here is that the alternative applies to body
   clauses only, and annex figures, tables and formulae keep the
   Directives' annex-letter numbering (`Figure A.1`, `Table A.1`,
   `Formula (A.1)`). The consistency requirement is met at the document
   level: the variant profile is chosen for the whole document.
2. **Subclause-carried assets take the clause prefix.** The Directives
   define the second number as "the sequence of figures [tables,
   formulae] in the clause"; the clause is the unit, so a figure in
   subclause 3.1 is `Figure 3-1` within clause 3's sequence, not
   `Figure 3.1-1`. The profile binds the three asset labellers to
   `ClauseContext`, so their counters are scoped to the clause element.
3. **Continuation forms are not modelled.** Part 2:2021 also describes
   page-continuation designations: when a figure is continued over
   several pages, "it can be useful to repeat the figure designation,
   followed by the title (optional) and by '(1 of #)', where # is the
   total number of pages on which the figure appears" (28.3.1, EXAMPLE
   `Figure x (1 of #)`); for a table continued over several pages, "it
   can be useful to indicate the continuation" (29.3, EXAMPLE 1
   `Table x (continued)`, EXAMPLE 2 `Table x (1 of #)`). These are
   page-layout repetitions of an existing designation, not distinct
   labels, and the MN 112 content tree carries no representation of
   page continuations; the profile declares no template for them and no
   vector pins them. They are recorded here as not modelled.
4. **The alternative is a document-wide choice, not a per-element
   override.** The Directives say the chosen system "shall be
   consistent within any given series" and the Q&A says throughout the
   document; the variant is therefore a separate profile, not a
   template condition on the default profile.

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
pins every resolved behavior in the vector sets. The alternative
clause-prefixed numbering permitted by the ninth edition (rule 16) is
now a declared variant, `iso_iec_clause_prefixed_label_style`, proven
by `clause-prefixed-tree` on the hyphen separator the IEC Q&A requires;
its page-continuation forms (`Figure x (1 of #)`, `Table x (continued)`)
are recorded as not modelled, and annex numbering stays annex-lettered
as the Directives' annex rule states. The 2026 Amendment 1 (management
system standards, Clause 35) leaves these numbering rules unchanged.
The ISO/IEC LADL profile set now covers every labeling rule in the
ISO/IEC Directives, Part 2 that a MN 112 labeling engine is
responsible for.
