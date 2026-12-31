# frozen_string_literal: true

# The schema gate: validates every profile, document, expected map,
# label manifest, JSON-LD label manifest, anchors map, document-lint
# findings and label report under vectors/ against the JSON Schema
# artifacts in schemas/ — plus
# the conformance kit's result fixture against
# schemas/conformance.schema.json (kaleidl/kaleidl-testsuite#122) — and
# prints a per-file PASS/FAIL summary. Exits nonzero if any file fails.
#
#   ruby tools/validate_schemas.rb            # the whole vectors/ tree
#   ruby tools/validate_schemas.rb <path>...  # only the named vector files
#
# Requirement: the `json_schemer` gem (JSON Schema draft 2020-12) plus
# Ruby's stdlib `json` and `yaml` (Psych). The suite carries no other
# runtime dependency, so the gem is declared in the minimal `Gemfile` at
# the repository root:
#
#   bundle install && bundle exec ruby tools/validate_schemas.rb
#
# With the gem already installed, plain `ruby tools/validate_schemas.rb`
# works. The CI gate is the `schemas` job in
# `.github/workflows/ci.yml`.
#
# Also checked, beyond what JSON Schema can express:
#
# - each schema is itself a valid draft 2020-12 schema;
# - profile instance names are unique within a document (the loaders
#   refuse a duplicate);
# - element ids are unique within a document tree (the expected maps are
#   keyed by element id);
# - every label manifest (`*-manifest.json`) covers exactly the elements
#   of its expected labels map (`*-labels.json`) and carries the same two
#   label forms for each (the manifest is the map plus the provenance).

require "json"
require "yaml"

begin
  require "json_schemer"
rescue LoadError
  warn "json_schemer is missing: run `bundle install` (or `gem install json_schemer`)"
  exit 2
end

ROOT = File.expand_path("..", __dir__)
SCHEMA_DIR = File.join(ROOT, "schemas")
VECTORS_DIR = File.join(ROOT, "vectors")

# The file classes of the suite and the schema each validates against.
# `labels-*.json` is not a tree but the host i18n vocabulary: it
# validates against the `vocabulary` definition of the document schema.
# The document-lint tree comes before the document class: it is the
# relaxed `lintDocument` definition of the same schema (the tree
# deliberately has missing/duplicate ids to make every lint rule fire).
CLASSES = {
  "profile" => {
    glob: File.join(VECTORS_DIR, "profiles", "*.yaml"),
    schema: "profile.schema.json",
    reader: ->(text) { YAML.safe_load(text, aliases: false) },
    what: "mn112/1 profile, YAML realization"
  },
  "lint_document_tree" => {
    glob: File.join(VECTORS_DIR, "documents", "document-lint-tree.json"),
    schema: "document.schema.json",
    definition: "lintDocument",
    reader: ->(text) { JSON.parse(text) },
    what: "content tree document (relaxed lint definition)"
  },
  "document" => {
    glob: File.join(VECTORS_DIR, "documents", "**", "*-tree.json"),
    schema: "document.schema.json",
    reader: ->(text) { JSON.parse(text) },
    what: "content tree document"
  },
  "vocabulary" => {
    glob: File.join(VECTORS_DIR, "documents", "labels-*.json"),
    schema: "document.schema.json",
    definition: "vocabulary",
    reader: ->(text) { JSON.parse(text) },
    what: "host i18n vocabulary"
  },
  "expected" => {
    glob: File.join(VECTORS_DIR, "expected", "**", "*-labels*.json"),
    schema: "expected.schema.json",
    reader: ->(text) { JSON.parse(text) },
    what: "expected labels map"
  },
  "manifest" => {
    glob: File.join(VECTORS_DIR, "expected", "*-manifest.json"),
    schema: "manifest.schema.json",
    reader: ->(text) { JSON.parse(text) },
    what: "expected label manifest"
  },
  # The JSON-LD projection of a label manifest (kaleidl/kaleidl-testsuite#151):
  # generated from the manifest map by tools/build_jsonld_manifest.py.
  "manifest_jsonld" => {
    glob: File.join(VECTORS_DIR, "expected", "*-manifest-jsonld.json"),
    schema: "label-manifest-jsonld.schema.json",
    reader: ->(text) { JSON.parse(text) },
    what: "expected JSON-LD label manifest (kaleidl-label-manifest-jsonld/1)"
  },
  # The anchors expected map, the document-lint findings and the label
  # report (kaleidl/kaleidl-rs#136, kaleidl/kaleidl-testsuite#123).
  "anchors" => {
    glob: File.join(VECTORS_DIR, "expected", "**", "*-anchors.json"),
    schema: "anchors.schema.json",
    reader: ->(text) { JSON.parse(text) },
    what: "expected anchors map"
  },
  "document_lint" => {
    glob: File.join(VECTORS_DIR, "expected", "document-lint.json"),
    schema: "document-lint.schema.json",
    reader: ->(text) { JSON.parse(text) },
    what: "expected document-lint findings"
  },
  "label_report" => {
    glob: File.join(VECTORS_DIR, "expected", "label-report.json"),
    schema: "label-report.schema.json",
    reader: ->(text) { JSON.parse(text) },
    what: "expected label report"
  },
  # The conformance kit's result document (kaleidl/kaleidl-testsuite#122):
  # the fixture is a `tools/conformance.py` output; the schema is published
  # as schemas/conformance.schema.json and checked here with the rest.
  "conformance" => {
    glob: File.join(ROOT, "tools", "tests", "fixtures", "conformance-result.json"),
    schema: "conformance.schema.json",
    reader: ->(text) { JSON.parse(text) },
    what: "conformance kit result (kaleidl-conformance/1)"
  }
}.freeze

