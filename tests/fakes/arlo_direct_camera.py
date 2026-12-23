from __future__ import annotations

import socket
import threading
import time

from adapters.arlo_protocol import decode_messages, encode_message


class FakeArloCamera:
    def __init__(self, hub_host: str, hub_port: int, serial: str = "TESTSERIAL01", model: str = "VMC4030P") -> None:
        self.hub_host = hub_host
        self.hub_port = hub_port
        self.serial = serial
        self.model = model
        self.commands: list[dict] = []
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def start_command_port(self, port: int = 4000) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", port))
        sock.listen(4)
        sock.settimeout(0.3)
        self._sock = sock
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._sock:
            self._sock.close()

    def _serve(self) -> None:
        assert self._sock is not None
        while not self._stop.is_set():
            try:
                conn, _addr = self._sock.accept()
            except OSError:
                break
            with conn:
                data = conn.recv(4096)
                messages, _ = decode_messages(data)
                self.commands.extend(messages)
                if messages:
                    conn.sendall(encode_message({"Type": "response", "ID": messages[0].get("ID"), "Response": "Ack"}))

    def register(self) -> None:
        payload = {
            "Type": "registration",
            "ID": 1,
            "SystemSerialNumber": self.serial,
            "SystemModelNumber": self.model,
            "BatPercent": 77,
            "SignalStrengthIndicator": 4,
        }
        self._send(encode_message(payload))

    def send_status(self) -> None:
        self._send(
            encode_message(
                {
                    "Type": "status",
                    "ID": 2,
                    "SystemSerialNumber": self.serial,
                    "BatPercent": 70,
                    "SignalStrengthIndicator": 3,
                }
            )
        )

    def send_raw(self, data: bytes) -> None:
        self._send(data)

    def _send(self, data: bytes) -> None:
        with socket.create_connection((self.hub_host, self.hub_port), timeout=3) as sock:
            sock.sendall(data)
            sock.recv(4096)
        time.sleep(0.05)
