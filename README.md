# Agent Rule Audit

**Keep recurring agent instructions small without silently losing critical constraints.**

A local, read-only command-line tool for maintainers of agent prompts, Skills, `AGENTS.md`, and recurring-task state. No account, API key, network calls, dependencies, or automated edits. Use it before and after a human-triggered review, not as a replacement for one.

[日本語](README.ja.md) · [Review workflow](docs/REVIEW.md) · [Change log](CHANGELOG.md)

## Quick start

Python 3.9+; Python 3.11+ recommended. Download and extract the release, then run from its directory (on Windows, use `py -3` if `python` is unavailable):

```sh
python audit.py inspect examples/before.txt --runs-per-day 8
python audit.py compare examples/before.txt examples/after.txt --locks examples/locks.txt
python audit.py budget examples/budget.json
python audit.py state-check examples/seen-before.jsonl examples/seen-after.jsonl
python -m unittest discover -s tests -v
```

The commands output JSON. All inputs are read-only. Examples are synthetic, not real production logs.

## What it checks

| Command | Measures or checks | What it cannot establish |
| --- | --- | --- |
| `inspect` | UTF-8 bytes, Unicode characters, lines, repeated nonempty lines, SHA-256, hypothetical daily full-read volume | Actual context, token usage or billing |
| `compare` | Exact protected whole-line retention in both versions, byte and character counts | Semantic equivalence or absence of contradictions |
| `budget` | Weekly full-read byte estimates ranked by recurring task | What a provider actually loads or caches |
| `state-check` | Missing, added, duplicate or changed ID/status records across two snapshots | Completeness of the source log, archive fidelity or correctness of the status assignments |

### Rank recurring read costs

Specify only files that the task actually reads. Example manifest (paths relative to the manifest's directory):

```json
{
  "version": 1,
  "tasks": [
    {"runs_per_week": 56, "files": ["before.txt", "seen-before.jsonl"]},
    {"runs_per_week": 7, "files": ["before.txt"]}
  ]
}
```

The example yields 12,971 hypothetical full-read bytes/week: task 1 = 12,264, task 2 = 707. The shared file is counted once per task per run; it is not deduplicated across executions. A zero frequency represents a paused task. Results identify tasks by their 1-based manifest index, not their paths. An optional `--max-weekly-bytes 13000` makes a budget overrun exit with status 1. Set a budget based on observed workflow needs, not an arbitrary universal limit.

### Protect critical rules

`locks.txt` contains one unique, nonempty rule per line. Each complete line (after trimming outer whitespace) must appear in both the baseline and the proposal. A substring buried in another line is insufficient. Do not put passwords or secrets in the lock file. Retention is a narrow regression check: even exact rules can be quoted, overridden, or contradicted. Inspect the diff and run a real behavioral test before adopting an edit.

### Verify a state migration

Use a compact JSON Lines projection, with exactly two fields per record:

```json
{"id":"sample-001","status":"notified"}
{"id":"sample-002","status":"skipped"}
{"id":"sample-003","status":"pending"}
```

First preserve the original raw log separately, then produce and verify a baseline projection from it. Compare that projection with the proposed active state. The check is order-independent, rejects duplicate IDs and duplicate JSON keys, and fails on missing/added IDs or changed statuses. An empty baseline is rejected unless explicitly allowed. A nonempty baseline going to an empty proposal always fails. IDs and statuses must be nonempty strings; extra fields are rejected rather than silently ignored. To see a deliberately failing example:

```sh
python audit.py state-check examples/seen-before.jsonl examples/seen-broken.jsonl
```

This checks only the projection, not the extraction process, historical log completeness, or delivery success. Do not mark a record notified until the actual delivery is verified.

## Reproducible synthetic demo

Run `python examples/demo.py`. A fictional log of 100 records shrinks from 317,075 to 4,075 bytes (98.71% fewer bytes), with the ID/status projection unchanged. It deliberately simulates repetitive diagnostics; it does not measure real provider quota or promise the same reduction on other inputs.

## Exit codes and boundaries

- `0`: command completed, or the requested narrow check passed.
- `1`: one or more protected lines are missing, a budget is exceeded, or a state snapshot differs.
- `2`: invalid input, unsupported format, inaccessible file or size limit.

UTF-8 (optional BOM), regular text files only, maximum 10 MiB per file. The manifest supports up to 1,000 tasks, 100 files/task, and 100,000 runs/week. Absolute paths, escapes outside the manifest directory, and duplicate resolved paths in one task are rejected. Use a trusted, stable local directory: this is not a sandbox or a security scanner. Reports do not include source contents or input paths on normal execution; hashes, counts, and shell/argument-error logs can still reveal information. Review before sharing. No automatic uploads or model calls.

## Contributing

A reproducible bug report or small, tested pull request is welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). Do not submit real private prompts, credentials, or customer data. The project is deliberately small: deterministic measurements, explicit state projections, and guardrails for a manual review. No claim of actual provider quota savings, cross-model audit success, or external adoption is made.

License: MIT (see [LICENSE](LICENSE)).
