# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Mapping specification model (YAML) and the study configuration (``study.yaml``)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

OPS = (
    "direct",
    "constant",
    "concat",
    "ct_map",
    "iso8601",
    "study_day",
    "seq",
    "epoch",
    "lookup",
    "transpose",
    "unit_convert",
    "baseline_flag",
    "expr",
    "supp",
)

STATUSES = ("proposed", "approved", "auto_approved", "rejected")


class VarSpec(BaseModel):
    """One target variable: a DSL operation plus its parameters, confidence and rationale."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    op: str
    src: str | list[str] | None = None
    value: Any = None
    sep: str = ""
    # ct_map
    codelist: str | None = None
    values: dict[str, Any] | None = None
    ci: bool = True
    passthrough: bool = False
    # iso8601 and lookup date handling
    formats: list[str] | None = None
    # study_day, epoch, baseline_flag
    dtc: str | None = None
    result: str | None = None
    # seq
    by: list[str] | None = None
    sort: list[str] | None = None
    # lookup
    from_: str | None = Field(default=None, alias="from")
    on: str | dict[str, str] | None = None
    agg: str | None = None
    # unit_convert
    test: str | None = None
    unit: str | None = None
    output: str = "value"
    # supp
    qnam: str | None = None
    qlabel: str | None = None
    qorig: str = "CRF"
    qeval: str = ""
    # review metadata
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    rationale: str = ""
    status: str = "proposed"
    justification: str = ""

    def sources(self) -> list[str]:
        if self.src is None:
            return []
        return [self.src] if isinstance(self.src, str) else list(self.src)

    def to_yaml_dict(self) -> dict[str, Any]:
        data = self.model_dump(by_alias=True, exclude_none=True)
        defaults = {
            "sep": "",
            "ci": True,
            "passthrough": False,
            "output": "value",
            "qorig": "CRF",
            "qeval": "",
            "confidence": 1.0,
            "rationale": "",
            "status": "proposed",
            "justification": "",
        }
        return {
            k: v for k, v in data.items() if k == "op" or not (k in defaults and v == defaults[k])
        }


class JoinSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file: str
    on: str | dict[str, str]  # column present in both, or {left_col: right_col}


class TransposeSpec(BaseModel):
    """Wide to long: each listed column becomes one record with the given constant columns."""

    model_config = ConfigDict(extra="forbid")

    id: list[str]
    columns: dict[str, dict[str, Any]]
    value_column: str = "_VALUE"
    source_column_name: str = "_SOURCE_COLUMN"


class DomainSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    source: str
    joins: list[JoinSpec] = Field(default_factory=list)
    transpose: TransposeSpec | None = None
    row_filter: str | None = None
    distinct: list[str] | None = None
    variables: dict[str, VarSpec] = Field(default_factory=dict)
    supp: list[VarSpec] = Field(default_factory=list)
    omit: dict[str, str] = Field(default_factory=dict)  # expected variables not collected + reason
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    rationale: str = ""


class Spec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    spec_version: int = 1
    studyid: str
    sdtmig: str = "3.4"
    ct_version: str = ""
    domains: dict[str, DomainSpec] = Field(default_factory=dict)

    def all_rows(self) -> list[tuple[str, str, VarSpec]]:
        """(domain, variable or QNAM, spec) for every variable and supplemental qualifier."""
        rows: list[tuple[str, str, VarSpec]] = []
        for dname, dom in self.domains.items():
            rows.extend((dname, v, vs) for v, vs in dom.variables.items())
            rows.extend((dname, f"SUPP:{s.qnam}", s) for s in dom.supp)
        return rows


class Arm(BaseModel):
    armcd: str
    arm: str


class Visit(BaseModel):
    name: str
    visitnum: float
    day: int | None = None
    window_low: int | None = None
    window_high: int | None = None


class EpochDef(BaseModel):
    name: str
    start_day: int | None = None  # inclusive, relative to RFSTDTC (study day)
    end_day: int | None = None  # inclusive


class TrialSummaryItem(BaseModel):
    tsparmcd: str
    tsparm: str = ""
    tsval: str = ""
    tsvalcd: str = ""
    tsvcdref: str = ""
    tsvcdver: str = ""
    tsgrpid: str = ""


class StudyConfig(BaseModel):
    model_config = ConfigDict(extra="allow")

    studyid: str
    sponsor: str = ""
    title: str = ""
    phase: str = ""
    raw_dir: str = "raw"
    dictionaries: dict[str, str] = Field(default_factory=dict)  # name -> path (relative to study)
    arms: list[Arm] = Field(default_factory=list)
    visits: list[Visit] = Field(default_factory=list)
    epochs: list[EpochDef] = Field(default_factory=list)
    trial_summary: list[TrialSummaryItem] = Field(default_factory=list)
    reference_start_rule: str = "First study treatment start date (earliest exposure record)"
    timestamp: str = "2000-01-01T00:00:00"  # fixed creation time keeps outputs byte-identical


def load_spec(path: Path | str) -> Spec:
    return Spec.model_validate(yaml.safe_load(Path(path).read_text()))


def dump_spec(spec: Spec) -> str:
    domains: dict[str, Any] = {}
    for dname, dom in spec.domains.items():
        d: dict[str, Any] = {"source": dom.source}
        if dom.joins:
            d["joins"] = [j.model_dump() for j in dom.joins]
        if dom.transpose:
            d["transpose"] = dom.transpose.model_dump()
        if dom.row_filter:
            d["row_filter"] = dom.row_filter
        if dom.distinct:
            d["distinct"] = dom.distinct
        if dom.omit:
            d["omit"] = dom.omit
        if dom.confidence != 1.0:
            d["confidence"] = dom.confidence
        if dom.rationale:
            d["rationale"] = dom.rationale
        d["variables"] = {v: vs.to_yaml_dict() for v, vs in dom.variables.items()}
        if dom.supp:
            d["supp"] = [s.to_yaml_dict() for s in dom.supp]
        domains[dname] = d
    payload = {
        "spec_version": spec.spec_version,
        "studyid": spec.studyid,
        "sdtmig": spec.sdtmig,
        "ct_version": spec.ct_version,
        "domains": domains,
    }
    return yaml.safe_dump(payload, sort_keys=False, width=100, allow_unicode=True)


def save_spec(spec: Spec, path: Path | str) -> None:
    Path(path).write_text(dump_spec(spec))


def load_study(path: Path | str) -> StudyConfig:
    return StudyConfig.model_validate(yaml.safe_load(Path(path).read_text()))
