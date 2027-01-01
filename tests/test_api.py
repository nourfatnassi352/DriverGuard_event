def make_event(local_id=1, driver_id="d1", level_to=1, ts="2026-11-22T10:00:00Z"):
    return {"driver_id": driver_id, "local_id": local_id, "ts": ts, "state": "drowsy",
            "level_from": max(level_to - 1, 0), "level_to": level_to, "lat": 36.8065, "lon": 10.1815}


def test_health_is_public(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_post_requires_api_key(client):
    body = {"events": [make_event()]}
    assert client.post("/events", json=body).status_code == 401
    assert client.post("/events", json=body, headers={"X-API-Key": "wrong"}).status_code == 401


def test_get_requires_api_key(client):
    assert client.get("/events").status_code == 401


def test_post_inserts_events(client, headers):
    body = {"events": [make_event(1), make_event(2, level_to=2)]}
    r = client.post("/events", json=body, headers=headers)
    assert r.status_code == 200
    assert r.json() == {"received": 2, "inserted": 2, "duplicates": 0}


def test_post_is_idempotent_across_requests(client, headers):
    body = {"events": [make_event(1)]}
    client.post("/events", json=body, headers=headers)
    r = client.post("/events", json=body, headers=headers)
    assert r.json() == {"received": 1, "inserted": 0, "duplicates": 1}
    assert len(client.get("/events", headers=headers).json()) == 1


def test_post_is_idempotent_inside_one_batch(client, headers):
    body = {"events": [make_event(7), make_event(7)]}
    r = client.post("/events", json=body, headers=headers)
    assert r.json()["inserted"] == 1 and r.json()["duplicates"] == 1


def test_same_local_id_for_different_drivers_is_allowed(client, headers):
    body = {"events": [make_event(1, "d1"), make_event(1, "d2")]}
    assert client.post("/events", json=body, headers=headers).json()["inserted"] == 2


def test_level4_vehicle_stopped_is_stored(client, headers):
    body = {"events": [make_event(4, level_to=4)]}
    client.post("/events", json=body, headers=headers)
    stored = client.get("/events", headers=headers).json()
    assert stored[0]["level_to"] == 4


def test_invalid_payload_is_rejected(client, headers):
    bad = make_event(1, level_to=9)
    assert client.post("/events", json={"events": [bad]}, headers=headers).status_code == 422
    assert client.post("/events", json={"events": []}, headers=headers).status_code == 422


def test_list_limit_filter_and_order(client, headers):
    evs = [make_event(i, "d1", ts=f"2026-11-22T10:0{i}:00Z") for i in range(5)]
    evs.append(make_event(1, "d2"))
    client.post("/events", json={"events": evs}, headers=headers)
    assert len(client.get("/events?limit=3", headers=headers).json()) == 3
    only_d2 = client.get("/events?driver_id=d2", headers=headers).json()
    assert [e["driver_id"] for e in only_d2] == ["d2"]
    d1 = client.get("/events?driver_id=d1", headers=headers).json()
    assert d1[0]["local_id"] == 4  # newest first


def test_limit_is_bounded(client, headers):
    assert client.get("/events?limit=0", headers=headers).status_code == 422
    assert client.get("/events?limit=100000", headers=headers).status_code == 422




def test_dangerous_values_are_rejected(client, headers):
    assert client.get("/events", params={"driver_id": "\x00"}, headers=headers).status_code == 422
    bad = {**make_event(1), "local_id": 2**31}
    assert client.post("/events", json={"events": [bad]}, headers=headers).status_code == 422 