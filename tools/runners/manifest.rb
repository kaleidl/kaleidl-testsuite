# frozen_string_literal: true

# The label manifest shared by the Ruby runners (kaleidl/kaleidl-rs#85):
# only the tree walk lives here, because the two Ruby engines name the
# label parts differently (`reference` / `global_value` are aliases both
# ways) and neither orders its labels-by-element-id map by document.
#
# The manifest is the record the core's `manifest` bin prints: every
# labeled element's full Label record keyed by element id, in document
# order — `assignment` (the value), `reference`, `hierarchical` (the
# ancestor-chain path), `sequence_value`, `position`, `labeller_id` and
# `anchor` (the rendered document-unique anchor, null when the labeller
# declares none, kaleidl/kaleidl-rs#136).
module RunnerManifest
  module_function

  def entry(label)
    {
      "assignment" => label.value,
      "reference" => label.reference,
      "hierarchical" => label.hierarchical,
      "sequence_value" => label.sequence_value,
      "position" => label.position,
      "labeller_id" => label.labeller_id,
      "anchor" => label.anchor,
    }
  end

  # Walks the ContentElement tree depth-first; an element with no label
  # is absent, one without an id is skipped (the core bin's rule).
  def build(root, labels)
    out = {}
    root.each do |element|
      next if element.id.nil? || element.id.empty?

      label = labels[element.id]
      out[element.id] = entry(label) if label
    end
    out
  end
end
