"""Single source of truth for the product identity (PRD s22).

A rename is one package-directory move plus ``[project] name`` in
``pyproject.toml`` and ``name`` in ``.claude-plugin/plugin.json``.
"""

NAME = "pharmaskills"
DISPLAY_NAME = "PharmaSkills"
VERSION = "0.5.0"
TAGLINE = "Pharma skills for AI agents."
USER_AGENT = f"{NAME}/{VERSION} (+https://github.com/aiagentpro/{NAME})"
