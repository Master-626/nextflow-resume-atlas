# Synthetic training captures

These **invented** TSVs and JSON-format dump records exercise decision boundaries offline. The hex strings are illustrative, **not** Nextflow's actual hashing algorithm or measurements. See [the real fixture](../real/) for engine-generated captures.

Compare `before` with `after`. Ten review rows represent ten before attempts and eleven after attempts. The order of the after trace is deliberately reversed. Two **SORT_WORDS** tasks have one shared script-digest change. Two **COUNT_LINES** tasks have different input digests and supplied upstream edges: propagation is inferred rather than asserted. **INDEX_TEXT** changes an input directly. **CHECK_TEXT** records two cache hits. **NO_DUMP** lacks hash evidence; **WRITE_NOTE** executes with unchanged base digests; **RETRY_TEST** contains two candidate attempts. Those last three rows remain unknown.

The oracle is **5 confirmed / 2 inferred / 3 unknown**, including **1 ambiguous** key, and **9 executed / 2 cached** after attempts. Sum of timed after executions: **4,460 ms**. None of those durations represent a benchmark.
