from tests.test_api import make_event


def test_metrics_format(client, headers):
    client.post("/events", json={"events": [make_event(1), make_event(1)]}, headers=headers)
    r = client.get("/metrics")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert 'http_requests_total{method="POST",route="/events",status="200"}' in r.text
    assert 'http_request_duration_seconds_bucket{le="0.005",method="POST",route="/events"}' in r.text
    assert 'driverguard_events_total{result="inserted"}' in r.text
    assert 'driverguard_events_total{result="duplicate"}' in r.text