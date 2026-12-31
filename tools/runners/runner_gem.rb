# frozen_string_literal: true

# The fuzz runner of the pure-Ruby reference implementation
# (kaleidl/kaleidl, the gem released through 0.1.8).
#
#   bundle exec ruby tools/runners/runner_gem.rb [--manifest] [--relabel] \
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
relabel = !args.delete("--relabel").nil?
profile_path, tree_path, labels_path = args
abort "usage: runner_gem.rb [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]" if tree_path.nil?

# With --relabel the reference has no relabel of its own: it labels the
# EDITED tree in full — the fuzzer's deterministic edit (tools/fuzz.sh
# --relabel: the root's first child, or the root, plus one appended copy
# of its first child, the copy's id suffixed `--added`) applied here —
# so every relabeling row is diffed against a full walk of the same tree.
def fuzz_edit(root)
  children = root["children"] || []
  has_children = !children.empty?
  node = has_children ? children[0] : root
  replacement = Marshal.load(Marshal.dump(node))
  node_children = replacement["children"] || []
  template = if node_children.empty?
               Marshal.load(Marshal.dump(replacement)).merge("children" => [])
             else
               Marshal.load(Marshal.dump(node_children[0]))
             end
  added = Marshal.load(Marshal.dump(template))
  added["id"] = "#{template['id']}--added"
  added["children"] = []
  replacement["children"] = node_children + [added]
  return Marshal.load(Marshal.dump(replacement)) unless has_children

  edited = Marshal.load(Marshal.dump(root))
  edited["children"][0] = replacement
  edited
end

def build(node)
  Kaleidl::ContentElement.new(
    id: node["id"],
    type: node["type"],
    label_context: node["context"],
    definition: node["definition"],
    number: node["number"],
    target: node["target"],
    children: (node["children"] || []).map { |child| build(child) },
  )
end

def load_catalog(path)
  return {} unless path
  JSON.parse(File.read(path))
end

profile = Kaleidl.load_profile(profile_path)
root_json = JSON.parse(File.read(tree_path))["root"]
root_json = fuzz_edit(root_json) if relabel
root = build(root_json)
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
