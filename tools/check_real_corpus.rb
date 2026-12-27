# frozen_string_literal: true

# Checks the real-standards corpus (kaleidl/kaleidl-testsuite#84): for every
# real/<name>-tree.json with a sibling <name>-labels.json and
# <name>-published.json, compares the kaleidl labels with the numbering the
# published document carries (extracted from the published HTML into the
# *-published.json fixture).
#
#   ruby tools/check_real_corpus.rb [real-dir]
#
# Verdict per document:
# - sections: the published numbered headings (clauses, subclauses, annexes,
#   annex clauses) in document order must equal the kaleidl assignments, in
#   order; any extra kaleidl section beyond the published list is reported.
# - tables: the published table numbers must equal the kaleidl table labels.
# - figures: the same; a published figure number that kaleidl labels as an
#   example is reported as the documented divergence (Metanorma's
#   `:example-caption: Figure` renders a titled example as a Figure, which
#   the ISO/IEC profile's example template — EXAMPLE — does not).
#
# Exits 1 when a section, table or figure comparison fails.

require "json"

REAL_DIR = ARGV[0] ? File.expand_path(ARGV[0]) : File.expand_path("../real", __dir__)
failures = 0

def strip_annex(value)
  value.sub(/\A(Annex|Annexe)\s+/, "")
end

Dir[File.join(REAL_DIR, "*-tree.json")].sort.each do |tree_path|
  base = tree_path.sub(/-tree\.json\z/, "")
  name = File.basename(base)
  labels_path = "#{base}-labels.json"
  published_path = "#{base}-published.json"
  next unless File.exist?(labels_path) && File.exist?(published_path)

  tree = JSON.parse(File.read(tree_path))["root"]
  labels = JSON.parse(File.read(labels_path))
  published = JSON.parse(File.read(published_path))

  sections = []
  figures = []
  tables = []
  example_annexes = []
  walk = lambda do |node, annex_letter = nil|
    type = node["type"]
    label = labels[node["id"]]
    # An example directly under an annex takes no label from the ISO/IEC
    # profile (its example labellers bind to clauses); it is still the
    # element a published "Figure X.n" may stand for.
    example_annexes << annex_letter if type == "example" && annex_letter
    if label
      sections << strip_annex(label["assignment"]) if %w[clause subclause annex].include?(type)
      figures << label["assignment"].sub(/\AFigure\s+/, "") if type == "figure"
      tables << label["assignment"].sub(/\ATable\s+/, "") if type == "table"
      annex_letter = label["assignment"].split.last if type == "annex"
    end
    (node["children"] || []).each { |child| walk.call(child, annex_letter) }
  end
  walk.call(tree)

  published_sections = published["sections"].map { |s| strip_annex(s) }
  section_diffs = []
  published_sections.each_with_index do |want, index|
    got = sections[index]
    section_diffs << "#{index}: published #{want.inspect}, kaleidl #{got.inspect}" if want != got
  end
  extras = sections.drop(published_sections.size)

  table_diffs = published["tables"].sort - tables.sort
  figure_diffs = published["figures"].sort - figures.sort
  example_figures = figure_diffs.select { |number| example_annexes.include?(number.split(".").first) }

  ok = section_diffs.empty? && table_diffs.empty? && (figure_diffs - example_figures).empty?
  failures += 1 unless ok

  puts "#{ok ? 'PASS' : 'FAIL'} #{name}: #{published_sections.size} published sections, " \
       "#{tables.size} tables, #{figures.size} figures"
  section_diffs.each { |diff| puts "  section mismatch #{diff}" }
  puts "  extra kaleidl sections beyond the published list: #{extras.inspect}" unless extras.empty?
  puts "  table mismatches: #{table_diffs.inspect}" unless table_diffs.empty?
  (figure_diffs - example_figures).each { |number| puts "  figure mismatch: published Figure #{number} not labeled as a figure" }
  example_figures.each do |number|
    puts "  documented divergence: published Figure #{number} is a titled example the sample " \
         "renders as a Figure (`:example-caption: Figure`); the ISO/IEC profile's example " \
         "labellers bind to clauses and annex clauses, so the annex-level example takes no label"
  end
end

exit(failures.zero? ? 0 : 1)
