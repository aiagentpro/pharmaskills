"""E2: spec validation, native conformance, CORE parsing, proposal, repair, init, models."""

from __future__ import annotations

import json
import stat
import sys
from pathlib import Path
from typing import Any

import httpx
import polars as pl
import pytest

from pharmaskills.config import ModelSettings, load_settings
from pharmaskills.ct import parse_package
from pharmaskills.sdtm import core, native_rules
from pharmaskills.sdtm.classify import classify_file
from pharmaskills.sdtm.engine import Dataset
from pharmaskills.sdtm.init import draft_study, write_study_yaml
from pharmaskills.sdtm.metadata import load_metadata
from pharmaskills.sdtm.models import (
    FakeModelClient,
    HttpModelClient,
    ModelError,
    ModelNotConfigured,
    make_client,
)
from pharmaskills.sdtm.pipeline import build_datasets, load_study_folder
from pharmaskills.sdtm.profile import detect_date_formats, profile_frame
from pharmaskills.sdtm.propose import propose_spec, skeleton_spec
from pharmaskills.sdtm.readers import RawReadError, load_raw_dir, read_raw_file
from pharmaskills.sdtm.repair import HeuristicRepairer, LLMRepairer, apply_changes, repair_loop
from pharmaskills.sdtm.spec import Spec, dump_spec, load_spec
from pharmaskills.sdtm.validate import validate_datasets
from pharmaskills.sdtm.validate_spec import raw_columns_of, validate_spec

ROOT = Path(__file__).resolve().parents[2]
PSK1 = ROOT / "synthetic" / "studies" / "PSK-001"
PSK2 = ROOT / "synthetic" / "studies" / "PSK-002"
CT_FILE = ROOT / "tests" / "fixtures" / "ct" / "sdtm_terminology_subset.txt"
CT = parse_package(CT_FILE, "fixture")
MD = load_metadata()


def folder(path: Path = PSK1) -> Any:
    return load_study_folder(path, spec_path=path / "gold" / "spec.yaml")


# ---------------------------------------------------------------- readers and profile
def test_read_raw_variants(tmp_path: Path) -> None:
    (tmp_path / "a.csv").write_text("# comment\nX, Y \n1, 2\n,3\n")
    df = read_raw_file(tmp_path / "a.csv")
    assert df.columns == ["X", "Y"] and df.row(1) == (None, "3")
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["A", "B"])
    ws.append([1, "x"])
    wb.save(tmp_path / "b.xlsx")
    assert read_raw_file(tmp_path / "b.xlsx").row(0) == ("1", "x")
    from pharmaskills.sdtm.xpt import write_xpt

    write_xpt(pl.DataFrame({"A": ["q"], "N": [2.0]}), tmp_path / "c.xpt", "C", "c", {})
    assert read_raw_file(tmp_path / "c.xpt").row(0) == ("q", "2.0")
    with pytest.raises(RawReadError):
        read_raw_file(tmp_path / "d.txt")
    with pytest.raises(RawReadError):
        load_raw_dir(tmp_path / "missing")
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(RawReadError):
        load_raw_dir(empty)
    assert set(load_raw_dir(tmp_path)) == {"a", "b", "c"}


def test_profile_detects_dates_partials_and_keys() -> None:
    f = folder()
    p = profile_frame("ae", f.raw["ae"])
    cols = {c["name"]: c for c in p["columns"]}
    assert cols["START_DATE"]["inferred_type"] == "date"
    fmts = cols["START_DATE"]["date_formats"]
    assert fmts["partial_dates"] > 0 and "%d-%b-%Y" in fmts["formats"]
    assert "SUBJ" in p["candidate_subject_keys"]
    assert len(cols["AE_VERBATIM"]["samples"]) <= 20
    d = detect_date_formats(["2025-01-02", "UN-MAR-2025", "nonsense"])
    assert d["unparsed"] == 1 and d["partial_dates"] == 1


def test_classify_files_by_name_and_columns() -> None:
    assert classify_file("ae", ["AE_VERBATIM", "SEV"]).domain == "AE"
    assert classify_file("consent", ["ICF_DT"]).domain == "AUX"
    assert classify_file("vitals", ["VISIT", "TESTCODE", "VALUE", "UOM"]).domain == "VS"
    assert classify_file("zzz", ["q"]).domain == "unmapped"


