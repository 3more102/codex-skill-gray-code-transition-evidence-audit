# Input contract

Exactly `schema_version` (integer 1), `cases` (1–128). Each case requires unique `id` (ASCII identifier 1–96 chars; first letter, then letters/digits/_.:-), `width` (integer 1–128), `direction` ("up" or "down"), `samples` (ordered array, may be empty), optionally `claims`. At most 4096 sample rows across all cases.

Each sample has exactly `step`, `binary`, `gray`, true JSON integer types. `step` in 0…1,000,000,000; arbitrary initial index, subsequent positions must increment by one, in supplied order. `binary` and `gray` are bounded at 39 decimal digits plus optional minus; values outside 0…2^width−1 are **well-typed evidence failures**, not silently masked or coerced. All samples are explicitly declared accepted steps; this is not a clock-cycle trace with idle events. No reconstruction from missing steps.

For each sample output `encoding_rows` objects `step`, `binary`, `gray`, `binary_in_range`, `gray_in_range`, `expected_gray` (binary XOR binary>>1 if binary in range, otherwise null), `encoding_valid` (both values in range, observed Gray matches expected).

For each adjacent pair output `transitions` objects:
- `from_step`, `to_step`, `step_consecutive` (to=from+1).
- `expected_binary`: expected next binary modulo 2^width, plus one for up, minus one for down, only if step consecutive and both binary values in range; otherwise null.
- `counter_valid`: observed next equals expected binary, or null if not evaluated.
- `hamming_distance`: count of differing Gray bits if consecutive and both Gray values in range; else null.
- `one_bit`: distance equals one, or null if not evaluated.
- `wrap`: true only if counter progression valid and actual boundary crossed (up maximum→0; down 0→maximum); false for evaluated non-wrap or incorrect progression; null when counter not evaluated.
A gap prevents both transition evaluations even if the two endpoint codes look legal; do not infer missing events. Gray Hamming check is independent of binary validity, and encoding correctness remains separate.

`counts` and optional individual `claims` fields (in fixed order): `samples` (number rows), `transitions` (consecutive step pairs), `encoding_errors` (false encoding_valid), `step_gaps` (nonconsecutive adjacent pairs), `counter_errors` (false evaluated counter_valid), `hamming_errors` (false evaluated one_bit), `wraps` (true wrap). Claims count integers 0–4096, Boolean invalid. Null evaluations excluded from error/wrap counts; gaps and encoding defects already fail. Unknown claim fields invalid. Claims compare exact values; a correct claim about bad observations still FAILs.

Output each case `id`, `width`, `direction`, `counts`, `encoding_rows`, `transitions`, `missing_claims` (fixed field order), `contradictions` (objects field/claimed/observed), `status`. FAIL for any encoding, step-gap, counter or Hamming error or contradiction; otherwise REVIEW if fewer than two samples or missing claim; otherwise PASS. Top schema_version/status/cases, aggregate FAIL > REVIEW > PASS. Exit 0 PASS, 1 FAIL, 2 REVIEW, 3 INVALID status/error only. JSON integers exact; use a lossless parser for large integers.

Strict UTF-8 JSON ≤1 MiB, no duplicate keys, floats, NaN/Infinity, extra fields or Boolean/integer substitution. POSIX regular file only, no-follow/nonblocking open, compare device/inode/mode/size/mtime/ctime before open, after open, after read and final path; reject detected changes, final-component symlink/FIFO/directory/oversize. Parent directory symlinks not forbidden. Not a cryptographic snapshot or malicious-filesystem guarantee; no file writes/network/RTL execution.
