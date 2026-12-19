"""Keyboard profiles: a VIA definition JSON plus a few viakeys extras.

A profile file is a standard VIA definition (name, vendorId, productId, matrix,
layouts.keymap in KLE format, customKeycodes) so any VIA JSON imports as-is.
Optional extras:

  "customKeycodes": [{"name": "RK_FROW", "title": "...", "shortName": "#⇄F", "code": "0x7E58"}]
      "code" pins an entry to a value; without it entry i is CUSTOM(i) = 0x7E00 + i, as in VIA.
  "viakeys": {"layerNames": ["Base", "Fn", ...]}
"""

from __future__ import annotations

import json
import os
import re
import shutil
import time
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from .keycodes import CUSTOM_BASE, Custom


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "viakeys"


def data_dir() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "viakeys"


@dataclass(frozen=True)
class Key:
    row: int
    col: int
    x: float
    y: float
    w: float = 1.0
    h: float = 1.0


@dataclass
class Profile:
    name: str
    vid: int
    pid: int
    rows: int
    cols: int
    keys: list[Key]
    customs: dict[int, Custom] = field(default_factory=dict)
    layer_names: list[str] = field(default_factory=list)
    source: str = ""

    def layer_name(self, i: int) -> str:
        return self.layer_names[i] if i < len(self.layer_names) and self.layer_names[i] else ""

    @property
    def width(self) -> float:
        return max((k.x + k.w for k in self.keys), default=0)

    @property
    def height(self) -> float:
        return max((k.y + k.h for k in self.keys), default=0)


def _hexint(v) -> int:
    return int(v, 16) if isinstance(v, str) else int(v)


def parse_kle(rows: list) -> list[Key]:
    """Read key positions from a KLE layout as VIA uses it.

    Legend 0 is "row,col". Legend 8, when present, is "option,choice" for
    alternative layouts; only choice 0 of each option is kept.
    """
    keys: list[Key] = []
    y = 0.0
    for row in rows:
        if not isinstance(row, list):
            continue  # KLE metadata object
        x, w, h, decal = 0.0, 1.0, 1.0, False
        for item in row:
            if isinstance(item, dict):
                x += item.get("x", 0)
                y += item.get("y", 0)
                w = item.get("w", w)
                h = item.get("h", h)
                decal = item.get("d", decal)
                continue
            legends = str(item).split("\n")
            m = re.fullmatch(r"\s*(\d+)\s*,\s*(\d+)\s*", legends[0])
            opt = legends[8] if len(legends) > 8 else ""
            om = re.fullmatch(r"\s*(\d+)\s*,\s*(\d+)\s*", opt)
            if m and not decal and (not om or om[2] == "0"):
                keys.append(Key(int(m[1]), int(m[2]), x, y, w, h))
            x += w
            w, h, decal = 1.0, 1.0, False
        y += 1
    if keys:  # alternative layouts may sit off to the side; normalise to origin
        x0 = min(k.x for k in keys)
        y0 = min(k.y for k in keys)
        keys = [Key(k.row, k.col, k.x - x0, k.y - y0, k.w, k.h) for k in keys]
    return keys


def from_via(data: dict, source: str = "") -> Profile:
    customs: dict[int, Custom] = {}
    for i, c in enumerate(data.get("customKeycodes") or []):
        code = _hexint(c["code"]) if "code" in c else CUSTOM_BASE + i
        customs[code] = Custom(
            code, c.get("name") or f"CUSTOM({code - CUSTOM_BASE})", c.get("title", ""), c.get("shortName", "")
        )
    extras = data.get("viakeys") or {}
    return Profile(
        name=data["name"],
        vid=_hexint(data["vendorId"]),
        pid=_hexint(data["productId"]),
        rows=data["matrix"]["rows"],
        cols=data["matrix"]["cols"],
        keys=parse_kle(data["layouts"]["keymap"]),
        customs=customs,
        layer_names=list(extras.get("layerNames") or []),
        source=source,
    )


