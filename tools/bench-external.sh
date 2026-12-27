#!/usr/bin/env bash
# tools/bench-external.sh — kaleidl against the alternatives
# (kaleidl/kaleidl-testsuite#84): the same synthetic standard document
# labeled by Asciidoctor's own `:sectnums:` numbering and by a kaleidl
# profile, timed side by side.
#
#   tools/bench-external.sh [--clauses N] [--rounds R] [--iterations I] \
#     <kaleidl-ruby> [<kaleidl-rs> [<kaleidl-py>]]
#
# The document: N clauses (default 200), each a figure, a table, a note,
# an ordered list and a subclause, plus one annex with its figure and
# clause — generated once as AsciiDoc and as the equivalent content-tree
# JSON (the tree the Asciidoctor adapter derives from that AsciiDoc, so
# the two inputs describe the same document).
#
# What is compared, and what is not:
#
# * The in-process rows measure the SAME work in the SAME Ruby process:
#   Asciidoctor parses the AsciiDoc and converts it to HTML5 — once with
#   its built-in `:sectnums:` numbering, once with numbering driven by a
#   kaleidl profile through the Asciidoctor adapter
#   (kaleidl-ruby examples/asciidoctor_numbering.rb). The difference is
#   the labeling engine; parse and render are common to both rows.
# * The labeling rows measure kaleidl's walk alone — the profile and the
#   tree loaded once, the label run repeated — in the native Ruby runtime
#   and in the Python port (native extension).
# * The process rows measure one command a user runs: start-up, load and
#   everything. Asciidoctor renders a whole HTML document; the kaleidl
#   rows label a pre-parsed tree. They are NOT the same work — the
#   process rows show what each tool costs per invocation, nothing more.
#
# Mean milliseconds per run; in-process rows over --iterations (default
# 10) after one warm-up, process rows over --rounds (default 5). The
# kaleidl rows print the label count they produced, so a row that
# labelled nothing cannot pass for a fast one. A missing toolchain is
# SKIP with the reason and never affects the other rows (tools/bench.sh's
# discovery posture).

set -u

CLAUSES=200
ROUNDS=5
ITERATIONS=10
while [ "$#" -gt 0 ]; do
  case "${1:-}" in
    --clauses) CLAUSES=${2:?--clauses needs a value}; shift 2 ;;
    --rounds) ROUNDS=${2:?--rounds needs a value}; shift 2 ;;
    --iterations) ITERATIONS=${2:?--iterations needs a value}; shift 2 ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
if [ "$#" -lt 1 ] || [ "$#" -gt 3 ]; then
  echo "usage: tools/bench-external.sh [--clauses N] [--rounds R] [--iterations I]" \
       "<kaleidl-ruby> [<kaleidl-rs> [<kaleidl-py>]]" >&2
  exit 2
fi

SUITE_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PROFILE="$SUITE_DIR/vectors/profiles/iso_iec_label_style.yaml"
PROFILE_LML="$SUITE_DIR/vectors/profiles/iso_iec_label_style.lml"
abspath() { (CDPATH= cd -- "$1" 2>/dev/null && pwd) || printf '%s' "$1"; }
RUBY_DIR=$(abspath "$1")
RS_DIR=${2:+$(abspath "$2")}
PY_DIR=${3:+$(abspath "$3")}
have() { command -v "$1" >/dev/null 2>&1; }

WORKDIR=$(mktemp -d) || exit 2
trap 'rm -rf "$WORKDIR"' EXIT HUP INT TERM
ADOC="$WORKDIR/bench.adoc"
TREE="$WORKDIR/bench-tree.json"

