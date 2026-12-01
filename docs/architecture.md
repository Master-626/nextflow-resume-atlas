# From capture to handoff

Atlas has two entry points: the Python CLI/API produces reports; a saved HTML file is the interactive review desk. Neither needs an account or a server. The static project homepage presents a public, original example. It has no upload route.

```text
before/ and after/  ── fixed file reader ──► task and hash observations
                                          │
                       conservative matching + evidence classification
                                          │
                          report.json  ◄──┴──► local HTML inspector
                                          │
                          allowlisted sharing projection
                                          └──► redacted HTML + JSON
```

## Boundaries that matter

- **Producer and reviewer are separate.** The reviewer reads named regular files, not arbitrary scripts or serialized cache objects. It does not resolve paths embedded inside records. It does not need Java. The opt-in Linux fixture runner is a separate program under `examples/real`. It only runs the checked-in word-processing pipeline in a new directory.
- **Trace status, task identity and reason are separate.** A row can represent multiple observations when a retry prevents a one-to-one match. Counts of after-run attempts are not counts of comparable findings. A changed component is a confirmed recorded *difference*, not proof of the reason a scheduler made a particular decision.
- **Sidecar provenance is the producer's responsibility.** Declare a stable key only after verifying it. Neither task ID, dynamic task index nor trace row position is a stable key. An edge sidecar must come from actual provenance, not a guessed DAG. The pinned example checks staged file links. The engine compares supplied edges on both sides; it does not independently authenticate these assertions.
- **No Nextflow cache/lineage database reader.** This release works with exported traces, JSON hash logs and small UTF-8 sidecars. It does not open LevelDB, require a particular object-store service, parse scheduler stderr, calculate historic savings, or design or run the user's workflow.
- **Determinism is scoped.** Exactly the same static inputs and options produce identical structured exports. Fresh Nextflow captures have new session IDs, work paths and timings; their *observed behavior* is compared to an oracle, not to a preselected hash value.

## Code map

| Location | Responsibility |
|---|---|
| `resume_atlas/capture.py` | Fixed-name reader; validates trace/sidecar relationships; extracts hash digests and discards values. |
| `resume_atlas/engine.py` | Conservative matching, change grouping and evidence levels; builds allowlisted share projection. |
| `resume_atlas/__main__.py` | Command, error status, new-output policy and report delivery. |
| `resume_atlas/web.py` and `assets/` | Embed model and UI in a self-contained HTML document. No runtime CDN. |
| `examples/real/` | Pinned, owned text pipeline, capture producer, recorded evidence and control observations. |
| `examples/synthetic/` | Constructed edge cases; clearly separate from real Nextflow records. |
| `tools/build_release.py` | Manifest-allowlisted, deterministic offline ZIP and zipapp. |
| `tools/check_edition.py` | Two independent reviewers plus failed-import recovery against the packaged program. |

## Privacy and deployment

Treat imported traces, the associated logs and **local report folders** as private. A local folder's HTML embeds the local model as well as the share projection. Never redact it by hiding columns, deleting only JSON, or renaming the file. Build a fresh folder with `--share`, or use the browser's redacted JSON download. The share projection emits fixed categories and aliases, not raw identifiers, paths, payloads, scripts, cache hashes or timings. Counts, statuses, component positions, repetition and graph shape remain; an informed recipient might identify a workflow from them.

The package accepts data, not plugins. It offers no remote API, hosted upload, telemetry, authentication, temporary link or access revocation. Use ordinary access controls for sensitive source files and reports. The inspector uses text nodes for untrusted data and a content security policy; the browser test opens actual local HTML with the network offline.

## Provenance and license

Original code, word lists, documentation and product media are distributed under the [MIT license](../LICENSE). AI assistance was used during development. The repository does not bundle Nextflow, a JDK, a VM image, browser binaries or private workflows. Those tools keep their respective licenses. Nextflow and Seqera are not project sponsors.
