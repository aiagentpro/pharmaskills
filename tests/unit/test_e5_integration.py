"""E5 integration additions: official-host command and shared domain policy."""

from __future__ import annotations

import json

from typer.testing import CliRunner

from pharmaskills.cli import app

runner = CliRunner()


def test_official_host_accepts_official_rejects_unofficial_and_paywalled() -> None:
    ok = runner.invoke(app, ["docs", "official-host", "https://www.ema.europa.eu/en/x", "--json"])
    assert ok.exit_code == 0 and json.loads(ok.stdout)["data"]["official"] is True
    bad = runner.invoke(app, ["docs", "official-host", "https://example.com/guidance", "--json"])
    assert bad.exit_code == 2 and json.loads(bad.stdout)["data"]["official"] is False
    http = runner.invoke(app, ["docs", "official-host", "http://www.fda.gov/x"])
    assert http.exit_code == 2  # plain http is never accepted
    pay = runner.invoke(app, ["docs", "official-host", "https://www.sciencedirect.com/x", "--json"])
    assert pay.exit_code == 2 and json.loads(pay.stdout)["data"]["paywalled"] is True
