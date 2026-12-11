# frozen_string_literal: true

# The schema gate: validates every profile, document and expected map
# under vectors/ against the JSON Schema artifacts in schemas/, and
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
#   keyed by element id).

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
CLASSES = {
  "profile" => {
    glob: File.join(VECTORS_DIR, "profiles", "*.yaml"),
    schema: "profile.schema.json",
    reader: ->(text) { YAML.safe_load(text, aliases: false) },
    what: "mn112/1 profile, YAML realization"
  },
  "document" => {
    glob: File.join(VECTORS_DIR, "documents", "*-tree.json"),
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
    glob: File.join(VECTORS_DIR, "expected", "*.json"),
    schema: "expected.schema.json",
    reader: ->(text) { JSON.parse(text) },
    what: "expected labels map"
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

  CLASSES.flat_map do |class_name, spec|
    Dir[spec[:glob]].sort.map { |path| [File.expand_path(path), class_name] }
  end.sort_by(&:first)
end

# The file class of a path outside vectors/: a profile by extension, a
# content tree otherwise (the `labels-*.json` vocabulary is the one
# document-shaped exception).
def classify(path)
  case File.basename(path)
    when /\.ya?ml\z/ then "profile"
    when /\Alabels-.*\.json\z/ then "vocabulary"
    when /\.json\z/ then "document"
    else
      warn "cannot classify #{path}: not a profile, document or expected map"
      nil
  end
end

def relative(path)
  path.delete_prefix("#{ROOT}/")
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
  if problems.empty?
    puts "PASS  #{label}"
  else
    failures += 1
    puts "FAIL  #{label}"
    problems.each { |problem| puts "      #{problem}" }
  end
end

puts "#{files.size - failures}/#{files.size} file(s) PASS against schemas/ " \
     "(profiles, documents, expected)"
exit(failures.zero? && schema_failures.zero? ? 0 : 1)