# The structural checks of each file class, as procs returning an array
# of problem strings for a loaded document.
STRUCTURAL = {
  "profile" => lambda do |data|
    instance_names = Array(data["instances"]).map { |instance| instance["name"] }
    duplicates(instance_names, "profile instance name")
  end,
  "document" => lambda do |data|
    ids = []
    collect = lambda do |node|
      ids << node["id"]
      Array(node["children"]).each { |child| collect.call(child) }
    end
    collect.call(data["root"]) if data["root"].is_a?(Hash)
    duplicates(ids, "element id")
  end
}.freeze

def duplicates(values, what)
  values.tally.select { |_, count| count > 1 }.keys
        .map { |value| "duplicate #{what} #{value.inspect}" }
end

# Each label manifest against its expected labels map: the same element
# ids, and the same `assignment` / `reference` per element. Returns the
# problem strings (empty when the pair agrees).
def manifest_pair_problems(manifest_path)
  labels_path = manifest_path.sub(/-manifest\.json\z/, "-labels.json")
  return ["no expected labels map at #{relative(labels_path)}"] unless File.exist?(labels_path)

  manifest = JSON.parse(File.read(manifest_path))
  labels = JSON.parse(File.read(labels_path))
  problems = []
  problems << "element ids differ from #{relative(labels_path)}" if manifest.keys != labels.keys
  manifest.each do |id, entry|
    next if labels[id].nil?

    %w[assignment reference].each do |form|
      if entry[form] != labels[id][form]
        problems << "#{id}: #{form} #{entry[form].inspect} differs from the labels map's #{labels[id][form].inspect}"
      end
    end
  end
  problems
end

# Each JSON-LD label manifest against its label manifest map: one
# ElementLabel per manifest entry, in the manifest's order, with the same
# manifest members (`anchor` null when the manifest omits it). Returns
# the problem strings (empty when the pair agrees).
def manifest_jsonld_pair_problems(jsonld_path)
  manifest_path = jsonld_path.sub(/-manifest-jsonld\.json\z/, "-manifest.json")
  return ["no label manifest map at #{relative(manifest_path)}"] unless File.exist?(manifest_path)

  labels = Array(JSON.parse(File.read(jsonld_path))["labels"])
  manifest = JSON.parse(File.read(manifest_path))
  problems = []
  ids = labels.map { |entry| entry["element"] }
  problems << "element order differs from #{relative(manifest_path)}" if ids != manifest.keys
  labels.each do |entry|
    expected = manifest[entry["element"]]
    next if expected.nil?

    %w[assignment reference hierarchical sequence_value position labeller_id anchor].each do |member|
      if entry[member] != expected[member]
        problems << "#{entry['element']}: #{member} #{entry[member].inspect} " \
                    "differs from the manifest's #{expected[member].inspect}"
      end
    end
  end
  problems
end

def read_schema(file_name, definition = nil)
  schema = JSON.parse(File.read(File.join(SCHEMA_DIR, file_name)))
  return schema unless definition

  # One named definition of a schema, with the same `$defs` table so its
  # internal references keep resolving.
  { "$schema" => schema["$schema"], "$ref" => "#/$defs/#{definition}",
    "$defs" => schema["$defs"] }
end

# json_schemer's classic error output carries a readable message; fall
# back to the location and type when a keyword provides none.
def describe(error)
  error["error"] ||
    [error["data_pointer"], error["type"], error["details"]].compact.join(" ")
end

