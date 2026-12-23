from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from adapters.base import CameraAdapter, CameraStatus, ConnectResult, DiscoveredCamera


def validate_rtsp_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"rtsp", "rtsps"}:
        raise ValueError("RTSP URL must start with rtsp:// or rtsps://")
    if not parsed.hostname:
        raise ValueError("RTSP URL is missing a host")
    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("RTSP URL must point at a camera on the network, not the recorder itself")
    return url.strip()


class RtspAdapter(CameraAdapter):
    adapter_type = "rtsp"
    display_name = "Standard RTSP / ONVIF"

    def __init__(self) -> None:
        self._procs: dict[str, subprocess.Popen[bytes]] = {}

    def _cfg(self, camera: dict[str, Any]) -> dict[str, Any]:
        raw = camera.get("config") or {}
        if isinstance(raw, str):
            raw = json.loads(raw or "{}")
        return raw

    def _url(self, camera: dict[str, Any]) -> str:
        cfg = self._cfg(camera)
        url = cfg.get("rtsp_url") or cfg.get("url")
        if not url:
            raise RuntimeError("This RTSP camera has no stream URL configured")
        return validate_rtsp_url(str(url))

    def _ffmpeg(self) -> str:
        path = shutil.which("ffmpeg")
        if not path:
            raise RuntimeError("FFmpeg is required for RTSP cameras. Install ffmpeg and restart OpenWatch.")
        return path

    async def connect(self, credentials: dict[str, Any]) -> ConnectResult:
        try:
            url = validate_rtsp_url(str(credentials.get("rtsp_url") or ""))
        except ValueError as exc:
            return ConnectResult(ok=False, message=str(exc))
        name = str(credentials.get("name") or "RTSP Camera")
        probe_error = await self._probe(url)
        if probe_error:
            return ConnectResult(ok=False, message=probe_error)
        device = DiscoveredCamera(
            external_id=url,
            name=name,
            model=str(credentials.get("model") or "ONVIF/RTSP"),
            location=str(credentials.get("location") or ""),
            ptz_capable=bool(credentials.get("ptz_capable")),
            extra={"rtsp_url": url, "onvif_url": credentials.get("onvif_url") or ""},
        )
        return ConnectResult(ok=True, message="RTSP camera answered and is ready", devices=[device])

    async def _probe(self, url: str) -> str | None:
        from backend.config import get_config

        if get_config().testing:
            return None
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            return "FFmpeg is required to connect an RTSP camera."
        cmd = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-rtsp_transport", "tcp",
            "-i", url, "-frames:v", "1", "-f", "null", "-",
        ]
        try:
            proc = await asyncio.to_thread(subprocess.run, cmd, capture_output=True, timeout=8, check=False)
        except subprocess.TimeoutExpired:
            return "The camera did not answer in time. Check the RTSP address, Wi-Fi, and that the camera is on."
        if proc.returncode != 0:
            err = (proc.stderr or b"").decode("utf-8", errors="ignore")
            if "401" in err or "Unauthorized" in err:
                return "The camera rejected the RTSP username or password."
            return "Could not open the RTSP stream. Check the address, port, and camera Wi-Fi."
        return None

    async def snapshot(self, camera: dict[str, Any]) -> bytes:
        url = self._url(camera)
        ffmpeg = self._ffmpeg()
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            out = Path(tmp.name)
        cmd = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-rtsp_transport",
            "tcp",
            "-i",
            url,
            "-frames:v",
            "1",
            "-q:v",
            "3",
            "-y",
            str(out),
        ]
        try:
            proc = await asyncio.to_thread(
                subprocess.run,
                cmd,
                capture_output=True,
                timeout=12,
                check=False,
            )
            if proc.returncode != 0 or not out.exists() or out.stat().st_size == 0:
                err = (proc.stderr or b"").decode("utf-8", errors="ignore")[:240]
                raise RuntimeError(err or "Unable to grab RTSP snapshot")
            return out.read_bytes()
        finally:
            out.unlink(missing_ok=True)

    async def stream_frames(self, camera: dict[str, Any]):
        url = self._url(camera)
        ffmpeg = self._ffmpeg()
        cmd = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-rtsp_transport",
            "tcp",
            "-i",
            url,
            "-an",
            "-f",
            "mjpeg",
            "-q:v",
            "5",
            "-r",
            "8",
            "pipe:1",
        ]
        proc = await asyncio.to_thread(
            subprocess.Popen,
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        key = str(camera.get("id"))
        self._procs[key] = proc
        buf = b""
        try:
            assert proc.stdout is not None
            while True:
                chunk = await asyncio.to_thread(proc.stdout.read, 4096)
                if not chunk:
                    break
                buf += chunk
                while True:
                    start = buf.find(b"\xff\xd8")
                    end = buf.find(b"\xff\xd9")
                    if start != -1 and end != -1 and end > start:
                        frame = buf[start : end + 2]
                        buf = buf[end + 2 :]
                        yield frame
                    else:
                        break
        finally:
            proc.kill()
            self._procs.pop(key, None)

    async def status(self, camera: dict[str, Any]) -> CameraStatus:
        try:
            self._url(camera)
            online = shutil.which("ffmpeg") is not None
            return CameraStatus(online=online, signal_percent=camera.get("signal_percent") or 90, detail="RTSP")
        except Exception as exc:  # noqa: BLE001
            return CameraStatus(online=False, detail=str(exc))

    async def stop_live(self, camera: dict[str, Any]) -> None:
        proc = self._procs.pop(str(camera.get("id")), None)
        if proc:
            proc.kill()
