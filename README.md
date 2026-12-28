# Codex Gray-code transition evidence audit

Original offline skill checks explicit accepted-step binary/Gray observations against reflected Gray encoding and declared direction, including wrap. Missing events are not inferred.

## Run (POSIX, Python 3.10+)

```sh
git clone https://github.com/3more102/codex-skill-gray-code-transition-evidence-audit.git
cd codex-skill-gray-code-transition-evidence-audit
python3 .agents/skills/gray-code-transition-evidence-audit/scripts/audit.py examples/pass.json
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

See [schema and limits](.agents/skills/gray-code-transition-evidence-audit/references/schema.md). All examples synthetic. Exit 0 PASS, 1 FAIL, 2 REVIEW, 3 INVALID.

## Install for a local repository
From the clone directory choose the repository skill location. Do not overwrite an existing skill.

```sh
DEST=/absolute/path/to/your/repository/.agents/skills
mkdir -p "$DEST"
test ! -e "$DEST/gray-code-transition-evidence-audit" && test ! -L "$DEST/gray-code-transition-evidence-audit" && cp -R .agents/skills/gray-code-transition-evidence-audit "$DEST/"
```

Ask Codex to use `$gray-code-transition-evidence-audit` with admitted local observations. No live agent invocation, CDC electrical/timing behavior or hardware validation claimed.

## Verification

47 native tests and 240 independent CLI scenarios replayed twice, including
1,120 encoding observations and 880 adjacent-pair evidence records. See
`evidence/` for exact bit-string oracle comparisons and native test output.
Format validation is not a live Codex-session evaluation.
