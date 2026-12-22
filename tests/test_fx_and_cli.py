"""Unit tests for Bank of Canada FX service, CLI commands, and JS asset syntax."""

import shutil
import subprocess
from importlib import resources

import httpx
import pytest
from typer.testing import CliRunner

from cask_watch.config.settings import Settings
from cask_watch.main import app
from cask_watch.services.cache import PriceCache
from cask_watch.services.fx import refresh_exchange_rates


@pytest.mark.asyncio
async def test_refresh_exchange_rates_parses_latest_and_caches(tmp_path):
    payload = {
        "observations": [
            {
                "d": "2026-12-18",
                "FXCNYCAD": {"v": "0.2110"},
                "FXGBPCAD": {"v": "1.8200"},
                "FXEURCAD": {"v": "1.5200"},
                "FXUSDCAD": {"v": "1.4100"},
            },
            {
                "d": "2026-12-21",
                "FXCNYCAD": {"v": "0.2146"},
                "FXGBPCAD": {"v": "1.8395"},
                "FXEURCAD": {"v": "1.5405"},
                "FXUSDCAD": {"v": "1.4250"},
            },
        ]
    }
    calls = 0

    def _handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=payload)

    settings = Settings(cache_dir=tmp_path)
    with PriceCache(settings) as cache:
        async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as client:
            rates1 = await refresh_exchange_rates(settings, cache=cache, client=client)
            assert calls == 1
            assert rates1["cny"] == pytest.approx(0.2146)
            assert rates1["gbp"] == pytest.approx(1.8395)
            assert rates1["eur"] == pytest.approx(1.5405)
            assert settings.rate_eur_to_cad == pytest.approx(1.5405)

            # Second call reads 12h cache without hitting network
            settings2 = Settings(cache_dir=tmp_path)
            rates2 = await refresh_exchange_rates(settings2, cache=cache, client=client)
            assert calls == 1
            assert rates2["cny"] == pytest.approx(0.2146)
            assert settings2.rate_cny_to_cad == pytest.approx(0.2146)


@pytest.mark.asyncio
async def test_refresh_exchange_rates_falls_back_when_offline(tmp_path):
    def _fail_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    settings = Settings(
        cache_dir=tmp_path,
        rate_cny_to_cad=0.20,
        rate_gbp_to_cad=1.75,
        rate_eur_to_cad=1.50,
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(_fail_handler)) as client:
        rates = await refresh_exchange_rates(settings, cache=None, client=client)
    assert rates["cny"] == pytest.approx(0.20)
    assert rates["gbp"] == pytest.approx(1.75)
    assert rates["eur"] == pytest.approx(1.50)


def test_cli_list_and_cache_stats_commands(tmp_path, monkeypatch):
    monkeypatch.setenv("CASK_WATCH_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("CASK_WATCH_CACHE_TTL_SECONDS", "21600")
    runner = CliRunner()

    res_list = runner.invoke(app, ["list"])
    assert res_list.exit_code == 0
    assert "Tracked Whisky SKUs (90)" in res_list.output
    assert "12385" in res_list.output

    res_stats = runner.invoke(app, ["cache-stats"])
    assert res_stats.exit_code == 0
    assert "Fresh (<6h):" in res_stats.output

    res_bad = runner.invoke(app, ["discover", "--mode", "bogus"])
    assert res_bad.exit_code == 1
    assert "Invalid mode" in res_bad.output


def test_static_report_js_syntax_is_valid():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    js_path = resources.files("cask_watch.output.assets").joinpath("report.js")
    with resources.as_file(js_path) as path:
        proc = subprocess.run([node, "--check", str(path)], capture_output=True, text=True)
    assert proc.returncode == 0, f"report.js syntax error:\n{proc.stderr}"
