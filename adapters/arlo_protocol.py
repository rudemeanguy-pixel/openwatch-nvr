"""Arlo base-station wire format used by the experimental direct adapter.

Message framing and field names are taken from the public behaviour documented by
Meatballs1/arlo-cam-api, mliang2/arlo-cam-api, and frandallfarmer/arlo-open-base-station.
Those projects either have no licence or include unlicensed upstream code, so this
module is an independent implementation and does not copy their source.
"""

from __future__ import annotations

import json
from typing import Any

CAMERA_PORT = 4000
DOORBELL_PORT = 4100
RTSP_PORT = 554
RTSP_4K_PORT = 555
STREAM_PATH = "/live"

# Models that appear on published tested-working lists for this protocol.
TESTED_MODELS = {"VMC5040", "VMC4030P", "VMC4030", "VMC2030B", "VMC2030", "AAD1001", "AVD1001"}
# Arlo documents that Essential Pan Tilt cameras cannot pair to a SmartHub/base station.
UNSUPPORTED_MODELS = {"VMC3083", "VMC2083", "VMC3073", "VMC2073"}


def encode_message(payload: dict[str, Any]) -> bytes:
    body = json.dumps(payload, separators=(",", ":"))
    return f"L:{len(body)} {body}".encode("utf-8")


def decode_messages(buffer: bytes) -> tuple[list[dict[str, Any]], bytes]:
    messages: list[dict[str, Any]] = []
    while True:
        if not buffer.startswith(b"L:"):
            if b"L:" in buffer:
                buffer = buffer[buffer.index(b"L:") :]
            else:
                return messages, b""
        space = buffer.find(b" ")
        if space < 0:
            return messages, buffer
        try:
            length = int(buffer[2:space])
        except ValueError:
            return messages, b""
        start = space + 1
        end = start + length
        if len(buffer) < end:
            return messages, buffer
        raw = buffer[start:end]
        buffer = buffer[end:]
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if isinstance(parsed, dict):
            messages.append(parsed)
    return messages, buffer


def ack_for(message_id: Any) -> dict[str, Any]:
    return {"Type": "response", "ID": message_id, "Response": "Ack"}


def register_set(values: dict[str, Any], message_id: int = 1) -> dict[str, Any]:
    return {"Type": "registerSet", "ID": message_id, "SetValues": values}


def status_request(message_id: int = 2) -> dict[str, Any]:
    return {"Type": "statusRequest", "ID": message_id}


def stream_url(ip: str, model: str = "") -> str:
    port = RTSP_4K_PORT if "VMC5040" in (model or "").upper() or "VMC5050" in (model or "").upper() else RTSP_PORT
    return f"rtsp://{ip}:{port}{STREAM_PATH}"


def model_support(model: str) -> str:
    upper = (model or "").upper()
    for item in UNSUPPORTED_MODELS:
        if item in upper:
            return "unsupported"
    for item in TESTED_MODELS:
        if item in upper:
            return "tested-elsewhere"
    if "VMC4070" in upper:
        return "unverified"
    return "unknown"
