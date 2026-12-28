---
name: gray-code-transition-evidence-audit
description: Audit explicit ordered accepted counter steps for reflected Gray encoding, consecutive binary progression, wrap and one-bit transitions, with exact evidence claims. Use for observational Gray-code digital verification evidence; not for reconstructing missing events, arbitrary encodings, CDC timing/metastability proof, or executing RTL.
---

# Gray-code transition evidence audit

Read [schema and transition rules](references/schema.md). Obtain explicit width, direction and ordered accepted step observations with independently supplied binary and Gray values. Do not synthesize missing observations, reorder steps, infer a wrap from gaps, or coerce out-of-range integers.

Run `python3 scripts/audit.py /absolute/path/to/evidence.json` in the skill directory. Report each encoding error, explicit gap and evaluated counter/one-bit failure, exact wraps, missing or contradicted claims. Unevaluated transitions are null, not successes. Fewer than two samples cannot demonstrate progression.

A finite passing trace checks only these accepted mathematical observations. It does not prove all events were captured, physical synchronizer behavior, metastability, bus skew, CDC correctness, actual RTL execution or hardware performance.
