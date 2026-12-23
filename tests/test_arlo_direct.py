from __future__ import annotations

import socket
import time

from adapters.arlo_direct import HUB
from adapters.arlo_protocol import decode_messages, encode_message, model_support, stream_url
from tests.fakes.arlo_direct_camera import FakeArloCamera


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def setup_function() -> None:
    HUB.stop()
    HUB.cameras.clear()
    HUB.last_error = ""


def teardown_function() -> None:
    HUB.stop()
    HUB.cameras.clear()


def test_protocol_roundtrip_and_stream_url() -> None:
    raw = encode_message({"Type": "registration", "ID": 1, "SystemSerialNumber": "ABC"})
    messages, rest = decode_messages(raw)
    assert rest == b""
    assert messages[0]["SystemSerialNumber"] == "ABC"
    assert stream_url("172.14.1.20", "VMC4030P") == "rtsp://172.14.1.20:554/live"
    assert stream_url("172.14.1.20", "VMC5040") == "rtsp://172.14.1.20:555/live"


def test_model_support_marks_unverified_and_unsupported() -> None:
    assert model_support("VMC4070") == "unverified"
    assert model_support("VMC3083") == "unsupported"
    assert model_support("VMC4030P") == "tested-elsewhere"


def test_direct_listener_registers_and_reconnects() -> None:
    port = _free_port()
    HUB.start("127.0.0.1", port)
    camera = FakeArloCamera("127.0.0.1", port)
    camera.register()
    time.sleep(0.1)
    assert HUB.state == "registered"
    assert "TESTSERIAL01" in HUB.cameras
    camera.send_status()
    camera.register()
    assert HUB.cameras["TESTSERIAL01"].battery in {70, 77}


def test_malformed_input_does_not_register() -> None:
    port = _free_port()
    HUB.start("127.0.0.1", port)
    camera = FakeArloCamera("127.0.0.1", port)
    camera.send_raw(b"not-a-message")
    camera.send_raw(b"L:4 {bad")
    time.sleep(0.1)
    assert HUB.cameras == {}
    assert HUB.state == "waiting"


def test_never_registers_stays_waiting() -> None:
    port = _free_port()
    HUB.start("127.0.0.1", port)
    time.sleep(0.2)
    assert HUB.state == "waiting"
    assert HUB.list_cameras() == []


def test_listener_refuses_all_interfaces() -> None:
    try:
        HUB.start("0.0.0.0", _free_port())
        raised = False
    except RuntimeError:
        raised = True
    assert raised
