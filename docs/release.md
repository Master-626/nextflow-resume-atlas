# Verify an offline edition

## Run, without installing

Extract the offline ZIP into a new folder and open `docs/demo.html`. To compare different captures, use Python 3.10+ and run `python resume-atlas.pyz compare BEFORE AFTER --out NEW_DIRECTORY`. To start from a source archive without the zipapp use `python -m resume_atlas` in its root. No package resolution or Java is involved.

Compare your digest against **SHA256SUMS** in the same release. For example:

```console
python -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('nextflow-resume-atlas-1.0.0-offline.zip').read_bytes()).hexdigest())"
```

A checksum verifies byte identity, not publisher identity. Verify the repository owner and tag before downloading.

## Repeatable package

```console
python tools/build_release.py new-edition
python tools/check_edition.py
```

The build enumerates **RELEASE-FILES.txt**, not the working directory. It uses sorted paths, a fixed ZIP timestamp, fixed Unix file attributes, no compression-version dependence, and no host paths or build date. The ZIP holds the source, original fixtures, a generated real-case report, bilingual documentation, the media, the exact packaging recipe and the zipapp. The embedded zipapp is rebuilt from the package's Python sources and static assets. No signing key, VM image, user configuration or cache is a build input.

The black-box rehearsal extracts the ZIP, rebuilds it in a different path and compares SHA-256. Two distinct review folders containing only the app and static synthetic input must produce byte-identical private and share exports. The runtime audit guard blocks network and child-process creation. A malformed input fails without a partial report; the program must recover after the original input is restored. A second attempt cannot overwrite an existing report.

## Additional checks

- **Model, privacy, ambiguity and recorded Nextflow controls:** `python -m unittest discover -s tests -v`.
- **Browser E2E** (test dependency only): install Python Playwright 1.65.2 and Chromium, then set `ATLAS_REQUIRE_BROWSER=1` and run `python -m unittest discover -s tests -p test_ui_browser.py -v`. On a Linux CI worker use `python -m playwright install --with-deps chromium`. Normal end users do not need Playwright.
- **Actual Nextflow regeneration:** see [the capture protocol](captures.md); this has distinct Linux/JDK/Nextflow dependencies. Only run the included, reviewed demonstration code in a new directory. Review of the archived data remains fully offline.
- **Remote receipt:** the [Evidence checks workflow](https://github.com/Master-626/nextflow-resume-atlas/actions/workflows/evidence.yml) tests Windows and Linux, the standalone offline archive, browser interaction and a fresh Linux capture. A tag identifies the tested source; release assets can be checked against local rebuilds from that tag.

## Failure and recovery

| What you see | Action |
|---|---|
| Input/header or sidecar error; exit 2 | Preserve the original captures, fix a copy and rerun. Look at the named file and required columns. |
| Output directory exists | Choose a new sibling directory. Atlas will not overwrite an existing report. |
| Unpaired tasks or unknown reasons | Check stable identities, hash-log association and evidence availability. Do not manufacture metadata to fill gaps. |
| A shared file was sent by mistake | Local exports are ordinary files with no revocation mechanism. Follow the recipient and storage controls in your environment. |
