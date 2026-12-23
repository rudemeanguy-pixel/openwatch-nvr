from __future__ import annotations

import asyncio
import json
import logging
import socket
import threading
import time
from typing import Any, Callable

from adapters.arlo_protocol import (
    CAMERA_PORT,
    ack_for,
    decode_messages,
    encode_message,
    model_support,
    register_set,
    status_request,
    stream_url,
)
from adapters.base import CameraAdapter, CameraStatus, ConnectResult, DiscoveredCamera
from adapters.rtsp import RtspAdapter

_LOGGER = logging.getLogger("openwatch.arlo_direct")

OnRegister = Callable[[dict[str, Any]], None]


class DirectCamera:
    def __init__(self, ip: str, registration: dict[str, Any]) -> None:
        self.ip = ip
        self.registration = registration
        self.status_payload: dict[str, Any] = {}
        self.serial = str(registration.get("SystemSerialNumber") or "")
        self.model = str(registration.get("SystemModelNumber") or registration.get("UpdateSystemModelNumber") or "")
        self.last_seen = time.time()
        self.streaming = False
        self.support = model_support(self.model)

    @property
    def battery(self) -> int | None:
        value = self.status_payload.get("BatPercent", self.registration.get("BatPercent"))
        return int(value) if isinstance(value, (int, float)) else None

    @property
    def signal(self) -> int | None:
        value = self.status_payload.get("SignalStrengthIndicator", self.registration.get("SignalStrengthIndicator"))
        if isinstance(value, (int, float)):
            return int(value) * 20 if value <= 5 else int(value)
        return None


class ArloDirectHub:
    def __init__(self) -> None:
        self.cameras: dict[str, DirectCamera] = {}
        self.state = "stopped"
        self.bind_host = ""
        self.bind_port = CAMERA_PORT
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.on_register: OnRegister | None = None
        self.last_error = ""

    def start(self, bind_host: str, bind_port: int = CAMERA_PORT) -> None:
        if not bind_host or bind_host in {"0.0.0.0", "::", "*"}:
            raise RuntimeError("Arlo direct must listen on the camera-network address only, not every interface.")
        self.stop()
        self.bind_host = bind_host
        self.bind_port = bind_port
        self._stop.clear()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((bind_host, bind_port))
        sock.listen(12)
        sock.settimeout(0.5)
        self._sock = sock
        self.state = "waiting"
        self._thread = threading.Thread(target=self._serve, name="arlo-direct", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        self._sock = None
        self.state = "stopped"

    def _serve(self) -> None:
        assert self._sock is not None
        while not self._stop.is_set():
            try:
                conn, addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle, args=(conn, addr[0]), daemon=True).start()

    def _handle(self, conn: socket.socket, ip: str) -> None:
        conn.settimeout(5)
        buffer = b""
        try:
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buffer += chunk
                messages, buffer = decode_messages(buffer)
                if not messages and buffer == b"" and chunk:
                    self.last_error = "Ignored malformed camera input"
                    break
                for message in messages:
                    self._on_message(ip, message)
                    conn.sendall(encode_message(ack_for(message.get("ID"))))
        except OSError:
            self.last_error = "Camera connection dropped"
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def _on_message(self, ip: str, message: dict[str, Any]) -> None:
        kind = str(message.get("Type") or "")
        serial = str(message.get("SystemSerialNumber") or "")
        with self._lock:
            if kind == "registration" and serial:
                camera = DirectCamera(ip, message)
                self.cameras[serial] = camera
                self.state = "registered"
                snapshot = self._public(camera)
            elif kind == "status" and serial and serial in self.cameras:
                camera = self.cameras[serial]
                camera.ip = ip
                camera.status_payload = message
                camera.last_seen = time.time()
                snapshot = None
            elif kind == "alert":
                snapshot = None
            else:
                if kind not in {"registration", "status", "alert", "response"}:
                    self.last_error = f"Ignored unknown camera message type {kind or 'missing'}"
                snapshot = None
        if snapshot and self.on_register:
            try:
                self.on_register(snapshot)
            except Exception:  # noqa: BLE001
                _LOGGER.warning("Arlo direct registration callback failed")

    def _public(self, camera: DirectCamera) -> dict[str, Any]:
        return {
            "serial": camera.serial,
            "model": camera.model,
            "ip": camera.ip,
            "battery": camera.battery,
            "signal": camera.signal,
            "support": camera.support,
            "stream_url": stream_url(camera.ip, camera.model),
            "state": "unsupported" if camera.support == "unsupported" else ("streaming" if camera.streaming else "registered"),
        }

    def list_cameras(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._public(camera) for camera in self.cameras.values()]

    def get(self, serial: str) -> DirectCamera | None:
        with self._lock:
            return self.cameras.get(serial)

    def send_to_camera(self, ip: str, payload: dict[str, Any], port: int = CAMERA_PORT) -> bool:
        try:
            with socket.create_connection((ip, port), timeout=5) as sock:
                sock.sendall(encode_message(payload))
                data = sock.recv(4096)
            messages, _rest = decode_messages(data)
            return bool(messages)
        except OSError:
            return False


