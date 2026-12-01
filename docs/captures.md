# Field notebook: seven actual local-executor runs

**Question.** If four task instances are aligned across two runs, what can a reviewer know about reruns from trace and hash evidence alone? The example is two **invented word lists**: no research, customer, or third-party samples. Two independent lanes feed `SORT_WORDS → COUNT_LINES`. All 28 trace rows were produced by actual Nextflow execution, not generated to fit the classifier.

## Read the frozen experiment offline

From the repository root, using Python 3.10 or newer:

```sh
python examples/real/verify.py
python -m resume_atlas compare examples/real/base examples/real/input-change --out input-review
```

Open `input-review/index.html` from disk. Select the **amber** count to see the dependency and hash evidence; compare **teal**, which was cached. For a counterexample switch the second directory to `examples/real/missing-output`: identical *base* hash and entry digests do not establish why a leaf executed.

| Second run (before = base) | Controlled intervention | Actually executed / cached | What the captures warrant |
|---|---|---:|---|
| base | Cold execution of 3 amber and 2 teal words | 4 / 0 | Baseline; not a cache miss diagnosis |
| resumed | Same data and source; resume | 0 / 4 | Trace confirms reuse |
| reordered | Reverse source channel emission order | 0 / 4 | Same logical tasks; ordering is not identity |
| input-change | Append `kiwi` to amber; teal untouched | 2 / 2 | Amber sort input digest changed. Its linked count is a plausible downstream effect |
| script-change | Restore baseline data; reverse the sort command | 4 / 0 | Two sorts share one script change. Two counts have only a changed file input and a verified edge |
| missing-output | Restore source; remove only baseline amber count output | 1 / 3 | Amber count ran with the same base hash: *cause unknown to Atlas*. Do not confuse its new work-directory hash with the base hash |
| recovered | Resume again without changing anything | 0 / 4 | The new amber count result was reused |

The lab notebook knows which output the **operator** removed. The product deliberately does **not** accept that fact as an inference from the trace; the `removed-output.txt` intervention receipt is for independent validation, not ingested by the comparison engine. A changed hash entry confirms a difference, not that it was the only cause.

## Evidence inventory

Each run directory includes:

- `trace.tsv`: the exact selected trace fields from the local executor. `duration` and `realtime` are raw milliseconds; cached entries can carry historical durations.
- `hashes.log`: native `-dump-hashes json` blocks, with original headers and JSON payload. Only the blocks were selected from stdout; launcher chatter is not part of the file. These artifacts are **not redacted**. The paths inside this public example belong only to the disposable fictional lab.
- `identities.tsv`: an explicit within-process stable key for this experiment (amber or teal), not an assumption about arbitrary Nextflow tags.
- `dump-links.tsv`: per-run association between a trace task ID and a native dump header. In this pinned version the header can contain a scheduling ordinal instead of the eventual trace tag! The adapter joins by the process name and unique value of the named `label` input encoded inside the JSON. It **does not** match the ordinal to a task number. Duplicate or absent keys stop the adapter.
- `slots.tsv`: verified component indices for this exact version and two-process source (slot 2 = task source, slot 6 = file input). **Not** a version-independent generic hash schema.
- `edges.tsv`: upstream ID → downstream ID recorded only after the collector verified the count's actually staged `sorted.txt` symlink resolves to that sort's actual output file. This is a verified local-executor dependency, not an assertion about arbitrary workflows or a native lineage database.
- `channel-order.txt`, `outputs.tsv`: requested emission order, actual sorted-byte SHA-256 and line counts. The independent verifier compares these against hand-specified word lists, parses native JSON independently of the emitting awk program, and checks all 28 records and component-delta sets without opening the paths in the trace.

## Repeat the experiment itself

The analysis never runs Nextflow. Recollection below is a **separate developer tool for this repository's fixed original workflow only**. Requires Linux, Nextflow **25.10.2 build 10555** already on PATH, Java 17–23, Bash, GNU coreutils, awk, sed, grep and procps. To use the same distribution, download the [official standalone asset](https://github.com/nextflow-io/nextflow/releases/download/v25.10.2/nextflow-25.10.2-dist) as `nextflow`; the captured SHA-256 is `59c6f48fce6139157b2e8a28fdca8166bc502a22d9ef1a0a70065ecc9c3ae4a3`. No network is needed after this runtime is installed.

```sh
# The argument must name a NEW DIRECTORY under an existing parent.
bash examples/real/reproduce.sh /tmp/atlas-evidence-run
python examples/real/verify.py /tmp/atlas-evidence-run
python -m resume_atlas compare /tmp/atlas-evidence-run/base /tmp/atlas-evidence-run/input-change --out /tmp/atlas-fresh-review
```

The collector refuses to overwrite an existing destination. It copies the owned workflow into `local/` there, makes both input files itself, writes the Nextflow cache and tasks **there**, and removes only the guard-checked leaf output in its own disposable work directory. The main Atlas CLI never calls this script. If interrupted, retain the partial experiment for inspection and choose another fresh output directory. Do not distribute `local/`, full logs, or unreviewed capture files from your own machine.

The checked-in run used an offline local x86-64 VM (Ubuntu 24.04 userspace, Linux 6.12.51, Zulu Java 21; exact runtime in [runtime.txt](../examples/real/runtime.txt)). Timestamp, duration, UUID, work path, scheduling and native hash values vary on a fresh run; require the **observed semantics**, not identical generated bytes. Reanalyzing the **same frozen captures**, on the other hand, produces a deterministic structured report.

For the runtime's own semantics, see [Nextflow cache and resume](https://docs.seqera.io/nextflow/cache-and-resume) and the pinned [25.10.2 hash construction / dump implementation](https://github.com/nextflow-io/nextflow/blob/v25.10.2/modules/nextflow/src/main/groovy/nextflow/processor/TaskProcessor.groovy).
