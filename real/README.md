# Real-standards corpus

Published documents converted to the content-tree JSON and labeled with the
ISO/IEC profile, then checked against the numbering the published
document carries (kaleidl/kaleidl-testsuite#84; grown for
kaleidl/kaleidl-ruby#119). Not part of the conformance matrix
(`vectors/`): the vectors are the hand-written worked documents every
runtime must reproduce exactly; the corpus is the evidence that the
engine numbers *real* standards the way they were published.

## Documents

| name | published document | source | published numbering |
| --- | --- | --- | --- |
| `iec-rice-en` | IEC 17301-1:2016 *Cereals and pulses – Specifications and test methods for rice* (English sample) | [metanorma/mn-samples-iec](https://github.com/metanorma/mn-samples-iec) `sources/iec-rice-en.adoc` at `506c147` | [published HTML](https://metanorma.github.io/mn-samples-iec/documents/iec-rice-en.html) |
| `iec-rice-fr` | the same standard, French sample | `sources/iec-rice-fr.adoc` at `506c147` | [published HTML](https://metanorma.github.io/mn-samples-iec/documents/iec-rice-fr.html) |
| `iso-guide-en` | ISO guide sample — *Guidelines for addressing climate change in standards* (the ISO Guide template) | [metanorma/mn-samples-iso](https://github.com/metanorma/mn-samples-iso) `sources/guide/document.adoc` at `682dfb7` | [published HTML](https://metanorma.github.io/mn-samples-iso/documents/guide/document.html) |
| `iso-ts-en` | ISO technical-specification sample | `sources/technical-specification/document.adoc` at `682dfb7` | [published HTML](https://metanorma.github.io/mn-samples-iso/documents/technical-specification/document.html) |
| `iso-tr-en` | ISO technical-report sample | `sources/technical-report/document.adoc` at `682dfb7` | [published HTML](https://metanorma.github.io/mn-samples-iso/documents/technical-report/document.html) |

The national-body samples (`metanorma/mn-samples-gb`,
`metanorma/mn-samples-jis`) publish no rendered document — the GB Pages
site carries only a landing page and the JIS repository has no Pages
site — so they carry no published-numbering fixture and are not corpus
documents.

Files per document: `<name>-tree.json` (the imported content tree, the
`vectors/documents` shape), `<name>-labels.json` (the core's labels, the
`vectors/expected` shape — `assignment` and `reference` per element),
`<name>-published.json` (the numbering extracted from the published
HTML: every numbered heading in document order, the figure and table
captions).

## Verification

    ruby tools/check_real_corpus.rb

IEC rice (en and fr): **all 62 published numbered headings reproduced
exactly, in order** — clauses 1–9, every subclause (3.1 … 6.5.2.3),
annexes A–E (A–D in French) and every annex clause (A.1 … B.7) — and
both tables (`Table 1`, `Table D.1`). Two documented divergences remain,
both about what the *sample* does rather than about a number:

- `Figure C.2` — in the source it is a titled example block; the sample
  sets `:example-caption: Figure`, so Metanorma renders it as a figure.
  The ISO/IEC profile's example labellers bind to clauses and annex
  clauses, so an example placed directly under an annex takes no label.
  `Figure A.1` and `Figure C.1` (captioned images) are reproduced.
- `E.1` (English only) — the sample's `[%appendix] === Appendix 1`
  inside Annex E, which the published HTML renders as the run-in
  "Appendix 1 Appendix 1" heading; the importer maps it as an annex
  clause and kaleidl numbers it.

ISO guide: all 15 published headings (clauses 1–4, 3.1 with its four
definition entries 3.1.1–3.1.4, 3.2, 4.1–4.2.1, Annex A, Annex B) and
`Figure 1` — the guide's only image is untitled and the published
rendering captions it "Figure 1". ISO TS and TR: all 17 headings and
`Figure 1` each.

The `kaleidl` CLI verifies each document as rendered, too
(`kaleidl verify`, kaleidl/kaleidl-ruby#119); CI runs it over every
corpus document:

    kaleidl verify vectors/profiles/iso_iec_label_style.lml \
      real/iso-guide-en-tree.json --labels real/iso-guide-en-labels.json

The importer follows the published rendering rather than plain
Asciidoctor in four places (front/back matter skipped, the annex run
continued, `[%inline-header]` run-in headings not numbered, every
block-level image a figure — Metanorma captions an untitled one "Figure
N"); the rules are documented at the head of `tools/import_asciidoc.rb`.

## Regenerating

The importer runs under the kaleidl-ruby bundle (the asciidoctor gem is
its development dependency); the labels come from the core's
`gen_vectors` bin; the published-numbering fixture comes from
`tools/extract_published.rb`:

    git clone https://github.com/metanorma/mn-samples-iso /tmp/mn-samples-iso
    cd kaleidl-ruby && bundle exec ruby ../kaleidl-testsuite/tools/import_asciidoc.rb \
      /tmp/mn-samples-iso/sources/guide/document.adoc \
      ../kaleidl-testsuite/real/iso-guide-en-tree.json
    kaleidl-rs/target/release/gen_vectors \
      kaleidl-testsuite/vectors/profiles/iso_iec_label_style.lml \
      kaleidl-testsuite/real/iso-guide-en-tree.json \
      kaleidl-testsuite/real/iso-guide-en-labels.json ""
    ruby kaleidl-testsuite/tools/extract_published.rb /tmp/iso-guide-published.html \
      --document "ISO guide sample — metanorma/mn-samples-iso sources/guide/document.adoc (commit 682dfb7)" \
      --published-html "https://metanorma.github.io/mn-samples-iso/documents/guide/document.html" \
      > kaleidl-testsuite/real/iso-guide-en-published.json

`tools/extract_published.rb` reads the published HTML: every heading
carrying a number or an `Annex X` / `Annexe X` label, and every
`Figure X — …` / `Table X — …` / `Tableau X — …` caption, in document
order; `tools/check_real_corpus.rb` is the comparison. It reproduces
the IEC fixtures byte-for-byte.
