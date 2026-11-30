# frozen_string_literal: true

# Realization equivalence check: loads an LML and a YAML realization of
# the same profile and deep-compares the derived instance data (the
# method used by spec/yaml_realization_spec.rb).
#
# Usage: bundle exec ruby check_realization.rb <profile.lml> <profile.yaml>

require "kaleidl"

def instance_data(profile)
  data = { "style" => profile.style.to_hash }
  profile.labeller_names.sort.each do |name|
    data["labeller:#{name}"] = profile.labeller(name).to_hash
  end
  profile.context_names.sort.each do |name|
    data["context:#{name}"] = profile.context(name).to_hash
  end
  profile.template_names.sort.each do |name|
    data["template:#{name}"] = profile.template(name).to_hash
  end
  profile.sequence_names.sort.each do |name|
    data["sequence:#{name}"] = profile.sequence(name).to_hash
  end
  data
end

lml_path, yaml_path = ARGV
lml = instance_data(Kaleidl::ProfileLoader.load_file(lml_path))
yaml = instance_data(Kaleidl::ProfileLoader.load_file(yaml_path))

if yaml == lml
  warn "EQUIVALENT (#{lml.keys.size} instances)"
  exit 0
end

(lml.keys | yaml.keys).sort.each do |key|
  next if lml[key] == yaml[key]

  warn "DIFFERS: #{key}"
  warn "  lml:  #{lml[key].inspect[0, 300]}"
  warn "  yaml: #{yaml[key].inspect[0, 300]}"
end
warn "NOT EQUIVALENT"
exit 1
