# viakeys

[![CI](https://github.com/Derrekito/viakeys/actions/workflows/ci.yml/badge.svg)](https://github.com/Derrekito/viakeys/actions/workflows/ci.yml)

Edit the keymap of any VIA keyboard from the terminal. It sends the same raw-HID
commands as usevia.app, so it works on stock VIA firmware: no flashing.

## Install

    ./install.sh              # the viakeys command + a udev rule so no sudo is needed
    ./install.sh --dry-run    # show what it would do
    ./install.sh --uninstall

It also installs `viakeys-float` (viakeys in its own foot window) and a
"Keymap Editor" desktop entry. On Omarchy it adds `~/.config/hypr/viakeys.lua`
(required from `hyprland.lua`): the window floats centered, and **SUPER + ALT + K**
opens it, or focuses it if it's already open.

Re-run `./install.sh` after importing a profile for a new keyboard, so the
rule covers it, then replug that keyboard.

## Use

    viakeys              # TUI for the connected keyboard
    viakeys list         # connected keyboards, which profile each uses
    viakeys dump         # print the keymap
    viakeys backup       # save the keymap (also done automatically before every write)
    viakeys restore      # put the newest backup back (or: viakeys restore FILE)
    viakeys set 1 4 0 KC_NO   # one key: layer row col keycode

In the TUI: arrows/hjkl move, `[` `]` switch layer, Enter picks a keycode
(type `a`, `esc`, `MO(1)`, `LCTL(KC_C)`, `LT(1,SPC)`, `0x7E58`, or a profile name),
`t` = transparent, `x` = no-op, `u` undo, `w` writes (backup first), `R` restores, `?` help.
Nothing reaches the keyboard until you press `w`.

## Several keyboards

Press `s` in the TUI to switch between connected VIA keyboards (unwritten changes
ask first). viakeys opens the keyboard you edited last; `--device /dev/hidrawN` picks one.

## Themes

On Omarchy, viakeys uses the active theme's palette
(`~/.local/state/omarchy/current/theme/colors.toml`) and recolours itself live when
you run `omarchy theme set`. Without Omarchy it uses a built-in dark palette.

## Profiles: one per keyboard

A profile is a VIA definition JSON (the file usevia.app asks for), matched to the
keyboard by vendorId/productId. To add a new keyboard:

    viakeys import ~/Downloads/new_board.json             # vendor's VIA JSON, or from github.com/the-via/keyboards
    viakeys import board.json --pid 0xE508                # when your unit's product id differs

Profiles live in `~/.config/viakeys/profiles/` and override the bundled ones in
`src/viakeys/profiles/`. Two optional extras beyond VIA's format:

    "customKeycodes": [{"name": "RK_FROW", "shortName": "#⇄F", "title": "...", "code": "0x7E58"}],
    "viakeys": {"layerNames": ["Win", "Win Fn", ...]}

`code` pins a vendor keycode to its value (otherwise entry i is CUSTOM(i) = 0x7E00+i, as in VIA).
Backups live in `~/.local/share/viakeys/backups/<vid>_<pid>/`.

No profile yet? `viakeys --matrix 5x15` opens the keyboard as a plain grid.

## Keycodes

Names follow QMK 0.19+ (VIA protocol 12). On older firmware the basic keys and
modifier combos are right; layer/lighting codes show as hex.

## Development

    uv sync                    # venv with ruff, ty, shellcheck, pytest (versions from uv.lock)
    uv tool install prek && prek install    # git hooks
    prek run --all-files                    # commit checks: ruff, shellcheck, file hygiene
    prek run --hook-stage pre-push --all-files   # push checks: ty, pytest

CI runs the same `.pre-commit-config.yaml` on Python 3.11 and 3.14, plus gitleaks.

## License

MIT, see `LICENSE`. Exception: `src/viakeys/profiles/framework_laptop_16_ansi_32ac_0012.json`
is derived from `keyboards/framework/kle/via_ansi_design.json` in
[FrameworkComputer/qmk_firmware](https://github.com/FrameworkComputer/qmk_firmware)
(GPL-2.0-or-later), with keycode names taken from that firmware's source.
