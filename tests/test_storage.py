from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.models import Camera, Event
from backend.storage import prune_storage


def test_prune_removes_old_events(admin_client, tmp_path: Path) -> None:
    from backend.db import session_scope
    from backend.settings_store import set_setting

    cameras = admin_client.get("/api/cameras").json()
    camera_id = cameras[0]["id"]
    recorded = admin_client.post(f"/api/cameras/{camera_id}/record")
    assert recorded.status_code == 200
    event_id = recorded.json()["id"]

    with session_scope() as db:
        event = db.get(Event, event_id)
        assert event is not None
        event.started_at = datetime.now(timezone.utc) - timedelta(days=40)
        set_setting(db, "retention_days", 14)
        db.commit()
        result = prune_storage(db)
        assert result["deleted"] >= 1
        assert db.get(Event, event_id) is None
        assert db.get(Camera, camera_id) is not None
