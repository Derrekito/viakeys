"""Edit state for one keyboard: the keymap read from it plus pending, unwritten changes."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .profile import Profile, save_backup


class Device(Protocol):
    layers: int
    protocol: int

    def read_keymap(self, rows: int, cols: int, /) -> list[list[list[int]]]: ...
    def set_keycode(self, layer: int, row: int, col: int, code: int, /) -> None: ...
    def write_keymap(self, keymap: list[list[list[int]]], /) -> None: ...
    def close(self) -> None: ...


class Session:
    def __init__(self, device: Device, profile: Profile):
        self.device = device
        self.profile = profile
        self.keymap = device.read_keymap(profile.rows, profile.cols)
        self.pending: dict[tuple[int, int, int], int] = {}

    @property
    def layers(self) -> int:
        return len(self.keymap)

    def stored(self, layer: int, row: int, col: int) -> int:
        return self.keymap[layer][row][col]

    def code(self, layer: int, row: int, col: int) -> int:
        return self.pending.get((layer, row, col), self.stored(layer, row, col))

    def set(self, layer: int, row: int, col: int, code: int) -> None:
        if code == self.stored(layer, row, col):
            self.pending.pop((layer, row, col), None)
        else:
            self.pending[(layer, row, col)] = code

    def revert(self, layer: int, row: int, col: int) -> None:
        self.pending.pop((layer, row, col), None)

    def write(self) -> Path:
        """Back up the keyboard's current keymap, then write every pending change."""
        backup = save_backup(self.profile, self.keymap, note="before viakeys write")
        for (l, r, c), code in sorted(self.pending.items()):
            self.device.set_keycode(l, r, c, code)
            self.keymap[l][r][c] = code
        self.pending.clear()
        return backup

    def reload(self) -> None:
        self.keymap = self.device.read_keymap(self.profile.rows, self.profile.cols)
        self.pending.clear()

    def restore(self, keymap: list[list[list[int]]]) -> Path:
        backup = save_backup(self.profile, self.keymap, note="before viakeys restore")
        self.device.write_keymap(keymap)
        self.reload()
        return backup
