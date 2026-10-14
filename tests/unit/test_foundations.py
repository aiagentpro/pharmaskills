"""E1.S1: layout, name constant, config precedence, path guard, safe XML, no telemetry."""

from __future__ import annotations

import ast
import tempfile
from pathlib import Path

import pytest

from pharmaskills import _meta
from pharmaskills.config import (
    EXTRA_ENV_VARS,
    env_var_names,
    load_settings,
)
from pharmaskills.util.paths import PathTraversalError, resolve_within
from pharmaskills.util.xmlsafe import UnsafeXmlError, parse_xml_bytes

SRC = Path(__file__).resolve().parents[2] / "src" / "pharmaskills"

EXPECTED_PATHS = [
    "README.md",
    "LICENSE",
    "NOTICE",
    "DISCLAIMER.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "SECURITY.md",
    "CLA.md",
    "TRADEMARKS.md",
    "pyproject.toml",
    "Makefile",
    ".claude-plugin/plugin.json",
    ".claude-plugin/marketplace.json",
    "skills",
    "synthetic",
    "bench",
    "docs",
    "examples",
    "tests/unit",
    "tests/integration",
    "tests/e2e",
    "tests/evals",
    "src/pharmaskills/cli.py",
    "src/pharmaskills/_meta.py",
    "src/pharmaskills/banners.py",
    "docs/DECISIONS.md",
    "docs/PROGRESS.md",
    "docs/OWNER_ACTIONS.md",
    "docs/EXTENSION_POINTS.md",
    ".env.example",
    "README.zh-CN.md",
    "README.ja.md",
]
SUBPACKAGES = [
    "standards",
    "ct",
    "sdtm",
    "adam",
    "define",
    "send",
    "docs",
    "stats",
    "chem",
    "safety",
    "connectors",
    "util",
]


def test_layout_matches_prd_section_7(repo_root: Path) -> None:
    missing = [p for p in EXPECTED_PATHS if not (repo_root / p).exists()]
    assert not missing, f"missing: {missing}"
    for sub in SUBPACKAGES:
        assert (repo_root / "src" / "pharmaskills" / sub).is_dir(), sub


def test_product_name_is_a_single_constant() -> None:
    """No module other than _meta may hold the bare product name as a string literal."""
    offenders: list[str] = []
    for path in SRC.rglob("*.py"):
        if path.name == "_meta.py":
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and node.value == _meta.NAME:
                offenders.append(f"{path.relative_to(SRC)}:{node.lineno}")
    assert not offenders, offenders


def test_plugin_name_matches_constant(repo_root: Path) -> None:
    import json

    plugin = json.loads((repo_root / ".claude-plugin" / "plugin.json").read_text())
    assert plugin["name"] == _meta.NAME


def test_version_single_source() -> None:
    import pharmaskills

    assert pharmaskills.__version__ == _meta.VERSION


def test_config_precedence_defaults_toml_env_override(tmp_path: Path) -> None:
    toml = tmp_path / "pharmaskills.toml"
    toml.write_text("[sdtm]\nreview_threshold = 0.7\nrepair_max_iter = 3\n[network]\nretries = 5\n")
    isolated = tmp_path / "isolated"
    isolated.mkdir()
    # an isolated cwd with no pharmaskills.toml in any parent below tmp_path
    s0 = load_settings(path=None, env={}, search_from=Path(tempfile.mkdtemp()))
    assert s0.sdtm.review_threshold == 0.8 and s0.sdtm.repair_max_iter == 5
    s1 = load_settings(path=toml, env={})
    assert s1.sdtm.review_threshold == 0.7 and s1.network.retries == 5
    s2 = load_settings(path=toml, env={"PHARMASKILLS_REVIEW_THRESHOLD": "0.9"})
    assert s2.sdtm.review_threshold == 0.9 and s2.sdtm.repair_max_iter == 3
    s3 = load_settings(
        path=toml,
        env={"PHARMASKILLS_REVIEW_THRESHOLD": "0.9"},
        overrides={"sdtm": {"review_threshold": 0.5}},
    )
    assert s3.sdtm.review_threshold == 0.5


def test_config_finds_toml_in_parent(tmp_path: Path) -> None:
    (tmp_path / "pharmaskills.toml").write_text('cache_dir = "/tmp/psk-cache"\n')
    deep = tmp_path / "a" / "b"
    deep.mkdir(parents=True)
    s = load_settings(env={}, search_from=deep)
    assert s.cache_dir == "/tmp/psk-cache"


def test_config_rejects_out_of_range(tmp_path: Path) -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        load_settings(env={"PHARMASKILLS_REVIEW_THRESHOLD": "1.5"})


def test_env_example_lists_every_env_var(repo_root: Path) -> None:
    text = (repo_root / ".env.example").read_text()
    names = env_var_names()
    assert set(EXTRA_ENV_VARS) <= set(names)
    missing = [n for n in names if f"{n}=" not in text]
    assert not missing, missing


def test_path_guard_blocks_traversal(tmp_path: Path) -> None:
    base = tmp_path / "proj"
    base.mkdir()
    assert resolve_within(base, "a/b.txt") == (base / "a" / "b.txt").resolve()
    with pytest.raises(PathTraversalError):
        resolve_within(base, "../outside.txt")
    with pytest.raises(PathTraversalError):
        resolve_within(base, "/etc/passwd")
    inside_abs = base / "ok.txt"
    assert resolve_within(base, inside_abs) == inside_abs.resolve()


def test_path_guard_blocks_symlink_escape(tmp_path: Path) -> None:
    base = tmp_path / "proj"
    base.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("x")
    (base / "link").symlink_to(outside)
    with pytest.raises(PathTraversalError):
        resolve_within(base, "link")


def test_xml_rejects_xxe_and_entities() -> None:
    xxe = b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]><r>&x;</r>'
    with pytest.raises(UnsafeXmlError):
        parse_xml_bytes(xxe)
    bomb = b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY a "aaaa">]><r>&a;</r>'
    with pytest.raises(UnsafeXmlError):
        parse_xml_bytes(bomb)


def test_xml_parses_plain_document() -> None:
    root = parse_xml_bytes(b"<r><c>1</c></r>")
    assert root.tag == "r" and root[0].text == "1"


def test_no_telemetry_libraries_imported() -> None:
    banned = {"sentry_sdk", "posthog", "segment", "analytics", "mixpanel", "amplitude", "datadog"}
    found: list[str] = []
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                found += [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                found.append(node.module.split(".")[0])
    assert not banned & set(found)
