# Contributing

Start with [the quick start](README.md), [project rules](docs/rules.md) and [data boundaries](docs/boundaries.md). Branch from master. Reproduce the problem with synthetic inputs, add a failing test, then change the implementation and documentation. Keep online adapters separate from research and never enable live trading.

Run `python3 check.py` with Git and Node.js available, then `node --check web/app.js`. Include the commands and any skipped checks in your pull request. Review the staged diff. Add new source paths individually to the allowlist in .gitignore. Never force-add files or submit data, generated output, credentials or local settings. Use the [security policy](SECURITY.md) for sensitive reports.