# Every file matched by a class glob, or — with paths on the command
# line — the named files only. A named path outside vectors/ (a fuzz
# case, for instance: `tools/gen_fuzz_case.py 7 /tmp/case` then
# `tools/validate_schemas.rb /tmp/case/profile.yaml /tmp/case/tree.json`)
# is classified by its file name, so generated cases are held to the
# same schemas as the corpus.
def targets(paths)
  unless paths.empty?
    return paths.filter_map do |path|
      expanded = File.expand_path(path)
      in_corpus = CLASSES.find do |_name, spec|
        Dir[spec[:glob]].include?(expanded)
      end
      [expanded, in_corpus ? in_corpus.first : classify(expanded)]
    end.sort_by(&:first)
  end

  seen = {}
  CLASSES.flat_map do |class_name, spec|
    Dir[spec[:glob]].sort.filter_map do |path|
      expanded = File.expand_path(path)
      # A file matched by an earlier class (the document-lint tree,
      # matched by both its specific class and the document glob)
      # keeps the first class.
      next if seen[expanded]

      seen[expanded] = true
      [expanded, class_name]
    end
  end.sort_by(&:first)
end

# The file class of a path outside vectors/: a profile by extension, a
# content tree otherwise (the `labels-*.json` vocabulary, the expected
# manifest / anchors / lint / label-report artifacts and the document
# lint tree are the document-shaped exceptions).
def classify(path)
  case File.basename(path)
    when /\.ya?ml\z/ then "profile"
    when /\Alabels-.*\.json\z/ then "vocabulary"
    when /-manifest-jsonld\.json\z/ then "manifest_jsonld"
    when /-manifest\.json\z/ then "manifest"
    when /-anchors\.json\z/ then "anchors"
    when /\Adocument-lint-tree\.json\z/ then "lint_document_tree"
    when /\Adocument-lint\.json\z/ then "document_lint"
    when /\Alabel-report\.json\z/ then "label_report"
    when /\.json\z/ then "document"
    else
      warn "cannot classify #{path}: not a profile, document or expected map"
      nil
  end
end

def relative(path)
  path.delete_prefix("#{ROOT}/")
end

BUILTINS_PATH = File.join(ROOT, "data", "builtins.json")
BUILTINS_FORMAT_KINDS = %w[decimal additive bijective_alpha positional enclosed cjk ethiopic].freeze

def validate_builtins(path)
  data = JSON.parse(File.read(path))
  problems = []
  required = %w[schema profile_schema profile_instance_types formats sequences label_vocabulary]
  (required - data.keys).each { |key| problems << "missing top-level key #{key}" }
  problems << "schema must be mn112-builtins/1" unless data["schema"] == "mn112-builtins/1"
  problems << "profile_schema must be mn112/1" unless data["profile_schema"] == "mn112/1"
  formats = data["formats"].is_a?(Hash) ? data["formats"] : {}
  sequences = data["sequences"].is_a?(Hash) ? data["sequences"] : {}
  problems << "expected 34 sequences, got #{sequences.size}" unless sequences.size == 34
  sequences.each do |name, spec|
    props = spec["properties"] || {}
    case spec["type"]
    when "NumericSequence"
      fmt = props["format"] || "decimal"
      problems << "sequence #{name} uses undefined format #{fmt}" unless formats.key?(fmt)
    when "CharacterSequence"
      chars = props["characters"]
      unless chars.is_a?(Array) && !chars.empty? && chars.all? { |c| c.is_a?(String) }
        problems << "sequence #{name} needs a non-empty characters list"
      end
    else
      problems << "sequence #{name} has unknown type #{spec['type'].inspect}"
    end
  end
  formats.each do |name, spec|
    kind = spec["kind"]
    problems << "format #{name} has unknown kind #{kind.inspect}" unless BUILTINS_FORMAT_KINDS.include?(kind)
    if %w[additive].include?(kind) && !spec["table"].is_a?(Array)
      problems << "additive format #{name} needs a table"
    end
    if kind == "enclosed" && !spec["ranges"].is_a?(Array)
      problems << "enclosed format #{name} needs ranges"
    end
  end
  vocabulary = data["label_vocabulary"]
  unless vocabulary.is_a?(Hash) && vocabulary.values.all? { |v| v.is_a?(String) }
    problems << "label_vocabulary must map keys to string patterns"
  end
  instances = data["profile_instance_types"]
  unless instances.is_a?(Array) && instances.all? { |t| t.is_a?(String) }
    problems << "profile_instance_types must be a string list"
  end
  problems
end

