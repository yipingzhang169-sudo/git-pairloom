# Changelog

All notable changes to Git Pairloom are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-31

### Added

- `pairloom review` for staged changes, `--working` for tracked changes
  against HEAD, and per-path review with `--top`.
- Counterexamples next to every suggestion, so a co-edit claim can be
  checked against the commits that did not follow it.
- `pairloom replay` to measure recovery on earlier commits, with text,
  JSON, and interactive HTML reports.
- `pairloom demo` with a fictional repository that runs without Git.
- Simplified Chinese README and a method document describing scoring and
  replay in detail.
- CI on Linux (Python 3.10 and 3.14) and Windows (Python 3.13), including
  packaging and demo smoke tests.