# The native runtime's CLDR plural specs read the sealed rhoella-cldr
# data package through RHOELLA_CLDR_DATA (tools/parity.sh's discovery).
if [ -z "${RHOELLA_CLDR_DATA:-}" ]; then
  for candidate in \
    "$SUITE_DIR/../rhoella-cldr/data" \
    "$SUITE_DIR/../../rhoella/rhoella-cldr/data" \
    "$SUITE_DIR/../../rhoella-cldr/data"; do
    if [ -d "$candidate" ]; then export RHOELLA_CLDR_DATA="$candidate"; break; fi
  done
fi

# ---- toolchain discovery ----------------------------------------------------
SKIP_ADOC=""; SKIP_RUBY=""; SKIP_RS=""; SKIP_PY=""
PYCMD=""
[ -d "$RUBY_DIR" ] || SKIP_ADOC="checkout not found: $RUBY_DIR"
[ -n "$SKIP_ADOC" ] || have bundle || SKIP_ADOC="bundle not on PATH"
[ -n "$SKIP_ADOC" ] || [ -f "$RUBY_DIR/Gemfile" ] || SKIP_ADOC="no Gemfile in $RUBY_DIR"
if [ -z "$SKIP_ADOC" ]; then
  # The adapter needs asciidoctor and the native runtime in one process:
  # the runtime's own bundle (the gem's dev dependency).
  if ! (cd "$RUBY_DIR" && bundle exec ruby -e 'require "asciidoctor"; require "kaleidl"' \
      >/dev/null 2>&1); then
    SKIP_ADOC="the bundle in $RUBY_DIR does not load asciidoctor + kaleidl (bundle install; bundle exec rake compile)"
  fi
fi
SKIP_RUBY=$SKIP_ADOC
[ -n "$SKIP_ADOC" ] || [ -f "$RUBY_DIR/examples/asciidoctor_numbering.rb" ] || \
  SKIP_ADOC="no examples/asciidoctor_numbering.rb in $RUBY_DIR (the Asciidoctor adapter)"

[ -n "$RS_DIR" ] || RS_DIR="$SUITE_DIR/../kaleidl-rs"
[ -d "$RS_DIR" ] || SKIP_RS="checkout not found: $RS_DIR"
if [ -z "$SKIP_RS" ]; then
  if [ ! -x "$RS_DIR/target/release/manifest" ]; then
    (cd "$RS_DIR" && cargo build --release --bins >/dev/null 2>&1) || \
      SKIP_RS="cargo build --release --bins failed"
  fi
  [ -n "$SKIP_RS" ] || [ -x "$RS_DIR/target/release/manifest" ] || \
    SKIP_RS="no manifest binary after the build"
fi

[ -n "$PY_DIR" ] || PY_DIR="$SUITE_DIR/../kaleidl-py"
[ -d "$PY_DIR" ] || SKIP_PY="checkout not found: $PY_DIR"
if [ -z "$SKIP_PY" ]; then
  if [ -x "$PY_DIR/.venv/bin/python" ] && \
    "$PY_DIR/.venv/bin/python" -c "import kaleidl" >/dev/null 2>&1; then
    PYCMD="$PY_DIR/.venv/bin/python"
  elif have python3 && python3 -c "import kaleidl" >/dev/null 2>&1; then
    PYCMD="$(command -v python3)"
  fi
  [ -n "$PYCMD" ] || SKIP_PY="no python imports kaleidl (no .venv, or not installed)"
fi