# The profile schema's closed enums mirror the shared builtins data:
# the schema const equals `profile_schema`, the instance `type` enum
# equals `profile_instance_types`, and the `format` enum equals the
# `formats` table. Drift between the schema and the SSOT fails here.
def validate_schema_builtins_links(schema, builtins)
  problems = []
  schema_const = schema.dig("properties", "schema", "const")
  unless schema_const == builtins["profile_schema"]
    problems << "schema const #{schema_const.inspect} differs from " \
                "builtins profile_schema #{builtins['profile_schema'].inspect}"
  end
  types = schema.dig("$defs", "instance", "properties", "type", "enum")
  want_types = builtins["profile_instance_types"]
  if types.is_a?(Array) && want_types.is_a?(Array) && types.sort != want_types.sort
    problems << "instance type enum differs from builtins profile_instance_types " \
                "(missing #{(want_types - types).inspect}, extra #{(types - want_types).inspect})"
  end
  formats = schema.dig("$defs", "numericSequence", "properties", "format", "enum")
  want_formats = builtins["formats"].is_a?(Hash) ? builtins["formats"].keys : []
  if formats.is_a?(Array) && formats.sort != want_formats.sort
    problems << "numericSequence format enum differs from builtins formats " \
                "(missing #{(want_formats - formats).inspect}, extra #{(formats - want_formats).inspect})"
  end
  problems
end

paths = ARGV.grep_v(/\A-/)
files = targets(paths)
schemers = CLASSES.map do |_class_name, spec|
  [spec[:schema], spec[:definition]]
end.uniq.to_h do |file_name, definition|
  [[file_name, definition], JSONSchemer.schema(read_schema(file_name, definition))]
end

# Each schema is checked against the draft 2020-12 meta-schema first: a
# broken schema would otherwise validate nothing at all.
schema_failures = CLASSES.map { |_name, spec| spec[:schema] }.uniq.sort.sum do |file_name|
  errors = JSONSchemer.validate_schema(JSON.parse(File.read(File.join(SCHEMA_DIR, file_name)))).to_a
  if errors.empty?
    puts "PASS  schemas/#{file_name} (valid draft 2020-12 schema)"
    0
  else
    puts "FAIL  schemas/#{file_name} (invalid draft 2020-12 schema)"
    errors.each { |error| puts "      #{describe(error)}" }
    1
  end
end

failures = 0
builtins_problems = validate_builtins(BUILTINS_PATH)
if builtins_problems.empty?
  puts "PASS  data/builtins.json (mn112-builtins/1 shared definitions)"
  link_problems = validate_schema_builtins_links(
    JSON.parse(File.read(File.join(SCHEMA_DIR, "profile.schema.json"))),
    JSON.parse(File.read(BUILTINS_PATH))
  )
  if link_problems.empty?
    puts "PASS  schemas/profile.schema.json (enums tied to data/builtins.json)"
  else
    failures += 1
    puts "FAIL  schemas/profile.schema.json (enums tied to data/builtins.json)"
    link_problems.each { |problem| puts "      #{problem}" }
  end
else
  failures += 1
  puts "FAIL  data/builtins.json (mn112-builtins/1 shared definitions)"
  builtins_problems.each { |problem| puts "      #{problem}" }
end

files.each do |path, class_name|
  spec = CLASSES.fetch(class_name)
  label = "#{relative(path)} (#{spec[:what]})"
  begin
    data = spec[:reader].call(File.read(path))
  rescue StandardError => e
    failures += 1
    puts "FAIL  #{label}: unreadable (#{e.class}: #{e.message})"
    next
  end

  schemer = schemers.fetch([spec[:schema], spec[:definition]])
  problems = schemer.validate(data).map { |error| describe(error) }
  problems.concat(Array(STRUCTURAL[class_name]&.call(data)))
  # A manifest of the corpus is held to its labels map; a generated case
  # validated by name has no sibling map to pair with.
  problems.concat(manifest_pair_problems(path)) if class_name == "manifest" && path.start_with?(VECTORS_DIR)
  problems.concat(manifest_jsonld_pair_problems(path)) if class_name == "manifest_jsonld" && path.start_with?(VECTORS_DIR)
  if problems.empty?
    puts "PASS  #{label}"
  else
    failures += 1
    puts "FAIL  #{label}"
    problems.each { |problem| puts "      #{problem}" }
  end
end

puts "#{files.size - failures}/#{files.size} file(s) PASS against schemas/ " \
     "(profiles, documents, expected maps, label manifests, JSON-LD label manifests, " \
     "anchors maps, document-lint findings, label reports, conformance results)"
exit(failures.zero? && schema_failures.zero? ? 0 : 1)