# ---------------------------------------------------------------- spec validation
def gold(path: Path = PSK1) -> Spec:
    return load_spec(path / "gold" / "spec.yaml")


def test_gold_specs_validate_cleanly() -> None:
    for path in (PSK1, PSK2):
        f = load_study_folder(path)
        rep = validate_spec(gold(path), raw_columns_of(f.raw), CT, MD)
        assert rep.ok, [i.to_dict() for i in rep.errors]


def _mutated(**edit: Any) -> Spec:
    data = json.loads(gold().model_dump_json(by_alias=True))
    for path, value in edit.items():
        cur = data
        keys = path.split("__")
        for k in keys[:-1]:
            cur = cur[k]
        if value is KeyError:
            cur.pop(keys[-1])
        else:
            cur[keys[-1]] = value
    return Spec.model_validate(data)


@pytest.mark.parametrize(
    ("edit", "code"),
    [
        ({"domains__AE__variables__AETERM": KeyError}, "S010"),
        ({"domains__AE__variables__AETERMX": {"op": "direct", "src": "AE_VERBATIM"}}, "S022"),
        ({"domains__AE__variables__AETERM": {"op": "direct", "src": "NO_SUCH"}}, "S026"),
        (
            {
                "domains__AE__variables__AESEV": {
                    "op": "ct_map",
                    "src": "SEV",
                    "codelist": "C99999",
                    "values": {"a": "b"},
                }
            },
            "S030",
        ),
        (
            {
                "domains__AE__variables__AESEV": {
                    "op": "ct_map",
                    "src": "SEV",
                    "codelist": "C66769",
                    "values": {"a": "MILDISH"},
                }
            },
            "S031",
        ),
        ({"domains__AE__variables__AESTDY": {"op": "expr", "value": "__import__('os')"}}, "S024"),
        ({"domains__AE__variables__AESTDY": {"op": "expr", "value": "NOPE + 1"}}, "S025"),
        ({"domains__AE__variables__AESTDY": {"op": "direct"}}, "S023"),
        ({"domains__AE__variables__AESTDY": {"op": "lookup", "from": "zzz.A", "on": "X"}}, "S029"),
        ({"domains__AE__variables__AESTDY": {"op": "study_day", "dtc": "NOPE"}}, "S027"),
        ({"domains__AE__source": "missing_file"}, "S002"),
    ],
)
def test_spec_validator_rules(edit: dict[str, Any], code: str) -> None:
    spec = _mutated(**edit)
    rep = validate_spec(spec, raw_columns_of(folder().raw), CT, MD)
    assert code in {i.code for i in rep.issues}, [i.to_dict() for i in rep.issues]


def test_expected_variable_needs_mapping_or_justification() -> None:
    spec = _mutated(domains__DM__omit={})
    rep = validate_spec(spec, raw_columns_of(folder().raw), CT, MD)
    assert {i.variable for i in rep.issues if i.code == "S011"} >= {"DTHFL", "DTHDTC"}


def test_spec_yaml_round_trip(tmp_path: Path) -> None:
    spec = gold()
    p = tmp_path / "s.yaml"
    p.write_text(dump_spec(spec))
    again = load_spec(p)
    assert again.domains.keys() == spec.domains.keys()
    assert dump_spec(again) == dump_spec(spec)


# ---------------------------------------------------------------- native conformance
def build_gold(path: Path = PSK1) -> dict[str, Dataset]:
    return build_datasets(folder(path), CT).datasets


def test_native_clean_on_gold_build() -> None:
    f = folder()
    justified = {d: dict(s.omit) for d, s in gold().domains.items() if s.omit}
    rep = native_rules.validate_native(build_gold(), CT, MD, justified)
    assert rep.passed and rep.errors == 0 and rep.engine == "pharmaskills-native"
    assert not [i for i in rep.issues if i.severity == "error"]
    assert f.study.studyid == "PSK-001"


def _corrupt(ds: dict[str, Dataset], domain: str, **cols: list[Any]) -> dict[str, Dataset]:
    out = dict(ds)
    d = out[domain]
    df = d.df.with_columns(*[pl.Series(k, v) for k, v in cols.items()])
    out[domain] = Dataset(d.name, d.label, df, d.meta, d.domain, d.supp, d.lineage)
    return out


