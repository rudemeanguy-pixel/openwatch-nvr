from fastapi.testclient import TestClient


def test_manual_record_creates_tagged_clip(admin_client: TestClient) -> None:
    cameras = admin_client.get("/api/cameras").json()
    gate = next(c for c in cameras if "Farm Gate" in c["name"])
    recorded = admin_client.post(f"/api/cameras/{gate['id']}/record")
    assert recorded.status_code == 200, recorded.text
    event = recorded.json()
    assert event["tag"] in {"person", "vehicle", "animal", "package", "motion"}
    assert event["clip_url"].endswith("/clip")

    listing = admin_client.get("/api/events")
    assert listing.status_code == 200
    assert any(item["id"] == event["id"] for item in listing.json())

    thumb = admin_client.get(event["thumbnail_url"])
    assert thumb.status_code == 200
    assert thumb.content[:2] == b"\xff\xd8"

    clip = admin_client.get(event["clip_url"])
    assert clip.status_code == 200
    assert clip.headers["content-type"].startswith("video/")
    assert len(clip.content) > 100

    download = admin_client.get(event["download_url"])
    assert download.status_code == 200
    assert "attachment" in download.headers.get("content-disposition", "")


def test_demo_trigger_and_tag_filter(admin_client: TestClient) -> None:
    triggered = admin_client.post("/api/demo/trigger", json={"scenario": "person"})
    assert triggered.status_code == 200, triggered.text
    assert triggered.json()["tag"] == "person"
    filtered = admin_client.get("/api/events", params={"tag": "person"})
    assert filtered.status_code == 200
    assert filtered.json()
    assert all(item["tag"] == "person" for item in filtered.json())


def test_family_can_view_and_download_clips(admin_client: TestClient) -> None:
    from tests.conftest import login

    triggered = admin_client.post("/api/demo/trigger", json={"scenario": "vehicle"})
    event_id = triggered.json()["id"]
    login(admin_client, "family", "family-viewer-pass")
    events = admin_client.get("/api/events")
    assert events.status_code == 200
    clip = admin_client.get(f"/api/events/{event_id}/download")
    assert clip.status_code == 200
    assert admin_client.delete(f"/api/events/{event_id}").status_code == 403
