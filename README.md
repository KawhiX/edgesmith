# EdgeSmith · 砺策

[简体中文启动指南](README.zh-CN.md) · [License](LICENSE) · [Release notes](CHANGELOG.md)

EdgeSmith is a local Python framework for strategy research and paper trading. Its first example models an overnight Hong Kong equity strategy. Compare two position limits across three execution scenarios and inspect how costs affect the result.

**v0.1.0 uses synthetic data by default.** No account, API key, paid feed, model provider, AI subscription or running broker is needed. There is no live trading or unattended order runner. The sample demonstrates mechanics only.

## Run your first experiment

Use a terminal with Python 3.11. These commands start in the directory where you keep projects.

```sh
git clone --branch master https://github.com/KawhiX/edgesmith.git
cd edgesmith
python3 --version
python3 -m apps.lab --report
```

Without Git, [download the source ZIP](https://github.com/KawhiX/edgesmith/archive/refs/heads/master.zip), extract it, open a terminal in the folder containing this README and run the last two commands. On Windows, substitute `py -3.11` for `python3`. Use UTF-8 for the Chinese CLI and dashboard. Run all commands from the project root.

**Check the result.** The terminal should show six rows, pairing `baseline` and `lower_size` with `ideal`, `standard` and `stress`. Open `local/reports/m5-demo.html` in a browser. The matching JSON archive stays in the same directory. Repeating the command refreshes the demo HTML. For a console-only run, omit `--report`. Use `python3 -m apps.lab --json` for machine-readable results under `runs`.

## Run with a local AI agent

Any agent that can read a project directory and run terminal commands on your computer can follow the same workflow. Examples include Codex, TRAE or a Doubao setup with local shell access. Capabilities depend on the host. A chat-only assistant can explain the commands for you to run. EdgeSmith has no runtime dependency on any agent. Open the extracted or cloned project and paste this prompt:

> Read README.md, AGENTS.md, docs/rules.md and docs/boundaries.md. Stay in the project root. Check for Python 3.11. Run python3 -m apps.lab --report, then python3 -m apps.lab --json. On Windows use py -3.11. Verify six runs and the HTML file. Summarize the standard and stress results for both variants, including costs and drawdown. Give me the local report path. If blocked, show the error and stop. Use only synthetic inputs. Do not inspect private files, upload anything, install packages, connect to a broker or place orders.

Use a fresh checkout for agents with cloud-backed models. Keep private files and account outputs outside their context. The framework runs locally. Your agent's own data handling depends on its settings.

## Dependencies by task

| Task | Requirements |
| --- | --- |
| Offline CLI, backtest, SQLite replay, local web server | Python 3.11 with standard library including sqlite3. No pip install. |
| View reports or dashboard | Modern browser. Assets are bundled. |
| Clone and run `python3 check.py` | Git on PATH. A time zone database with Asia/Hong_Kong is needed for adapter tests. If missing, install `tzdata` in a virtual environment. |
| JavaScript render checks | Node.js 20 tested. No npm install. Without Node this test is skipped. |
| Optional broker diagnostics | Local Futu OpenD, separately installed futu-api 10.14.7408, logged-in HK stock simulation account and appropriate permissions. |

The reference environment is macOS with Python 3.11 and Node.js 20. Other systems and individual agent products have not been certified.

## Next steps

| Command | What to expect |
| --- | --- |
| `python3 -m apps.dashboard` | Open http://127.0.0.1:8765/ and stop with Ctrl+C. The dashboard reads local files. Broker queries require an explicit click. |
| `python3 -m apps.preview` | Two synthetic strategies share a budget. |
| `python3 -m apps.center` | Inspect S1 snapshot scores, skipped candidates and reservations. |
| `python3 -m apps.replay` | Replay six synthetic bars in memory. |
| `python3 build.py --demo` | Open `local/ledger-demo.html` without a private ledger. |
| `python3 check.py` | Run offline regression and publication checks. Look for OK and check for skipped tests. |

**Optional OpenD setup.** Skip this entire step for the demo. On macOS or Linux, run `python3 -m venv .venv`, then `.venv/bin/python -m pip install futu-api==10.14.7408`. Start and sign in to OpenD locally on port 11111. Run `.venv/bin/python -m apps.observe` to check offline mode. Only if you want a read-only account query, run `.venv/bin/python -m apps.observe --connect HK.00001`. Keep all output private. See [adapter constraints](docs/futu.md). No SDK or market data is redistributed.

## Troubleshooting

- **No module named apps** — change into the directory containing `apps/` and use the module command above.
- **Python unavailable** — install [Python 3.11](https://www.python.org/downloads/) and reopen your terminal. If your executable is named `python3.11`, use that name instead.
- **Address already in use** — check for another local instance on port 8765. The offline HTML report works without a server.
- **Empty account view** — a fresh checkout has no user ledger. Use the experiment view for synthetic results.

See the [Chinese technical documentation index](README.zh-CN.md), [contribution guide](CONTRIBUTING.md) and [security policy](SECURITY.md). The MIT license covers this project's code. External tools and data remain subject to their own terms.
