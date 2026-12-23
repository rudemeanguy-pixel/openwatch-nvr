from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from backend.config import get_config
from backend.models import Event
from backend.settings_store import get_setting


def recordings_root() -> Path:
    path = get_config().recordings_dir
    path.mkdir(parents=True, exist_ok=True)
    return path


def thumbnails_root() -> Path:
    path = get_config().thumbnails_dir
    path.mkdir(parents=True, exist_ok=True)
    return path


def clip_path_for(camera_id: int, event_id: int, started_at: datetime) -> Path:
    day = started_at.strftime("%Y-%m-%d")
    folder = recordings_root() / str(camera_id) / day
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise RuntimeError("Could not create the recordings folder. The disk may be full.") from exc
    return folder / f"event-{event_id}.mp4"


def thumb_path_for(camera_id: int, event_id: int, started_at: datetime) -> Path:
    day = started_at.strftime("%Y-%m-%d")
    folder = thumbnails_root() / str(camera_id) / day
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"event-{event_id}.jpg"


def safe_media_path(stored: str, root: Path) -> Path:
    path = Path(stored).resolve()
    root_resolved = root.resolve()
    if root_resolved not in path.parents and path != root_resolved:
        raise ValueError("Refusing to serve a file outside the media directory")
    if not path.exists():
        raise FileNotFoundError(stored)
    return path


def directory_size_bytes(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    for dirpath, _dirnames, filenames in os.walk(path):
        for name in filenames:
            try:
                total += (Path(dirpath) / name).stat().st_size
            except OSError:
                continue
    return total


def storage_usage() -> dict[str, float | int]:
    rec = directory_size_bytes(recordings_root())
    thumbs = directory_size_bytes(thumbnails_root())
    total = rec + thumbs
    return {
        "recordings_bytes": rec,
        "thumbnails_bytes": thumbs,
        "total_bytes": total,
        "total_gb": round(total / (1024**3), 3),
    }


def _delete_event_files(event: Event) -> None:
    for stored in (event.clip_path, event.thumbnail_path):
        if not stored:
            continue
        path = Path(stored)
        try:
            path.unlink(missing_ok=True)
        except OSError:
            continue


def prune_storage(db: Session) -> dict[str, int]:
    retention_days = int(get_setting(db, "retention_days", 14) or 14)
    max_gb = float(get_setting(db, "max_storage_gb", 50) or 50)
    deleted = 0

    if retention_days > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
        old = db.query(Event).filter(Event.started_at < cutoff).all()
        for event in old:
            _delete_event_files(event)
            db.delete(event)
            deleted += 1
        db.commit()

    max_bytes = int(max_gb * (1024**3)) if max_gb > 0 else 0
    if max_bytes:
        while storage_usage()["total_bytes"] > max_bytes:
            oldest = db.query(Event).order_by(Event.started_at.asc()).first()
            if oldest is None:
                break
            _delete_event_files(oldest)
            db.delete(oldest)
            db.commit()
            deleted += 1

    return {"deleted": deleted, **{k: int(v) if isinstance(v, float) and k.endswith("bytes") else v for k, v in storage_usage().items()}}
