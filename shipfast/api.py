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
        self.base_url = base_url.rstrip("/")
        self.headers = {"X-API-Key": api_key}
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.sleep = sleep
        self.cache = {}

    def get_json(self, path, params=None):
        for attempt in range(self.max_retries + 1):
            delay = self.backoff * 2**attempt
            try:
                response = requests.get(self.base_url + path, headers=self.headers,
                                        params=params, timeout=self.timeout)
            except (requests.Timeout, requests.ConnectionError):
                status = None
            else:
                status = response.status_code
                if status == 200:
                    return response.json()
                if status not in {429, 500, 502, 503, 504}:
                    raise ApiError(status)
                delay = float(response.headers.get("Retry-After", delay))
            if attempt == self.max_retries:
                raise ApiError(status)
            self.sleep(delay)

    def get_rates(self, day: dt.date) -> dict:
        if day in self.cache:
            return self.cache[day]
        for offset in range(8):
            target = day - dt.timedelta(days=offset)
            try:
                rates = self.get_json("/rates", {"date": target.isoformat()})["rates"]
            except ApiError as error:
                if error.status != 404:
                    raise
            else:
                self.cache[target] = self.cache[day] = rates
                return rates
        raise ApiError(404)

    def get_rate(self, day: dt.date, currency: str) -> float:
        return 1.0 if currency == "USD" else float(self.get_rates(day)[currency])

    def get_all_customers(self) -> list:
        customers, page = [], 1
        while page is not None:
            result = self.get_json("/customers", {"page": page})
            customers.extend(result["items"])
            page = result["next_page"]
        return customers
