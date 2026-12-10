# Public benchmarks repository

This repository is public. Leaderboard rows arrive only as redacted aggregate
exports from an external private evaluation harness. Keep the harness unnamed
and follow the publication boundary in [Methodology](METHODOLOGY.md).

Every commit must pass all three checks:

- `python3 scripts/validate_results.py`
- `python3 -m unittest discover -s tests -v`
- `./.github/check-public-hygiene.sh`
