# Focused maintenance change set

## Bugs fixed

- A native hash header such as `[ALIGN (sample[case])]` was accepted as a trace name but lost its dump evidence or rejected a verified dump link; bracketed tags now retain their full native names, including ` - [` inside a tag (`tests/test_capture_regressions.py`).
- On Python 3.10–3.12, symlink loops in a capture path, `--out`, or an output ancestor raised an uncaught `RuntimeError` containing the path; the CLI now returns its safe error code 2 without writing files (`tests/test_cli_regressions.py`).
- When the Playwright SDK was installed without its managed Chromium, optional browser acceptance failed instead of reporting an unavailable dependency; only that missing default executable now skips, while required CI, explicit executables and unrelated launch failures still fail (`tests/test_browser_setup.py`).

## One new feature

`python -m resume_atlas validate CAPTURE` validates one capture without creating a report. It uses the existing loader, checks optional sidecars and dependency edges, prints task/edge counts on stdout, and reports fixed evidence warnings on stderr. Valid captures return 0, including empty or trace-only captures; invalid input and filesystem errors return 2. It does not print capture paths or task values.

Eight tests in `tests/test_validate.py` exercise read-only/offline behavior, real captures, trace-only and empty captures, malformed input, invalid sidecars, safe filesystem diagnostics and the module entry point without `PYTHONPATH`.

## Documentation and verification

- Improve the English README, add a short Chinese summary, and keep the full Chinese README consistent; retain every existing image and link target.
- Document the new command, exit codes, development checks and explicit limits of testing a source snapshot without its original media.
- Run Ruff and pytest on every push and pull request using the existing Ubuntu/Python 3.10 and Windows/Python 3.13 matrix. Preserve all previous unittest, demo freshness, edition, browser and capture jobs and pinned action SHAs.
- Add development-only pytest/Ruff extras, pytest 8-compatible configuration and whole-repository Ruff checks. Existing test and helper edits are small lint cleanups; intentional script import bootstraps have local, explained `E402` exceptions.
- Include new documentation and tests in the sorted release manifest. Existing media entries remain present.

Runtime dependencies remain empty. Existing `compare`, Python API signatures, report schema, example captures and generated demo bytes remain unchanged. No binary files are added, replaced or deleted.

## Local checks

From a complete checkout, install the development tools once, then run:

```console
python -m pip install -e ".[dev]"
python -m ruff check .
python -m pytest
python -m unittest discover -s tests -v
python tools/build_demos.py --check
python examples/real/verify.py examples/real
python tools/check_fresh.py examples/real
python tools/check_edition.py
```

The supplied maintenance input omits `docs/media/cover.png`, `workbench.png` and `walkthrough.mp4`. For that snapshot, use `python -m pytest -k "not test_local_site_targets_exist"`; the media check is explicitly deselected, not weakened. The release rebuild still requires the originals. Browser tests explicitly skip locally when their optional SDK or managed browser is absent; `ATLAS_REQUIRE_BROWSER=1` keeps the CI acceptance gate strict.
