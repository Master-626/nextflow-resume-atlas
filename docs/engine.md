# Engine and data contract · v1

The engine reads two *captures*, not a pipeline. All paths are explicitly selected local directories. Capture contents cannot prescribe commands, plugins, imports, URLs or additional file paths. No Java, Nextflow, hash recomputation, cache database, server or internet access is needed. No capture file is modified.

## Make a capture

Use artifacts from **one launch only** per directory. Copy the tab-delimited Nextflow trace as `trace.tsv` (UTF-8); include the headers `task_id`, `name`, `hash`, `status`. If present, `process`, `attempt` and `duration` are consumed. Other columns such as `script`, `workdir`, `submit` and arbitrary metadata are ignored. Task IDs must be unique within a trace; they are **not** cross-launch IDs. Files and per-file row counts are bounded at 64 MiB and 100,000 TSV rows or dump records. The standard CSV field limit applies. Empty traces with valid headers are allowed.

Optional files, all read as data:

| File | Contract | If absent |
| --- | --- | --- |
| `identities.tsv` | Columns `task_id`, `key`. Assert logical identity for individual tasks in **both** captures. Use a stable business key within a qualified process, not a row number. Repeated keys remain ambiguous. | Identical unique full hashes may pair; otherwise identity is unknown. |
| `hashes.log` | Native Nextflow `-dump-hashes json` record shape: `[name] cache hash: <32 hex>; mode: <mode>; entries: [ ... ]`. Each entry provides a 32-hex `hash` and JVM `type`; `value` is discarded. Auto-attach only if the full nonnumeric task display name is unique in **both** this trace and its log, or use a verified link below. | A short work hash alone cannot explain a rerun. |
| `dump-links.tsv` | Columns `task_id`, `dump_name`. Declare a verified within-run join from a trace task to an exact, unique, same-process native dump header (without the outer brackets). Entries are strictly one-to-one; malformed declarations abort. This table does **not** declare cross-run identity. | Numeric display names are not linked, even if they match a trace tag. |
| `slots.tsv` | Columns `task_id`, `slot`, `kind`. Zero-based index into that task's own entry list; permitted kinds: `input`, `script`, `session`, `process`, `container`, `environment`, `hash-entry`. Label only slots independently verified for the captured version and pipeline. | A digest difference is a generic **hash entry**, not a guessed input or script. |
| `edges.tsv` | Columns `upstream_id`, `downstream_id`, both IDs from this trace. Supply actual verified per-task dependencies from a lineage extraction or documented capture-specific join. No duplicates/self-edges/cycles. | No propagation inference. |

Example identity declaration (the separator is a tab):

```tsv
task_id	key
12	amber
17	cobalt
```

**Native identity pitfall.** A log may render `SORT_WORDS (2)` before the tag is evaluated, whereas the trace displays `SORT_WORDS (teal)`. A numeric display name alone is **never** sufficient to associate a hash record. Do not fix that discrepancy by sorting or comparing row numbers. Leave it unmatched or supply `dump-links.tsv` only after independently verifying unique identities in the dumped fields and the trace. Keep the original native records untouched. `hashes.log` can omit tasks; duplicate log names are not attached, and a recognized malformed JSON record aborts the comparison. Plain-text hash dumps, native lineage database formats and arbitrary JSON formats are not supported.

## Match, then classify

