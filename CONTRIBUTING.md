# Contributing to kaleidl-testsuite

This repository is the cross-runtime conformance contract: the profiles,
documents and expected label maps every kaleidl runtime must reproduce
exactly. [RUNTIME-CONTRACT.md](RUNTIME-CONTRACT.md) is normative.

## Where behavior changes start

The conformance reference is the Rust core,
[kaleidl-rs](https://github.com/kaleidl/kaleidl-rs): a change to labeling
behavior lands there first, and its `gen_vectors`, `check_realization` and
`coverage` bins are the generation authority for the expected maps here. A
vector change is therefore two steps — the core change with its vectors,
then the snapshot in this repository. Never hand-edit an expected map.

## Development

There is nothing to build. The tools in `tools/` are the legacy Ruby flow
and run under the original gem's bundle, from a
[kaleidl](https://github.com/kaleidl/kaleidl) checkout:

```sh
bundle exec ruby tools/gen_vectors.rb <profile.lml> <document.json> <out.json> [labels.json]
bundle exec ruby tools/check_realization.rb <profile.lml> <profile.yaml>
bundle exec ruby tools/coverage.rb <profile.yaml> <documents-dir>
```

The same guarantees are enforced by the core's bins (`cargo run --bin
gen_vectors|check_realization|coverage`), which supersede them. CI
(`contract.yml`) re-proves all three against a pinned revision of the
conformance reference (kaleidl-rs, `KALEIDL_RS_REF`): realization
equivalence over every profile pair, coverage over every profile, and
byte-identical regeneration of every expected map.

## Fuzzing

The corpus pins the contract; the fuzzer looks for disagreements off it.
`tools/fuzz.sh` generates seeded cases and diffs the label maps of every
runtime it can find in the five checkouts — run it before a release
gate, and after any change to a counter, a template or a loader:

```sh
tools/fuzz.sh ../kaleidl ../kaleidl-py ../kaleidl-rs ../kaleidl-ts ../kaleidl-ruby
```

A divergence is saved under `fuzz-failures/<seed>/` and is reproducible
from its seed alone. Minimize it, fix the runtime that is wrong against
the core, then pin the case as a vector set — never weaken the generator
to hide one. Details in the [README](README.md#differential-fuzzing).

## Publishing a snapshot

Add or change vectors, regenerate the expected maps from the core, update
`VERSION`, and let the release carry a `v`-prefixed tag. The runtime
repositories vendor `vectors/` and pin the tag in their CI
(`TESTSUITE_REF`), so each snapshot is a deliberate bump in every port.
Fleet-wide commands and the sync flow are in the
[README](README.md#sync) and [FLEET.md](FLEET.md).

## Docs

The guide and the playground live on
[www.kaleidl.org](https://www.kaleidl.org); `docs/` here carries the
validation write-ups that stay with the vectors.

## Pull requests

- Every change arrives as a pull request; nothing lands on `main` by
  direct commit.
- CI must be green before merge.
- Keep a pull request to one concern — one vector set, or one contract
  correction.
- Commits carry their human author only — no tool attribution trailers.

## Code of Conduct

Participation in this project is governed by the [Code of Conduct](CODE_OF_CONDUCT.md).
Report unacceptable behavior to open.source@ribose.com.

## Issues and discussions

Use the issue templates for bug reports, feature requests and
conformance-vector proposals. Questions and ideas are welcome in
[Discussions](https://github.com/kaleidl/kaleidl-testsuite/discussions).
