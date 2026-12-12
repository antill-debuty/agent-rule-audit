# Changelog

## 0.2.0 — release candidate

- Add a per-task weekly read-volume estimate (`budget`), including a configurable threshold.
- Add an order-independent ID/status projection check (`state-check`), with duplicate-ID, empty-baseline, and schema guards.
- Strengthen protected-line matching: exact trimmed whole lines instead of substrings, unique lock clauses, absent-baseline detection.
- Reject nonregular files and oversized inputs; handle UTF-8 BOM and Windows line endings. Reports remain local and omit content.
- Add synthetic examples, English/Japanese documentation and tests for valid and invalid paths.

## 0.1 — prototype

- Local byte/character/line measurements and repeated-line counts.
- Initial exact-phrase comparison and eight tests.