def test_native_detects_injected_defects() -> None:
    ds = build_gold()
    ae = ds["AE"].df
    n = ae.height
    cases = {
        "PSK-0003": _corrupt(ds, "AE", AETERM=[None] * n),
        "PSK-0005": _corrupt(ds, "AE", AESEV=["MEDIUM"] * n),
        "PSK-0006": _corrupt(ds, "AE", DOMAIN=["XX"] * n),
        "PSK-0007": _corrupt(ds, "AE", USUBJID=["NOT-IN-DM"] * n),
        "PSK-0008": _corrupt(ds, "AE", AESEQ=[1] * n),
        "PSK-0009": _corrupt(ds, "AE", AESTDTC=["12-JAN-2025"] * n),
        "PSK-0014": _corrupt(ds, "AE", AETERM=["café"] * n),
        "PSK-0019": _corrupt(ds, "AE", AETERM=["x" * 201] * n),
        "PSK-0017": _corrupt(ds, "AE", AETERM=[1.0] * n),
    }
    for rule, data in cases.items():
        rep = native_rules.validate_native(data, CT, MD)
        assert rule in {i.rule for i in rep.issues}, rule
    # missing required variable and non-standard variable
    dropped = dict(ds)
    dropped["AE"] = Dataset("AE", "x", ds["AE"].df.drop("AETERM"), ds["AE"].meta, "AE")
    assert "PSK-0001" in {i.rule for i in native_rules.validate_native(dropped, CT, MD).issues}
    extra = _corrupt(ds, "AE", BOGUS=["x"] * n)
    assert "PSK-0004" in {i.rule for i in native_rules.validate_native(extra, CT, MD).issues}


def test_native_study_day_dates_and_supp_checks() -> None:
    ds = build_gold()
    n = ds["AE"].df.height
    wrong_dy = _corrupt(ds, "AE", AESTDY=[999] * n)
    assert "PSK-0012" in {i.rule for i in native_rules.validate_native(wrong_dy, CT, MD).issues}
    swapped = _corrupt(ds, "AE", AESTDTC=["2025-06-01"] * n, AEENDTC=["2025-01-01"] * n)
    assert "PSK-0011" in {i.rule for i in native_rules.validate_native(swapped, CT, MD).issues}
    supp = ds["SUPPAE"]
    bad = Dataset(
        "SUPPAE",
        supp.label,
        supp.df.with_columns(pl.lit("TOOLONGQNAM").alias("QNAM"), pl.lit("999").alias("IDVARVAL")),
        supp.meta,
        "AE",
        supp=True,
    )
    out = dict(ds)
    out["SUPPAE"] = bad
    rules = {i.rule for i in native_rules.validate_native(out, CT, MD).issues}
    assert "PSK-0015" in rules


def test_native_duplicate_dm_and_missing_units() -> None:
    ds = build_gold()
    dm = ds["DM"]
    dup = Dataset("DM", dm.label, pl.concat([dm.df, dm.df.head(1)]), dm.meta, "DM")
    out = dict(ds)
    out["DM"] = dup
    assert "PSK-0020" in {i.rule for i in native_rules.validate_native(out, CT, MD).issues}
    vs = ds["VS"]
    nounit = _corrupt(ds, "VS", VSSTRESU=[None] * vs.df.height)
    assert "PSK-0018" in {i.rule for i in native_rules.validate_native(nounit, CT, MD).issues}


# ---------------------------------------------------------------- CORE
CORE_REPORT = {
    "Conformance_Details": {
        "CORE_Engine_Version": "0.9.1",
        "Standard": "SDTMIG",
        "Version": "3-4",
        "CT_Version": "sdtmct-2025-09-26",
    },
    "Issue_Summary": [
        {
            "dataset": "ae.xpt",
            "core_id": "CORE-000123",
            "message": "AESEV invalid",
            "issues": 3,
            "severity": "Error",
        },
        {"dataset": "dm.xpt", "core_id": "CORE-000456", "message": "AGE missing", "issues": 1},
        {
            "dataset": "vs.xpt",
            "core_id": "CORE-000789",
            "message": "info",
            "issues": 2,
            "severity": "Warning",
        },
    ],
    "Rules_Report": [
        {"core_id": "CORE-000123", "status": "ISSUE REPORTED"},
        {"core_id": "CORE-000999", "status": "SKIPPED"},
        {"core_id": "CORE-001000", "status": "EXECUTION ERROR"},
    ],
}


