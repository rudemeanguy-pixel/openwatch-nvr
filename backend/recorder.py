from __future__ import annotations

import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from adapters.demo_render import render_jpeg
from ai.detector import detect_objects
from backend.models import Camera, Event
from backend.storage import clip_path_for, thumb_path_for
from notifications.ntfy import send_ntfy_alert
from backend.settings_store import get_setting


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        raise RuntimeError("FFmpeg is required to write MP4 clips")
    return path


def encode_mp4(frames: list[bytes], dest: Path, fps: int = 8) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for idx, frame in enumerate(frames):
            (tmp_path / f"frame_{idx:04d}.jpg").write_bytes(frame)
        cmd = [
            _ffmpeg(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-framerate",
            str(fps),
            "-i",
            str(tmp_path / "frame_%04d.jpg"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(dest),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, check=False, timeout=30)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("FFmpeg timed out while writing a clip") from exc
        if proc.returncode != 0 or not dest.exists():
            err = (proc.stderr or b"").decode("utf-8", errors="ignore")[:300]
            raise RuntimeError(err or "FFmpeg failed to encode clip")


def camera_to_dict(camera: Camera) -> dict[str, Any]:
    import json

    try:
        config = json.loads(camera.config_json or "{}")
    except json.JSONDecodeError:
        config = {}
    return {
        "id": camera.id,
        "name": camera.name,
        "adapter_type": camera.adapter_type,
        "model": camera.model,
        "location": camera.location,
        "enabled": camera.enabled,
        "motion_enabled": camera.motion_enabled,
        "alerts_enabled": camera.alerts_enabled,
        "ptz_capable": camera.ptz_capable,
        "battery_powered": camera.battery_powered,
        "online": camera.online,
        "battery_percent": camera.battery_percent,
        "signal_percent": camera.signal_percent,
        "config": config,
    }


async def record_event(
    db: Session,
    runtime: Any,
    camera: Camera,
    *,
    source: str = "motion",
    scenario: str | None = None,
    seconds: float = 3.0,
    fps: int = 8,
    started_at: datetime | None = None,
    notify: bool = True,
) -> Event:
    started = started_at or datetime.now(timezone.utc)
    event = Event(
        camera_id=camera.id,
        started_at=started,
        source=source,
        tag="motion",
        confidence=0.0,
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    adapter = runtime.adapter_for(camera.adapter_type)
    cam = camera_to_dict(camera)
    frames: list[bytes] = []
    hint = None
    frame_count = max(8, int(seconds * fps))

    if camera.adapter_type == "demo":
        import json
        import time

        cfg = json.loads(camera.config_json or "{}")
        scene = cfg.get("scene") or "farm_gate"
        t0 = time.time()
        for i in range(frame_count):
            jpeg, hint = render_jpeg(
                scene=scene,
                camera_name=camera.name,
                model=camera.model or "DEMO",
                t=t0 + (i / fps),
                scenario=scenario,
                width=640,
                height=360,
            )
            frames.append(jpeg)
    else:
        for _ in range(frame_count):
            try:
                frames.append(await adapter.snapshot(cam))
            except Exception:  # noqa: BLE001
                if frames:
                    frames.append(frames[-1])
            await _sleep_frame(fps)

    if not frames:
        raise RuntimeError("No frames captured for recording")

    thumb = thumb_path_for(camera.id, event.id, started)
    clip = clip_path_for(camera.id, event.id, started)
    try:
        thumb.write_bytes(frames[min(2, len(frames) - 1)])
        encode_mp4(frames, clip, fps=fps)
    except OSError as exc:
        raise RuntimeError("Could not write the clip. The disk may be full.") from exc

    detection = detect_objects(frames[min(2, len(frames) - 1)], frames[0], hint=hint)
    event.tag = detection.tag
    event.confidence = detection.confidence
    event.clip_path = str(clip)
    event.thumbnail_path = str(thumb)
    event.duration_ms = int((len(frames) / fps) * 1000)
    event.ended_at = datetime.now(timezone.utc)
    event.notes = f"{detection.backend}"
    db.commit()
    db.refresh(event)

    if notify:
        await maybe_notify(db, camera, event, thumb.read_bytes())
    return event


async def _sleep_frame(fps: int) -> None:
    import asyncio

    await asyncio.sleep(1 / max(fps, 1))


async def maybe_notify(db: Session, camera: Camera, event: Event, thumbnail: bytes) -> None:
    arm_mode = str(get_setting(db, "arm_mode", "away"))
    if arm_mode == "disarmed":
        return
    if arm_mode == "home" and event.tag == "motion":
        return
    if not camera.alerts_enabled:
        return
    if not get_setting(db, "ntfy_enabled", False):
        return
    topic = str(get_setting(db, "ntfy_topic", "") or "")
    server = str(get_setting(db, "ntfy_server", "https://ntfy.sh") or "https://ntfy.sh")
    public_url = str(get_setting(db, "public_url", "") or "").rstrip("/")
    click = f"{public_url}/events?id={event.id}" if public_url else f"/events?id={event.id}"
    title = f"{event.tag.title()} · {camera.name}"
    message = f"{camera.location or camera.name}: {event.tag} detected ({int(event.confidence * 100)}%)"
    priority = "high" if event.tag == "person" else "default"
    await send_ntfy_alert(
        server=server,
        topic=topic,
        title=title,
        message=message,
        click_url=click,
        thumbnail=thumbnail,
        tags=event.tag,
        priority=priority,
    )
