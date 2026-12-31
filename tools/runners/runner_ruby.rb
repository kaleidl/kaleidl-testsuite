# frozen_string_literal: true

# The fuzz and conformance runner of the Ruby native runtime
# (kaleidl/kaleidl-ruby, the magnus-backed gem that continues the
# reference's gem record).
#
#   RUBYLIB=<kaleidl-ruby>/lib ruby tools/runners/runner_ruby.rb \
#     [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]
#   RUBYLIB=<kaleidl-ruby>/lib ruby tools/runners/runner_ruby.rb \
#     --manifest-jsonld <profile.yaml> <tree.json> [labels.json]
#   RUBYLIB=<kaleidl-ruby>/lib ruby tools/runners/runner_ruby.rb \
#     --lint-document <tree.json>
#   RUBYLIB=<kaleidl-ruby>/lib ruby tools/runners/runner_ruby.rb \
#     --label-report <profile.yaml> <tree.json> [labels.json]
#
# Loads the profile, labels the document tree and writes the labels map
# to stdout as JSON: element id -> { "assignment" =>, "reference" => },
# the same two forms as the suite's expected maps. Elements the engine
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
# `Kaleidl::Engine#manifest_jsonld_json` — the `LabelManifest`
# envelope (`@context`, `@type`, `schema`, `labels`) with one
# `ElementLabel` per manifest entry, in document order, pretty-printed
# with a trailing newline; the fixtures
# `vectors/expected/*-manifest-jsonld.json` are the exact output the
# conformance kit compares.
#
# With --relabel the run is the incremental relabel (kaleidl/kaleidl-rs#91):
# the tree is labeled, the fuzzer's deterministic edit is applied (the
# root's first child, or the root, plus one appended copy of its first
# child, its id suffixed `--added`) and only that subtree is re-labeled
# through `Engine#relabel`; the output is the edited tree's labels. The
# same edit on every runtime, so tools/fuzz.sh --relabel diffs the
# relabels against each other and against the reference's full label.
#
# With --lint-document it writes the document-lint findings array
# (kaleidl/kaleidl-rs#136) of the document — no profile is loaded:
# `[ { "code", "severity", "element", "message" } ]` in depth-first
# pre-order, per element in the fixed rule order.
#
# With --label-report it writes the error-tolerant label report
# (kaleidl/kaleidl-rs#136): `{ "labels", "anchors", "errors" }` —
# `Engine#label_report`'s partial result (`labels` and `anchors` keyed by
# element id in document order) and its ordered per-element errors
# (`{ "element", "code", "message" }`).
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
require_relative "manifest"

USAGE = <<~TEXT
  usage: runner_ruby.rb [--manifest] [--relabel] <profile.yaml> <tree.json> [labels.json]
         runner_ruby.rb --manifest-jsonld <profile.yaml> <tree.json> [labels.json]
         runner_ruby.rb --lint-document <tree.json>
         runner_ruby.rb --label-report <profile.yaml> <tree.json> [labels.json]
TEXT

# Builds the document JSON into typed Kaleidl::ContentElement
# instances — the runtime's documented primary API, exercised by every
# differential fuzz and vector run.
def build_element(node)
  element = Kaleidl::ContentElement.new(
    id: node["id"], type: node["type"], context: node["context"],
    definition: node["definition"], number: node["number"],
    target: node["target"]
  )
  (node["children"] || []).each { |child| element.add_child(build_element(child)) }
  element
end

# The entries of an element-id -> value map keyed in document order
# (the native engine's map comes from a HashMap): walking the tree
# keeps the first position of a repeated id and the map's last value,
# matching the core's labels_by_element_id / anchors_by_element_id.
def in_document_order(tree, entries)
  out = {}
  tree.each do |element|
    id = element.id
    next if id.nil? || id.empty?
    next unless entries.key?(id)

    out[id] = entries[id]
  end
  out
end

# The fuzzer's deterministic edit (tools/fuzz.sh --relabel): the root's
# first child (or the root when it has none) with one appended copy of
# its first child, the copy's id suffixed `--added`. Returns the replaced
# node's path, its replacement and the edited root.
def fuzz_edit(root)
  children = root["children"] || []
  has_children = !children.empty?
  path = has_children ? [0] : []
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
  edited = Marshal.load(Marshal.dump(root))
  if has_children
    edited["children"][0] = Marshal.load(Marshal.dump(replacement))
  else
    edited = Marshal.load(Marshal.dump(replacement))
  end
  [path, replacement, edited]
end

args = ARGV.dup
manifest = !args.delete("--manifest").nil?
manifest_jsonld = !args.delete("--manifest-jsonld").nil?
relabel = !args.delete("--relabel").nil?
lint_document = !args.delete("--lint-document").nil?
label_report = !args.delete("--label-report").nil?

if lint_document
  abort USAGE unless args.length == 1
  root = JSON.parse(File.read(args[0]))["root"]
  findings = Kaleidl.lint_document(build_element(root))
  $stdout.write(JSON.generate(findings.map(&:to_h)))
  exit 0
end

profile_path, tree_path, labels_path = args
abort USAGE if tree_path.nil? || args.length > 3

profile = Kaleidl.load_profile(profile_path)
root = JSON.parse(File.read(tree_path))["root"]
tree = build_element(root)
catalog = labels_path ? JSON.parse(File.read(labels_path)) : {}
engine = Kaleidl::Engine.new(profile, catalog)

if label_report
  report = engine.label_report(tree)
  labels = in_document_order(tree, report.result.labels_by_element_id)
  out = {
    "labels" => labels.transform_values do |label|
      { "assignment" => label.value, "reference" => label.reference }
    end,
    "anchors" => in_document_order(tree, report.result.anchors_by_element_id),
    "errors" => report.errors.map(&:to_h),
  }
  $stdout.write(JSON.generate(out))
  exit 0
end

engine.label(tree)
if relabel
  path, replacement, edited = fuzz_edit(root)
  engine.relabel(path, build_element(replacement))
  tree = build_element(edited)
end
labels = engine.labels_by_element_id

if manifest_jsonld
  $stdout.write(engine.manifest_jsonld_json)
elsif manifest
  $stdout.write(JSON.generate(RunnerManifest.build(tree, labels)))
else
  out = labels.transform_values do |label|
    { "assignment" => label.value, "reference" => label.reference }
  end
  $stdout.write(JSON.generate(out))
end
