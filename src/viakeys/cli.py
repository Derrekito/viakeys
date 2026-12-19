"""viakeys: edit the keymap of any VIA keyboard from the terminal."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import NoReturn

from . import keycodes as kc
from .device import DeviceError, HidInfo, Keyboard, find_devices
from .profile import (
    Profile,
    all_profiles,
    data_dir,
    find_profile,
    grid,
    import_via,
    latest_backups,
    load_backup,
    save_backup,
)

LAST = "last_keyboard"


def _last_used() -> str:
    try:
        return (data_dir() / LAST).read_text().strip()
    except OSError:
        return ""


def _remember(info: HidInfo) -> None:
    try:
        data_dir().mkdir(parents=True, exist_ok=True)
        (data_dir() / LAST).write_text(f"{info.vid:04x}:{info.pid:04x}\n")
    except OSError:
        pass


UDEV_PATH = "/etc/udev/rules.d/60-viakeys.rules"


def _die(msg: str) -> NoReturn:
    print(f"viakeys: {msg}", file=sys.stderr)
    sys.exit(1)


def _pick_device(args) -> HidInfo:
    devs = find_devices()
    if args.device:
        devs = [d for d in devs if d.path == args.device]
        if not devs:
            _die(f"{args.device} is not a VIA keyboard (see `viakeys list`)")
    if not devs:
        _die("no VIA keyboard found. Plugged in, and in wired/USB mode?")
    # Prefer keyboards we have a profile for (unless --matrix asks for a bare grid).
    last = _last_used()
    devs.sort(
        key=lambda d: (
            find_profile(d.vid, d.pid) is None and not args.matrix,
            not d.accessible,
            f"{d.vid:04x}:{d.pid:04x}" != last,
        )
    )
    info = devs[0]
    if not info.accessible:
        _die(
            f"no permission to open {info.path}. Run install.sh from the viakeys source\n"
            f"directory (it installs the udev rule), then unplug and replug the keyboard."
        )
    return info


def _profile_for(info: HidInfo, args) -> Profile:
    p = find_profile(info.vid, info.pid)
    if p:
        return p
    if args.matrix:
        rows, cols = (int(n) for n in args.matrix.lower().split("x"))
        return grid(info.vid, info.pid, info.name, rows, cols)
    _die(
        f"no profile for {info.name} ({info.vid:04x}:{info.pid:04x}).\n"
        f"Import its VIA definition JSON (from the vendor, or github.com/the-via/keyboards):\n"
        f"  viakeys import path/to/keyboard.json\n"
        f"or open it as a bare grid if you know its matrix size: viakeys --matrix 5x15"
    )


def _open(args) -> tuple[Keyboard, Profile]:
    info = _pick_device(args)
    prof = _profile_for(info, args)
    try:
        return Keyboard(info), prof
    except DeviceError as e:
        _die(str(e))


def cmd_tui(args) -> None:
    from .session import Session
    from .tui import ViakeysApp

    kb, prof = _open(args)

    def list_boards():
        return [(d, find_profile(d.vid, d.pid)) for d in find_devices()]

    def open_board(info, profile):
        session = Session(Keyboard(info), profile)
        _remember(info)
        return session

    _remember(kb.info)
    app = ViakeysApp(Session(kb, prof), list_boards, open_board, path=kb.info.path)
    try:
        app.run()
    finally:
        app.session.device.close()


def cmd_list(args) -> None:
    devs = find_devices()
    if not devs:
        print("No VIA keyboards connected.")
    for d in devs:
        p = find_profile(d.vid, d.pid)
        access = "ok" if d.accessible else "NO ACCESS (run install.sh, then replug)"
        print(f"{d.path}  {d.vid:04x}:{d.pid:04x}  {d.name}")
        print(f"    profile: {p.name + '  [' + p.source + ']' if p else 'none'}   access: {access}")
    print("\nProfiles:")
    for p in all_profiles():
        print(f"  {p.vid:04x}:{p.pid:04x}  {p.name}  [{p.source}]")


def cmd_dump(args) -> None:
    kb, prof = _open(args)
    with kb:
        km = kb.read_keymap(prof.rows, prof.cols)
        print(f"{prof.name}: VIA protocol {kb.protocol}, {kb.layers} layers, {prof.rows}x{prof.cols} matrix")
    layers = [args.layer] if args.layer is not None else range(len(km))
    for l in layers:
        nm = prof.layer_name(l)
        print(f"\n== layer {l}{' — ' + nm if nm else ''}")
        for k in sorted(prof.keys, key=lambda k: (k.y, k.x)):
            code = km[l][k.row][k.col]
            if args.all or code not in (0, 1) or l == 0:
                print(
                    f"  r{k.row:<2}c{k.col:<3}{kc.name(code, prof.customs, kb.protocol):<28}"
                    f"{kc.describe(code, prof.customs, kb.protocol) if code > 0xFF else ''}"
                )


def cmd_backup(args) -> None:
    kb, prof = _open(args)
    with kb:
        km = kb.read_keymap(prof.rows, prof.cols)
    print(save_backup(prof, km, note=args.note or "manual backup"))


def cmd_restore(args) -> None:
    kb, prof = _open(args)
    path = Path(args.file) if args.file else next(iter(latest_backups(prof.vid, prof.pid, 1)), None)
    if not path:
        _die("no backup given and none saved for this keyboard")
    data = load_backup(path)
    with kb:
        if (data["vid"], data["pid"]) != (prof.vid, prof.pid):
            _die("that backup is for a different keyboard")
        if not args.yes and input(f"Overwrite the keyboard's keymap with {path}? [y/N] ").lower() != "y":
            return
        pre = save_backup(prof, kb.read_keymap(prof.rows, prof.cols), note="before restore")
        kb.write_keymap(data["layers"])
    print(f"Restored and verified. The replaced keymap is saved at {pre}")


def cmd_set(args) -> None:
    kb, prof = _open(args)
    try:
        code = kc.parse(args.keycode, prof.customs)
    except kc.ParseError as e:
        _die(str(e))
    with kb:
        km = kb.read_keymap(prof.rows, prof.cols)
        old = km[args.layer][args.row][args.col]
        pre = save_backup(prof, km, note="before viakeys set")
        kb.set_keycode(args.layer, args.row, args.col, code)
    print(
        f"layer {args.layer} r{args.row}c{args.col}: {kc.name(old, prof.customs)} -> "
        f"{kc.name(code, prof.customs)}  (backup: {pre})"
    )


def cmd_import(args) -> None:
    pid = int(args.pid, 16) if args.pid else None
    try:
        dest = import_via(Path(args.file), pid)
    except (OSError, ValueError, KeyError) as e:
        _die(f"cannot import {args.file}: {e}")
    print(f"Profile saved to {dest}")
    print("Re-run install.sh so the udev rule covers this keyboard.")


def cmd_udev(args) -> None:
    ids = {(d.vid, d.pid) for d in find_devices()} | {(p.vid, p.pid) for p in all_profiles()}
    print("# viakeys: let the logged-in user talk to VIA keyboards (raw HID)")
    for vid, pid in sorted(ids):
        print(
            f'KERNEL=="hidraw*", SUBSYSTEM=="hidraw", ATTRS{{idVendor}}=="{vid:04x}", '
            f'ATTRS{{idProduct}}=="{pid:04x}", TAG+="uaccess"'
        )


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="viakeys", description=__doc__)
    ap.add_argument("--device", help="hidraw path, when several VIA keyboards are plugged in")
    ap.add_argument("--matrix", help="ROWSxCOLS, to open a keyboard that has no profile as a grid")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("list", help="connected VIA keyboards and known profiles")
    p = sub.add_parser("dump", help="print the keymap")
    p.add_argument("--layer", type=int)
    p.add_argument("--all", action="store_true", help="include transparent/empty keys")
    p = sub.add_parser("backup", help="save the keyboard's keymap to a file")
    p.add_argument("--note")
    p = sub.add_parser("restore", help="write a saved keymap back (default: newest backup)")
    p.add_argument("file", nargs="?")
    p.add_argument("-y", "--yes", action="store_true")
    p = sub.add_parser("set", help="set one key: viakeys set LAYER ROW COL KEYCODE")
    p.add_argument("layer", type=int)
    p.add_argument("row", type=int)
    p.add_argument("col", type=int)
    p.add_argument("keycode")
    p = sub.add_parser("import", help="add a VIA definition JSON as a profile")
    p.add_argument("file")
    p.add_argument("--pid", help="override productId (hex), when your unit's id differs")
    sub.add_parser("udev", help="print a udev rule giving your user access to these keyboards")
    args = ap.parse_args(argv)
    {
        "list": cmd_list,
        "dump": cmd_dump,
        "backup": cmd_backup,
        "restore": cmd_restore,
        "set": cmd_set,
        "import": cmd_import,
        "udev": cmd_udev,
        None: cmd_tui,
    }[args.cmd](args)


if __name__ == "__main__":
    main()
