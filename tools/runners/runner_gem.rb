# frozen_string_literal: true

# The fuzz runner of the pure-Ruby reference implementation
# (kaleidl/kaleidl, the gem released through 0.1.8).
#
#   bundle exec ruby tools/runners/runner_gem.rb [--manifest] \
#     <profile.yaml> <tree.json> [labels.json]
#
# Loads the profile, labels the document tree and writes the labels map
# to stdout as JSON: element id -> { "assignment" =>, "reference" => },
# the same two forms as the suite's expected maps (`assignment` is the
# label's `value`, `reference` its `global_value`). Elements the engine
# labeled not at all are absent, exactly as in the expected maps.
#
# With --manifest it writes the label manifest instead
# (kaleidl/kaleidl-rs#85): every labeled element's full Label record
# (assignment, reference, hierarchical, sequence_value, position,
# labeller_id) keyed by element id in document order — the record the
# core's `manifest` bin prints.
#
# The optional third argument is the host label catalog of MN 112 "Label
# catalog messages": message id -> Fluent pattern, the language selection
# of the suite's `-fr` vector runs.
#
require "kaleidl"
require "json"
require_relative "manifest"

args = ARGV.dup
manifest = !args.delete("--manifest").nil?
profile_path, tree_path, labels_path = args
abort "usage: runner_gem.rb [--manifest] <profile.yaml> <tree.json> [labels.json]" if tree_path.nil?

def build(node)
  Kaleidl::ContentElement.new(
    id: node["id"],
    type: node["type"],
    label_context: node["context"],
    number: node["number"],
    children: (node["children"] || []).map { |child| build(child) },
  )
end

def load_catalog(path)
  return {} unless path
  JSON.parse(File.read(path))
end

profile = Kaleidl.load_profile(profile_path)
root = build(JSON.parse(File.read(tree_path))["root"])
labels = Kaleidl::Runtime::Engine.new(profile, labels: load_catalog(labels_path))
  .label(root).labels_by_element_id

if manifest
  $stdout.write(JSON.generate(RunnerManifest.build(root, labels)))
else
  out = labels.transform_values do |label|
    { "assignment" => label.value, "reference" => label.global_value }
  end
  $stdout.write(JSON.generate(out))
end