def test_core_report_parser(tmp_path: Path) -> None:
    p = tmp_path / "r.json"
    p.write_text(json.dumps(CORE_REPORT))
    rep = core.parse_core_report(p)
    assert rep.engine == "cdisc-core" and rep.engine_version == "0.9.1"
    assert rep.errors == 4 and rep.warnings == 2 and not rep.passed
    assert {i.domain for i in rep.issues} == {"AE", "DM", "VS"}
    assert any("skipped" in n for n in rep.notes) and any(
        "execution errors" in n for n in rep.notes
    )


def _fake_core(tmp_path: Path, report: dict[str, Any] | None) -> str:
    script = tmp_path / "fakecore"
    body = "#!/bin/sh\n"
    if report is not None:
        body += 'out=""; while [ $# -gt 0 ]; do [ "$1" = "-o" ] && out="$2"; shift; done\n'
        body += f"cat > \"$out.json\" <<'EOF'\n{json.dumps(report)}\nEOF\n"
    script.write_text(body)
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


@pytest.mark.skipif(sys.platform == "win32", reason="fake executable is a POSIX shell script")
def test_core_executable_runner_and_fallback(tmp_path: Path) -> None:
    ds = build_gold()
    exe = _fake_core(tmp_path, CORE_REPORT)
    s = load_settings(env={}, overrides={"core": {"executable": exe}})
    rep = validate_datasets(ds, s, CT, tmp_path, "auto", tmp_path / "w", MD)
    assert rep.engine == "cdisc-core" and rep.errors == 4
    with pytest.raises(core.CoreUnavailable):
        core.run_core(load_settings(env={}).core, tmp_path)
    quiet_dir = tmp_path / "quiet"
    quiet_dir.mkdir()
    silent = load_settings(env={}, overrides={"core": {"executable": _fake_core(quiet_dir, None)}})
    fb = validate_datasets(ds, silent, CT, tmp_path, "auto", tmp_path / "w3", MD)
    assert fb.engine == "pharmaskills-native" and any("CORE did not run" in n for n in fb.notes)
    none = load_settings(env={})
    with pytest.raises(core.CoreUnavailable):
        validate_datasets(ds, none, CT, tmp_path, "core", None, MD)
    plain = validate_datasets(ds, none, CT, None, "auto", None, MD)
    assert plain.engine == "pharmaskills-native" and any(
        "not by CDISC CORE" in n for n in plain.notes
    )


# ---------------------------------------------------------------- proposal
def test_skeleton_is_valid_enough_and_classifies_both_layouts() -> None:
    for path in (PSK1, PSK2):
        f = load_study_folder(path)
        spec, cls = skeleton_spec(f.study, f.raw, CT, MD)
        assert set(spec.domains) == {"DM", "AE", "CM", "VS", "LB", "EX"}
        assert {c.domain for c in cls.values()} >= {"DM", "AE", "CM", "VS", "LB", "EX", "AUX"}
        ae = spec.domains["AE"].variables
        assert ae["AETERM"].op == "direct" and ae["AESTDTC"].op == "iso8601"
        assert ae["AESEQ"].op == "seq" and ae["AESEV"].op == "ct_map"
        assert all(
            0 < v.confidence <= 1 for d in spec.domains.values() for v in d.variables.values()
        )


def test_propose_with_recorded_model_response_and_retry() -> None:
    f = load_study_folder(PSK1)
    good = f"```yaml\n{dump_spec(gold())}\n```"
    client = FakeModelClient(["no yaml here: [", good])
    res = propose_spec(f.study, f.raw, CT, client, MD)
    assert res.attempts == 2 and res.report.ok
    assert any("refined" in n for n in res.notes)
    # the second prompt carries the validator feedback from the first attempt
    assert "not a valid spec" in client.calls[1][1]
    assert "DETERMINISTIC SKELETON" in client.calls[0][1] and "direct" in client.calls[0][1]
    # a model that never produces a valid spec leaves the skeleton in place
    bad = FakeModelClient(["nope", "still nope"])
    kept = propose_spec(f.study, f.raw, CT, bad, MD)
    assert any("kept skeleton" in n for n in kept.notes)
    none = propose_spec(f.study, f.raw, CT, None, MD)
    assert any("no model configured" in n for n in none.notes)


