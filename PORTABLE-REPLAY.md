# Optional non-destructive replay on the original source

The historical `run.sh`, `REPLAY_HASHES.txt`, source data and original published results remain unchanged. `run.sh` regenerates results in place and requires **exact Linux reference bytes** using `sha256sum`. The [existing Mac validation](MAC-VALIDATION.md) records exact local replay and exact historical CSV bytes, but a metrics JSON difference solely in the Python patch-version metadata (`3.12.15` vs `3.12.16`). That is an important distinction, not a numerical failure or permission to ignore an arbitrary checksum mismatch.

The optional standard-library launcher below keeps all newly generated details outside the archived result tree. With the original requirements installed, use the already verified source ZIP (or obtain it separately through the existing original fetcher; this launcher does not download anything):

```sh
python3 -m unittest -v test_replay_portable
python3 replay_portable.py --source data/source.zip --output replay/my-check
```

The output directory must not exist. Inside a Git checkout choose a new ignored subdirectory of `replay/` (never the historical `results/`, data, tracked paths or an existing directory); alternatively use a new location outside the checkout. The launcher verifies the exact original source ZIP and original replay manifest, calls the original `study.py` twice into separate `first/` and `second/` directories, and runs the independent **strict complete-coverage** entry point `audit_strict.py` on the first. It requires both local output sets and their byte contents to match exactly, all three generated CSVs to match the original Linux fingerprints, and the generated metrics JSON to match original bytes or differ **only** in its actual recorded local Python version. For the latter, both original and replay JSON must be in their original canonical serialization, and replacing that one metadata field must restore the original metrics bytes exactly. There is no floating tolerance or permitted difference in other numeric or nonnumeric fields.

A separate `verification.json` records source and output digests, local replay status, strict coverage status, and exact historical byte status. `--require-linux-reference` additionally insists that every original output byte matches:

```sh
python3 replay_portable.py --source data/source.zip --output replay/strict-check --require-linux-reference
```

Exit 0 means both local replays and strict independent audit passed, all historical CSV bytes match, and metrics JSON is exact or differs solely in its recorded Python version (all historical bytes exact if strict flag requested). Exit 2 means only the documented Python-version field differs and strict historical byte identity was explicitly required. Exit 1 means another failure; do not treat any partial output as validated. Use a new output location every time.

The generated source-derived daily details and individual dated reconstruction results remain local private research artifacts even in this separate directory; never add or distribute them. Only existing public aggregate reports are suitable for the repository. This launcher does not change numerical methods, original input/output hashes, historical source attribution or conclusions about the one recorded meter. No new data, occupancy inference, tariff, energy-cost, actual-outage, deployment or financial claim is made.

Validation in the original Linux Python 3.12.16 environment: seven synthetic-only launcher controls exercise directory/input checks, exact metadata-only and unexpected differences, CSV mismatch, exact local byte comparisons and both historical strict/non-strict statuses. Full source replay produces two identical local sets, all five strict coverage/audit tests pass, all four files exactly match historical hashes. The precise documented Mac metadata-only path is independently tested with synthetic and original public aggregate JSON controls; a successful actual Mac launcher replay should be reported separately, not assumed from the Linux test. The original historical runner and checksum manifest are not rewritten.

**Independent Apple silicon verification, 27 December 2026:** the seven
launcher controls passed after canonicalizing the fixture's temporary path
on macOS. With the existing NumPy 2.3.5 and Python 3.12.15 environment, both
full local replays and all five strict-coverage tests passed. All three
historical CSV digests matched, and replacing only the actual recorded
Python version in the canonical metrics JSON restored the original Linux
3.12.16 bytes exactly. A second full launcher invocation using
`--require-linux-reference` reproduced identical output fingerprints and
correctly returned exit 2. All four original archived local result hashes
still matched the untouched historical manifest. No generated dated data
or private output files are included.
