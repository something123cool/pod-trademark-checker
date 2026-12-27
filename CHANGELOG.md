# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Planned
- Batch checking (paste a list of phrases / upload CSV)
- Listing copy audit (title + tags + backend keywords in one pass)
- Copycat / image-theft monitoring for your own bestsellers
- EUIPO (EU) trademark lookup

## [0.1.0] - 2026-12-28

### Added
- Web UI: enter a design phrase, pick the product, get risk level + matching
  live US trademarks + plain-language advice.
- Command line: single phrase, `--product`, `--class`, `--json`, `--offline`.
- Built-in list of 76 well-known brands / characters / slogans POD sellers
  most often trip over (exact, contained and look-alike spelling matches).
- Live lookup against the USPTO trademark search backend with 7-day local
  cache and graceful fallback to the built-in list.
- Windows single-file EXE (PyInstaller, built by GitHub Actions) attached to
  each release — double-click, no Python needed.
- Unit tests (offline), CI on Linux/Windows, MIT license.
