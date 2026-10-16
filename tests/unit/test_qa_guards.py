"""E1.S2: dash check and licence guards."""

from __future__ import annotations

from pathlib import Path

from pharmaskills.qa import dashcheck, licenseguard
from pharmaskills.qa.dashcheck import EM_DASH, EN_DASH

PSK_HEADER = "# PSK-DICT synthetic dictionary, not MedDRA, not WHODrug\n"


def test_dash_scan_finds_em_and_en(tmp_path: Path) -> None:
    (tmp_path / "ok.md").write_text("plain - hyphen only\n", encoding="utf-8")
    (tmp_path / "bad.md").write_text(f"one {EM_DASH} two\nthree {EN_DASH} four\n", encoding="utf-8")
    hits = dashcheck.scan(tmp_path)
    assert [(h.path.name, h.line) for h in hits] == [("bad.md", 1), ("bad.md", 2)]


def test_dash_scan_skips_excluded_dirs_and_binaries(tmp_path: Path) -> None:
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "x.md").write_text(EM_DASH)
    (tmp_path / "_bmad").mkdir()
    (tmp_path / "_bmad" / "y.md").write_text(EM_DASH)
    (tmp_path / "img.png").write_bytes(b"\x89PNG" + EM_DASH.encode())
    assert dashcheck.scan(tmp_path) == []


def test_repo_itself_has_no_dashes(repo_root: Path) -> None:
    hits = dashcheck.scan(repo_root)
    assert hits == [], [(str(h.path), h.line) for h in hits[:10]]


def test_dictionary_without_header_is_flagged(tmp_path: Path) -> None:
    bad = tmp_path / "meddra_llt.csv"
    bad.write_text("llt_code,llt_name\n1,Headache\n")
    issues = licenseguard.scan_dictionaries(tmp_path)
    assert len(issues) == 1 and "PSK-DICT" in issues[0].message


def test_dictionary_with_psk_header_is_allowed(tmp_path: Path) -> None:
    ok = tmp_path / "psk_terms.csv"
    ok.write_text(PSK_HEADER + "pt_code,pt_name\n1,Synthetic headache\n")
    assert licenseguard.scan_dictionaries(tmp_path) == []


def test_header_token_heuristic_without_telltale_name(tmp_path: Path) -> None:
    sneaky = tmp_path / "terms.csv"
    sneaky.write_text("soc_code,pt_name,llt_code\n1,a,b\n")
    assert len(licenseguard.scan_dictionaries(tmp_path)) == 1


def test_ordinary_data_is_not_flagged(tmp_path: Path) -> None:
    (tmp_path / "dm.csv").write_text("USUBJID,AGE,SEX\nS1,40,M\n")
    assert licenseguard.scan_dictionaries(tmp_path) == []


def test_repo_has_no_unmarked_dictionary(repo_root: Path) -> None:
    assert licenseguard.scan_dictionaries(repo_root) == []


def test_license_allow_list() -> None:
    assert licenseguard.license_allowed("MIT License")
    assert licenseguard.license_allowed("BSD-3-Clause")
    assert licenseguard.license_allowed("Apache Software License")
    assert licenseguard.license_allowed("GNU Lesser General Public License v3 (LGPLv3)")
    assert not licenseguard.license_allowed("GNU General Public License v3 (GPLv3)")
    assert not licenseguard.license_allowed("")


def test_runtime_dependencies_pass_license_allow_list() -> None:
    issues = licenseguard.check_dependency_licenses(
        ["typer", "pydantic", "pyyaml", "polars", "python-docx", "lxml", "httpx", "jsonschema"]
    )
    # Distributions with no licence metadata are reported as unknown; real GPL would also show here.
    assert [
        i for i in issues if "gpl" in i.message.lower() and "lgpl" not in i.message.lower()
    ] == []


def test_license_short_keeps_first_line_only() -> None:
    long_text = "BSD 3-Clause License\n\nCopyright\n" + "GNU General Public License\n" * 50
    assert licenseguard._short(long_text) == "BSD 3-Clause License"
    assert licenseguard.license_allowed(licenseguard._short(long_text))


def test_license_file_fallback_for_unknown_metadata(tmp_path: Path) -> None:
    info = tmp_path / "fakepkg-1.0.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: fakepkg\nVersion: 1.0\nLicense: UNKNOWN\n"
    )
    (info / "LICENSE").write_text("MIT License\n\nCopyright (c) 2022\n")
    (info / "RECORD").write_text(
        "fakepkg-1.0.dist-info/LICENSE,,\nfakepkg-1.0.dist-info/METADATA,,\n"
    )
    from importlib import metadata

    dist = metadata.PathDistribution(info)
    assert licenseguard._license_of(dist) == "mit license"


def test_build_only_gpl_tools_are_never_imported_at_runtime(repo_root: Path) -> None:
    import ast

    for path in (repo_root / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            assert not any(n.split(".")[0].lower().startswith("pyinstaller") for n in names)


def test_yaml_and_markdown_mentioning_dictionaries_are_not_flagged(tmp_path: Path) -> None:
    (tmp_path / "004-meddra-refusal.yaml").write_text("id: x\n")
    (tmp_path / "meddra_notes.md").write_text("notes\n")
    assert licenseguard.scan_dictionaries(tmp_path) == []
