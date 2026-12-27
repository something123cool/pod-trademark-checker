# Contributing

Thanks for helping POD sellers avoid takedowns. Small, focused changes are best.

## Ways to contribute

- **Brand list** (`pod_trademark_checker/brands.json`): add well-known brands,
  characters or slogans that commonly get POD listings removed. Include the
  owner and the Nice classes where relevant. Only add marks you are confident
  are real, live and enforced — no speculation.
- **False positives / negatives**: open an issue with the exact phrase, the
  product, what the tool said and what you expected.
- **Code**: bug fixes, better scoring, new data sources (e.g. EUIPO).

## Development

```bash
git clone https://github.com/something123cool/pod-trademark-checker.git
cd pod-trademark-checker
python3 check.py "Just Do It Like Nike"      # CLI
python3 check.py                             # web UI on 127.0.0.1:8765
python3 -m unittest discover -s tests -v     # tests (offline, no network)
```

No third-party dependencies — standard library only. Please keep it that way;
it is what makes the single-file EXE and zero-install story work.

## Ground rules

- This tool is a preliminary screen, **not legal advice**. Wording in UI,
  README and results must never promise that a phrase is "safe" or
  "guaranteed non-infringing".
- Be gentle with the USPTO endpoint: keep caching, low request counts and
  the offline fallback intact.
- Add or update a test for behavior changes. CI must pass on Linux and Windows.

## Releases

Maintainer tags `vX.Y.Z`; GitHub Actions builds the Windows EXE and publishes
the release with notes from `CHANGELOG.md`.
