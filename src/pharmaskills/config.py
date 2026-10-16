# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Configuration loading: defaults < pharmaskills.toml < environment < explicit overrides."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from pharmaskills._meta import NAME

CONFIG_FILENAME = f"{NAME}.toml"
ENV_PREFIX = "PHARMASKILLS_"


class ModelSettings(BaseModel):
    """Standalone model access for ``sdtm propose`` and ``sdtm repair`` only."""

    provider: str = ""  # anthropic | openai | gemini | openai-compatible
    name: str = ""
    endpoint: str = ""
    timeout_s: float = 120.0


class NetworkSettings(BaseModel):
    timeout_s: float = 20.0
    retries: int = 3
    backoff_s: float = 0.5
    cache_ttl_hours: int = 24
    ncbi_tool: str = NAME
    ncbi_email: str = ""
    ncbi_api_key: str = ""
    openfda_api_key: str = ""
    cdisc_library_api_key: str = ""


class DictionarySettings(BaseModel):
    """User-supplied licensed dictionaries. Never bundled."""

    meddra_path: str = ""
    whodrug_path: str = ""


class SdtmSettings(BaseModel):
    ct_version: str = ""  # empty means latest at sync time, then pinned per study
    review_threshold: float = Field(default=0.8, ge=0.0, le=1.0)
    repair_max_iter: int = Field(default=5, ge=0, le=50)
    sdtmig_version: str = "3.4"


class CoreSettings(BaseModel):
    """CDISC CORE conformance engine. The PyPI library ships no rules or cache, so a CORE
    executable (release binary or `python core.py`) is configured here."""

    executable: str = ""
    standard: str = "sdtmig"
    version: str = "3-4"
    timeout_s: float = 1800.0


class EvalSettings(BaseModel):
    cost_cap_usd: float = 25.0
    reference_model: str = ""
    judge_model: str = ""


class Settings(BaseModel):
    cache_dir: str = ""
    model: ModelSettings = ModelSettings()
    network: NetworkSettings = NetworkSettings()
    dictionaries: DictionarySettings = DictionarySettings()
    sdtm: SdtmSettings = SdtmSettings()
    core: CoreSettings = CoreSettings()
    eval: EvalSettings = EvalSettings()

    def resolved_cache_dir(self) -> Path:
        base = self.cache_dir or str(Path.home() / ".cache" / NAME)
        return Path(base).expanduser()


# (environment variable, dotted settings path, caster)
_ENV_MAP: list[tuple[str, str, type]] = [
    ("PHARMASKILLS_CACHE_DIR", "cache_dir", str),
    ("PHARMASKILLS_MODEL_PROVIDER", "model.provider", str),
    ("PHARMASKILLS_MODEL_NAME", "model.name", str),
    ("PHARMASKILLS_MODEL_ENDPOINT", "model.endpoint", str),
    ("NCBI_API_KEY", "network.ncbi_api_key", str),
    ("PHARMASKILLS_NCBI_TOOL", "network.ncbi_tool", str),
    ("PHARMASKILLS_NCBI_EMAIL", "network.ncbi_email", str),
    ("OPENFDA_API_KEY", "network.openfda_api_key", str),
    ("CDISC_LIBRARY_API_KEY", "network.cdisc_library_api_key", str),
    ("PHARMASKILLS_MEDDRA_PATH", "dictionaries.meddra_path", str),
    ("PHARMASKILLS_WHODRUG_PATH", "dictionaries.whodrug_path", str),
    ("PHARMASKILLS_CT_VERSION", "sdtm.ct_version", str),
    ("PHARMASKILLS_REVIEW_THRESHOLD", "sdtm.review_threshold", float),
    ("PHARMASKILLS_REPAIR_MAX_ITER", "sdtm.repair_max_iter", int),
    ("PHARMASKILLS_CORE_PATH", "core.executable", str),
    ("PHARMASKILLS_EVAL_COST_CAP_USD", "eval.cost_cap_usd", float),
]

# Env vars the code reads that are NOT settings paths (kept for the .env.example test).
EXTRA_ENV_VARS = ["ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"]


def env_var_names() -> list[str]:
    """Every environment variable the package reads."""
    return sorted({e for e, _, _ in _ENV_MAP} | set(EXTRA_ENV_VARS))


def _set_path(data: dict[str, Any], dotted: str, value: Any) -> None:
    cur = data
    parts = dotted.split(".")
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


def _deep_merge(base: dict[str, Any], extra: Mapping[str, Any]) -> dict[str, Any]:
    for key, value in extra.items():
        if isinstance(value, Mapping) and isinstance(base.get(key), dict):
            _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def find_config_file(start: Path | None = None) -> Path | None:
    """Look for pharmaskills.toml in ``start`` and its parents, then in the user config dir."""
    here = (start or Path.cwd()).resolve()
    for folder in [here, *here.parents]:
        candidate = folder / CONFIG_FILENAME
        if candidate.is_file():
            return candidate
    user = Path.home() / ".config" / NAME / CONFIG_FILENAME
    return user if user.is_file() else None


def load_settings(
    path: Path | None = None,
    env: Mapping[str, str] | None = None,
    overrides: Mapping[str, Any] | None = None,
    search_from: Path | None = None,
) -> Settings:
    """Build settings. Precedence: defaults < toml < env < overrides."""
    data: dict[str, Any] = {}
    cfg = path if path is not None else find_config_file(search_from)
    if cfg is not None:
        with cfg.open("rb") as fh:
            _deep_merge(data, tomllib.load(fh))
    environ = os.environ if env is None else env
    for var, dotted, caster in _ENV_MAP:
        raw = environ.get(var)
        if raw is None or raw == "":
            continue
        _set_path(data, dotted, caster(raw))
    if overrides:
        _deep_merge(data, overrides)
    return Settings.model_validate(data)