# ---------------------------------------------------------------- repair
def _spec_with_bad_map() -> Spec:
    return _mutated(
        domains__AE__variables__AESEV={
            "op": "ct_map",
            "src": "SEV",
            "codelist": "C66769",
            "values": {"Mild": "MILD", "Severe": "SEVERE"},  # "Mod" has no mapping
        }
    )


def _evaluator(f: Any) -> Any:
    def evaluate(s: Spec) -> tuple[list[dict[str, Any]], int]:
        res = build_datasets(f, CT, s, MD)
        issues = [
            {
                "rule": i.code,
                "domain": i.domain,
                "variable": i.variable,
                "severity": i.severity,
                "count": i.count,
                "message": i.message,
            }
            for i in res.issues
        ]
        return issues, sum(i["count"] for i in issues if i["severity"] == "error")

    return evaluate


def test_repair_loop_fixes_ct_issue_by_changing_spec_only() -> None:
    f = folder()
    start = _spec_with_bad_map()
    assert _evaluator(f)(start)[1] > 0
    before = dump_spec(start)
    out = repair_loop(
        start,
        _evaluator(f),
        HeuristicRepairer(CT),
        lambda s: validate_spec(s, raw_columns_of(f.raw), CT, MD),
        5,
    )
    assert out.converged and out.stopped_reason == "converged"
    assert out.iterations[0].verdict == "accepted"
    assert dump_spec(start) == before  # input spec never mutated
    fixed = out.spec.domains["AE"].variables["AESEV"].values or {}
    assert fixed["Mod"] == "MODERATE"
    changed_domains = {c["domain"] for it in out.iterations for c in it.changes}
    assert changed_domains == {"AE"}


