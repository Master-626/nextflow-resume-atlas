# Nextflow Resume Atlas

[中文](README.zh-CN.md) · [Open the example report](https://master-626.github.io/nextflow-resume-atlas/demo.html) · [Download 1.0.0](https://github.com/Master-626/nextflow-resume-atlas/releases/tag/v1.0.0) · [Watch the walkthrough](https://master-626.github.io/nextflow-resume-atlas/#watch)

![Resume Atlas cover, featuring the real offline workbench](docs/media/cover.png)

**Two workflow runs, one evidence ledger.** Compare saved Nextflow captures to see which tasks executed again, inspect the evidence behind each explanation and hand off a redacted report. Atlas keeps uncertain matches and missing evidence visible. It reads exported files without launching Nextflow, inspecting your work directory or contacting a service.

**Requirements:** Python 3.10 or newer; no runtime dependencies, Java, Nextflow installation or server. Generated reports open directly from disk in a modern browser.

### First review in under three commands

Unzip `nextflow-resume-atlas-1.0.0-offline.zip` from the release. In that directory, with Python 3.10 or newer:

```console
python resume-atlas.pyz compare examples/real/base examples/real/input-change --out my-review
```

Open **my-review/index.html** directly in a modern browser. Its companion **report.json** is the machine-readable ledger. From a source checkout substitute `python -m resume_atlas` for `python resume-atlas.pyz`. No installation is required in either case. To browse before using Python, open the included **docs/demo.html**.

Run source commands from the repository root. Choose a new output directory outside both captures; an existing report is never overwritten. Successful commands return exit code **0**; invalid captures and filesystem errors return **2** with a short diagnostic.

1. Start with **Executed after**: these are observed after-run attempts, not pairings or estimated cache misses. Cached task durations are not charged as new execution time.
2. Select a finding. Read the identity basis, before/after statuses and source references in the inspector. A session-scoped ID alone never makes a cross-run pair.
3. For a collaborator, use **Share safely** to preview/download the restricted JSON, or generate a separate shareable HTML + JSON folder:

```console
python resume-atlas.pyz compare examples/real/base examples/real/input-change --out handoff --share
```

### What does “why” mean here?

| Evidence | Claim you can make | What not to conclude |
|---|---|---|
| Confirmed | A specific recorded hash component changed; or the trace explicitly records reuse. | That the change was the sole cause, or that reuse came from the selected before run. |
| Inferred | An input component changed on a child and an independently supplied parent edge exists in both captures, with evidence of a parent change. | That all of the child's change necessarily came from that parent. |
| Unknown | The data do not identify a cause, or tasks cannot be paired safely. | A different work hash does not prove a script change; a matching base hash does not prove an output was deleted. |

The original [Nextflow issue](https://github.com/nextflow-io/nextflow/issues/4367) describes manual log comparison, not a still-open product bug. Nextflow's [cache and resume guide](https://docs.seqera.io/nextflow/cache-and-resume) covers hashing and comparing individual tasks via lineage. Atlas is for **workflow-wide matching, ambiguity, evidence classification and offline handoff**. It is not a cache repair tool or a replacement for Nextflow's native debugging.

### Bring your own captures

Create two directories; put one UTF-8 Nextflow trace in each as **trace.tsv**. It needs `task_id`, `name`, `hash`, `status`. Add the corresponding native `-dump-hashes json` records as **hashes.log** if you have them. Optional TSVs describe stable identities, verified edges and version-specific slot meanings. **Keep the sidecars absent if you cannot establish them.** No run pairing by log order, displayed ordinals or short hash prefixes.

Check one capture before choosing a comparison or creating a report:

```console
python -m resume_atlas validate examples/real/base
```

For this fixture the command prints `Resume Atlas: valid capture; 4 tasks; 2 dependency edges.` Validation reads the same known files and applies the same schema, sidecar and graph checks as `compare`. It creates no files and prints no task names or paths. Missing optional evidence produces warnings on stderr while keeping exit code 0; malformed input returns 2. A valid capture may still lack enough evidence for cross-run matching. The command is available in this source revision and zipapps rebuilt from it.

[Input schema, limits, Python API and matching rules](docs/engine.md) · [Capture protocol and oracle](docs/captures.md) · [Architecture and privacy](docs/architecture.md)

### Pick a case

| Compare against `examples/real/base` | Question |
|---|---|
| `resumed` | Did the unchanged run reuse its tasks? |
| `reordered` | Does a different channel enumeration cause false matches? |
| `input-change` | Which sorting task has a direct difference, and what can be inferred about its consumer? |
| `script-change` | Do repeated component differences group together across tasks? |
| `missing-output` | Can the reviewer refrain from diagnosing a known intervention that it cannot observe in the hash records? |
| `recovered` | Did a subsequent resume recover after the fixture rebuilt its output? |

These captures were generated with **Nextflow 25.10.2** using only original lists of words, sort and line count. [The fixture](examples/real/workflow/main.nf) is not a biology pipeline. The separate [synthetic pair](examples/synthetic) adds ambiguous retries, absent dumps and privacy test cases. It is test data, not a recording.

### Verify or rebuild

Install the optional development tools once, then run the checks from the repository root. The application still has no runtime dependencies; the tests use only local fixtures.

```console
python -m pip install -e ".[dev]"
python -m ruff check .
python -m pytest
python -m unittest discover -s tests -v
python tools/build_demos.py --check
python tools/check_edition.py
python tools/build_release.py my-new-edition
```

`check_edition.py` builds twice in independent directories, executes the packaged CLI with network/process creation blocked, compares two reviewers' exports and checks failed-input recovery. `build_release.py` produces a byte-reproducible source-and-demo ZIP, zipapp and SHA-256 checksums. CI runs Ruff, pytest and the existing checks on every push and pull request, including Ubuntu/Python 3.10 and Windows/Python 3.13. [Reproduction guide](docs/release.md) · [CI](https://github.com/Master-626/nextflow-resume-atlas/actions/workflows/evidence.yml)

Browser tests are optional locally: they skip if Playwright or its managed Chromium is absent. Set `ATLAS_REQUIRE_BROWSER=1` to make that absence a failure; CI's separate browser job does so. Explicit executable failures and other browser launch errors are never silently skipped. Install Playwright and Chromium ahead of time if you need to run that acceptance suite offline.

Delivery and edition checks require the original `docs/media` assets. For a source snapshot supplied without binary media, run `python -m pytest -k "not test_local_site_targets_exist"`; this explicitly deselects only the media-link check. Keep the full checks enabled in the complete checkout and restore the original media before running the edition rebuild.

![The actual finding ledger and evidence inspector](docs/media/workbench.png)

### 中文摘要

用于离线比较两次 Nextflow 运行：核对实际执行与缓存记录，按证据区分已证实、推断和无法判断，并导出可审阅的脱敏报告。需要 Python 3.10+，无运行时依赖。新增 `python -m resume_atlas validate 采集目录` 可先检查单份采集件，不生成文件；正常返回 0，输入或文件系统错误返回 2。完整说明、数据边界和检查命令见开头的中文文档。

**License:** [MIT](LICENSE), including original examples and project media. Independent of Nextflow and Seqera; names are used for compatibility. Development, interface and documentation were AI-assisted. Screenshots and recording show the running product; no public or customer workflow records are bundled.
