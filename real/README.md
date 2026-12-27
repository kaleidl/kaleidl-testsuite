# Real-standards corpus

Published documents converted to the content-tree JSON and labeled with the
ISO/IEC profile, then checked against the numbering the published
document carries (kaleidl/kaleidl-testsuite#84). Not part of the
conformance matrix (`vectors/`): the vectors are the hand-written worked
documents every runtime must reproduce exactly; the corpus is the
evidence that the engine numbers *real* standards the way they were
published.

## Documents

| name | published document | source | published numbering |
| --- | --- | --- | --- |
| `iec-rice-en` | IEC 17301-1:2016 *Cereals and pulses – Specifications and test methods for rice* (English sample) | [metanorma/mn-samples-iec](https://github.com/metanorma/mn-samples-iec) `sources/iec-rice-en.adoc` at `506c147` | [published HTML](https://metanorma.github.io/mn-samples-iec/documents/iec-rice-en.html) |
| `iec-rice-fr` | the same standard, French sample | `sources/iec-rice-fr.adoc` at `506c147` | [published HTML](https://metanorma.github.io/mn-samples-iec/documents/iec-rice-fr.html) |

Files per document: `<name>-tree.json` (the imported content tree, the
`vectors/documents` shape), `<name>-labels.json` (the core's labels, the
`vectors/expected` shape — `assignment` and `reference` per element),
`<name>-published.json` (the numbering extracted from the published
HTML: every numbered heading in document order, the figure and table
captions).

## Verification

    ruby tools/check_real_corpus.rb

Both documents: **all 62 published numbered headings reproduced exactly,
in order** — clauses 1–9, every subclause (3.1 … 6.5.2.3), annexes A–E
(A–D in French) and every annex clause (A.1 … B.7) — and both tables
(`Table 1`, `Table D.1`). Two documented divergences remain, both about
what the *sample* does rather than about a number:

- `Figure C.2` — in the source it is a titled example block; the sample
  sets `:example-caption: Figure`, so Metanorma renders it as a figure.
  The ISO/IEC profile's example labellers bind to clauses and annex
  clauses, so an example placed directly under an annex takes no label.
  `Figure A.1` and `Figure C.1` (captioned images) are reproduced.
- `E.1` (English only) — the sample's `[%appendix] === Appendix 1`
  inside Annex E, which the published HTML renders as the run-in
  "Appendix 1 Appendix 1" heading; the importer maps it as an annex
  clause and kaleidl numbers it.

The importer follows the published rendering rather than plain
Asciidoctor in four places (front/back matter skipped, the annex run
continued, `[%inline-header]` run-in headings not numbered, only
captioned images counted as figures); the rules are documented at the
head of `tools/import_asciidoc.rb`.

## Regenerating

The importer runs under the kaleidl-ruby bundle (the asciidoctor gem is
its development dependency); the labels come from the core's
`gen_vectors` bin:

    git clone https://github.com/metanorma/mn-samples-iec /tmp/mn-samples-iec
    cd kaleidl-ruby && bundle exec ruby ../kaleidl-testsuite/tools/import_asciidoc.rb \
      /tmp/mn-samples-iec/sources/iec-rice-en.adoc \
      ../kaleidl-testsuite/real/iec-rice-en-tree.json
    kaleidl-rs/target/release/gen_vectors \
      kaleidl-testsuite/vectors/profiles/iso_iec_label_style.lml \
      kaleidl-testsuite/real/iec-rice-en-tree.json \
      kaleidl-testsuite/real/iec-rice-en-labels.json ""

The published-numbering fixtures were extracted from the published HTML
(every `<h1>`–`<h6>` carrying a number, `Annex X` / `Annexe X`, and the
`Figure X — …` / `Table X — …` / `Tableau X — …` captions), in document
order; `tools/check_real_corpus.rb` is the comparison.
