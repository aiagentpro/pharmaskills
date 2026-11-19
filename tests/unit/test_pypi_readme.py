"""The README on PyPI must not carry repository-relative images or links (D59)."""

from __future__ import annotations

import importlib.util
import re
import sys
import tomllib
from pathlib import Path
from types import ModuleType

from pharmaskills import _meta

ROOT = Path(__file__).resolve().parents[2]
RAW = "https://raw.githubusercontent.com/aiagentpro/pharmaskills"
BLOB = "https://github.com/aiagentpro/pharmaskills/blob"


def _load() -> ModuleType:
    path = ROOT / "scripts" / "pypi_readme.py"
    spec = importlib.util.spec_from_file_location("pypi_readme", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["pypi_readme"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_images_go_to_raw_and_links_to_blob_at_the_tag() -> None:
    mod = _load()
    text = (
        '<img alt="x" src="docs/assets/logo.svg"> <source srcset="docs/assets/dark.svg">\n'
        "[Benchmarks](docs/benchmarks.md) and [LICENSE](LICENSE) ![d](docs/a.png)\n"
        '<a href="LICENSE">l</a> [ex](examples/clinical/x) [up](./CHANGELOG.md)\n'
    )
    out = mod.absolutize(text, "v1.0.0")
    assert f'src="{RAW}/v1.0.0/docs/assets/logo.svg"' in out
    assert f'srcset="{RAW}/v1.0.0/docs/assets/dark.svg"' in out
    assert f"![d]({RAW}/v1.0.0/docs/a.png)" in out
    assert f"[Benchmarks]({BLOB}/v1.0.0/docs/benchmarks.md)" in out
    assert f'href="{BLOB}/v1.0.0/LICENSE"' in out
    assert f"[ex]({BLOB}/v1.0.0/examples/clinical/x)" in out
    assert f"[up]({BLOB}/v1.0.0/CHANGELOG.md)" in out


def test_absolute_urls_anchors_and_code_are_left_alone() -> None:
    mod = _load()
    text = (
        '[a](https://pypi.org/x) [b](#quickstart) [c](mailto:x@example.org) <a href="#x">y</a>\n'
        "```bash\nsee [not a link](docs/x.md)\n```\n"
    )
    assert mod.absolutize(text, "v1.0.0") == text


def test_the_real_readme_has_no_relative_reference_left() -> None:
    mod = _load()
    out = mod.absolutize((ROOT / "README.md").read_text(encoding="utf-8"), f"v{_meta.VERSION}")
    prose = re.sub(r"```.*?```", "", out, flags=re.S)
    rel = re.findall(r'(?:src|srcset|href)="(?!https?:|#|mailto:)([^"]+)"', prose)
    rel += re.findall(r"\]\((?!https?:|#|mailto:)([^)]+)\)", prose)
    assert rel == []
    assert f"{RAW}/v{_meta.VERSION}/docs/assets/demo-light.svg" in out


def test_pyproject_builds_the_readme_through_the_hook() -> None:
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "readme" in cfg["project"]["dynamic"] and "readme" not in cfg["project"]
    hook = cfg["tool"]["hatch"]["metadata"]["hooks"]["custom"]["path"]
    assert hook == "scripts/hatch_metadata.py"
    sdist = set(cfg["tool"]["hatch"]["build"]["targets"]["sdist"]["include"])
    assert {"src", "scripts/hatch_metadata.py", "scripts/pypi_readme.py"} <= sdist


def test_release_check_fails_on_a_relative_pypi_description() -> None:
    spec = importlib.util.spec_from_file_location("publish", ROOT / "scripts" / "publish.py")
    assert spec and spec.loader
    pub = importlib.util.module_from_spec(spec)
    sys.modules["publish"] = pub
    spec.loader.exec_module(pub)
    head = "Metadata-Version: 2.4\nName: pharmaskills\n\n"
    bad = head + '<img src="docs/assets/logo.svg"> [x](LICENSE)\n'
    good = head + f'<img src="{RAW}/v1/docs/a.svg"> [x]({BLOB}/v1/LICENSE) [y](#top)\n'
    assert pub.pypi_description_status(bad)[0] == "FAIL"
    assert "LICENSE" in pub.pypi_description_status(bad)[2]
    assert pub.pypi_description_status(good)[0] == "PASS"


def test_pypi_sidebar_links() -> None:
    urls = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["urls"]
    assert {"Homepage", "Documentation", "Source", "Changelog", "Issues"} <= set(urls)
    assert all(u.startswith("https://") for u in urls.values())
