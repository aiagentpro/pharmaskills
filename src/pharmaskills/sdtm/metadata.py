# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""SDTMIG variable metadata loader (domain label, class, structure, keys, variables)."""

from __future__ import annotations

from functools import lru_cache
from importlib import resources
from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class VarMeta(BaseModel):
    name: str
    label: str
    type: str  # Char | Num
    core: str  # Req | Exp | Perm
    codelist: str = ""

    @property
    def is_num(self) -> bool:
        return self.type.lower() == "num"


class DomainMeta(BaseModel):
    name: str = ""
    label: str
    class_: str = Field(alias="class")
    structure: str = ""
    keys: list[str] = Field(default_factory=list)
    variables: list[VarMeta]

    model_config = {"populate_by_name": True}

    def var(self, name: str) -> VarMeta | None:
        return next((v for v in self.variables if v.name == name), None)

    def names(self) -> list[str]:
        return [v.name for v in self.variables]

    def required(self) -> list[str]:
        return [v.name for v in self.variables if v.core == "Req"]

    def expected(self) -> list[str]:
        return [v.name for v in self.variables if v.core == "Exp"]


class SdtmigMetadata(BaseModel):
    id: str
    version: str
    domains: dict[str, DomainMeta]

    def domain(self, name: str) -> DomainMeta | None:
        return self.domains.get(name)


def _path() -> Path:
    return Path(
        str(resources.files("pharmaskills.standards") / "data" / "cdisc" / "sdtmig-3.4.yaml")
    )


def load_metadata_file(path: Path | str) -> SdtmigMetadata:
    raw = yaml.safe_load(Path(path).read_text())
    meta = SdtmigMetadata.model_validate(raw)
    for name, dom in meta.domains.items():
        dom.name = name
    return meta


@lru_cache(maxsize=1)
def load_metadata() -> SdtmigMetadata:
    return load_metadata_file(_path())


def domain_prefix(domain: str) -> str:
    """Two-letter variable prefix for a domain (``AE`` for ``AE``)."""
    return domain[:2]