def test_repair_circuit_breaker_and_no_proposals_and_validator_rejection() -> None:
    f = folder()
    start = _spec_with_bad_map()
    check = lambda s: validate_spec(s, raw_columns_of(f.raw), CT, MD)  # noqa: E731

    class Useless:
        name = "useless"

        def propose(self, spec: Spec, issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
            v = spec.domains["AE"].variables["AESEV"].model_dump(by_alias=True, exclude_none=True)
            return [{"domain": "AE", "variable": "AESEV", "action": "set", "mapping": v}]

    out = repair_loop(start, _evaluator(f), Useless(), check, 5)
    assert (
        not out.converged and "circuit breaker" in out.stopped_reason and len(out.iterations) == 1
    )
    empty = repair_loop(start, _evaluator(f), HeuristicRepairer(None), check, 5)
    assert empty.stopped_reason == "no further proposals"

    class Breaks:
        name = "breaks"

        def propose(self, spec: Spec, issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
            return [
                {
                    "domain": "AE",
                    "variable": "AETERM",
                    "action": "set",
                    "mapping": {"op": "direct", "src": "DOES_NOT_EXIST"},
                }
            ]

    rej = repair_loop(start, _evaluator(f), Breaks(), check, 5)
    assert rej.stopped_reason == "validator rejected the proposal"
    assert rej.spec.domains["AE"].variables["AETERM"].src == "AE_VERBATIM"
    zero = repair_loop(gold(), _evaluator(f), HeuristicRepairer(CT), check, 5)
    assert zero.converged and zero.iterations == []
    capped = repair_loop(start, _evaluator(f), Useless(), check, 0)
    assert "maximum iterations" in capped.stopped_reason


def test_apply_changes_handles_supp_remove_and_bad_input() -> None:
    spec = gold()
    new, rej = apply_changes(
        spec,
        [
            {"domain": "AE", "variable": "SUPP:AEOTHSP", "action": "remove"},
            {
                "domain": "AE",
                "variable": "AEDTC",
                "action": "set",
                "mapping": {"op": "iso8601", "src": ["START_DATE"], "formats": ["%Y-%m-%d"]},
            },
            {"domain": "ZZ", "variable": "X", "action": "set", "mapping": {}},
            {"domain": "AE", "variable": "AEX", "action": "set", "mapping": {"nonsense": 1}},
        ],
    )
    assert new.domains["AE"].supp == [] and "AEDTC" in new.domains["AE"].variables
    assert len(rej) == 2 and len(spec.domains["AE"].supp) == 1


def test_llm_repairer_parses_changes() -> None:
    spec = _spec_with_bad_map()
    reply = (
        "```yaml\nchanges:\n  - domain: AE\n    variable: AESEV\n    action: set\n"
        "    mapping: {op: ct_map, src: SEV, codelist: C66769, values: {Mod: MODERATE}}\n```"
    )
    client = FakeModelClient([reply])
    changes = LLMRepairer(client, CT).propose(
        spec,
        [
            {
                "rule": "B001",
                "domain": "AE",
                "variable": "AESEV",
                "severity": "error",
                "count": 1,
                "message": "value 'Mod'",
            }
        ],
    )
    assert changes[0]["variable"] == "AESEV"
    assert "CURRENT SPEC" in client.calls[0][1] and "Mild" in client.calls[0][1]


# ---------------------------------------------------------------- init and models
def test_init_reads_protocol_tables(tmp_path: Path) -> None:
    root = tmp_path / "study"
    (root / "raw").mkdir(parents=True)
    (root / "raw" / "rand.csv").write_text("SUBJ,ARM_NAME\n1,Placebo\n2,Drug\n")
    data, confirm = draft_study(root, PSK1 / "protocol.docx")
    assert data["studyid"] == "PSK-001"
    assert [a["armcd"] for a in data["arms"]] == ["PBO", "ACT"]
    assert len(data["trial_summary"]) == 16 and len(data["epochs"]) == 3
    assert data["visits"][0]["name"] == "SCREENING"
    path = write_study_yaml(root, data)
    assert path.is_file()
    data2, confirm2 = draft_study(root, None, "X-1")
    assert data2["studyid"] == "X-1" and data2["arms"][0]["arm"] == "Drug"
    assert any("no protocol" in c for c in confirm2)
    assert confirm


def test_model_client_providers_with_mock_transport() -> None:
    seen: dict[str, Any] = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"] = str(req.url)
        seen["auth"] = dict(req.headers)
        if "anthropic" in str(req.url):
            return httpx.Response(200, json={"content": [{"type": "text", "text": "hi"}]})
        if "generativelanguage" in str(req.url):
            return httpx.Response(
                200, json={"candidates": [{"content": {"parts": [{"text": "hi"}]}}]}
            )
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}]})

    http = httpx.Client(transport=httpx.MockTransport(handler))
    env = {"ANTHROPIC_API_KEY": "k", "OPENAI_API_KEY": "k", "GEMINI_API_KEY": "k"}
    for provider, expect in [
        ("anthropic", "x-api-key"),
        ("openai", "authorization"),
        ("gemini", ""),
    ]:
        c = HttpModelClient(ModelSettings(provider=provider, name="m"), env, http)
        assert c.complete("s", "u") == "hi"
        if expect:
            assert expect in seen["auth"]
    local = HttpModelClient(
        ModelSettings(provider="openai-compatible", name="m", endpoint="http://localhost:1/v1"),
        {},
        http,
    )
    assert local.complete("s", "u") == "hi" and seen["url"].startswith("http://localhost:1/v1")
    with pytest.raises(ModelNotConfigured):
        HttpModelClient(ModelSettings(provider="anthropic", name="m"), {}, http).complete("s", "u")
    with pytest.raises(ModelNotConfigured):
        HttpModelClient(ModelSettings(provider="mystery", name="m"), {}, http).complete("s", "u")
    err = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    with pytest.raises(ModelError):
        HttpModelClient(
            ModelSettings(provider="openai", name="m"), {"OPENAI_API_KEY": "k"}, err
        ).complete("s", "u")
    with pytest.raises(ModelNotConfigured):
        make_client(ModelSettings())
    fake = FakeModelClient([])
    with pytest.raises(ModelError):
        fake.complete("s", "u")


def test_llm_sdk_imports_only_in_models_module() -> None:
    import ast

    banned = {"anthropic", "openai", "google", "cohere", "mistralai"}
    for path in (ROOT / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            assert not {n.split(".")[0] for n in names} & banned, path
