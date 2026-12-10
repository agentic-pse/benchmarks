# Agentic PSE benchmarks

This repository publishes redacted aggregate benchmark results. An external
private evaluation harness runs the tasks, scores them, and exports one row
per run, suite, and experimental arm. The public repository holds those
aggregates and the rules used to validate them.

Each row identifies the evaluated plugin by its full source commit and the
SHA-256 tree hash of the evaluated plugin payload, as recorded by the harness.
Use both fields to compare evaluated revisions. Release numbers are excluded
from plugin identification.

Review each export against the public fields and redaction rules, then validate
it with `python3 scripts/validate_results.py` before proposing it for
publication. CI checks the export, validator tests, and public repository
hygiene. The public checks establish that a row conforms to the publication
rules. The private harness supplies the scores and provenance.

See [Methodology](METHODOLOGY.md) for scoring and reporting conventions.
