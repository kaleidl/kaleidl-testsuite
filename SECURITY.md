# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| v0.1.2 (current snapshot) | yes |
| older snapshots | no |

## Reporting a vulnerability

This repository has no reporting form of its own yet. Report privately
through GitHub private vulnerability reporting on the fleet's core
repository: open a security advisory at
https://github.com/kaleidl/kaleidl-rs/security/advisories/new and name
this repository in the title. Please do not open a public issue.

## Scope

This is a data repository: profiles, documents and expected label maps,
with a few legacy Ruby tools. It runs no service and opens no ports; the
surface is the files a runtime parses.

In scope: a vector file that makes a conforming engine crash, hang or
exhaust memory when it loads the snapshot, and any tool here that reads
outside the paths it is given. A parsing flaw in an engine itself belongs
to that engine's repository — the core for behavior, the runtime for its
loader.
