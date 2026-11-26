# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Human equivalent dose and maximum recommended starting dose (FDA 2005 guidance).

Source: FDA, "Estimating the Maximum Safe Starting Dose in Initial Clinical Trials for
Therapeutics in Adult Healthy Volunteers" (July 2005), Tables 1 and 2.
HED (mg/kg) = animal NOAEL (mg/kg) x (animal Km / human Km), human Km = 37.
With a supplied animal weight: HED = NOAEL x (W_animal / W_human)^0.33.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pharmaskills.stats.samplesize import StatsInputError, check_positive

HUMAN_KM = 37.0
DEFAULT_HUMAN_WEIGHT_KG = 60.0
DEFAULT_SAFETY_FACTOR = 10.0
BSA_EXPONENT = 0.33

# species: (Km, reference body weight kg), FDA 2005 Table 1.
SPECIES_TABLE: dict[str, tuple[float, float]] = {
    "human": (37.0, 60.0),
    "mouse": (3.0, 0.02),
    "hamster": (5.0, 0.08),
    "rat": (6.0, 0.15),
    "ferret": (7.0, 0.30),
    "guinea pig": (8.0, 0.40),
    "rabbit": (12.0, 1.8),
    "dog": (20.0, 10.0),
    "primate": (12.0, 3.0),
    "monkey": (12.0, 3.0),
    "marmoset": (6.0, 0.35),
    "squirrel monkey": (7.0, 0.60),
    "baboon": (20.0, 12.0),
    "micro-pig": (27.0, 20.0),
    "minipig": (27.0, 40.0),
    "mini-pig": (27.0, 40.0),
}

MECHANISM_CLASSES = ("standard", "agonist", "immune-activating", "novel")
HIGH_RISK_MECHANISMS = {"agonist", "immune-activating", "novel"}


def normalize_species(name: str) -> str:
    key = name.strip().lower().replace("_", " ")
    if key in ("cynomolgus", "cynomolgus monkey", "rhesus", "rhesus monkey", "nhp"):
        return "monkey"
    if key in ("guinea-pig", "guineapig"):
        return "guinea pig"
    if key in ("minipig", "mini pig"):
        return "minipig"
    return key


@dataclass
class SpeciesHed:
    species: str
    noael_mg_per_kg: float
    km: float
    animal_weight_kg: float | None
    weight_source: str
    method: str
    hed_mg_per_kg: float

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)


def hed_from_noael(
    species: str,
    noael: float,
    animal_weight_kg: float | None = None,
    human_weight_kg: float = DEFAULT_HUMAN_WEIGHT_KG,
) -> SpeciesHed:
    """HED in mg/kg for one species (Km method, or weight^0.33 if a weight is supplied)."""
    sp = normalize_species(species)
    if sp == "human" or sp not in SPECIES_TABLE:
        raise StatsInputError(
            f"unknown animal species {species!r}; known: "
            + ", ".join(k for k in SPECIES_TABLE if k != "human")
        )
    check_positive("noael", noael)
    km, std_w = SPECIES_TABLE[sp]
    if animal_weight_kg is not None:
        check_positive("animal weight", animal_weight_kg)
        hed = noael * (animal_weight_kg / human_weight_kg) ** BSA_EXPONENT
        return SpeciesHed(sp, noael, km, animal_weight_kg, "supplied", "weight^0.33", hed)
    hed = noael * km / HUMAN_KM
    return SpeciesHed(sp, noael, km, std_w, "standard table", "Km", hed)


def mrsd(
    noaels: dict[str, float],
    animal_weights: dict[str, float] | None = None,
    safety_factor: float = DEFAULT_SAFETY_FACTOR,
    human_weight_kg: float = DEFAULT_HUMAN_WEIGHT_KG,
    relevant_species: list[str] | None = None,
    mechanism: str = "standard",
    mabel_dose_mg: float | None = None,
) -> dict[str, Any]:
    """Compute HED per species, pick the most sensitive, apply the safety factor.

    ``mabel_dose_mg`` is a total human dose in mg from a MABEL derivation (EMA 2017); when
    given, the lower of the NOAEL-based MRSD and MABEL dose is reported as recommended.
    """
    if not noaels:
        raise StatsInputError("at least one species NOAEL is required")
    check_positive("safety_factor", safety_factor)
    check_positive("human_weight_kg", human_weight_kg)
    if mechanism not in MECHANISM_CLASSES:
        raise StatsInputError(f"unknown mechanism {mechanism!r}; choose {MECHANISM_CLASSES}")
    if mabel_dose_mg is not None:
        check_positive("mabel_dose", mabel_dose_mg)
    weights = {normalize_species(k): v for k, v in (animal_weights or {}).items()}
    rows = [
        hed_from_noael(sp, v, weights.get(normalize_species(sp)), human_weight_kg)
        for sp, v in noaels.items()
    ]
    candidates = rows
    if relevant_species:
        rel = {normalize_species(s) for s in relevant_species}
        candidates = [r for r in rows if r.species in rel]
        if not candidates:
            raise StatsInputError("none of the relevant species has a NOAEL")
    chosen = min(candidates, key=lambda r: r.hed_mg_per_kg)
    mrsd_kg = chosen.hed_mg_per_kg / safety_factor
    mrsd_mg = mrsd_kg * human_weight_kg
    high_risk = mechanism in HIGH_RISK_MECHANISMS
    recommendation: dict[str, Any] = {
        "approach": "MABEL" if high_risk else "NOAEL",
        "reason": (
            f"{mechanism} mechanism: the EMA 2017 guideline on first-in-human trials "
            "(EMEA/CHMP/SWP/28367/07 Rev. 1) recommends a minimal anticipated biological effect "
            "level (MABEL) approach, because a NOAEL-based dose may not protect against "
            "pharmacology-driven effects at low exposure."
            if high_risk
            else "Conventional NOAEL-based approach (FDA 2005) applies; consider MABEL if the "
            "mechanism is an agonist, immune-activating or novel."
        ),
    }
    final_mg = mrsd_mg
    final_basis = "NOAEL-based MRSD"
    if mabel_dose_mg is not None:
        if mabel_dose_mg < mrsd_mg:
            final_mg, final_basis = mabel_dose_mg, "MABEL (lower than NOAEL-based MRSD)"
        else:
            final_basis = "NOAEL-based MRSD (lower than MABEL dose)"
    elif high_risk:
        final_basis = "NOAEL-based MRSD only: MABEL dose not supplied, derive it before use"
    return {
        "species": [r.to_dict() for r in rows],
        "most_sensitive_species": chosen.species,
        "hed_mg_per_kg": chosen.hed_mg_per_kg,
        "safety_factor": safety_factor,
        "mrsd_mg_per_kg": mrsd_kg,
        "human_weight_kg": human_weight_kg,
        "mrsd_mg": mrsd_mg,
        "mabel_dose_mg": mabel_dose_mg,
        "recommended_starting_dose_mg": final_mg,
        "recommended_basis": final_basis,
        "mechanism": mechanism,
        "recommendation": recommendation,
        "assumptions": [
            "Km method (FDA 2005 Table 1) for species without a supplied body weight.",
            f"Human Km {HUMAN_KM:g}; human weight {human_weight_kg:g} kg.",
            "Most sensitive species = lowest HED among the relevant species supplied.",
            "NOAEL must come from adequately designed GLP toxicology studies.",
            "Default safety factor 10; adjust for steep dose-response, severe toxicity, "
            "non-monitorable toxicity or novel mechanism (FDA 2005 section V.B).",
        ],
    }
