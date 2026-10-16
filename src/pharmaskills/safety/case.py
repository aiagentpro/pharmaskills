# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Pydantic model of an individual case safety report (``case.json``).

Missing information is represented explicitly as ``None`` or an empty list and is never
invented. Dates are ISO 8601 partial dates (``YYYY``, ``YYYY-MM``, ``YYYY-MM-DD``) with an
optional time (``THH:MM[:SS]``).
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

_ISO_PARTIAL = re.compile(
    r"^\d{4}(-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01])(T([01]\d|2[0-3]):[0-5]\d(:[0-5]\d)?)?)?)?$"
)


def _check_date(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    if not _ISO_PARTIAL.match(value):
        raise ValueError(f"not an ISO partial date: {value!r}")
    return value


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Reporter(_Base):
    name: str | None = None
    initials: str | None = None
    qualification: str | None = None
    country: str | None = None  # ISO 3166-1 alpha-2
    contactable: bool | None = None


class Patient(_Base):
    initials: str | None = None
    age: float | None = None
    age_unit: Literal["year", "month", "week", "day", "hour"] | None = None
    year_of_birth: int | None = None
    sex: Literal["male", "female", "unknown"] | None = None
    weight_kg: float | None = None


class Product(_Base):
    name: str | None = None
    role: Literal["suspect", "concomitant", "interacting"] = "suspect"
    dose: str | None = None
    route: str | None = None
    start: str | None = None
    stop: str | None = None
    indication: str | None = None
    batch: str | None = None

    @field_validator("start", "stop")
    @classmethod
    def check_dates(cls, v: str | None) -> str | None:
        return _check_date(v)


class Event(_Base):
    verbatim: str | None = None
    onset: str | None = None
    end: str | None = None
    outcome: (
        Literal[
            "recovered",
            "recovering",
            "not_recovered",
            "recovered_with_sequelae",
            "fatal",
            "unknown",
        ]
        | None
    ) = None
    death: bool = False
    life_threatening: bool = False
    hospitalisation: bool = False
    disability: bool = False
    congenital_anomaly: bool = False
    other_medically_important: bool = False
    causality_reported: str | None = None

    @field_validator("onset", "end")
    @classmethod
    def check_dates(cls, v: str | None) -> str | None:
        return _check_date(v)


class LabTest(_Base):
    name: str
    date: str | None = None
    result: str | None = None
    unit: str | None = None

    @field_validator("date")
    @classmethod
    def check_dates(cls, v: str | None) -> str | None:
        return _check_date(v)


class Source(_Base):
    type: Literal["email", "call_note", "literature", "other"] = "other"
    citation: str | None = None


class Dates(_Base):
    receipt_date: str | None = None
    first_received: str | None = None

    @field_validator("receipt_date", "first_received")
    @classmethod
    def check_dates(cls, v: str | None) -> str | None:
        return _check_date(v)


class ExpectednessInputs(_Base):
    label_text: str | None = None
    listed_reactions: list[str] = []


class Study(_Base):
    name: str | None = None
    registration_number: str | None = None


class Case(_Base):
    case_id: str | None = None
    reporter: Reporter = Reporter()
    patient: Patient = Patient()
    products: list[Product] = []
    events: list[Event] = []
    tests: list[LabTest] = []
    narrative: str | None = None
    source: Source = Source()
    dates: Dates = Dates()
    expectedness: ExpectednessInputs = ExpectednessInputs()
    study: Study | None = None


def blank(value: str | None) -> bool:
    """True when a text field carries no information."""
    return value is None or not value.strip()