def grid(vid: int, pid: int, name: str, rows: int, cols: int) -> Profile:
    """A plain matrix grid for a keyboard with no profile."""
    keys = [Key(r, c, float(c), float(r)) for r in range(rows) for c in range(cols)]
    return Profile(name, vid, pid, rows, cols, keys, source="generic grid")


def _profile_files() -> list[tuple[str, str]]:
    """(text, source) for bundled then user profiles; user files win on a vid/pid tie."""
    out = []
    for f in sorted(resources.files("viakeys.profiles").iterdir(), key=lambda f: f.name):
        if f.name.endswith(".json"):
            out.append((f.read_text(), f"bundled:{f.name}"))
    user = config_dir() / "profiles"
    if user.is_dir():
        for f in sorted(user.glob("*.json")):
            out.append((f.read_text(), str(f)))
    return out


def all_profiles() -> list[Profile]:
    by_id: dict[tuple[int, int], Profile] = {}
    for text, source in _profile_files():
        try:
            p = from_via(json.loads(text), source)
        except (ValueError, KeyError, TypeError) as e:
            print(f"viakeys: skipping bad profile {source}: {e}")
            continue
        by_id[(p.vid, p.pid)] = p
    return list(by_id.values())


def find_profile(vid: int, pid: int) -> Profile | None:
    for p in all_profiles():
        if (p.vid, p.pid) == (vid, pid):
            return p
    return None


def import_via(path: Path, pid: int | None = None) -> Path:
    """Copy a VIA definition into the user profile dir, optionally re-targeting its product id."""
    data = json.loads(path.read_text())
    if pid is not None:
        data["productId"] = f"0x{pid:04X}"
    p = from_via(data)  # validates
    if not p.keys:
        raise ValueError("definition has no keys in layouts.keymap")
    dest_dir = config_dir() / "profiles"
    dest_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "_", p.name.lower()).strip("_")
    dest = dest_dir / f"{slug}_{p.vid:04x}_{p.pid:04x}.json"
    dest.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return dest


# ---------------------------------------------------------------- backups
def backup_dir(vid: int, pid: int) -> Path:
    return data_dir() / "backups" / f"{vid:04x}_{pid:04x}"


def save_backup(profile: Profile, keymap: list[list[list[int]]], note: str = "") -> Path:
    d = backup_dir(profile.vid, profile.pid)
    d.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = d / f"{stamp}.json"
    n = 1
    while path.exists():
        path = d / f"{stamp}-{n}.json"
        n += 1
    path.write_text(
        json.dumps(
            {
                "keyboard": profile.name,
                "vendorId": f"0x{profile.vid:04X}",
                "productId": f"0x{profile.pid:04X}",
                "rows": profile.rows,
                "cols": profile.cols,
                "note": note,
                "saved": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "layers": [[[f"0x{c:04X}" for c in row] for row in layer] for layer in keymap],
            },
            indent=1,
        )
        + "\n"
    )
    return path


def load_backup(path: Path) -> dict:
    data = json.loads(path.read_text())
    data["layers"] = [[[int(c, 16) for c in row] for row in layer] for layer in data["layers"]]
    data["vid"] = int(data["vendorId"], 16)
    data["pid"] = int(data["productId"], 16)
    return data


def latest_backups(vid: int, pid: int, n: int = 10) -> list[Path]:
    d = backup_dir(vid, pid)
    return sorted(d.glob("*.json"), reverse=True)[:n] if d.is_dir() else []


def copy_profile_to_user(p: Profile) -> Path | None:
    """Copy a bundled profile into the user dir so it can be edited."""
    if not p.source.startswith("bundled:"):
        return None
    src = resources.files("viakeys.profiles") / p.source.removeprefix("bundled:")
    dest = config_dir() / "profiles" / src.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    with resources.as_file(src) as f:
        shutil.copyfile(f, dest)
    return dest
