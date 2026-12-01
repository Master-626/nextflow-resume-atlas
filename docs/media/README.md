# The workbench in use

All three assets show the actual offline workbench. The displayed records come from the **synthetic** fixture, not the measured Nextflow runs. The cover uses a real browser screenshot and an original cartographic line motif. There are no user recordings, names, external images or network calls in the demo.

**Silent walkthrough (text alternative).** The selected finding compares two completed attempts. Opening the script slot reveals the before/after digests. Filtering to *Inferred* reveals a possible downstream relationship; selecting its parent returns to the upstream observation. The *Ambiguous* filter shows a retry with multiple candidate attempts instead of picking one. Searching for a process narrows the ledger. The guide explains what each evidence level means. Finally, *Share safely* shows the exact redacted projection and downloads that JSON, not the local HTML.

## Rebuild the assets

From the repository root, in a developer environment with Python, Playwright and FFmpeg (libx264):

```sh
python -m pip install playwright==1.65.2
python -m playwright install chromium
python tools/ui_media.py --out /path/to/new/media --ffmpeg ffmpeg
```

The script runs the CLI on the bundled synthetic captures, opens its report offline, takes the screenshots, performs the interactions in a video-recorded Chromium context and transcodes the recording to H.264 MP4. Set `ATLAS_BROWSER_EXE` to use an installed Chrome executable. Font rendering and timing vary by machine; regenerated media are not claimed byte-identical. The release packer instead reuses the reviewed originals.
