# frozen_string_literal: true

# One-off importer from an AsciiDoc document to the content-tree JSON
# (kaleidl/kaleidl-testsuite#84, the real-standards corpus). It runs under
# the kaleidl-ruby bundle, which carries the asciidoctor gem:
#
#   cd kaleidl-ruby && bundle exec ruby ../kaleidl-testsuite/tools/import_asciidoc.rb \
#     DOCUMENT.adoc OUT.json
#
# The mapping mirrors the Asciidoctor adapter (kaleidl-ruby
# examples/asciidoctor_numbering.rb): top-level sections become clauses
# (ClauseContext), deeper ones subclauses, `[appendix]` sections annexes
# (AnnexContext) whose own sections are annex clauses (AnnexClauseContext)
# and subclauses; a titled image block a figure, a table a table, an
# example block an example, a NOTE admonition a note, ordered/unordered
# lists a list (ListContext) with their items.
#
# Four normalizations follow the published Metanorma rendering rather than
# plain Asciidoctor: an `Introduction` section and the bibliography
# section (a `[bibliography]` section titled "Bibliography") are skipped
# as front/back matter; once an `[appendix]` section begins, later
# top-level sections stay annexes (Metanorma numbers them Annex B,
# Annex C, … without an attribute on every one); a `[%inline-header]`
# heading is a run-in list term, not a numbered subclause; and every
# block-level image is a figure — Metanorma captions an untitled one
# "Figure N" — while an image inside an example is the example's
# content.

require "asciidoctor"
require "json"

source, out_path = ARGV
abort "usage: import_asciidoc.rb DOCUMENT.adoc OUT.json" unless out_path

document = Asciidoctor.load_file(source, safe: :safe)

seq = 0
ids = {}
pairs = []

register = lambda do |node, type, context|
  id = node.id.to_s
  if id.empty? || ids.key?(id)
    seq += 1
    id = "kaleidl-#{seq}"
  end
  ids[id] = node
  pairs << [node, id]
  element = { "type" => type, "id" => id }
  element["context"] = context if context
  element
end

children_for = nil
block_element = nil
list_element = nil

children_for = lambda do |parent, annex:, depth:|
  parent.blocks.filter_map do |block|
    if block.context == :section
      # A run-in (`[%inline-header]`) heading is a list term in the
      # published rendering, not a numbered subclause.
      next if block.attributes.key?("inline-header-option")

      type = depth.zero? ? "clause" : "subclause"
      context = depth.zero? ? (annex ? "AnnexClauseContext" : "ClauseContext") : nil
      element = register.call(block, type, context)
      element["children"] = children_for.call(block, annex: annex, depth: depth + 1)
      element
    else
      block_element.call(block, annex: annex, depth: depth)
    end
  end
end

block_element = lambda do |block, annex:, depth:|
  case block.context
  # A block-level image is a figure whether or not it is captioned: for an
  # untitled image Metanorma publishes the bare caption "Figure N" (the
  # ISO guide sample's only figure is one). An image inside an example is
  # the example's content — the example is a leaf and its images are
  # never visited.
  when :image then register.call(block, "figure", nil)
  when :table then register.call(block, "table", nil)
  # An example is a leaf: its own images are the example's content.
  when :example then register.call(block, "example", nil)
  when :admonition then block.style == "NOTE" ? register.call(block, "note", nil) : nil
  when :olist then list_element.call(block, ordered: true)
  when :ulist then list_element.call(block, ordered: false)
  end
end

list_element = lambda do |block, ordered:|
  element = register.call(block, "list", "ListContext")
  item_type = ordered ? "list_item_ordered_level1" : "list_item_unordered"
  element["children"] = block.items.map { |item| register.call(item, item_type, nil) }
  element
end

annex_element = lambda do |block|
  element = register.call(block, "annex", "AnnexContext")
  element["children"] = children_for.call(block, annex: true, depth: 0)
  element
end

clause_element = lambda do |block|
  element = register.call(block, "clause", "ClauseContext")
  element["children"] = children_for.call(block, annex: false, depth: 1)
  element
end

annexes_started = false
top_children = document.blocks.filter_map do |block|
  if block.context == :section
    title = block.title.to_s.strip
    next if title == "Introduction"
    # The bibliography: a `[bibliography]` section titled so, or one after
    # the annex run (the English sample styles "Normative References" with
    # `[bibliography]` too, and the published rendering numbers it as a clause).
    next if block.sectname == "bibliography" &&
      (annexes_started || title.match?(/\A(Bibliography|Bibliographie)\z/i))

    if block.sectname == "appendix"
      annexes_started = true
      annex_element.call(block)
    elsif annexes_started
      # Metanorma keeps a run of annexes without an attribute on each.
      annex_element.call(block)
    else
      clause_element.call(block)
    end
  else
    block_element.call(block, annex: false, depth: 0)
  end
end

root = {
  "type" => "document", "id" => "doc", "context" => "DocumentContext",
  "children" => top_children
}
name = File.basename(out_path, ".json").sub(/-tree\z/, "")
File.write(out_path, JSON.pretty_generate({
  "name" => name,
  "description" => "Imported from #{File.basename(source)} by tools/import_asciidoc.rb " \
                   "(kaleidl/kaleidl-testsuite#84, the real-standards corpus).",
  "root" => root
}) + "\n")
warn "imported #{pairs.size} labeled elements -> #{out_path}"
