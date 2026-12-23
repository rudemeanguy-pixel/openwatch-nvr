from __future__ import annotations

import asyncio
import json
import random
from datetime import datetime, timedelta, timezone
from typing import Any

from adapters import ADAPTERS
from adapters.base import CameraAdapter
from adapters.demo import DEMO_CAMERAS
from backend.config import get_config
from backend.db import session_scope
from backend.models import Camera, Event
from backend.recorder import camera_to_dict, record_event
from backend.settings_store import ensure_defaults, get_setting
from backend.storage import prune_storage


class Runtime:
    def __init__(self) -> None:
        self.adapters: dict[str, CameraAdapter] = {name: cls() for name, cls in ADAPTERS.items()}
        self._tasks: list[asyncio.Task[Any]] = []
        self._started = False
        self.bridge_status: dict[str, Any] = {
            "arlo": {"connected": False, "message": "Not connected"},
            "ring": {"connected": False, "message": "Not connected"},
        }

    def adapter_for(self, adapter_type: str) -> CameraAdapter:
        adapter = self.adapters.get(adapter_type)
        if adapter is None:
            raise RuntimeError(f"Unknown adapter: {adapter_type}")
        return adapter

    def start_background(self) -> None:
        if self._started:
            return
        self._started = True
        cfg = get_config()
        if cfg.testing:
            return
        self._tasks.append(asyncio.create_task(self._retention_loop(), name="retention"))
        self._tasks.append(asyncio.create_task(self._demo_event_loop(), name="demo-events"))
        self._tasks.append(asyncio.create_task(self._status_loop(), name="status"))

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        self._tasks.clear()
        self._started = False

    async def _retention_loop(self) -> None:
        while True:
            try:
                with session_scope() as db:
                    prune_storage(db)
            except Exception:  # noqa: BLE001
                pass
            await asyncio.sleep(600)

    async def _status_loop(self) -> None:
        while True:
            try:
                await self.refresh_statuses()
            except Exception:  # noqa: BLE001
                pass
            await asyncio.sleep(30)

    async def _demo_event_loop(self) -> None:
        await asyncio.sleep(20)
        scenarios = ["person", "vehicle", "animal", "package", "motion"]
        while True:
            try:
                with session_scope() as db:
                    demo_on = bool(get_setting(db, "demo_enabled", True))
                    arm = str(get_setting(db, "arm_mode", "away"))
                    cameras = db.query(Camera).filter(Camera.adapter_type == "demo", Camera.enabled.is_(True)).all()
                if demo_on and arm != "disarmed" and cameras:
                    camera_id = random.choice(cameras).id
                    scenario = random.choice(scenarios)
                    with session_scope() as db:
                        camera = db.get(Camera, camera_id)
                        if camera and camera.motion_enabled:
                            await record_event(db, self, camera, source="demo", scenario=scenario, seconds=3.0, notify=True)
            except Exception:  # noqa: BLE001
                pass
            await asyncio.sleep(random.randint(75, 140))

    async def refresh_statuses(self) -> None:
        with session_scope() as db:
            cameras = db.query(Camera).all()
            payload = [(c.id, camera_to_dict(c)) for c in cameras]
        for camera_id, cam in payload:
            try:
                status = await self.adapter_for(cam["adapter_type"]).status(cam)
            except Exception:  # noqa: BLE001
                continue
            with session_scope() as db:
                row = db.get(Camera, camera_id)
                if row is None:
                    continue
                row.online = status.online
                if status.battery_percent is not None:
                    row.battery_percent = status.battery_percent
                if status.signal_percent is not None:
                    row.signal_percent = status.signal_percent

    def ensure_demo_cameras(self, db) -> list[Camera]:
        existing = {
            json.loads(c.config_json or "{}").get("external_id"): c
            for c in db.query(Camera).filter(Camera.adapter_type == "demo").all()
        }
        created: list[Camera] = []
        for item in DEMO_CAMERAS:
            if item["external_id"] in existing:
                cam = existing[item["external_id"]]
                cam.enabled = True
                created.append(cam)
                continue
            cam = Camera(
                name=item["name"],
                adapter_type="demo",
                model=item["model"],
                location=item["location"],
                ptz_capable=item["ptz_capable"],
                battery_powered=item["battery_powered"],
                battery_percent=item["battery_percent"],
                signal_percent=item["signal_percent"],
                online=True,
                config_json=json.dumps({"external_id": item["external_id"], "scene": item["scene"]}),
            )
            db.add(cam)
            created.append(cam)
        db.commit()
        for cam in created:
            db.refresh(cam)
        return created

    def disable_demo_cameras(self, db) -> None:
        for cam in db.query(Camera).filter(Camera.adapter_type == "demo").all():
            cam.enabled = False
        db.commit()

    async def seed_demo_events(self) -> None:
        cfg = get_config()
        if not cfg.seed_events:
            return
        with session_scope() as db:
            if db.query(Event).count() > 0:
                return
            cameras = db.query(Camera).filter(Camera.adapter_type == "demo", Camera.enabled.is_(True)).all()
            camera_ids = [c.id for c in cameras]
        if not camera_ids:
            return
        plan = [
            (0, "person", 26),
            (2, "vehicle", 18),
            (1, "animal", 11),
            (0, "package", 7),
            (2, "motion", 4),
            (1, "person", 2),
            (0, "vehicle", 1),
            (2, "animal", 0),
        ]
        now = datetime.now(timezone.utc)
        for idx, scenario, hours_ago in plan:
            camera_id = camera_ids[idx % len(camera_ids)]
            started = now - timedelta(hours=hours_ago, minutes=idx * 7)
            with session_scope() as db:
                camera = db.get(Camera, camera_id)
                if camera is None:
                    continue
                await record_event(
                    db,
                    self,
                    camera,
                    source="demo-seed",
                    scenario=scenario,
                    seconds=2.5,
                    started_at=started,
                    notify=False,
                )


