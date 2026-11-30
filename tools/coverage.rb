# frozen_string_literal: true

# Profile-instance coverage: which declared instances are exercised by
# the vector documents. Usage:
#   bundle exec ruby coverage.rb <profile.yaml> <documents-dir>

require "kaleidl"
require "json"

profile_path, documents_dir = ARGV
profile = Kaleidl::ProfileLoader.load_file(profile_path)

used_labellers = Hash.new(0)
used_templates = Hash.new(0)
used_sequences = Hash.new(0)
used_contexts = Hash.new(0)

Dir[File.join(documents_dir, "*.json")].sort.each do |document_path|
  next if File.basename(document_path) == "labels-fr.json"
  doc = JSON.parse(File.read(document_path))
  root = doc["root"]
  next unless root

  # walk the tree resolving labellers the way the engine does
  resolved = Kaleidl::Runtime::Resolver.new(profile)
  engine_walk = lambda do |element, ancestors|
    context = element["context"]
    candidates = if context
      resolved.labeller_for_context(context, element["type"])
    end
    labeller = candidates
    if labeller.nil?
      ancestors.reverse_each do |declared|
        next unless declared
        labeller = resolved.labeller_for_context(declared, element["type"])
        break if labeller
      end
    end
    if labeller
      name = resolved.instance_name_of(labeller)
      used_labellers[name] += 1
      Array(labeller.template).each { |t| used_templates[t.pattern] += 1 }
      Array(labeller.global_template).each { |t| used_templates[t.pattern] += 1 }
      used_sequences[labeller.sequence] += 1 if labeller.sequence
      used_contexts[labeller.context] += 1
    end
    ancestors.push(context || ancestors.last)
    Array(element["children"]).each { |child| engine_walk.call(child, ancestors) }
    ancestors.pop
  end
  engine_walk.call(root, [])
end

puts "== #{File.basename(profile_path)} (documents: #{Dir[File.join(documents_dir, '*.json')].reject { |p| File.basename(p) == 'labels-fr.json' }.count})"
puts "-- labellers"
profile.labeller_names.sort.each do |name|
  count = used_labellers[name] || 0
  puts format("  %-40s %s", name, count.zero? ? "UNUSED" : "used x#{count}")
end
puts "-- builtin sequences referenced"
profile.sequence_names.sort.each do |name|
  count = used_sequences[name] || 0
  puts format("  %-40s %s", name, count.zero? ? "UNUSED" : "used x#{count}")
end