# ---- the document ----------------------------------------------------------
# gen_document <clauses> <adoc-out> <tree-out> — the same standard in the
# two input shapes. The tree mirrors what the Asciidoctor adapter derives
# from the AsciiDoc: a clause carries its blocks (figure, table, note,
# list with three items) and then its subclause; the annex is an annex
# with its clause and figure.
gen_document() {
  python3 - "$@" <<'PY'
import json, sys

clauses, adoc_out, tree_out = int(sys.argv[1]), sys.argv[2], sys.argv[3]

def clause(i):
    adoc = f"""
[[c_{i}]]
== Clause {i}

Clause {i} states the requirements of the benchmark. This paragraph stands
for the prose a real standard carries; its length does not affect the
numbering, but it is what a converter has to render.

[[fig_{i}]]
.The figure of clause {i}
image::arch-{i}.png[alt=Figure {i}]

[[tab_{i}]]
.Parameters of clause {i}
|===
| Parameter | Value

| alpha_{i} | 1
| beta_{i} | 2
|===

[[note_{i}]]
NOTE: A note in clause {i}.

[[list_{i}]]
Items of clause {i}

. First item
. Second item
. Third item

[[c_{i}_s]]
=== General {i}

Clause {i}, general: the subclause restates the scope in one paragraph
and carries no blocks of its own.
"""
    tree = {
        "type": "clause", "id": f"c_{i}", "context": "ClauseContext",
        "children": [
            {"type": "figure", "id": f"fig_{i}"},
            {"type": "table", "id": f"tab_{i}"},
            {"type": "note", "id": f"note_{i}"},
            {
                "type": "list", "id": f"list_{i}", "context": "ListContext",
                "children": [
                    {"type": "list_item_ordered_level1", "id": f"li_{i}_{n}"}
                    for n in (1, 2, 3)
                ],
            },
            {"type": "subclause", "id": f"c_{i}_s"},
        ],
    }
    return adoc, tree

adoc = ["= Synthetic standard\n:doctype: book\n\n"]
children = []
for i in range(1, clauses + 1):
    text, tree = clause(i)
    adoc.append(text)
    children.append(tree)
adoc.append("""
[appendix]
[[annex_a]]
== Extra

[[fig_a1]]
.The annex figure
image::anx.png[alt=Annex figure]

[[annex_a_s]]
=== Detail

The annex detail.
""")
children.append({
    "type": "annex", "id": "annex_a", "context": "AnnexContext",
    "children": [
        {"type": "figure", "id": "fig_a1"},
        {"type": "clause", "id": "annex_a_s", "context": "AnnexClauseContext"},
    ],
})
with open(adoc_out, "w", encoding="utf-8") as out:
    out.write("".join(adoc))
with open(tree_out, "w", encoding="utf-8") as out:
    json.dump({"root": {"type": "document", "id": "doc",
                        "context": "DocumentContext", "children": children}}, out)
PY
}
gen_document "$CLAUSES" "$ADOC" "$TREE" || exit 2

# ---- the harness ------------------------------------------------------------
# time_cmd <cwd> <cmd...> — milliseconds of one subprocess run, printed.
time_cmd() {
  python3 - "$@" <<'PY'
import subprocess, sys, time
cwd, cmd = sys.argv[1], sys.argv[2:]
start = time.perf_counter()
result = subprocess.run(cmd, cwd=cwd, capture_output=True)
elapsed = (time.perf_counter() - start) * 1000.0
if result.returncode != 0:
    sys.stderr.write(result.stderr.decode("utf-8", "replace")[-300:])
sys.stdout.write(f"{elapsed:.2f}")
sys.exit(result.returncode)
PY
}

# process_row <name> <skip> <cwd> <cmd...> — the mean over ROUNDS.
process_row() {
  local name=$1 skip=$2 cwd=$3
  shift 3
  if [ -n "$skip" ]; then printf '| %s | SKIP — %s |\n' "$name" "$skip"; return; fi
  local sum=0 round ms
  for ((round = 1; round <= ROUNDS; round++)); do
    if ! ms=$(time_cmd "$cwd" "$@" 2>"$WORKDIR/err"); then
      printf '| %s | ERROR — %s |\n' "$name" "$(tail -c 200 "$WORKDIR/err" | tr '\n' ' ')"
      return
    fi
    sum=$(python3 -c "print($sum + $ms)")
  done
  printf '| %s | %s |\n' "$name" "$(python3 -c "print(f'{${sum} / ${ROUNDS}:.0f}')")"
}