runtime = Runtime()


def bootstrap_runtime() -> None:
    with session_scope() as db:
        ensure_defaults(db)
        cfg = get_config()
        demo_enabled = bool(get_setting(db, "demo_enabled", cfg.demo))
        if demo_enabled:
            runtime.ensure_demo_cameras(db)
    start_arlo_direct_if_enabled()


def start_arlo_direct_if_enabled() -> None:
    from adapters.arlo_direct import HUB
    from backend.config import get_config

    cfg = get_config()
    if not cfg.arlo_direct:
        return
    if cfg.testing:
        return
    HUB.on_register = persist_direct_camera
    HUB.start(cfg.arlo_direct_bind, cfg.arlo_direct_port)


def persist_direct_camera(info: dict) -> None:
    from backend.db import session_scope
    from backend.models import Camera

    with session_scope() as db:
        existing = None
        for camera in db.query(Camera).filter(Camera.adapter_type == "arlo_direct").all():
            try:
                config = json.loads(camera.config_json or "{}")
            except json.JSONDecodeError:
                config = {}
            if config.get("external_id") == info["serial"]:
                existing = camera
                break
        payload = {
            "external_id": info["serial"],
            "serial": info["serial"],
            "rtsp_url": info["stream_url"],
            "ip": info["ip"],
            "support": info["support"],
        }
        if existing is None:
            db.add(
                Camera(
                    name=f"Arlo {info['model'] or 'camera'}",
                    adapter_type="arlo_direct",
                    model=info["model"],
                    location="Camera network",
                    battery_powered=info.get("battery") is not None,
                    battery_percent=info.get("battery"),
                    signal_percent=info.get("signal"),
                    online=info.get("support") != "unsupported",
                    config_json=json.dumps(payload),
                )
            )
        else:
            existing.model = info["model"]
            existing.battery_percent = info.get("battery")
            existing.signal_percent = info.get("signal")
            existing.online = info.get("support") != "unsupported"
            existing.config_json = json.dumps(payload)
        db.commit()
