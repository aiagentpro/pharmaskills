# Install

PharmaSkills 1.0 is published on PyPI (`pharmaskills`), npm (`pharmaskills`, a launcher for the
Python package) and GHCR (`ghcr.io/aiagentpro/pharmaskills`). You can also install
[from source](#from-source).

## One command

You need [uv](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`).
Then:

```bash
uvx pharmaskills setup
```

`setup` does four things and prints one line for each:

1. Installs the pinned `pharmaskills` version as a persistent tool, so the bare `pharmaskills`
   command that skills and the MCP server call is on your `PATH` (uses `uv tool install`, or
   `pipx` when `uv` is missing).
2. Copies the 36 skills into each agent's skills folder.
3. Registers the MCP server with each agent.
4. Runs `doctor` (without the network probe).

Options: `--agent <name>` (repeatable; default is every agent found on this machine),
`--scope user|project` (default `user`), `--dry-run`, `--no-tool`, `--no-mcp`, `--json`.
It is idempotent: run it again after an upgrade. Restart your agent afterwards.

There are two parts. They are versioned together.

- The **skills** (`skills/<id>/SKILL.md`) that teach an agent the workflow.
- The **tools package** (`pharmaskills`): the CLI, the deterministic checkers and the MCP
  server that skills call.

## Channels

| Channel | Command |
| --- | --- |
| Tools package (uv) | `uv tool install pharmaskills` |
| Tools package (pipx) | `pipx install pharmaskills` |
| npm launcher | `npx pharmaskills ...` (for example `npx pharmaskills skills install --agent claude-code`) |
| skills CLI (Codex, Claude Code, Cursor, Gemini CLI, OpenCode) | `npx skills add aiagentpro/pharmaskills --skill '*'` (see [below](#skills-cli)) |
| Claude Code plugin marketplace | `/plugin marketplace add aiagentpro/pharmaskills` then `/plugin install pharmaskills` |
| Docker (CLI and MCP server) | `docker run ghcr.io/aiagentpro/pharmaskills` |
| MCP server config | `pharmaskills mcp install --client claude-code` |

## Skills CLI

The [skills CLI](https://skills.sh) (`npx skills`) installs the 36 skills only, without the tools
package or the MCP server. Run without options, it lists the skills unticked and you would tick
each one, so pass `--skill '*'` to take them all. Keep the quotes, or zsh expands the `*`.

| Goal | Command |
| --- | --- |
| All skills, choose the agents | `npx skills add aiagentpro/pharmaskills --skill '*'` |
| All skills into one agent, no prompts | `npx skills add aiagentpro/pharmaskills --skill '*' -a claude-code -y` |
| All skills into every supported agent, no prompts | `npx skills add aiagentpro/pharmaskills --all` |
| All skills for your user, every project | `npx skills add aiagentpro/pharmaskills --skill '*' -g` |
| Some skills | `npx skills add aiagentpro/pharmaskills --skill sdtm-mapper --skill define-xml` |
| See the list first | `npx skills add aiagentpro/pharmaskills --list` |

The skills call the `pharmaskills` tools for anything that must be exact, so install the tools
package too (`uv tool install pharmaskills`), or use `uvx pharmaskills setup`, which does both.
Update later with `npx skills update`.

## Per agent

| Agent | Skills install | MCP install |
| --- | --- | --- |
| Claude Code | `npx skills add aiagentpro/pharmaskills --skill '*' -a claude-code` or the plugin marketplace commands above | `pharmaskills mcp install --client claude-code` |
| Codex | `npx skills add aiagentpro/pharmaskills --skill '*' -a codex` | `pharmaskills mcp install --client codex` |
| Cursor | `npx skills add aiagentpro/pharmaskills --skill '*' -a cursor` | `pharmaskills mcp install --client cursor` |
| Gemini CLI | `npx skills add aiagentpro/pharmaskills --skill '*' -a gemini-cli` | `pharmaskills mcp install --client gemini-cli` |
| OpenCode | `npx skills add aiagentpro/pharmaskills --skill '*' -a opencode` | `pharmaskills mcp install --client opencode` |

`pharmaskills mcp install` accepts `--scope project|user` and `--dry-run` (print the change
only). The MCP client config formats for Codex (project scope) and OpenCode are flagged in the
project notes for verification against the current client documentation.

## From source

```bash
git clone https://github.com/aiagentpro/pharmaskills
cd pharmaskills
uv sync --extra dev
uv run pharmaskills doctor
uv run pharmaskills skills install --agent claude-code
uv run pharmaskills mcp install --client claude-code --dry-run
```

Manual alternative: copy the `skills/` folder (or single skill folders) into the agent's skills
folder. `pharmaskills skills install` does this without the `evals/` folders and is idempotent;
`pharmaskills skills uninstall` removes what it installed.

## Per-skill install

Users can add only the skills they need:

```bash
pharmaskills skills install --agent claude-code --skill sdtm-mapper
pharmaskills skills install --agent codex --skill csr-e3 --skill signal-detection
```

Each `SKILL.md` states the minimum `pharmaskills` version it needs in `min_pharmaskills`.
Check one with `pharmaskills skills check-version <id>`.

## Degraded mode (skills without the tools package)

Skills work without the tools package installed. In that case the skill tells the user the one
command to install it (`uv tool install pharmaskills`) and continues with template-only
guidance. Output produced this way is clearly marked **unverified**, because no deterministic
check ran. Install the tools package to get the checks.

## Docker

```bash
docker run --rm ghcr.io/aiagentpro/pharmaskills doctor --no-network
docker run --rm -i ghcr.io/aiagentpro/pharmaskills mcp serve
docker run --rm -v "$PWD:/work" ghcr.io/aiagentpro/pharmaskills sdtm run ./study
```

The image runs as a non-root user and holds the CLI and MCP server. It contains no licensed
dictionaries. Mount your own files if you have licences.

## CDISC CORE and the native engine

The validation engine is selected with `--engine auto|core|native`. Point
`PHARMASKILLS_CORE_PATH` at a CDISC CORE executable to use it. Without it, native checks run and
every report says `pharmaskills-native`. CDISC CORE was not run in the build environment for
this release.

## Local models and confidential data

Skills run inside your agent. Point the agent at a local OpenAI-compatible endpoint if the data
must not leave your machine. The standalone model access used by `sdtm propose` and `sdtm repair`
is configured in `pharmaskills.toml` or by environment variables:

```bash
export PHARMASKILLS_MODEL_PROVIDER=openai-compatible
export PHARMASKILLS_MODEL_NAME=<your local model name>
export PHARMASKILLS_MODEL_ENDPOINT=http://localhost:11434/v1
```

Use `--no-model` to run without any model. There is no telemetry.

## Verify the install

```bash
pharmaskills --version
pharmaskills doctor
pharmaskills skills list
pharmaskills skills lint
```