# warm_ruby <mode> — "<mean ms> <labels>" over ITERATIONS of one Ruby
# in-process run; the label count is what the run produced, so a row that
# labelled nothing cannot pass for a fast one.
#   sectnums  Asciidoctor parses + converts with :sectnums: (built-in)
#   kaleidl   the same, numbered by the kaleidl profile through the
#             adapter; the registry (the profile load) is built once, as a
#             site build does, and reused across documents
#   label     the native runtime's walk over the loaded tree, alone
warm_ruby() {
  (cd "$RUBY_DIR" && bundle exec ruby - "$1" "$PROFILE" "$ADOC" "$TREE" "$ITERATIONS" \
      "$RUBY_DIR/examples/asciidoctor_numbering.rb" <<'RB'
mode, profile_path, adoc_path, tree_path, iterations, adapter = ARGV
iterations = iterations.to_i
require "asciidoctor"
require "kaleidl"
require adapter

def mean_ms(iterations)
  yield # warm-up, untimed
  start = Process.clock_gettime(Process::CLOCK_MONOTONIC)
  iterations.times { yield }
  (Process.clock_gettime(Process::CLOCK_MONOTONIC) - start) * 1000.0 / iterations
end

case mode
when "sectnums"
  source = File.read(adoc_path)
  puts format("%.1f %s", mean_ms(iterations) do
    Asciidoctor.convert(source, safe: :safe, attributes: { "sectnums" => "" })
  end, "built-in numbering")
when "kaleidl"
  source = File.read(adoc_path)
  registry = KaleidlAsciidoctor.registry(profile_path)
  document = Asciidoctor.load(source, safe: :safe, extension_registry: registry)
  labels = KaleidlAsciidoctor.rows(document).size
  puts format("%.1f %d labels", mean_ms(iterations) do
    Asciidoctor.convert(source, safe: :safe, extension_registry: registry)
  end, labels)
when "label"
  require "json"
  profile = Kaleidl.load_profile(profile_path)
  tree = Kaleidl::ContentElement.new(
    type: "document", id: "doc", context: "DocumentContext"
  )
  build = lambda do |node, parent|
    element = Kaleidl::ContentElement.new(
      id: node["id"], type: node["type"], context: node["context"]
    )
    parent.add_child(element)
    (node["children"] || []).each { |child| build.call(child, element) }
  end
  root = JSON.parse(File.read(tree_path))["root"]
  (root["children"] || []).each { |child| build.call(child, tree) }
  engine = Kaleidl::Engine.new(profile)
  puts format("%.1f %d labels", mean_ms(iterations) { engine.label(tree) },
    engine.labels_by_element_id.size)
end
RB
  ) 2>"$WORKDIR/err" || { tail -c 300 "$WORKDIR/err" >&2; return 1; }
}

# warm_python — the Python port's walk over the loaded tree, alone.
warm_python() {
  "$PYCMD" - "$PROFILE" "$TREE" "$ITERATIONS" <<'PY'
import json, sys, time
import kaleidl

profile_path, tree_path, iterations = sys.argv[1], sys.argv[2], int(sys.argv[3])
profile = kaleidl.load_profile(profile_path)

def build(node):
    return kaleidl.Element(
        type=node["type"], id=node["id"], context=node.get("context"),
        children=[build(child) for child in node.get("children", [])],
    )

root = build(json.load(open(tree_path, encoding="utf-8"))["root"])
engine = kaleidl.Engine(profile)
def run():
    return engine.label(root)
run()  # warm-up, untimed
start = time.perf_counter()
for _ in range(iterations):
    run()
print(f"{(time.perf_counter() - start) * 1000.0 / iterations:.1f} {len(engine.result)} labels")
PY
}

