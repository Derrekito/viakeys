"""Talking to a VIA keyboard over its raw HID interface (/dev/hidrawN).

Each request and reply is a 32-byte report; the first byte is the command id.
"""

from __future__ import annotations

import os
import select
from dataclasses import dataclass
from pathlib import Path

CMD_PROTOCOL_VERSION = 0x01
CMD_GET_KEYCODE = 0x04
CMD_SET_KEYCODE = 0x05
CMD_LAYER_COUNT = 0x11
CMD_GET_BUFFER = 0x12
CMD_SET_BUFFER = 0x13
CMD_UNHANDLED = 0xFF

REPORT = 32
CHUNK = 28  # payload bytes per buffer read/write


class DeviceError(RuntimeError):
    pass


@dataclass(frozen=True)
class HidInfo:
    path: str
    vid: int
    pid: int
    name: str

    @property
    def accessible(self) -> bool:
        return os.access(self.path, os.R_OK | os.W_OK)


def _is_via(descriptor: bytes) -> bool:
    # Usage Page 0xFF60, Usage 0x61: the QMK raw HID interface VIA uses.
    return b"\x06\x60\xff" in descriptor and b"\x09\x61" in descriptor


def find_devices(sys_root: str = "/sys/class/hidraw") -> list[HidInfo]:
    found = []
    root = Path(sys_root)
    if not root.exists():
        return found
    for node in sorted(root.iterdir(), key=lambda p: int(p.name.removeprefix("hidraw") or 0)):
        dev = node / "device"
        try:
            desc = (dev / "report_descriptor").read_bytes()
            uevent = (dev / "uevent").read_text()
        except OSError:
            continue
        if not _is_via(desc):
            continue
        props = dict(line.split("=", 1) for line in uevent.splitlines() if "=" in line)
        try:
            _bus, vid, pid = props["HID_ID"].split(":")
        except (KeyError, ValueError):
            continue
        found.append(HidInfo(f"/dev/{node.name}", int(vid, 16), int(pid, 16),
                             props.get("HID_NAME", "?")))
    return found


class Keyboard:
    """A VIA keyboard. Keymap layout is layer-major: [layer][row][col]."""

    def __init__(self, info: HidInfo, timeout: float = 1.0):
        self.info = info
        self.timeout = timeout
        try:
            self.fd = os.open(info.path, os.O_RDWR)
        except PermissionError:
            raise DeviceError(
                f"no permission to open {info.path}; run install.sh to install the udev rule"
            ) from None
        self.protocol = self._u16(self.cmd(CMD_PROTOCOL_VERSION), 1)
        self.layers = self.cmd(CMD_LAYER_COUNT)[1]

    def close(self) -> None:
        os.close(self.fd)

    def __enter__(self) -> Keyboard:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    @staticmethod
    def _u16(b: bytes, i: int) -> int:
        return (b[i] << 8) | b[i + 1]

    def cmd(self, *payload: int) -> bytes:
        msg = bytes(payload).ljust(REPORT, b"\0")
        try:
            os.write(self.fd, b"\0" + msg)  # leading 0 = report id
        except OSError as e:
            raise DeviceError(f"write failed: {e}") from None
        while True:
            ready, _, _ = select.select([self.fd], [], [], self.timeout)
            if not ready:
                raise DeviceError("keyboard did not answer")
            reply = os.read(self.fd, REPORT)
            if reply[:1] == bytes([CMD_UNHANDLED]):
                raise DeviceError(f"keyboard does not support command 0x{payload[0]:02X}")
            if reply[:1] == bytes([payload[0]]):
                return reply

    # -- keymap -------------------------------------------------------------
    def read_keymap(self, rows: int, cols: int) -> list[list[list[int]]]:
        size = self.layers * rows * cols * 2
        buf = bytearray()
        while len(buf) < size:
            n = min(CHUNK, size - len(buf))
            off = len(buf)
            reply = self.cmd(CMD_GET_BUFFER, off >> 8, off & 0xFF, n)
            buf += reply[4:4 + n]
        flat = [(buf[i] << 8) | buf[i + 1] for i in range(0, size, 2)]
        per = rows * cols
        return [[flat[l * per + r * cols:l * per + (r + 1) * cols] for r in range(rows)]
                for l in range(self.layers)]

    def get_keycode(self, layer: int, row: int, col: int) -> int:
        return self._u16(self.cmd(CMD_GET_KEYCODE, layer, row, col), 4)

    def set_keycode(self, layer: int, row: int, col: int, code: int) -> None:
        self.cmd(CMD_SET_KEYCODE, layer, row, col, code >> 8, code & 0xFF)
        got = self.get_keycode(layer, row, col)
        if got != code:
            raise DeviceError(
                f"layer {layer} ({row},{col}): wrote 0x{code:04X}, keyboard has 0x{got:04X}")

    def write_keymap(self, keymap: list[list[list[int]]]) -> None:
        """Write a whole keymap (used by restore) and verify it."""
        if len(keymap) != self.layers:
            raise DeviceError(f"keymap has {len(keymap)} layers, keyboard has {self.layers}")
        buf = bytearray()
        for layer in keymap:
            for row in layer:
                for code in row:
                    buf += bytes([code >> 8, code & 0xFF])
        for off in range(0, len(buf), CHUNK):
            chunk = buf[off:off + CHUNK]
            self.cmd(CMD_SET_BUFFER, off >> 8, off & 0xFF, len(chunk), *chunk)
        rows, cols = len(keymap[0]), len(keymap[0][0])
        if self.read_keymap(rows, cols) != keymap:
            raise DeviceError("verify after restore failed: keyboard differs from backup")
