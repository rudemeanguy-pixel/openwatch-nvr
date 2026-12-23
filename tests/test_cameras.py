from fastapi.testclient import TestClient


def test_demo_snapshot_and_ptz(admin_client: TestClient) -> None:
    cameras = admin_client.get("/api/cameras").json()
    gate = next(c for c in cameras if "Farm Gate" in c["name"])
    barn = next(c for c in cameras if c["ptz_capable"])

    snap = admin_client.get(f"/api/cameras/{gate['id']}/snapshot")
    assert snap.status_code == 200
    assert snap.headers["content-type"].startswith("image/jpeg")
    assert snap.content[:2] == b"\xff\xd8"

    moved = admin_client.post(f"/api/cameras/{barn['id']}/ptz", json={"action": "left", "speed": 0.8})
    assert moved.status_code == 200
    assert moved.json()["pan"] < 0

    denied = admin_client.post(f"/api/cameras/{gate['id']}/ptz", json={"action": "left"})
    assert denied.status_code == 400


def test_rtsp_url_validation(admin_client: TestClient) -> None:
    bad = admin_client.post("/api/bridges/rtsp/connect", json={"name": "Bad", "rtsp_url": "http://example.com/stream"})
    assert bad.status_code == 400
    good = admin_client.post(
        "/api/bridges/rtsp/connect",
        json={"name": "Driveway Cam", "rtsp_url": "rtsp://192.168.1.40:554/stream1", "location": "Drive"},
    )
    assert good.status_code == 200
    assert good.json()["cameras"][0]["adapter_type"] == "rtsp"


def test_arlo_and_ring_bridges_report_optional_deps(admin_client: TestClient) -> None:
    status = admin_client.get("/api/bridges/status")
    assert status.status_code == 200
    body = status.json()
    assert "tip" in body["arlo"]
    arlo = admin_client.post(
        "/api/bridges/arlo/connect",
        json={"username": "friend@example.com", "password": "not-a-real-password"},
    )
    assert arlo.status_code == 200
    # Without pyaarlo this is a clean failure, never a crash.
    body = arlo.json()
    assert "message" in body
    assert "not-a-real-password" not in str(body)
    if not body.get("dependency_available", True):
        assert "install-arlo-mac.sh" in body["message"] or "pyaarlo" in body["message"].lower()
    pending = admin_client.post("/api/bridges/arlo/2fa", json={"code": "123456"})
    assert pending.status_code == 200
    assert pending.json()["ok"] is False
    assert "tip" in pending.json()
    ring = admin_client.post(
        "/api/bridges/ring/connect",
        json={"username": "friend@example.com", "password": "not-a-real-password"},
    )
    assert ring.status_code == 200
    assert "message" in ring.json()


def test_arm_modes(admin_client: TestClient) -> None:
    assert admin_client.get("/api/system/arm").json()["mode"] == "away"
    updated = admin_client.post("/api/system/arm", json={"mode": "home"})
    assert updated.status_code == 200
    assert admin_client.get("/api/system/arm").json()["mode"] == "home"
