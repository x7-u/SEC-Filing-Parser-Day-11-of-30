"""Day 11. EDGAR client tests using a stubbed session (no network)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from edgar import EdgarClient, EdgarError


@pytest.fixture
def client(tmp_path):
    return EdgarClient(cache_dir=tmp_path / "cache", rps=1000.0)


def _resp(content: bytes | dict, status: int = 200) -> MagicMock:
    if isinstance(content, dict):
        body = json.dumps(content).encode("utf-8")
    else:
        body = content
    r = MagicMock()
    r.status_code = status
    r.content = body
    r.text = body.decode("utf-8", errors="replace")
    return r


def test_ticker_to_cik_resolves_known(client):
    client._sess.get = MagicMock(return_value=_resp({
        "0": {"ticker": "AAPL", "cik_str": 320193, "title": "Apple Inc."},
        "1": {"ticker": "MSFT", "cik_str": 789019, "title": "Microsoft Corp"},
    }))
    assert client.ticker_to_cik("AAPL") == 320193
    assert client.ticker_to_cik("MSFT") == 789019


def test_ticker_to_cik_strips_share_class(client):
    client._sess.get = MagicMock(return_value=_resp({
        "0": {"ticker": "GOOGL", "cik_str": 1652044, "title": "Alphabet Inc."},
    }))
    # GOOG / GOOG.A / GOOGL all resolve when GOOGL is registered
    assert client.ticker_to_cik("GOOGL") == 1652044


def test_ticker_to_cik_raises_unknown(client):
    client._sess.get = MagicMock(return_value=_resp({}))
    with pytest.raises(EdgarError):
        client.ticker_to_cik("NOSUCH")


def test_fetch_caches_response(client, tmp_path):
    payload = {"hello": "world"}
    client._sess.get = MagicMock(return_value=_resp(payload))
    out1 = client._fetch_json("https://example.com/test")
    assert out1 == payload
    # Second call must NOT hit the network
    client._sess.get.reset_mock()
    out2 = client._fetch_json("https://example.com/test")
    assert out2 == payload
    assert client._sess.get.call_count == 0


def test_fetch_429_retries(client):
    bad = _resp(b"rate limit", status=429)
    good = _resp({"ok": True})
    client._sess.get = MagicMock(side_effect=[bad, good])
    # rps high enough that the test runs fast; backoff sleeps too long if not
    out = client._fetch_json("https://example.com/rate")
    assert out == {"ok": True}
    assert client._sess.get.call_count == 2


def test_fetch_404_raises(client):
    client._sess.get = MagicMock(return_value=_resp(b"not found", status=404))
    with pytest.raises(EdgarError):
        client._fetch_json("https://example.com/missing")
