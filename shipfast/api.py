"""T7: client for the ShipFast partner API (mock_api/server.py)."""
from __future__ import annotations

import datetime as dt
import time

import requests  # noqa: F401


class ApiError(Exception):
    """Raised for API failures. `status` is the HTTP status code, or None for a timeout/connection error."""

    def __init__(self, status, message=""):
        super().__init__(f"API error {status}: {message}")
        self.status = status


class ApiClient:
    def __init__(self, base_url, api_key, timeout=2.0, max_retries=4, backoff=0.5, sleep=time.sleep):
        """Keep every argument. Always wait with self.sleep (never time.sleep directly): tests replace it."""
        self.base_url = base_url
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.sleep = sleep
        self.cache = {}

    def get_json(self, path, params=None):
        """GET base_url + path with retries. Returns the parsed JSON body."""
        status = None
        for k in range(self.max_retries + 1):
            r = None
            try:
                r = requests.get(self.base_url + path, params=params, headers={"X-API-Key": self.api_key},
                                 timeout=self.timeout)
                status = r.status_code
            except (requests.Timeout, requests.ConnectionError):
                status = None
            if status == 200:
                return r.json()
            if status is not None and status not in (429, 500, 502, 503, 504):
                raise ApiError(status)
            if k < self.max_retries:
                wait = self.backoff * 2 ** k
                if r is not None and r.headers.get("Retry-After"):
                    try:
                        wait = float(r.headers["Retry-After"])
                    except ValueError:
                        pass
                self.sleep(wait)
        raise ApiError(status, "too many retries")

    def get_rates(self, day: dt.date) -> dict:
        """Rates for `day` (or the closest earlier day that has rates, at most 7 days back). Cached."""
        if day in self.cache:
            return self.cache[day]
        for back in range(8):
            d = day - dt.timedelta(days=back)
            try:
                rates = self.get_json("/rates", {"date": d.isoformat()})["rates"]
            except ApiError as e:
                if e.status == 404:
                    continue
                raise
            self.cache[day] = rates
            return rates
        raise ApiError(404, f"no rates for {day} or the 7 days before")

    def get_rate(self, day: dt.date, currency: str) -> float:
        """Units of `currency` per 1 USD on `day`. USD is always 1.0 (no request)."""
        if currency == "USD":
            return 1.0
        return float(self.get_rates(day)[currency])

    def get_all_customers(self) -> list:
        """Every customer, following next_page until it is null."""
        customers, page = [], 1
        while page is not None:
            data = self.get_json("/customers", {"page": page})
            customers += data["items"]
            page = data["next_page"]
        return customers
