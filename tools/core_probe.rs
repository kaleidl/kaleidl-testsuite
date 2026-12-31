//! The core probe: runs the core's error-tolerant labeling surface
//! (`Engine::label_report`, kaleidl/kaleidl-rs#136) over a testsuite
//! vector and prints the report as JSON.
//!
//! The core also exposes the report as the `kaleidl label-report`
//! subcommand (kaleidl/kaleidl-rs#156); the testsuite keeps this small
//! program as the direct library-API check, compiled against the core
//! checkout through `tools/core_probe.py` (a path dependency on the
//! core crate, no third-party dependency beyond the core's own
//! `serde_json`).
//!
//! Usage: kaleidl-vector-probe <profile.lml|profile.yaml> <document.json> [labels.json]
//!
//! Output: one JSON object, pretty-printed:
//!
//!   {
//!     "labels":  { "<id>": { "assignment": "...", "reference": "..." } },
//!     "anchors": { "<id>": "<anchor>" },
//!     "errors":  [ { "element": "<id>"|null, "code": "KALEIDL_*", "message": "..." } ]
//!   }
//!
//! `labels` and `anchors` carry the elements that rendered, keyed by
//! element id in document order (the same rule as `gen_vectors`: a
//! repeated id keeps its first position and takes the last label; an
//! idless element is omitted); `anchors` omits elements with no anchor.
//! `errors` is the report's errors in document/plan order.

use std::collections::{HashMap, HashSet};

use serde_json::{json, Map, Value};

fn fail(message: &str) -> ! {
    eprintln!("{message}");
    std::process::exit(1);
}

fn parse_element(value: &Value) -> kaleidl::Element {
    kaleidl::Element {
        etype: value["type"].as_str().unwrap_or("").to_string(),
        id: value["id"].as_str().unwrap_or("").to_string(),
        context: value["context"].as_str().map(str::to_string),
        definition: value["definition"].as_str().map(str::to_string),
        number: value["number"].as_str().map(str::to_string),
        target: value["target"].as_str().map(str::to_string),
        children: value["children"]
            .as_array()
            .map(|a| a.iter().map(parse_element).collect())
            .unwrap_or_default(),
    }
}

/// The document root: the `root` member when the document is an object
/// carrying one, the document itself otherwise.
fn document_root(document: &Value) -> &Value {
    if let Value::Object(object) = document {
        if let Some(root) = object.get("root") {
            return root;
        }
    }
    document
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if !(2..=3).contains(&args.len()) {
        fail("Usage: kaleidl-vector-probe <profile.lml|profile.yaml> <document.json> [labels.json]");
    }
    let profile = kaleidl::load_profile(&args[0])
        .unwrap_or_else(|err| fail(&format!("profile load failed: {err}")));
    let source = std::fs::read_to_string(&args[1])
        .unwrap_or_else(|err| fail(&format!("cannot read {}: {err}", args[1])));
    let document: Value = serde_json::from_str(&source)
        .unwrap_or_else(|err| fail(&format!("document parse failed: {err}")));
    let tree = parse_element(document_root(&document));
    let labels_input: HashMap<String, String> = match args.get(2) {
        Some(path) => {
            let text = std::fs::read_to_string(path)
                .unwrap_or_else(|err| fail(&format!("cannot read {path}: {err}")));
            serde_json::from_str(&text)
                .unwrap_or_else(|err| fail(&format!("labels parse failed: {err}")))
        }
        None => HashMap::new(),
    };

    let mut engine =
        kaleidl::Engine::new(profile, labels_input).unwrap_or_else(|err| fail(&err.to_string()));
    let report = engine.label_report(&tree);
    let labels_by_id = report.result.labels_by_element_id();
    let anchors = report.result.anchors_by_element_id();

    let mut labels = Map::new();
    let mut anchor_map = Map::new();
    let mut seen: HashSet<&str> = HashSet::new();
    for element in tree.iter() {
        if element.id.is_empty() || !seen.insert(element.id.as_str()) {
            continue;
        }
        if let Some(label) = labels_by_id.get(&element.id) {
            labels.insert(
                element.id.clone(),
                json!({
                    "assignment": label.value,
                    "reference": label.reference,
                }),
            );
            if let Some(anchor) = anchors.get(&element.id) {
                anchor_map.insert(element.id.clone(), Value::String(anchor.clone()));
            }
        }
    }
    let errors: Vec<Value> = report.errors.iter().map(|error| error.to_json()).collect();
    let out = json!({
        "labels": labels,
        "anchors": anchor_map,
        "errors": errors,
    });
    println!(
        "{}",
        serde_json::to_string_pretty(&out).unwrap_or_else(|err| fail(&err.to_string()))
    );
}