1. Partition by full process name. Prefer producer-declared stable keys; `--trust-tags` opts in to nonnumeric tags **only** if the reviewer asserts they have stable meaning. Numeric scheduler tags and ordinals are never fallback identifiers. With no keys, matching unique base hashes (or full 32-hex work hashes in both traces when neither has a dump) can establish hash-equivalence. A short prefix cannot. Do not treat hash-equivalence as a statement about a person's or sample's identity.
2. Leave missing counterparts unpaired. Duplicated candidates and known retries do not become single pairs. An unresolved group can aggregate multiple attempts. Reported outcomes come from after-side trace statuses independently of pairing.
3. `CACHED` confirms reuse; it does not prove which run supplied it. `COMPLETED` and `FAILED` are counted as **executed attempts** (the trace's classification, not independent evidence of successful command completion). Other statuses are retained but not counted as executed. A `STORED` result is not a cache hit.
4. For an executed pair, compare **base cache hashes** and entries, not work-directory prefixes. A change in hash mode or entry layout is confirmed as such, without falsely interpreting slots. When base and aligned slot digests change, confirm *what differs*, not that it was the exclusive cause. Compare types/array length before aligning slots; semantic labels require agreement of sidecars on both sides. Contradictory hash/entry evidence remains unknown.
5. If only declared input slots changed and the same matched parent→child edge exists in both runs, a parent with confirmed changed evidence can support a **propagation inference**. The actual child entry differences remain visible. A dependency edge does not prove that a specific upstream output caused that input change. Unchanged base + execution, missing dumps, retries and failed recovery without sufficient evidence remain unknown; no attempt is made to guess deleted outputs, disabled resume or cache corruption.
6. Group **identical direct deltas** by process, slot, semantic kind and the old/new entry digests. The result is a navigation aid, not proof of a single global root cause. Entry/base digests are available in the local inspector. Raw input values are never exported; entry and base digests do not enter the redacted projection.

`confirmed/inferred/unknown` count comparison *rows*. `before_tasks/after_tasks/executed/cached` count trace *attempts*. `after_runtime_ms` sums the `duration` column only for timed after-side COMPLETED/FAILED attempts: elapsed task durations (can include queue time), **not** workflow wall-clock, CPU time or cache savings. Numeric raw durations use milliseconds. Missing durations are omitted and `timed_tasks` states coverage; zero observed timings yields JSON null.

## CLI and API

```sh
python -m resume_atlas validate first
python -m resume_atlas compare first second --out review-local
python -m resume_atlas compare first second --out review-to-share --share
```

`validate CAPTURE` checks one directory using the same loader as `compare`, including optional sidecars and acyclic edges. It prints task/edge counts on stdout and safe evidence warnings on stderr, without creating files or exposing task names or paths. Valid empty or trace-only captures return 0; missing optional evidence remains a warning. Invalid input and filesystem failures return 2. Validation does not establish cross-run identity or explain a cache miss.

Output must be a new directory outside both captures. It contains `index.html` (self-contained reviewer) and `report.json` (schema `1`). A validation error returns exit code 2 without publishing partial results; correct the capture in a separate copy and rerun. Existing outputs are never overwritten. On simulated I/O failure after writing one output the CLI removes its own partial files; an OS crash/power failure may leave a partial directory, so retry with a **new** destination. CLI success returns 0.

```python
from resume_atlas import compare, share_report
local = compare("first", "second", trust_tags=False)
print(local["summary"])
for case in local["rows"]:
    print(case["id"], case["match"], case["outcome"], case["level"])
safe_to_review = share_report(local)    # freshly engine-produced model, not imported JSON
```

The model contains `schema, sharing, summary, rows, groups, warnings`. Each row has a stable report-scoped ID, process, key, match basis, match status, after outcome, evidence level, reason code, explanation, before/after attempt lists, component/slot changes, source locators and verified common parents. Evidence source locators are capture-relative logical identifiers, not the user's filesystem paths. Groups reference report row IDs. Same captures, mode, schema, and release reproduce the identical structured export, independent of TSV row order or absolute directory path.

**Share boundary.** Local HTML/JSON contain original process names, keys, trace names, task IDs, trace hashes and timings. Do not distribute them casually. `--share` and the reviewer's redacted JSON download build a separate fixed-field projection. It replaces identifiers with report-scoped aliases; strips names, values, commands, paths, trace/base hashes, raw evidence locators, times and run-specific warnings. It retains counts, coarse outcomes, categories, slot indexes, dependency edges, group membership and evidence source types. This prevents direct disclosure of strings; distinctive workflow structure or workload counts may still identify a workflow. Review before sharing. The projector is for models returned by this engine, not a scrubber for arbitrary JSON.

## Relation to Nextflow

Nextflow's [cache and resume documentation](https://docs.seqera.io/nextflow/cache-and-resume) describes the hash inputs, work directory, dump mechanism and built-in lineage comparison for a pair of tasks. [Upstream issue 4367](https://github.com/nextflow-io/nextflow/issues/4367) records the manual work involved in comparing runs; it is closed, not a claim of an unfixed defect. Resume Atlas adds **run-wide** conservative matching, evidence tiers, grouped direct differences and controlled offline handoff. It does not replace Nextflow's own engine, native lineage queries or cache inspection.