HUB = ArloDirectHub()


class ArloDirectAdapter(CameraAdapter):
    adapter_type = "arlo_direct"
    display_name = "Arlo direct (no Arlo login)"

    def __init__(self) -> None:
        self._rtsp = RtspAdapter()
        self._live: set[str] = set()

    def dependency_message(self) -> str:
        return (
            "Experimental. Off unless OPENWATCH_ARLO_DIRECT=1 and OPENWATCH_ARLO_DIRECT_BIND is the camera-network address. "
            "No Arlo account is used. VMC4070 and VMC3083 are not on any published tested list."
        )

    def _cfg(self, camera: dict[str, Any]) -> dict[str, Any]:
        raw = camera.get("config") or {}
        if isinstance(raw, str):
            raw = json.loads(raw or "{}")
        return raw

    def _serial(self, camera: dict[str, Any]) -> str:
        return str(self._cfg(camera).get("external_id") or self._cfg(camera).get("serial") or "")

    def _rtsp_camera(self, camera: dict[str, Any]) -> dict[str, Any]:
        serial = self._serial(camera)
        direct = HUB.get(serial)
        url = self._cfg(camera).get("rtsp_url")
        if direct is not None:
            url = stream_url(direct.ip, direct.model)
        if not url:
            raise RuntimeError("This Arlo direct camera has not registered yet.")
        merged = dict(camera)
        merged["config"] = {**self._cfg(camera), "rtsp_url": url}
        return merged

    async def discover(self) -> list[DiscoveredCamera]:
        devices = []
        for item in HUB.list_cameras():
            devices.append(
                DiscoveredCamera(
                    external_id=item["serial"],
                    name=f"Arlo {item['model'] or 'camera'} {item['serial'][-4:]}",
                    model=item["model"],
                    battery_powered=item["battery"] is not None,
                    battery_percent=item["battery"],
                    signal_percent=item["signal"],
                    extra={"serial": item["serial"], "rtsp_url": item["stream_url"], "ip": item["ip"], "support": item["support"]},
                )
            )
        return devices

    async def snapshot(self, camera: dict[str, Any]) -> bytes:
        serial = self._serial(camera)
        direct = HUB.get(serial)
        if direct is None:
            raise RuntimeError("Waiting for this Arlo camera to register on the camera network.")
        if direct.support == "unsupported":
            raise RuntimeError("This Arlo model is not supported by the direct base-station path.")
        HUB.send_to_camera(direct.ip, status_request())
        return await self._rtsp.snapshot(self._rtsp_camera(camera))

    async def start_live(self, camera: dict[str, Any]) -> dict[str, Any]:
        serial = self._serial(camera)
        direct = HUB.get(serial)
        if direct is None:
            raise RuntimeError("Waiting for this Arlo camera to register.")
        if direct.support == "unsupported":
            raise RuntimeError("This Arlo model cannot use the direct base-station path.")
        HUB.send_to_camera(direct.ip, register_set({"UserStreamActive": 0}))
        direct.streaming = True
        HUB.state = "streaming"
        self._live.add(serial)
        return {"ok": True, "mode": "rtsp", "stream_url": stream_url(direct.ip, direct.model)}

    async def stop_live(self, camera: dict[str, Any]) -> None:
        serial = self._serial(camera)
        direct = HUB.get(serial)
        if direct is not None:
            HUB.send_to_camera(direct.ip, register_set({"UserStreamActive": 1}))
            direct.streaming = False
        self._live.discard(serial)
        if HUB.cameras and HUB.state == "streaming" and not self._live:
            HUB.state = "registered"
        await self._rtsp.stop_live(camera)

    async def stream_frames(self, camera: dict[str, Any]):
        await self.start_live(camera)
        try:
            async for frame in self._rtsp.stream_frames(self._rtsp_camera(camera)):
                yield frame
        finally:
            await self.stop_live(camera)

    async def status(self, camera: dict[str, Any]) -> CameraStatus:
        direct = HUB.get(self._serial(camera))
        if direct is None:
            return CameraStatus(online=False, detail="waiting")
        if direct.support == "unsupported":
            return CameraStatus(online=False, detail="unsupported")
        return CameraStatus(
            online=True,
            battery_percent=direct.battery,
            signal_percent=direct.signal,
            streaming=direct.streaming,
            detail="streaming" if direct.streaming else "registered",
        )

    async def connect(self, credentials: dict[str, Any]) -> ConnectResult:
        return ConnectResult(ok=False, message="Arlo direct cameras register themselves. Enable the listener; do not sign in.")
