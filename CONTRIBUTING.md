# Contributing

Please use tiny, original text fixtures. Do not attach real run logs, sample IDs, paths, access tokens or cache directories to an issue. Report which version you used and whether the result was **execution status**, **pairing** or **causal classification**. A reduced synthetic example is more useful than an unredacted production trace.

For engine changes, add tests covering both a supported conclusion and a case where the engine must leave the cause unknown. For UI changes, run the offline browser tests at desktop and mobile sizes. See [release verification](docs/release.md). Keep screenshot and recording examples distinguishable from actual incident data. Do not regenerate golden captures by editing recorded observations.
