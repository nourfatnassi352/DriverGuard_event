import json

from fastapi.testclient import TestClient

from app import main
from tests.test_api import make_event


def test_metrics_format(client, headers):
    client.post("/events", json={"events": [make_event(1), make_event(1)]}, headers=headers)
    r = client.get("/metrics")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert 'http_requests_total{method="POST",route="/events",status="200"}' in r.text
    assert 'http_request_duration_seconds_bucket{le="0.005",method="POST",route="/events"}' in r.text
    assert 'driverguard_events_total{result="inserted"}' in r.text
    assert 'driverguard_events_total{result="duplicate"}' in r.text


def last_log(capsys):
    return json.loads(capsys.readouterr().out.strip().splitlines()[-1])


def test_each_request_gives_one_json_log(client, headers, capsys):
    capsys.readouterr()
    client.get("/events", headers=headers)
    log = last_log(capsys)
    assert (log["level"], log["method"], log["path"], log["status"]) == ("INFO", "GET", "/events", 200)
    assert len(log["trace_id"]) == 32 and log["duration_ms"] >= 0


def test_crash_gives_one_json_error_log(client, headers, capsys, monkeypatch):
    monkeypatch.setattr(main, "engine", None)  # breaks the route on purpose
    quiet_client = TestClient(main.app, raise_server_exceptions=False)
    assert quiet_client.get("/events", headers=headers).status_code == 500
    log = last_log(capsys)
    assert log["level"] == "ERROR" and log["error"] == "AttributeError"


def test_health_returns_503_when_database_is_down(client, monkeypatch):
    monkeypatch.setattr(main, "engine", None)
    assert client.get("/health").status_code == 503