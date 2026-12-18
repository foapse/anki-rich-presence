"""Minimal Discord Rich Presence client over Discord's local IPC socket.

No third-party dependencies and no asyncio, so it runs safely in a plain
background thread inside Anki.
"""

from __future__ import annotations

import json
import os
import socket
import struct
import sys
import uuid
from typing import Any, Optional

OP_HANDSHAKE = 0
OP_FRAME = 1
OP_CLOSE = 2
OP_PING = 3
OP_PONG = 4

SOCKET_TIMEOUT = 5.0


class DiscordIPCError(Exception):
    pass


class DiscordAPIError(Exception):
    pass


def _candidate_paths() -> list[str]:
    if sys.platform == "win32":
        return [rf"\\?\pipe\discord-ipc-{i}" for i in range(10)]

    bases = [os.environ.get(k) for k in ("XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP")]
    bases.append("/tmp")
    # Plain install, Flatpak, Snap, Vesktop (Flatpak)
    subdirs = (
        "",
        "app/com.discordapp.Discord",
        "snap.discord",
        ".flatpak/dev.vencord.Vesktop/xdg-run",
    )
    paths: list[str] = []
    for base in bases:
        if not base:
            continue
        for sub in subdirs:
            for i in range(10):
                path = os.path.join(base, sub, f"discord-ipc-{i}")
                if path not in paths and os.path.exists(path):
                    paths.append(path)
    return paths


class DiscordIPC:
    def __init__(self, client_id: str) -> None:
        self.client_id = client_id
        self._pipe: Any = None  # Windows
        self._sock: Optional[socket.socket] = None  # Linux / macOS

    @property
    def connected(self) -> bool:
        return self._pipe is not None or self._sock is not None

    def connect(self) -> None:
        self.close()
        last_error: Optional[Exception] = None
        for path in _candidate_paths():
            try:
                self._open(path)
            except OSError as e:
                last_error = e
                continue
            try:
                self._handshake()
                return
            except DiscordAPIError:
                self.close()
                raise
            except (OSError, ValueError, DiscordIPCError) as e:
                self.close()
                last_error = e
        raise DiscordIPCError(f"Discord is not running or not reachable ({last_error})")

    def set_activity(self, activity: Optional[dict]) -> None:
        args: dict[str, Any] = {"pid": os.getpid()}
        if activity is not None:
            args["activity"] = activity
        payload = {"cmd": "SET_ACTIVITY", "args": args, "nonce": str(uuid.uuid4())}
        try:
            self._send(OP_FRAME, payload)
            op, data = self._recv()
        except (OSError, ValueError) as e:
            self.close()
            raise DiscordIPCError(str(e)) from e
        if op == OP_CLOSE:
            self.close()
            raise DiscordIPCError(f"Discord closed the connection: {data}")
        if data.get("evt") == "ERROR":
            raise DiscordAPIError((data.get("data") or {}).get("message", str(data)))

    def close(self) -> None:
        for conn in (self._pipe, self._sock):
            if conn is not None:
                try:
                    conn.close()
                except OSError:
                    pass
        self._pipe = None
        self._sock = None

    def _open(self, path: str) -> None:
        if sys.platform == "win32":
            self._pipe = open(path, "r+b", buffering=0)
        else:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(SOCKET_TIMEOUT)
            try:
                sock.connect(path)
            except OSError:
                sock.close()
                raise
            self._sock = sock

    def _handshake(self) -> None:
        self._send(OP_HANDSHAKE, {"v": 1, "client_id": self.client_id})
        op, data = self._recv()
        if op == OP_CLOSE:
            raise DiscordAPIError(data.get("message") or str(data))
        if data.get("evt") != "READY":
            raise DiscordIPCError(f"Unexpected handshake reply: {data}")

    def _send(self, op: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._write(struct.pack("<II", op, len(body)) + body)

    def _recv(self) -> tuple[int, dict]:
        while True:
            op, length = struct.unpack("<II", self._read_exact(8))
            body = self._read_exact(length)
            data = json.loads(body.decode("utf-8")) if body else {}
            if op == OP_PING:
                self._send(OP_PONG, data)
                continue
            return op, data

    def _write(self, data: bytes) -> None:
        if self._sock is not None:
            self._sock.sendall(data)
            return
        if self._pipe is None:
            raise DiscordIPCError("Not connected")
        view = memoryview(data)
        while view:
            written = self._pipe.write(view)
            if not written:
                raise DiscordIPCError("Write to Discord pipe failed")
            view = view[written:]

    def _read_exact(self, size: int) -> bytes:
        buf = b""
        while len(buf) < size:
            if self._sock is not None:
                chunk = self._sock.recv(size - len(buf))
            elif self._pipe is not None:
                chunk = self._pipe.read(size - len(buf))
            else:
                raise DiscordIPCError("Not connected")
            if not chunk:
                raise DiscordIPCError("Discord closed the connection")
            buf += chunk
        return buf
