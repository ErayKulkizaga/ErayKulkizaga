# ErayKulkizaga (GitHub profile README)

- Profile repo: its README.md is shown on github.com/ErayKulkizaga. Do not turn README.md into project docs.
- `scripts/build_profile.py` renders `assets/avatar.jpg` as ASCII and writes `dark_mode.svg` / `light_mode.svg` with live stats.
- Stats: `GITHUB_TOKEN` in CI, local `gh` CLI otherwise. Workflow `update.yml` refreshes daily.
- Checks: `uv run pytest -q`, `uv run ruff check .`, `uv run ruff format .`
- Profile text must match verified facts (see JobAutomation `profile/PROFIL.md`); never list CGPA.
