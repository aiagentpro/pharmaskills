# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Declarative ADaM spec (YAML) for the v1 derivations (ADSL and ADAE only)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator


class SpecError(ValueError):
    """The ADaM spec file is missing, unparsable or invalid."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ArmSpec(_Strict):
    """One planned or actual treatment arm keyed by its SDTM ARMCD."""

    trt: str
    n: int


class AgeBand(_Strict):
    """Inclusive age band; ``low`` or ``high`` may be null for open ends."""

    label: str
    n: int
    low: int | None = None
    high: int | None = None


class AeSpec(_Strict):
    followup_days: int = Field(default=30, ge=0)
    partial_start: Literal["conservative", "earliest", "latest"] = "conservative"
    partial_end: Literal["earliest", "latest"] = "latest"
    missing_start_is_emergent: bool = True
    severity: dict[str, int] = Field(
        default_factory=lambda: {"MILD": 1, "MODERATE": 2, "SEVERE": 3}
    )


class AdamSpec(_Strict):
    study: str = ""
    arms: dict[str, ArmSpec]
    not_randomised_armcds: list[str] = Field(
        default_factory=lambda: ["SCRNFAIL", "NOTASSGN", "NOTTRT"]
    )
    safety_min_dose: float = 0.0
    age_bands: list[AgeBand] = Field(default_factory=list)
    ae: AeSpec = Field(default_factory=AeSpec)

    @model_validator(mode="after")
    def _check(self) -> AdamSpec:
        if not self.arms:
            raise ValueError("arms must define at least one ARMCD")
        labels = [b.label for b in self.age_bands]
        if len(set(labels)) != len(labels):
            raise ValueError("age band labels must be unique")
        return self


def load_spec(path: Path | str) -> AdamSpec:
    p = Path(path)
    if not p.is_file():
        raise SpecError(f"spec file not found: {p}")
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise SpecError(f"cannot parse {p.name}: {exc}") from exc
    if not isinstance(raw, dict):
        raise SpecError(f"{p.name}: spec must be a mapping")
    try:
        return AdamSpec.model_validate(raw)
    except ValidationError as exc:
        first = exc.errors()[0]
        loc = ".".join(str(x) for x in first["loc"])
        raise SpecError(f"{p.name}: {loc}: {first['msg']}") from exc


def dump_spec(spec: AdamSpec) -> str:
    return yaml.safe_dump(spec.model_dump(mode="json"), sort_keys=True)
