from datetime import date, datetime
from decimal import Decimal
from unittest.mock import Mock, patch

import pytest
import requests

from shipfast.api import ApiClient, ApiError
from shipfast.parsing import parse_amount, parse_datetime
from shipfast.events import read_events


@pytest.mark.parametrize("value", ["1,23,456", "1.250,555", "12.3.4", "12USDx"])
def test_invalid_amount(value):
    with pytest.raises(ValueError):
        parse_amount(value)


def test_separators():
    assert parse_amount("-1.250,50 UZS") == Decimal("-1250.50")
    assert parse_amount("125,000") == Decimal("125000.00")


def test_midnight():
    assert parse_datetime("2026-11-30T23:30+03:00") == datetime(2026, 12, 1, 1, 30)


def test_first_valid_event(tmp_path):
    line = '{"event_id":"a","shipment_id":"b","type":"delivered","ts":"2026-11-30T23:30Z"}'
    (tmp_path / "b.jsonl").write_text(line.replace("23:30", "01:00"))
    (tmp_path / "a.jsonl").write_text("[]\n\n" + line)
    frame, stats = read_events(tmp_path)
    assert stats == dict(files=2, lines=3, events=1, bad_lines=1, duplicates=1)
    assert frame.iloc[0].ts == datetime(2026, 12, 1, 4, 30)


@patch("shipfast.api.requests.get")
def test_retries_and_cache(get):
    wait = Mock()
    client = ApiClient("http://localhost", "test", sleep=wait)
    ok = Mock(status_code=200)
    ok.json.return_value = {"rates": {"KZT": 500}}
    get.side_effect = [requests.Timeout(), Mock(status_code=429, headers={"Retry-After": "3"}),
                       Mock(status_code=404), ok]
    for _ in range(2):
        assert client.get_rate(date(2026, 11, 1), "KZT") == 500
    assert get.call_count == 4
    assert [c.args[0] for c in wait.call_args_list] == [0.5, 3]


@patch("shipfast.api.requests.get", side_effect=requests.ConnectionError)
def test_exhaustion(get):
    with pytest.raises(ApiError) as error:
        ApiClient("http://localhost", "test", sleep=Mock()).get_json("/rates")
    assert error.value.status is None
    assert get.call_count == 5
