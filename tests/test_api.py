import datetime as dt

import pytest
import requests

from shipfast.api import ApiClient, ApiError


class Resp:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self.body, self.headers = status, body or {}, headers or {}

    def json(self):
        return self.body


def make_client(monkeypatch, answers, **kw):
    answers, calls, waits = list(answers), [], []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append((url, params))
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a

    monkeypatch.setattr(requests, "get", fake_get)
    return ApiClient("http://x", "key", sleep=waits.append, **kw), calls, waits


def test_retries_and_waits(monkeypatch):
    client, calls, waits = make_client(monkeypatch, [
        Resp(503), requests.Timeout(), Resp(429, headers={"Retry-After": "3"}), Resp(500), Resp(200, {"ok": 1})])
    assert client.get_json("/p", {"a": 1}) == {"ok": 1}
    assert len(calls) == 5
    assert waits == [0.5, 1.0, 3.0, 4.0]


def test_errors(monkeypatch):
    client, calls, waits = make_client(monkeypatch, [Resp(401)])
    with pytest.raises(ApiError) as e:
        client.get_json("/p")
    assert e.value.status == 401 and len(calls) == 1 and waits == []

    client, calls, waits = make_client(monkeypatch, [Resp(503)] * 5)
    with pytest.raises(ApiError) as e:
        client.get_json("/p")
    assert e.value.status == 503 and len(calls) == 5 and waits == [0.5, 1.0, 2.0, 4.0]

    client, calls, waits = make_client(monkeypatch, [Resp(503), requests.ConnectionError()], max_retries=1)
    with pytest.raises(ApiError) as e:
        client.get_json("/p")
    assert e.value.status is None and len(calls) == 2


def test_rates_cache_and_customers(monkeypatch):
    rates = {"UZS": 12800.0}
    client, calls, waits = make_client(monkeypatch, [
        Resp(404), Resp(404), Resp(200, {"rates": rates}),
        Resp(200, {"items": [1, 2], "next_page": 2}), Resp(200, {"items": [3], "next_page": None})])
    day = dt.date(2026, 11, 3)
    assert client.get_rates(day) == rates
    assert [p["date"] for _, p in calls] == ["2026-11-03", "2026-11-02", "2026-11-01"]
    assert client.get_rates(day) == rates
    assert client.get_rate(day, "UZS") == 12800.0
    assert client.get_rate(day, "USD") == 1.0
    assert len(calls) == 3
    assert client.get_all_customers() == [1, 2, 3]
    assert [p["page"] for _, p in calls[3:]] == [1, 2]
