# frozen_string_literal: true

# The fuzz and conformance runner of the pure-Ruby reference implementation
# (kaleidl/kaleidl, the gem released through 0.1.8).
#
#   bundle exec ruby tools/runners/runner_gem.rb [--manifest] [--relabel] \
#     <profile.yaml> <tree.json> [labels.json]
#   bundle exec ruby tools/runners/runner_gem.rb --manifest-jsonld \
#     <profile.yaml> <tree.json> [labels.json]
#   bundle exec ruby tools/runners/runner_gem.rb --lint-document <tree.json>
#   bundle exec ruby tools/runners/runner_gem.rb --label-report \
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
# labeller_id, anchor) keyed by element id in document order — the
# record the core's `manifest` bin prints.
#
# With --manifest-jsonld it writes the JSON-LD label manifest
# (kaleidl-label-manifest-jsonld/1, docs/jsonld.md) instead:
# `Kaleidl::Runtime::Engine#manifest_jsonld_json` — the `LabelManifest`
# envelope (`@context`, `@type`, `schema`, `labels`) with one
# `ElementLabel` per manifest entry, in document order, pretty-printed
# with a trailing newline; the fixtures
# `vectors/expected/*-manifest-jsonld.json` are the exact output the
# conformance kit compares.
#
# With --lint-document it writes the document-lint findings array
# (kaleidl/kaleidl-rs#136) of the document — no profile is loaded:
# `[ { "code", "severity", "element", "message" } ]` in depth-first
# pre-order, per element in the fixed rule order.
#
# With --label-report it writes the error-tolerant label report
# (kaleidl/kaleidl-rs#136): `{ "labels", "anchors", "errors" }` —
# `Runtime::Engine#label_report`'s partial result (`labels` and `anchors`
# keyed by element id in document order) and its ordered per-element
# errors (`{ "element", "code", "message" }`).
#
# The optional third argument is the host label catalog of MN 112 "Label
# catalog messages": message id -> Fluent pattern, the language selection
# of the suite's `-fr` vector runs.
#
require "kaleidl"
require "json"
require_relative "manifest"

USAGE = <<~TEXT
  usage: runner_gem.rb [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]
         runner_gem.rb --manifest-jsonld <profile.yaml> <tree.json> [labels.json]
         runner_gem.rb --lint-document <tree.json>
         runner_gem.rb --label-report <profile.yaml> <tree.json> [labels.json]
TEXT

args = ARGV.dup
manifest = !args.delete("--manifest").nil?
manifest_jsonld = !args.delete("--manifest-jsonld").nil?
relabel = !args.delete("--relabel").nil?
lint_document = !args.delete("--lint-document").nil?
label_report = !args.delete("--label-report").nil?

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

if lint_document
  abort USAGE unless args.length == 1
  root = JSON.parse(File.read(args[0]))["root"]
  findings = Kaleidl.lint_document(build(root))
  $stdout.write(JSON.generate(findings.map(&:to_hash)))
  exit 0
end

profile_path, tree_path, labels_path = args
abort USAGE if tree_path.nil? || args.length > 3

profile = Kaleidl.load_profile(profile_path)
root_json = JSON.parse(File.read(tree_path))["root"]
root_json = fuzz_edit(root_json) if relabel
root = build(root_json)
catalog = load_catalog(labels_path)

if label_report
  report = Kaleidl::Runtime::Engine.new(profile, labels: catalog)
    .label_report(root)
  out = {
    "labels" => report.result.labels_by_element_id.transform_values do |label|
      { "assignment" => label.value, "reference" => label.global_value }
    end,
    "anchors" => report.result.anchors_by_element_id,
    "errors" => report.errors.map(&:to_hash),
  }
  $stdout.write(JSON.generate(out))
  exit 0
end

engine = Kaleidl::Runtime::Engine.new(profile, labels: catalog)
labels = engine.label(root).labels_by_element_id

if manifest_jsonld
  $stdout.write(engine.manifest_jsonld_json)
elsif manifest
  $stdout.write(JSON.generate(RunnerManifest.build(root, labels)))
else
  out = labels.transform_values do |label|
    { "assignment" => label.value, "reference" => label.global_value }
  end
  $stdout.write(JSON.generate(out))
end
