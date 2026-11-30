"""Repository metadata guards: agent manifests, citation, community files and docs site (E7.S1)."""

from __future__ import annotations

import json
import re
import shutil
import struct
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml

from pharmaskills import _meta

ROOT = Path(__file__).resolve().parents[2]
REPO_URL = "https://github.com/aiagentpro/pharmaskills"
DOCS_URL = "https://aiagentpro.github.io/pharmaskills/"
MANIFESTS = (".codex-plugin/plugin.json", ".cursor-plugin/plugin.json", "gemini-extension.json")


def _json(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


@pytest.mark.parametrize("rel", MANIFESTS)
def test_agent_manifest_matches_identity(rel: str) -> None:
    data = _json(rel)
    assert data["name"] == _meta.NAME
    assert data["version"] == _meta.VERSION, f"{rel} version drifted from _meta.VERSION"
    assert "not validated GxP software" in data["description"]


@pytest.mark.parametrize("rel", (".codex-plugin/plugin.json", ".cursor-plugin/plugin.json"))
def test_plugin_skills_dir_exists(rel: str) -> None:
    skills = ROOT / _json(rel)["skills"]
    assert len(list(skills.glob("*/SKILL.md"))) == 36


def test_gemini_extension_pins_the_release_and_context_file_exists() -> None:
    data = _json("gemini-extension.json")
    server = data["mcpServers"]["pharmaskills"]
    assert server["command"] == "uvx"
    assert server["args"] == [f"pharmaskills@{_meta.VERSION}", "mcp", "serve"]
    context = ROOT / data["contextFileName"]
    imports = re.findall(r"^@(\S+)", context.read_text(encoding="utf-8"), re.MULTILINE)
    assert imports and all((ROOT / p).is_file() for p in imports)


def test_citation_version_and_links() -> None:
    cff = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    assert cff["cff-version"] == "1.2.0"
    assert cff["version"] == _meta.VERSION, "CITATION.cff version drifted from _meta.VERSION"
    assert cff["license"] == "Apache-2.0"
    assert cff["repository-code"] == REPO_URL
    assert cff["url"] == DOCS_URL


def test_citation_release_date_matches_the_changelog() -> None:
    cff = yaml.safe_load((ROOT / "CITATION.cff").read_text(encoding="utf-8"))
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(
        rf"^## \[{re.escape(_meta.VERSION)}\] - (\d{{4}}-\d{{2}}-\d{{2}})$", changelog, re.M
    )
    assert match, f"CHANGELOG.md has no dated entry for {_meta.VERSION}"
    assert str(cff["date-released"]) == match.group(1), "CITATION.cff date-released drifted"


def test_pyproject_urls_and_docs_site_agree() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    urls = project["urls"]
    assert urls["Documentation"] == DOCS_URL
    assert urls["Issues"] == f"{REPO_URL}/issues"
    assert urls["Changelog"].startswith(REPO_URL)
    mkdocs = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert f"site_url: {DOCS_URL}" in mkdocs
    status = [c for c in project["classifiers"] if c.startswith("Development Status ::")]
    # D53: 1.0 is Beta, because outputs are drafts and some cited values carry "verify" flags.
    assert status == ["Development Status :: 4 - Beta"]


def test_version_is_stable_and_no_surface_says_pre_release() -> None:
    major = int(_meta.VERSION.split(".")[0])
    assert major >= 1 and re.fullmatch(r"\d+\.\d+\.\d+", _meta.VERSION)
    history = {"DECISIONS.md", "PROGRESS.md"}
    docs = [
        p.relative_to(ROOT).as_posix()
        for p in sorted((ROOT / "docs").rglob("*.md"))
        if p.name not in history
    ]
    surfaces = [*READMES, *docs, "SECURITY.md"]
    stale_phrases = (
        "pre-1.0",
        "pre--1.0",
        "pre 1.0",
        "0.6.x",
        "pre-release",
        "not yet published",
        "once the owner publishes",
    )
    for rel in surfaces:
        text = (ROOT / rel).read_text(encoding="utf-8").lower()
        for stale in stale_phrases:
            assert stale not in text, f"{rel} still says {stale!r}"


def test_npm_trust_script_matches_the_release_job() -> None:
    """D62: scripts/npm-trust.sh binds the npm trusted publisher the npm job authenticates as."""
    script = (ROOT / "scripts" / "npm-trust.sh").read_text(encoding="utf-8")
    npm_job = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8"))[
        "jobs"
    ]["npm"]
    settings = dict(re.findall(r"^([A-Z]+)=(\S+)$", script, re.M))
    assert settings["PACKAGE"] == "pharmaskills"
    assert settings["REPO"] == "aiagentpro/pharmaskills"
    assert settings["WORKFLOW"] == "release.yml"
    assert settings["ENVIRONMENT"] == npm_job["environment"]
    assert "trust github" in script and "--allow-publish" in script
    assert "deprecate" in script, "the placeholder version must be deprecated"
    # npm's browser two-factor step polls a terminal; without one it fails at once with EOTP
    assert "[ -t 0 ]" in script and "[ -t 1 ]" in script
    assert "npm token" not in script.lower() or "no token" in script.lower()
    if shutil.which("sh"):
        assert subprocess.run(["sh", "-n", str(ROOT / "scripts" / "npm-trust.sh")]).returncode == 0


