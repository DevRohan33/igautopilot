# Contributing

Thanks for helping. Issues and pull requests are both welcome.

igautopilot is created and maintained by **Rohan Parveag** ([rohanparveag.in](https://rohanparveag.in)).
By submitting a contribution, you agree it is licensed under the project's [MIT License](LICENSE).
Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Set up

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[studio]" && python -m playwright install chromium
python -m unittest discover -s tests
bash scripts/install-git-hook.sh
```

- `python -m unittest discover -s tests`: must pass, needs no token or network
- `bash scripts/install-git-hook.sh`: blocks commits containing personal data

## Where things go

- A new **folder** in the workspace → `paths.py` (and `layout()`, so `where` and the docs show it).
- A new **command** → a `cmd_*` function in `cli.py` plus a line in its docstring and the README table.
- A new **dashboard section** → `@section` in `dashboard/sections.py`.
- A new **Instagram endpoint** → `instagram/client.py`, read-only unless it is clearly a publishing action.
- A new **setting** → `DEFAULTS` in `config.py`, the template `config.json`, and `docs/02-configuration.md`.

## Rules

- Core features use only the Python standard library. Optional extras go in `pyproject.toml`.
- Never write outside the workspace; never read secrets (see `resources.NEVER`).
- Nothing posts, replies or DMs without the user either making the content or approving it.
- No brand-specific strings in code or templates.
- Tests use temporary workspaces (`tests/_helpers.py`) and fake clients, never the real API.
- **No personal data in the repo**: no videos, images, audio, CSV/JSONL data, reports or workspace files.
  Example assets are HTML/CSS/SVG only. CI fails otherwise.
- **Never paste tokens, `.env`, or `state.json` contents in issues or PRs.**
