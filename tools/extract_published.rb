# frozen_string_literal: true

# Extracts the numbering a published Metanorma HTML document carries into
# a published-numbering fixture (kaleidl/kaleidl-testsuite#84, the
# real-standards corpus): every numbered heading — clauses, subclauses,
# annexes ("Annex X" / "Annexe X") — and every "Figure X — …" /
# "Table X — …" / "Tableau X — …" caption, in document order.
#
#   ruby tools/extract_published.rb PUBLISHED.html \
#     [--language en] [--document TEXT] [--published-html URL] > OUT.json
#
# No gems: the heading and caption markup is plain HTML, so the extractor
# strips the tags and decodes the character entities around the numbers
# (the captions carry a no-break space before the title).

require "json"

html_path = ARGV.shift
unless html_path
  abort "usage: extract_published.rb PUBLISHED.html [--language en] [--document TEXT] [--published-html URL]"
end

options = { "language" => "en" }
while (arg = ARGV.shift)
  case arg
  when "--language", "--document", "--published-html"
    options[arg.delete_prefix("--").tr("-", "_")] = ARGV.shift
  else
    abort "unknown option #{arg}"
  end
end

html = File.read(html_path, encoding: "UTF-8")

NUMBER = /(?:[A-Z]\.)?\d+(?:\.\d+)*/
CAPTION_NUMBER = /[A-Z]\.\d+(?:\.\d+)*|\d+(?:\.\d+)*|[A-Z]/

# Removes every `<...>` tag from +fragment+ — the same removal as
# `gsub(/<[^>]*>/, "")`, everything from a `<` through the next `>` is
# dropped and a `<` with no following `>` stays literal text. The scan is
# explicit rather than a regex substitution, so no replacement can splice
# a new tag together from the text around a removed one
# (rb/incomplete-multi-character-sanitization).
def strip_tags(fragment)
  out = +""
  cursor = 0
  index = 0
  while (index = fragment.index("<", index))
    closing = fragment.index(">", index + 1)
    break unless closing

    out << fragment[cursor...index]
    index = closing + 1
    cursor = index
  end
  out << fragment[cursor..]
  out
end

def text_of(fragment)
  strip_tags(fragment)
    .gsub(/&#x([0-9a-f]+);/i) { [Regexp.last_match(1).to_i(16)].pack("U") }
    .gsub(/&#(\d+);/) { [Regexp.last_match(1).to_i].pack("U") }
    .gsub("&nbsp;", " ").gsub("&amp;", "&").gsub("&lt;", "<").gsub("&gt;", ">")
    .gsub(/[  ]/, " ")
    .gsub(/\s+/, " ")
    .strip
end

sections = html.scan(/<h[1-6]\b[^>]*>(.*?)<\/h[1-6]\s*>/m).filter_map do |(inner)|
  text = text_of(inner)
  annex = text.match(/\A(Annex|Annexe)\s+([A-Z])\b/)
  next "#{annex[1]} #{annex[2]}" if annex

  number = text.match(/\A(#{NUMBER})(?=\s|\z)/)
  number && number[1]
end

captioned = lambda do |tag, words|
  html.scan(%r{<#{tag}\b[^>]*>(.*?)</#{tag}\s*>}m).filter_map do |(inner)|
    caption = text_of(inner).match(/\A(?:#{words})\s+(#{CAPTION_NUMBER})\b/)
    caption && caption[1]
  end
end

puts JSON.pretty_generate(
  options.merge(
    "sections" => sections,
    "figures" => captioned.call("figcaption", "Figure"),
    "tables" => captioned.call("caption", "Table|Tableau")
  )
)