def test_release_workflow_publishes_npm_by_trusted_publishing_only() -> None:
    """D62 (supersedes D52): npm is published by OIDC trusted publishing, never a token."""
    text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    wf = yaml.safe_load(text)
    npm = wf["jobs"]["npm"]
    assert npm["environment"] == "npm-publish"
    assert npm["permissions"] == {"contents": "read", "id-token": "write"}
    # the launcher pins the PyPI version, so npm waits for PyPI (or a dispatch that skips it)
    assert set(npm["needs"]) == {"verify", "pypi"}
    assert "needs.pypi.result == 'skipped'" in npm["if"]
    for token in ("NPM_TOKEN", "NODE_AUTH_TOKEN", "registry-url"):
        assert token not in text, f"release.yml must not use {token}; npm exchanges the OIDC token"
    steps = "\n".join(str(s.get("run", "")) for s in npm["steps"])
    assert "npm publish --access public --provenance" in steps
    assert "npm view" in steps, "a version already on npm must be skipped so re-runs succeed"
    assert "pypi.org/pypi/pharmaskills" in steps, "npm must wait until PyPI serves the version"
    upgrade = re.search(r"npm install -g npm@(\d+)\.(\d+)\.(\d+)", steps)
    assert upgrade, "pin an exact npm version"
    assert tuple(map(int, upgrade.groups())) >= (11, 5, 1), "trusted publishing needs npm 11.5.1+"
    assert set(wf["jobs"]["release"]["needs"]) == {"verify", "pypi", "docker"}


def test_dockerfile_build_stage_copies_everything_the_sdist_builds_from() -> None:
    """D61: the 1.0.0 image failed because the README metadata hook was not copied in."""
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    needed = {"pyproject.toml", *pyproject["tool"]["hatch"]["build"]["targets"]["sdist"]["include"]}
    build_stage = (ROOT / "Dockerfile").read_text(encoding="utf-8").split(" AS runtime")[0]
    copied: set[str] = set()
    for line in build_stage.splitlines():
        parts = line.split()
        if parts[:1] == ["COPY"] and not any(p.startswith("--from") for p in parts):
            copied.update(p.rstrip("/") for p in parts[1:-1])
    missing = sorted(n for n in needed if n not in copied)
    assert not missing, f"Dockerfile build stage does not copy {missing}"


def test_release_workflow_can_rerun_docker_and_release_for_an_existing_tag() -> None:
    """D61: release tags are immutable, so a failed image or release is re-run by dispatch."""
    text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    wf = yaml.safe_load(text)
    triggers = wf[True]  # PyYAML reads the bare key `on` as True
    assert triggers["push"]["tags"] == ["v*"]
    assert triggers["workflow_dispatch"]["inputs"]["version"]["required"] is True
    jobs = wf["jobs"]
    assert jobs["pypi"]["if"] == "github.event_name == 'push'", "dispatch must never upload to PyPI"
    assert "needs.pypi.result == 'skipped'" in jobs["release"]["if"]
    assert "needs.docker.result == 'success'" in jobs["release"]["if"]
    assert "env.VERSION" in text and "inputs.version" in text


