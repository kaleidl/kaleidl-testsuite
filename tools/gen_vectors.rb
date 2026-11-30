# frozen_string_literal: true

# Vector generator: runs the Ruby reference (kaleidl/kaleidl) over a
# testsuite vector document and emits the expected labels map.
#
# Usage: bundle exec ruby gen_vectors.rb <profile.lml> <document.json>
#        <expected-out.json> [labels-json]
#
# The profile is given as the LML realization (the SSOT;
# Kaleidl::ProfileLoader dispatches on the extension, so a .yaml path
# works equally). The document JSON:
# { "root": { type, id, context?, children? } }.
# The optional labels JSON is the host i18n vocabulary handed to
# Runtime::Engine#new(labels:).

require "kaleidl"
require "json"

def build(node)
  Kaleidl::ContentElement.new(
    id: node["id"],
    type: node["type"],
    label_context: node["context"],
    children: (node["children"] || []).map { |child| build(child) },
  )
end

profile_path, document_path, out_path, labels_path = ARGV
labels_path = nil if labels_path.to_s.empty?
profile = Kaleidl::ProfileLoader.load_file(profile_path)
root = build(JSON.parse(File.read(document_path))["root"])
labels = labels_path ? JSON.parse(File.read(labels_path)) : {}
result = Kaleidl::Runtime::Engine.new(profile, labels: labels).label(root)
labeled = result.labels_by_element_id
out = labeled.transform_values do |label|
  { "assignment" => label.value, "reference" => label.global_value }
end
File.write(out_path, JSON.pretty_generate(out))
warn "labeled #{labeled.size} elements -> #{out_path}"
