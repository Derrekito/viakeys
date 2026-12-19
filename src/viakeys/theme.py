"""Colours: follow the active Omarchy theme, live, or fall back to a built-in palette.

Omarchy writes the active theme's palette to ~/.local/state/omarchy/current/theme/colors.toml
and bumps theme.generation on every `omarchy theme set`, so polling that file is enough
to recolour a running viakeys when the theme changes.

Key caps use these extra theme variables (also usable in markup as [$vk-layer] etc.):
  vk-layer    layer keys (MO/TO/LT...)      vk-vendor   vendor/custom keycodes
  vk-setting  magic/lighting/system codes   vk-mod      modifier combos, mod-taps
  vk-muted    transparent/empty keys, key borders
  vk-pending  unwritten changes             vk-danger   bootloader / wipe keys
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

from textual.theme import Theme


def _state() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / "omarchy/current"


# Used when Omarchy isn't there (Rose Pine Moon-ish, readable on dark terminals).
FALLBACK = {
    "mode": "dark",
    "accent": "#9ccfd8",
    "muted": "#6e6a86",
    "background": "#232136",
    "dark_background": "#1b1a2a",
    "lighter_background": "#393552",
    "foreground": "#e0def4",
    "red": "#eb6f92",
    "yellow": "#f6c177",
    "green": "#3e8fb0",
    "cyan": "#ea9a97",
    "blue": "#9ccfd8",
    "magenta": "#c4a7e7",
}


def generation() -> str:
    """Changes whenever Omarchy applies a theme."""
    gen_file, colors = _state() / "theme.generation", _state() / "theme/colors.toml"
    for f in (gen_file, colors):
        try:
            st = f.stat()
            return f"{f}:{st.st_mtime_ns}:{f.read_text().strip() if f == gen_file else ''}"
        except OSError:
            continue
    return ""


def omarchy_palette() -> dict[str, str] | None:
    try:
        with (_state() / "theme/colors.toml").open("rb") as f:
            data = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return None
    if not isinstance(data.get("background"), str) or not isinstance(data.get("foreground"), str):
        return None
    return {k: v for k, v in data.items() if isinstance(v, str)}


def build(palette: dict[str, str], name: str) -> Theme:
    p = {**FALLBACK, **palette}
    dark = p.get("mode", "dark") != "light"
    return Theme(
        name=name,
        primary=p["accent"],
        secondary=p["magenta"],
        accent=p["accent"],
        warning=p["yellow"],
        error=p["red"],
        success=p["green"],
        foreground=p["foreground"],
        background=p["background"],
        surface=p.get("dark_background", p["background"]),
        panel=p.get("lighter_background", p["background"]),
        dark=dark,
        variables={
            "vk-layer": p["magenta"],
            "vk-vendor": p["cyan"],
            "vk-setting": p["blue"],
            "vk-mod": p["green"],
            "vk-muted": p.get("muted", p.get("dark_foreground", "#808080")),
            "vk-pending": p["yellow"],
            "vk-danger": p["red"],
            "vk-danger-text": p["background"],
            "footer-key-foreground": p["accent"],
        },
    )


def current(serial: int) -> tuple[Theme, str]:
    """The theme to use now, and a short description of where it came from."""
    pal = omarchy_palette()
    if pal is None:
        return build({}, "viakeys"), "built-in"
    try:
        label = (_state() / "theme.name").read_text().strip()
    except OSError:
        label = "Omarchy"
    # A fresh name per change: re-selecting the same theme name would not repaint.
    return build(pal, f"omarchy-{serial}"), label
