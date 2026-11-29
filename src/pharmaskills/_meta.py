# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Single source of truth for the product identity (PRD s22).

A rename is one package-directory move plus ``[project] name`` in
``pyproject.toml`` and ``name`` in ``.claude-plugin/plugin.json``.
"""

NAME = "pharmaskills"
DISPLAY_NAME = "PharmaSkills"
VERSION = "1.0.2"
TAGLINE = "Pharma skills for AI agents."
# Copyright holder used in NOTICE and every SPDX header; contributors are listed in AUTHORS.
COPYRIGHT = "2026 The PharmaSkills Authors"
USER_AGENT = f"{NAME}/{VERSION} (+https://github.com/aiagentpro/{NAME})"
