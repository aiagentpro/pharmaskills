# SPDX-FileCopyrightText: 2026 The PharmaSkills Authors
# SPDX-License-Identifier: Apache-2.0
"""Model access for the standalone ``sdtm propose`` and ``sdtm repair`` commands.

This is the only module that talks to an LLM provider. It speaks plain HTTP (no vendor SDK),
reads keys from the environment and never sends study data anywhere except the configured
endpoint. When run as a skill, the agent itself plays this role and this module is not used.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from typing import Any, Protocol

import httpx

from pharmaskills._meta import USER_AGENT
from pharmaskills.config import ModelSettings


class ModelNotConfigured(RuntimeError):
    pass


class ModelError(RuntimeError):
    pass


class ModelClient(Protocol):
    name: str

    def complete(self, system: str, user: str) -> str: ...


class FakeModelClient:
    """Replays recorded responses; used by tests and offline demonstrations."""

    def __init__(self, responses: Sequence[str], name: str = "fake") -> None:
        self.name = name
        self._responses = list(responses)
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        if not self._responses:
            raise ModelError("fake model has no more recorded responses")
        return self._responses.pop(0)


_KEYS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


class HttpModelClient:
    def __init__(
        self,
        settings: ModelSettings,
        env: dict[str, str] | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings
        self.env = dict(os.environ if env is None else env)
        self.http = client or httpx.Client(
            timeout=settings.timeout_s, headers={"User-Agent": USER_AGENT}
        )
        self.name = f"{settings.provider}:{settings.name}"

    def _key(self) -> str:
        var = _KEYS.get(self.settings.provider)
        key = self.env.get(var or "", "")
        if var and not key:
            raise ModelNotConfigured(f"{var} is not set")
        return key

    def complete(self, system: str, user: str) -> str:
        s = self.settings
        if not s.provider or not s.name:
            raise ModelNotConfigured("set model.provider and model.name in pharmaskills.toml")
        try:
            if s.provider == "anthropic":
                r = self.http.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={"x-api-key": self._key(), "anthropic-version": "2023-06-01"},
                    json={
                        "model": s.name,
                        "max_tokens": 8000,
                        "system": system,
                        "messages": [{"role": "user", "content": user}],
                    },
                )
                r.raise_for_status()
                return "".join(
                    b.get("text", "")
                    for b in r.json().get("content", [])
                    if b.get("type") == "text"
                )
            if s.provider in ("openai", "openai-compatible"):
                base = (
                    "https://api.openai.com/v1"
                    if s.provider == "openai"
                    else s.endpoint.rstrip("/")
                )
                if not base:
                    raise ModelNotConfigured("model.endpoint is required for openai-compatible")
                headers = {}
                key = self._key() if s.provider == "openai" else self.env.get("OPENAI_API_KEY", "")
                if key:
                    headers["Authorization"] = f"Bearer {key}"
                r = self.http.post(
                    f"{base}/chat/completions",
                    headers=headers,
                    json={
                        "model": s.name,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                    },
                )
                r.raise_for_status()
                return str(r.json()["choices"][0]["message"]["content"])
            if s.provider == "gemini":
                r = self.http.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{s.name}:generateContent",
                    params={"key": self._key()},
                    json={
                        "systemInstruction": {"parts": [{"text": system}]},
                        "contents": [{"role": "user", "parts": [{"text": user}]}],
                    },
                )
                r.raise_for_status()
                parts = r.json()["candidates"][0]["content"]["parts"]
                return "".join(p.get("text", "") for p in parts)
        except httpx.HTTPError as exc:
            raise ModelError(f"model request failed: {exc}") from exc
        except (KeyError, IndexError, ValueError) as exc:
            raise ModelError(f"unexpected model response: {exc}") from exc
        raise ModelNotConfigured(f"unknown model provider {s.provider!r}")


def make_client(settings: ModelSettings, env: dict[str, Any] | None = None) -> HttpModelClient:
    if not settings.provider or not settings.name:
        raise ModelNotConfigured(
            "no model configured: set model.provider and model.name in pharmaskills.toml "
            "(or PHARMASKILLS_MODEL_PROVIDER / PHARMASKILLS_MODEL_NAME)"
        )
    return HttpModelClient(
        settings, env=None if env is None else {k: str(v) for k, v in env.items()}
    )