echo "=== kaleidl against the alternatives: ${CLAUSES} clauses (figure, table, note, list, subclause each) + an annex ==="
echo
echo "In-process, same Ruby process — Asciidoctor parses + converts to HTML5; only the numbering engine differs (mean ms per document over ${ITERATIONS} runs, after a warm-up):"
echo
echo "| row | mean ms | produced |"
echo "| --- | ---: | --- |"
sect=""; kale=""
if [ -n "$SKIP_ADOC" ]; then
  printf '| Asciidoctor, `:sectnums:` (built-in) | SKIP — %s | |\n' "$SKIP_ADOC"
  printf '| Asciidoctor, kaleidl profile (adapter) | SKIP — %s | |\n' "$SKIP_ADOC"
  printf '| kaleidl labeling alone (native Ruby) | SKIP — %s | |\n' "$SKIP_RUBY"
else
  if out=$(warm_ruby sectnums); then
    read -r sect note <<< "$out"; printf '| Asciidoctor, `:sectnums:` (built-in) | %s | %s |\n' "$sect" "$note"
  else printf '| Asciidoctor, `:sectnums:` (built-in) | ERROR | |\n'; fi
  if out=$(warm_ruby kaleidl); then
    read -r kale note <<< "$out"; printf '| Asciidoctor, kaleidl profile (adapter) | %s | %s |\n' "$kale" "$note"
  else printf '| Asciidoctor, kaleidl profile (adapter) | ERROR | |\n'; fi
  if out=$(warm_ruby label); then
    read -r lab note <<< "$out"; printf '| kaleidl labeling alone (native Ruby) | %s | %s |\n' "$lab" "$note"
  else printf '| kaleidl labeling alone (native Ruby) | ERROR | |\n'; fi
  if [ -n "$sect" ] && [ -n "$kale" ]; then
    echo
    printf 'kaleidl'"'"'s numbering inside Asciidoctor adds %s ms per document over the built-in `:sectnums:` numbering (parse and HTML5 render common to both rows).\n' \
      "$(python3 -c "print(f'{$kale - $sect:.1f}')")"
  fi
fi
if [ -n "$SKIP_PY" ]; then
  printf '| kaleidl labeling alone (Python native) | SKIP — %s | |\n' "$SKIP_PY"
elif out=$(warm_python); then
  read -r py note <<< "$out"; printf '| kaleidl labeling alone (Python native) | %s | %s |\n' "$py" "$note"
else
  printf '| kaleidl labeling alone (Python native) | ERROR | |\n'
fi
echo
echo "One command per run — process start-up + everything (mean wall-clock ms over ${ROUNDS} rounds). NOT the same work: Asciidoctor renders a document, the kaleidl rows label a tree:"
echo
echo "| row | mean ms |"
echo "| --- | ---: |"
process_row "asciidoctor -a sectnums (html5, to /dev/null)" "$SKIP_ADOC" "$RUBY_DIR" \
  bundle exec asciidoctor -a sectnums -b html5 -o /dev/null "$ADOC"
process_row "kaleidl-ruby runner (yaml profile → labels)" "$SKIP_RUBY" "$RUBY_DIR" \
  env RUBYLIB="$RUBY_DIR/lib" ruby "$SUITE_DIR/tools/runners/runner_ruby.rb" "$PROFILE" "$TREE"
process_row "kaleidl-py runner (yaml profile → labels)" "$SKIP_PY" "$PY_DIR" \
  "$PYCMD" "$SUITE_DIR/tools/runners/runner_py.py" "$PROFILE" "$TREE"
process_row "kaleidl-rs manifest bin (lml profile → manifest)" "$SKIP_RS" "$RS_DIR" \
  "$RS_DIR/target/release/manifest" "$PROFILE_LML" "$TREE"
echo
echo "Methodology: the in-process rows share parse + HTML5 render and differ only in the numbering engine — the adapter row loads the profile, derives the element tree, labels it and writes the labels back (titles, captions, xrefs). The labeling-alone rows time kaleidl's walk with the profile and the tree already loaded. The process rows are what one invocation costs, nothing more: a fair end-to-end comparison needs an AsciiDoc importer on the kaleidl side."
