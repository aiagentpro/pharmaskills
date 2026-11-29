"""Official MCP Registry listing: server.json, ownership markers and the publish job (D63)."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import yaml

from pharmaskills import _meta

ROOT = Path(__file__).resolve().parents[2]
MCP_NAME = "io.github.aiagentpro/pharmaskills"
IMAGE = "ghcr.io/aiagentpro/pharmaskills"


def _server() -> dict:
    return json.loads((ROOT / "server.json").read_text(encoding="utf-8"))


def _release_jobs() -> dict:
    return yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8"))[
        "jobs"
    ]


def test_server_json_lists_every_channel_at_the_release_version() -> None:
    data = _server()
    assert data["name"] == MCP_NAME
    assert data["$schema"].startswith("https://static.modelcontextprotocol.io/schemas/")
    assert 0 < len(data["description"]) <= 100, "the registry rejects descriptions over 100"
    assert data["version"] == _meta.VERSION, "server.json version drifted from _meta.VERSION"
    repo = {"url": "https://github.com/aiagentpro/pharmaskills", "source": "github"}
    assert data["repository"] == repo
    packages = {p["registryType"]: p for p in data["packages"]}
    assert set(packages) == {"pypi", "npm", "oci"}
    assert packages["pypi"]["identifier"] == packages["npm"]["identifier"] == "pharmaskills"
    assert packages["pypi"]["version"] == packages["npm"]["version"] == _meta.VERSION
    assert packages["oci"]["identifier"] == f"{IMAGE}:{_meta.VERSION}"
    for kind, pkg in packages.items():
        assert pkg["transport"] == {"type": "stdio"}, kind
        assert [a["value"] for a in pkg["packageArguments"]] == ["mcp", "serve"], kind
    oci_args = [a["name"] for a in packages["oci"]["runtimeArguments"]]
    assert "-i" in oci_args, "a stdio server in Docker needs stdin attached"


def test_every_channel_carries_the_registry_ownership_marker() -> None:
    """The registry refuses a package that does not name the server it is listed under."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"mcp-name: {MCP_NAME}" in readme, "PyPI: the description must carry mcp-name"

    spec = importlib.util.spec_from_file_location(
        "build_npm_package", ROOT / "scripts" / "build_npm_package.py"
    )
    assert spec and spec.loader
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    assert builder.package_json(builder.read_meta())["mcpName"] == MCP_NAME, "npm: mcpName"

    runtime = (ROOT / "Dockerfile").read_text(encoding="utf-8").split(" AS runtime", 1)[1]
    assert f'io.modelcontextprotocol.server.name="{MCP_NAME}"' in runtime, "OCI: image label"


def test_release_workflow_publishes_the_listing_by_github_oidc() -> None:
    text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    job = _release_jobs()["mcp-registry"]
    # every package must exist before the registry validates it
    assert set(job["needs"]) == {"verify", "pypi", "npm", "docker"}
    for need in ("verify", "npm", "docker"):
        assert f"needs.{need}.result == 'success'" in job["if"]
    assert "needs.pypi.result == 'skipped'" in job["if"], "a dispatch re-run skips PyPI"
    # pre-releases are not listed; the env context is not available in a job-level if
    assert "!contains(github.ref_name, '-')" in job["if"], "pre-releases are not listed"
    assert "!contains(inputs.version, '-')" in job["if"]
    assert "env." not in job["if"]
    assert job["environment"] == "mcp-registry"
    assert job["permissions"] == {"contents": "read", "id-token": "write"}
    steps = "\n".join(str(s.get("run", "")) for s in job["steps"])
    assert "login github-oidc" in steps, "no registry token: GitHub OIDC proves the namespace"
    assert "sha256sum -c" in steps, "mcp-publisher is pinned by checksum"
    assert re.search(r'MCP_PUBLISHER_SHA256: [0-9a-f]{64}\n', text)
    assert "server.json" in steps and "v0.1/servers" in steps
    assert "already lists" in steps, "a listed version is skipped so re-runs succeed"
    assert "MCP_REGISTRY_TOKEN" not in text


def test_releasing_doc_covers_the_registry_setup() -> None:
    doc = (ROOT / "docs" / "releasing.md").read_text(encoding="utf-8")
    assert "mcp-registry" in doc and MCP_NAME in doc


def test_glama_listing_names_the_maintainer_and_has_a_square_thumbnail() -> None:
    """Glama reads glama.json to grant its maintainer the listing; its thumbnail must be square."""
    data = json.loads((ROOT / "glama.json").read_text(encoding="utf-8"))
    assert data["$schema"] == "https://glama.ai/mcp/schemas/server.json"
    owners = (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8").split()[1:]
    assert data["maintainers"] == [o.lstrip("@") for o in owners]
    png = (ROOT / "docs" / "assets" / "logo-512.png").read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) < 2_000_000, "Glama takes a PNG under 2 MB"
    width, height = int.from_bytes(png[16:20], "big"), int.from_bytes(png[20:24], "big")
    assert width == height >= 256
