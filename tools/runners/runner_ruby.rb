# frozen_string_literal: true

# The fuzz runner of the Ruby native runtime (kaleidl/kaleidl-ruby, the
# magnus-backed gem that continues the reference's gem record).
#
#   RUBYLIB=<kaleidl-ruby>/lib ruby tools/runners/runner_ruby.rb \
#     <profile.yaml> <tree.json> [labels.json]
#
# Loads the profile, labels the document tree and writes the labels map
# to stdout as JSON: element id -> { "assignment" =>, "reference" => },
# the same two forms as the suite's expected maps. Elements the engine
# labeled not at all are absent, exactly as in the expected maps.
#
# The optional third argument is the host label catalog of MN 112 "Label
# catalog messages": message id -> Fluent pattern, the language selection
# of the suite's `-fr` vector runs.
#
# There is no pure-Ruby fallback in this runtime: the compiled extension
# must be present (lib/kaleidl/<abi>/kaleidl_ruby, or the flat
# lib/kaleidl/kaleidl_ruby of a source build). tools/fuzz.sh skips this
# runner when it is not — it never builds it.

require "kaleidl"
require "json"

# Builds the document JSON into typed Kaleidl::ContentElement
# instances — the runtime's documented primary API, exercised by every
# differential fuzz and vector run.
def build_element(node)
  element = Kaleidl::ContentElement.new(
    id: node["id"], type: node["type"], context: node["context"],
    definition: node["definition"], number: node["number"]
  )
  (node["children"] || []).each { |child| element.add_child(build_element(child)) }
  element
end

profile_path, tree_path, labels_path = ARGV
abort "usage: runner_ruby.rb <profile.yaml> <tree.json> [labels.json]" if tree_path.nil?

profile = Kaleidl.load_profile(profile_path)
tree = build_element(JSON.parse(File.read(tree_path))["root"])
catalog = labels_path ? JSON.parse(File.read(labels_path)) : {}
labels = Kaleidl::Engine.new(profile, catalog).label(tree).labels_by_element_id

out = labels.transform_values do |label|
  { "assignment" => label.value, "reference" => label.reference }
end
$stdout.write(JSON.generate(out))
