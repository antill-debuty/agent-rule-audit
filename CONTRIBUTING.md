# Contributing

Keep the tool small, local, deterministic, dependency-free and read-only. Improvements should solve a reproducible problem, include a failing test for the old behavior, and avoid introducing provider-specific APIs. We welcome documentation fixes, portability reports, and focused regression tests.

Before filing an issue, use `python audit.py --version` and `python -m unittest discover -s tests -v`. Share only synthetic reproductions and sanitized output. Do not publish real prompts, state histories, API keys, identifiers or other confidential material. A matching rule is not proof of security; avoid claims beyond the test evidence.

Run the tests before a pull request. Explain the behavior change and its limits. Preserve the existing license and attribution for anything contributed; do not submit material you do not have rights to license.
