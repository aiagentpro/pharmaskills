# pharmaskills (npm launcher)

Pharma skills for AI agents. This npm package is a zero-dependency launcher for the
[`pharmaskills`](https://pypi.org/project/pharmaskills/) Python package, which is the single
source of truth. The launcher version always equals the PyPI version it runs.

```bash
# Install all 36 skills for an agent (native, no Python needed)
npx pharmaskills skills install --agent claude-code
npx pharmaskills skills install --agent codex --skill sdtm-mapper

# Everything else runs the pinned PyPI version through uvx (preferred) or pipx
npx pharmaskills doctor
npx pharmaskills mcp serve
```

Agents: `claude-code`, `codex`, `cursor`, `gemini-cli`, `opencode`. Options: `--skill ID`
(repeatable), `--dest DIR`, `--scope project|user`, `--dry-run`, `--json`.

The launcher needs [uv](https://docs.astral.sh/uv/) (preferred) or pipx. With only Python
available it prints the command that installs uv and exits 1; it installs nothing silently.
Set `PHARMASKILLS_LAUNCHER_DRY_RUN=1` to print the command it would run as JSON.

There are no npm dependencies and no install scripts. Source and issues:
https://github.com/aiagentpro/pharmaskills. Not validated for GxP use; see the disclaimer in the
repository.