def test_codeowners_names_the_repository_owner() -> None:
    owners = (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8").split()
    assert owners == ["*", "@aiagentpro"]


FORMS = sorted((ROOT / ".github" / "ISSUE_TEMPLATE").glob("*.yml"))


def test_issue_chooser_routes_questions_and_security() -> None:
    config = yaml.safe_load((ROOT / ".github/ISSUE_TEMPLATE/config.yml").read_text())
    assert config["blank_issues_enabled"] is False
    urls = [link["url"] for link in config["contact_links"]]
    assert f"{REPO_URL}/discussions" in urls
    assert f"{REPO_URL}/security/advisories/new" in urls


@pytest.mark.parametrize("form", [f for f in FORMS if f.name != "config.yml"], ids=lambda p: p.name)
def test_issue_form_is_well_formed(form: Path) -> None:
    data = yaml.safe_load(form.read_text(encoding="utf-8"))
    assert {"name", "description", "labels", "body"} <= set(data)
    ids = [item["id"] for item in data["body"] if item["type"] != "markdown"]
    assert len(ids) == len(set(ids)), "duplicate field ids break GitHub issue forms"
    assert any(item.get("validations", {}).get("required") for item in data["body"])


def test_no_markdown_issue_templates_left() -> None:
    assert not list((ROOT / ".github" / "ISSUE_TEMPLATE").glob("*.md"))


def test_internal_launch_material_is_not_published() -> None:
    mkdocs = yaml.safe_load((ROOT / "mkdocs.yml").read_text(encoding="utf-8"))
    nav = json.dumps(mkdocs["nav"])
    assert "launch/" not in nav and "OWNER_ACTIONS" not in nav
    assert {"launch/", "OWNER_ACTIONS.md"} <= set(mkdocs["exclude_docs"].split())
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert {"/docs/launch/", "/docs/OWNER_ACTIONS.md"} <= set(ignored)


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_internal_launch_material_is_not_tracked() -> None:
    out = subprocess.run(
        ["git", "ls-files", "docs/launch", "docs/OWNER_ACTIONS.md"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if out.returncode != 0:
        pytest.skip("not a git checkout")
    assert out.stdout.strip() == ""


def test_readme_brand_assets_exist_and_preview_is_github_size() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for rel in re.findall(r'src(?:set)?="(docs/assets/[^"]+)"', readme):
        assert (ROOT / rel).is_file(), rel
    png = (ROOT / "docs/assets/social-preview.png").read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", png[16:24]) == (1280, 640)
    assert "logo: assets/logo.svg" in (ROOT / "mkdocs.yml").read_text(encoding="utf-8")


READMES = (
    "README.md",
    "README.zh-CN.md",
    "README.ja.md",
    "README.ko.md",
    "README.es.md",
    "README.pt-BR.md",
    "README.de.md",
    "README.fr.md",
)


def _measured_counts() -> tuple[int, int, int]:
    import typer.main

    from pharmaskills.cli import app
    from pharmaskills.mcp_server import build_tool_specs

    def leaves(cmd: object) -> int:
        subs = getattr(cmd, "commands", None)
        return sum(leaves(s) for s in subs.values()) if isinstance(subs, dict) else 1

    skills = len(list((ROOT / "skills").glob("*/SKILL.md")))
    return skills, leaves(typer.main.get_command(app)), len(build_tool_specs())


@pytest.mark.parametrize("name", READMES)
def test_every_readme_has_the_language_bar_brand_and_measured_counts(name: str) -> None:
    text = (ROOT / name).read_text(encoding="utf-8")
    for other in READMES:
        assert f'href="{other}"' in text, f"{name} does not link {other}"
    assert "docs/assets/wordmark-light.svg" in text and "docs/assets/ecosystem-light.svg" in text
    skills, commands, tools = _measured_counts()
    strip = next(line for line in text.splitlines() if line.startswith("| ") and "MCP" in line)
    assert re.findall(r"\d+", strip)[:3] == [str(skills), str(commands), str(tools)], strip
    if name != "README.md":
        assert "README.md" in text.split("##", 1)[0], "translations must link the English source"


def test_readme_icons_exist() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    icons = re.findall(r'src="(docs/assets/icons/[^"]+\.svg)"', readme)
    assert len(icons) >= 9
    for rel in icons:
        svg = (ROOT / rel).read_text(encoding="utf-8")
        assert 'role="img"' in svg and "<title>" in svg, rel


def test_prompt_only_contrast_is_made_once_in_why_section() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    sections = re.split(r"^## ", readme, flags=re.MULTILINE)
    hits = [s.splitlines()[0] for s in sections if re.search(r"prompt[ -](pack|only)", s, re.I)]
    assert hits == ["Why PharmaSkills"], hits
    for rel in ("docs/index.md", "mkdocs.yml", "docs/assets/social-preview.html"):
        assert "prompt pack" not in (ROOT / rel).read_text(encoding="utf-8").lower(), rel


HEADER = (
    f"# SPDX-FileCopyrightText: {_meta.COPYRIGHT}",
    "# SPDX-License-Identifier: Apache-2.0",
)


def _shipped_python() -> list[Path]:
    dirs = (ROOT / "src", ROOT / "scripts", ROOT / "synthetic" / "generator")
    return sorted(p for d in dirs for p in d.rglob("*.py") if "__pycache__" not in p.parts)


def test_every_shipped_python_file_carries_copyright_and_licence_header() -> None:
    missing = []
    for path in _shipped_python():
        lines = path.read_text(encoding="utf-8").splitlines()
        if lines and lines[0].startswith("#!"):
            lines = lines[1:]
        if tuple(lines[:2]) != HEADER:
            missing.append(str(path.relative_to(ROOT)))
    assert not missing, f"{len(missing)} files lack the SPDX header, e.g. {missing[:5]}"


def test_notice_and_authors_name_the_copyright_holder_and_owner() -> None:
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    assert f"Copyright {_meta.COPYRIGHT}" in notice
    assert "@aiagentpro" in notice and "@vikas" not in notice
    authors = (ROOT / "AUTHORS").read_text(encoding="utf-8")
    assert "aiagentpro" in authors


def test_official_channels_are_listed_in_readme_and_security_policy() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    for text in (readme, security):
        assert "Official channels" in text
        for url in (REPO_URL, DOCS_URL, f"https://pypi.org/project/{_meta.NAME}/"):
            assert url in text, url
    assert "PharmaSkills™" in readme


def test_readme_carries_the_mcp_registry_marker() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"mcp-name: io.github.aiagentpro/{_meta.NAME}" in readme


POSITIONING = "The tested engine for AI agents in pharma."


def test_positioning_line_leads_every_english_surface() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f'<h3 align="center">{POSITIONING}</h3>' in readme
    for rel in ("docs/index.md", "docs/assets/social-preview.html", "mkdocs.yml"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert POSITIONING.rstrip(".") in text, rel
        assert "Skills, tested tools and live data" not in text, rel


def test_make_bench_calls_only_real_bench_commands() -> None:
    """`make bench` once called a `bench run` command that does not exist."""
    import typer

    from pharmaskills.cli import app

    bench = typer.main.get_command(app).commands["bench"]  # type: ignore[attr-defined]
    make = (ROOT / "Makefile").read_text(encoding="utf-8")
    recipe = make.split("\nbench:\n", 1)[1].split("\n\n", 1)[0]
    used = re.findall(r"pharmaskills bench (\w+)", recipe)
    assert used and set(used) <= set(bench.commands), used
    assert {"sdtm", "tools", "safety"} <= set(used)


def test_readme_badges_point_at_every_distribution_channel() -> None:
    """Discovery: each channel a visitor can install from has a badge in the README header."""
    header = (ROOT / "README.md").read_text(encoding="utf-8").split("<b>Works with</b>")[0]
    links = set(re.findall(r'<a href="([^"]+)"><img alt=', header))
    expected = {
        "https://pypi.org/project/pharmaskills/",
        "https://www.npmjs.com/package/pharmaskills",
        "https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.aiagentpro/pharmaskills",
        "https://github.com/aiagentpro/pharmaskills/pkgs/container/pharmaskills",
        DOCS_URL,
    }
    assert expected <= links, f"missing badges: {sorted(expected - links)}"
    assert "img.shields.io/pypi/pyversions/pharmaskills" in header


def test_readme_quick_start_shows_the_skills_cli_install() -> None:
    """skills.sh lists a repository from `npx skills add` installs, so the README shows it."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    quick = readme.split("## Why PharmaSkills")[0]
    # the skills CLI lists every skill unticked; '*' installs all 36 without ticking each one
    assert "npx skills add aiagentpro/pharmaskills --skill '*'" in quick


def test_install_guide_shows_every_skills_cli_way_to_install_all_skills() -> None:
    doc = (ROOT / "docs" / "install.md").read_text(encoding="utf-8")
    for command in (
        "npx skills add aiagentpro/pharmaskills --skill '*'",
        "npx skills add aiagentpro/pharmaskills --skill '*' -a claude-code -y",
        "npx skills add aiagentpro/pharmaskills --all",
        "npx skills add aiagentpro/pharmaskills --skill '*' -g",
        "npx skills add aiagentpro/pharmaskills --skill sdtm-mapper",
    ):
        assert command in doc, command
    bare = re.findall(r"`npx skills add aiagentpro/pharmaskills`", doc)
    assert not bare, "a bare `npx skills add` opens a list of 36 unticked skills"
