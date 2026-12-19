"""QMK keycode names <-> 16-bit values, for VIA protocol 12+ (QMK 0.19 and later).

Older firmware (protocol < 12) shares the basic range (0x00-0xFF) and the
modifier combos; the layer, magic and lighting ranges differ and are shown as hex.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# ---------------------------------------------------------------- basic range
BASIC: dict[int, str] = {0x00: "KC_NO", 0x01: "KC_TRNS"}
for i in range(26):
    BASIC[0x04 + i] = "KC_" + chr(ord("A") + i)
for i in range(9):
    BASIC[0x1E + i] = f"KC_{i + 1}"
BASIC[0x27] = "KC_0"
BASIC.update(
    {
        0x28: "KC_ENT",
        0x29: "KC_ESC",
        0x2A: "KC_BSPC",
        0x2B: "KC_TAB",
        0x2C: "KC_SPC",
        0x2D: "KC_MINS",
        0x2E: "KC_EQL",
        0x2F: "KC_LBRC",
        0x30: "KC_RBRC",
        0x31: "KC_BSLS",
        0x32: "KC_NUHS",
        0x33: "KC_SCLN",
        0x34: "KC_QUOT",
        0x35: "KC_GRV",
        0x36: "KC_COMM",
        0x37: "KC_DOT",
        0x38: "KC_SLSH",
        0x39: "KC_CAPS",
    }
)
for i in range(12):
    BASIC[0x3A + i] = f"KC_F{i + 1}"
BASIC.update(
    {
        0x46: "KC_PSCR",
        0x47: "KC_SCRL",
        0x48: "KC_PAUS",
        0x49: "KC_INS",
        0x4A: "KC_HOME",
        0x4B: "KC_PGUP",
        0x4C: "KC_DEL",
        0x4D: "KC_END",
        0x4E: "KC_PGDN",
        0x4F: "KC_RGHT",
        0x50: "KC_LEFT",
        0x51: "KC_DOWN",
        0x52: "KC_UP",
        0x53: "KC_NUM",
        0x54: "KC_PSLS",
        0x55: "KC_PAST",
        0x56: "KC_PMNS",
        0x57: "KC_PPLS",
        0x58: "KC_PENT",
    }
)
for i in range(9):
    BASIC[0x59 + i] = f"KC_P{i + 1}"
BASIC.update({0x62: "KC_P0", 0x63: "KC_PDOT", 0x64: "KC_NUBS", 0x65: "KC_APP", 0x67: "KC_PEQL"})
for i in range(12):
    BASIC[0x68 + i] = f"KC_F{i + 13}"
for i in range(9):
    BASIC[0x87 + i] = f"KC_INT{i + 1}"
    BASIC[0x90 + i] = f"KC_LNG{i + 1}"
BASIC.update(
    {
        0xA5: "KC_PWR",
        0xA6: "KC_SLEP",
        0xA7: "KC_WAKE",
        0xA8: "KC_MUTE",
        0xA9: "KC_VOLU",
        0xAA: "KC_VOLD",
        0xAB: "KC_MNXT",
        0xAC: "KC_MPRV",
        0xAD: "KC_MSTP",
        0xAE: "KC_MPLY",
        0xAF: "KC_MSEL",
        0xB0: "KC_EJCT",
        0xB1: "KC_MAIL",
        0xB2: "KC_CALC",
        0xB3: "KC_MYCM",
        0xB4: "KC_WSCH",
        0xB5: "KC_WHOM",
        0xB6: "KC_WBAK",
        0xB7: "KC_WFWD",
        0xB8: "KC_WSTP",
        0xB9: "KC_WREF",
        0xBA: "KC_WFAV",
        0xBB: "KC_MFFD",
        0xBC: "KC_MRWD",
        0xBD: "KC_BRIU",
        0xBE: "KC_BRID",
        0xBF: "KC_CPNL",
        0xC0: "KC_ASST",
        0xC1: "KC_MCTL",
        0xC2: "KC_LPAD",
        0xE0: "KC_LCTL",
        0xE1: "KC_LSFT",
        0xE2: "KC_LALT",
        0xE3: "KC_LGUI",
        0xE4: "KC_RCTL",
        0xE5: "KC_RSFT",
        0xE6: "KC_RALT",
        0xE7: "KC_RGUI",
    }
)

# Extra spellings accepted when typing a keycode (all map to a BASIC value).
ALIASES: dict[str, int] = {
    "KC_TRANSPARENT": 0x01,
    "_______": 0x01,
    "XXXXXXX": 0x00,
    "KC_ENTER": 0x28,
    "KC_ESCAPE": 0x29,
    "KC_BACKSPACE": 0x2A,
    "KC_SPACE": 0x2C,
    "KC_MINUS": 0x2D,
    "KC_EQUAL": 0x2E,
    "KC_BACKSLASH": 0x31,
    "KC_SEMICOLON": 0x33,
    "KC_QUOTE": 0x34,
    "KC_GRAVE": 0x35,
    "KC_COMMA": 0x36,
    "KC_SLASH": 0x38,
    "KC_CAPS_LOCK": 0x39,
    "KC_CAPSLOCK": 0x39,
    "KC_DELETE": 0x4C,
    "KC_INSERT": 0x49,
    "KC_PAGE_UP": 0x4B,
    "KC_PAGE_DOWN": 0x4E,
    "KC_RIGHT": 0x4F,
    "KC_PRINT_SCREEN": 0x46,
    "KC_SCROLL_LOCK": 0x47,
    "KC_SLCK": 0x47,
    "KC_PAUSE": 0x48,
    "KC_LCTRL": 0xE0,
    "KC_RCTRL": 0xE4,
    "KC_LSHIFT": 0xE1,
    "KC_RSHIFT": 0xE5,
    "KC_LWIN": 0xE3,
    "KC_RWIN": 0xE7,
    "KC_LCMD": 0xE3,
    "KC_RCMD": 0xE7,
    "KC_LOPT": 0xE2,
    "KC_ROPT": 0xE6,
    "KC_ALGR": 0xE6,
    "KC_MENU": 0x65,
    "KC_WWW_HOME": 0xB5,
}

# Short cap labels where the plain name is unhelpful.
LABELS: dict[int, str] = {
    0x00: "",
    0x01: "▽",
    0x28: "Enter",
    0x29: "Esc",
    0x2A: "Bksp",
    0x2B: "Tab",
    0x2C: "Space",
    0x2D: "-",
    0x2E: "=",
    0x2F: "[",
    0x30: "]",
    0x31: "\\",
    0x33: ";",
    0x34: "'",
    0x35: "`",
    0x36: ",",
    0x37: ".",
    0x38: "/",
    0x39: "Caps",
    0x4C: "Del",
    0x49: "Ins",
    0x4A: "Home",
    0x4B: "PgUp",
    0x4D: "End",
    0x4E: "PgDn",
    0x4F: "→",
    0x50: "←",
    0x51: "↓",
    0x52: "↑",
    0xE0: "Ctrl",
    0xE1: "Shift",
    0xE2: "Alt",
    0xE3: "Win",
    0xE4: "RCtrl",
    0xE5: "RShift",
    0xE6: "RAlt",
    0xE7: "RWin",
    0xA8: "Mute",
    0xA9: "Vol+",
    0xAA: "Vol-",
    0xAB: "Next",
    0xAC: "Prev",
    0xAE: "Play",
    0xAD: "Stop",
    0xBD: "Bri+",
    0xBE: "Bri-",
    0x46: "PrtSc",
    0x48: "Pause",
    0x47: "ScrLk",
}

# ---------------------------------------------------------------- fixed ranges
MAGIC = [
    "CL_SWAP",
    "CL_NORM",
    "CL_TOGG",
    "CL_CAPS",
    "CL_CTRL",
    "AG_LSWP",
    "AG_LNRM",
    "AG_RSWP",
    "AG_RNRM",
    "GU_ON",
    "GU_OFF",
    "GU_TOGG",
    "GE_SWAP",
    "GE_NORM",
    "BS_SWAP",
    "BS_NORM",
    "BS_TOGG",
    "NK_ON",
    "NK_OFF",
    "NK_TOGG",
]
RGB = [
    "RGB_TOG",
    "RGB_MOD",
    "RGB_RMOD",
    "RGB_HUI",
    "RGB_HUD",
    "RGB_SAI",
    "RGB_SAD",
    "RGB_VAI",
    "RGB_VAD",
    "RGB_SPI",
    "RGB_SPD",
]
QUANTUM = {
    0x7C00: "QK_BOOT",
    0x7C01: "QK_REBOOT",
    0x7C02: "QK_DEBUG_TOGGLE",
    0x7C03: "QK_CLEAR_EEPROM",
    0x7C16: "QK_GESC",
}

BACKLIGHT = ["BL_ON", "BL_OFF", "BL_TOGG", "BL_DOWN", "BL_UP", "BL_STEP", "BL_BRTG"]

FIXED: dict[int, str] = {}
FIXED.update({0x7800 + i: n for i, n in enumerate(BACKLIGHT)})
FIXED.update({0x7000 + i: n for i, n in enumerate(MAGIC)})
FIXED.update({0x7820 + i: n for i, n in enumerate(RGB)})
FIXED.update(QUANTUM)

DANGEROUS = {0x7C00, 0x7C03}  # bootloader, clear EEPROM

LAYER_OPS = [
    (0x5200, "TO"),
    (0x5220, "MO"),
    (0x5240, "DF"),
    (0x5260, "TG"),
    (0x5280, "OSL"),
    (0x52C0, "TT"),
    (0x52E0, "PDF"),
]
OSM_BASE = 0x52A0
CUSTOM_BASE = 0x7E00  # VIA's CUSTOM(n) == 0x7E00 + n

MOD_BITS = {"CTL": 1, "SFT": 2, "ALT": 4, "GUI": 8}
MOD_FNS = {f"{side}{m}": bits | (0x10 if side == "R" else 0) for side in "LR" for m, bits in MOD_BITS.items()}
MOD_FNS.update(
    {
        "LCTRL": 1,
        "LSHIFT": 2,
        "LOPT": 4,
        "LCMD": 8,
        "LWIN": 8,
        "RCTRL": 0x11,
        "RSHIFT": 0x12,
        "ROPT": 0x14,
        "RCMD": 0x18,
        "RWIN": 0x18,
        "ALGR": 0x14,
    }
)
# Single-modifier MT shorthands, e.g. LCTL_T(KC_A).
MT_FNS = {f"{n}_T": v for n, v in MOD_FNS.items()}


@dataclass(frozen=True)
class Custom:
    """A vendor keycode a profile gives a name to."""

    code: int
    name: str
    title: str = ""
    short: str = ""


def _mods_str(mods: int) -> str:
    side = "R" if mods & 0x10 else "L"
    parts = [f"MOD_{side}{m}" for m, b in MOD_BITS.items() if mods & b]
    return "|".join(parts) or "0"


def _mod_wrap(mods: int, inner: str) -> str:
    side = "R" if mods & 0x10 else "L"
    for m, b in reversed(MOD_BITS.items()):
        if mods & b:
            inner = f"{side}{m}({inner})"
    return inner


def name(code: int, customs: dict[int, Custom] | None = None, proto: int = 12) -> str:
    """The canonical text for a keycode; parse(name(x)) == x."""
    if customs and code in customs:
        return customs[code].name
    if code in BASIC:
        return BASIC[code]
    if code < 0x100:
        return f"0x{code:04X}"
    if proto < 12 and code >= 0x2000:
        return f"0x{code:04X}"
    if code < 0x2000:
        return _mod_wrap((code >> 8) & 0x1F, name(code & 0xFF))
    if code < 0x4000:
        return f"MT({_mods_str((code >> 8) & 0x1F)},{name(code & 0xFF)})"
    if code < 0x5000:
        return f"LT({(code >> 8) & 0xF},{name(code & 0xFF)})"
    if code < 0x5200:
        return f"LM({(code >> 5) & 0xF},{_mods_str(code & 0x1F)})"
    for base, op in LAYER_OPS:
        if base <= code < base + 0x20:
            return f"{op}({code - base})"
    if OSM_BASE <= code < OSM_BASE + 0x20:
        return f"OSM({_mods_str(code - OSM_BASE)})"
    if 0x5700 <= code < 0x5800:
        return f"TD({code - 0x5700})"
    if 0x7700 <= code < 0x7780:
        return f"MACRO({code - 0x7700})"
    if code in FIXED:
        return FIXED[code]
    if CUSTOM_BASE <= code <= 0x7FFF:
        return f"CUSTOM({code - CUSTOM_BASE})"
    return f"0x{code:04X}"


SHORT: dict[int, str] = {
    0x7820: "RGB",
    0x7821: "RGB▶",
    0x7822: "RGB◀",
    0x7823: "Hue+",
    0x7824: "Hue-",
    0x7825: "Sat+",
    0x7826: "Sat-",
    0x7827: "Lit+",
    0x7828: "Lit-",
    0x7829: "Spd+",
    0x782A: "Spd-",
    0x700B: "WinLk",
    0x7013: "NKRO",
    0x7C00: "BOOT",
    0x7C01: "Rbt",
    0x7C03: "WIPE",
    0x7C16: "GEsc",
    0x7800: "BL on",
    0x7801: "BL off",
    0x7802: "BL",
    0x7803: "BL-",
    0x7804: "BL+",
    0x7805: "BL▶",
    0x7806: "Brth",
}


def _mods_short(mods: int) -> str:
    s = "".join(ch for ch, b in zip("CSAG", (1, 2, 4, 8), strict=True) if mods & b)
    return ("R" if mods & 0x10 else "") + s


def label(code: int, customs: dict[int, Custom] | None = None, proto: int = 12) -> str:
    """A short label for drawing on a key cap."""
    if customs and code in customs:
        c = customs[code]
        return c.short or c.name
    if code in LABELS:
        return LABELS[code]
    if code in SHORT:
        return SHORT[code]
    if proto >= 12 or code < 0x2000:
        if 0x100 <= code < 0x2000:
            return _mods_short((code >> 8) & 0x1F) + "-" + label(code & 0xFF)
        if 0x2000 <= code < 0x4000:
            return _mods_short((code >> 8) & 0x1F) + "/" + label(code & 0xFF)
        if 0x4000 <= code < 0x5000:
            return f"L{(code >> 8) & 0xF}/" + label(code & 0xFF)
        for base, op in LAYER_OPS:
            if base <= code < base + 0x20:
                return f"{op}{code - base}"
    n = name(code, customs, proto)
    n = re.sub(r"\bKC_", "", n)
    if n.startswith("CUSTOM("):
        return "C" + n[7:-1]
    return n


def describe(code: int, customs: dict[int, Custom] | None = None, proto: int = 12) -> str:
    """A sentence on what a keycode does, for the info panel."""
    if customs and code in customs and customs[code].title:
        return customs[code].title
    n = name(code, customs, proto)
    m = re.fullmatch(r"(TO|MO|DF|TG|OSL|TT|PDF)\((\d+)\)", n)
    if m:
        what = {
            "TO": "switch to layer {} (until another TO or a replug)",
            "MO": "layer {} while held",
            "DF": "make layer {} the default (until replug)",
            "TG": "toggle layer {} on/off",
            "OSL": "layer {} for the next key only",
            "TT": "layer {} while held, toggles on tap-tap",
            "PDF": "make layer {} the default, saved across replugs",
        }[m[1]]
        return what.format(m[2])
    if code == 0x00:
        return "does nothing"
    if code == 0x01:
        return "transparent: falls through to the layer below"
    if code == 0x7C00:
        return "DANGER: reboots the keyboard into its bootloader (flashing mode)"
    if code == 0x7C03:
        return "DANGER: wipes saved settings, including this keymap"
    if n.startswith("CUSTOM("):
        return "vendor keycode with no name in this profile"
    return n


# ---------------------------------------------------------------- parsing
class ParseError(ValueError):
    pass


_NAME_TO_CODE: dict[str, int] = {v: k for k, v in BASIC.items()}
_NAME_TO_CODE.update({v: k for k, v in FIXED.items()})
_NAME_TO_CODE.update(ALIASES)


def _split_args(s: str) -> list[str]:
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
            continue
        depth += ch == "("
        depth -= ch == ")"
        cur += ch
    out.append(cur)
    return [a.strip() for a in out]


def _parse_mods(s: str) -> int:
    mods = 0
    for part in s.replace(" ", "").split("|"):
        p = part.upper().removeprefix("MOD_")
        if p.isdigit():
            mods |= int(p)
        elif p in MOD_FNS:
            mods |= MOD_FNS[p]
        else:
            raise ParseError(f"unknown modifier {part!r}")
    return mods


def _int(s: str, hi: int, what: str) -> int:
    try:
        v = int(s, 0)
    except ValueError:
        raise ParseError(f"{what} must be a number, got {s!r}") from None
    if not 0 <= v <= hi:
        raise ParseError(f"{what} must be 0-{hi}")
    return v


def parse(text: str, customs: dict[int, Custom] | None = None) -> int:
    """Turn typed text (KC_A, a, MO(1), LCTL(KC_C), 0x7e58, a profile name...) into a code."""
    s = text.strip()
    if not s:
        raise ParseError("empty")
    if re.fullmatch(r"0[xX][0-9a-fA-F]{1,4}", s):
        return int(s, 16)
    up = s.upper()
    if customs:
        for c in customs.values():
            if c.name.upper() == up:
                return c.code
    m = re.fullmatch(r"([A-Za-z0-9_]+)\((.*)\)", s)
    if not m:
        if up in _NAME_TO_CODE:
            return _NAME_TO_CODE[up]
        if "KC_" + up in _NAME_TO_CODE:
            return _NAME_TO_CODE["KC_" + up]
        raise ParseError(f"unknown keycode {s!r}")
    fn, args = m[1].upper(), _split_args(m[2])

    def one() -> str:
        if len(args) != 1:
            raise ParseError(f"{fn} takes one argument")
        return args[0]

    def basic(a: str) -> int:
        v = parse(a, customs)
        if v > 0xFF:
            raise ParseError(f"{fn} needs a basic key, not {a!r}")
        return v

    for base, op in LAYER_OPS:
        if fn == op:
            return base + _int(one(), 31, "layer")
    if fn in MOD_FNS:
        inner = parse(one(), customs)
        if inner > 0x1FFF:
            raise ParseError(f"{fn} needs a basic key or another modifier wrap")
        mods = MOD_FNS[fn]
        if inner >= 0x100 and ((inner >> 8) & 0x10) != (mods & 0x10):
            raise ParseError("cannot mix left and right modifiers in one keycode")
        return inner | (mods << 8)
    if fn in MT_FNS:
        return 0x2000 | (MT_FNS[fn] << 8) | basic(one())
    if fn == "MT":
        if len(args) != 2:
            raise ParseError("MT(mods, key)")
        return 0x2000 | (_parse_mods(args[0]) << 8) | basic(args[1])
    if fn == "LT":
        if len(args) != 2:
            raise ParseError("LT(layer, key)")
        return 0x4000 | (_int(args[0], 15, "layer") << 8) | basic(args[1])
    if fn == "LM":
        if len(args) != 2:
            raise ParseError("LM(layer, mods)")
        return 0x5000 | (_int(args[0], 15, "layer") << 5) | _parse_mods(args[1])
    if fn == "OSM":
        return OSM_BASE | _parse_mods(one())
    if fn == "TD":
        return 0x5700 + _int(one(), 255, "tap dance")
    if fn in ("MACRO", "M"):
        return 0x7700 + _int(one(), 127, "macro")
    if fn in ("CUSTOM", "USER"):
        return CUSTOM_BASE + _int(one(), 0x1FF, "custom index")
    raise ParseError(f"unknown function {fn}")


def catalog(layers: int, customs: dict[int, Custom] | None = None) -> list[tuple[str, str]]:
    """(text, hint) pairs offered in the key picker."""
    out: list[tuple[str, str]] = []
    for c in (customs or {}).values():
        out.append((c.name, c.title or f"vendor 0x{c.code:04X}"))
    for code, n in BASIC.items():
        out.append((n, describe(code)))
    for base, op in LAYER_OPS:
        for i in range(layers):
            out.append((f"{op}({i})", describe(base + i)))
    for code, n in FIXED.items():
        out.append((n, describe(code)))
    return out
