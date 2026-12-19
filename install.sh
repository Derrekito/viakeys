#!/usr/bin/env bash
# Install viakeys and the udev rule that lets your user edit VIA keyboards without sudo.
# Also installs a floating launcher (viakeys-float, a desktop entry) and, on Omarchy,
# a Hyprland module: SUPER + ALT + K opens or focuses it.
# Re-run after `viakeys import` adds a keyboard: the rule covers every profile and every
# VIA keyboard plugged in at the time.
#
#   ./install.sh              install or update
#   ./install.sh --dry-run    show what would change, touch nothing
#   ./install.sh --uninstall  remove the command and the rule
set -euo pipefail

RULE=/etc/udev/rules.d/60-viakeys.rules
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
contrib=$here/contrib/omarchy
bin_dir=$HOME/.local/bin
app_dir=$HOME/.local/share/applications
hypr_dir=$HOME/.config/hypr
hypr_mod=$hypr_dir/viakeys.lua
hypr_req='require("hypr.viakeys")'
is_omarchy() { command -v omarchy >/dev/null && [[ -f $hypr_dir/hyprland.lua ]]; }
hypr_validate() {
    ((dry)) && return 0
    hyprctl reload >/dev/null 2>&1 || return 0
    local errs
    errs=$(hyprctl configerrors 2>/dev/null)
    if [[ -n ${errs//[[:space:]]/} ]]; then echo "Hyprland config errors:"; echo "$errs"; fi
}
dry=0 uninstall=0
for arg in "$@"; do
    case $arg in
        --dry-run) dry=1 ;;
        --uninstall) uninstall=1 ;;
        -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
        *) echo "unknown option: $arg" >&2; exit 2 ;;
    esac
done

run() { if ((dry)); then echo "would run: $*"; else "$@"; fi; }

reload_udev() {
    run sudo udevadm control --reload
    run sudo udevadm trigger --subsystem-match=hidraw --action=change
}

if ((uninstall)); then
    run uv tool uninstall viakeys || true
    run rm -f "$bin_dir/viakeys-float" "$app_dir/viakeys.desktop"
    if [[ -f $hypr_mod ]]; then
        run sed -i -e "\\|^$hypr_req\$|d" -e "\\|^-- viakeys keymap editor|d" "$hypr_dir/hyprland.lua"
        run rm -f "$hypr_mod"
        hypr_validate
    fi
    if [[ -e $RULE ]]; then
        run sudo rm -f "$RULE"
        reload_udev
    fi
    echo "viakeys removed (backups and profiles in ~/.local/share/viakeys and ~/.config/viakeys are kept)."
    exit 0
fi

command -v uv >/dev/null || { echo "uv is required: https://docs.astral.sh/uv/" >&2; exit 1; }

echo "== installing the viakeys command"
run uv tool install --force --editable "$here" -q

# Generate the rule from the source tree, so this works even on a dry run.
new_rule=$(uv run --project "$here" -q viakeys udev)

echo "== udev rule ($RULE)"
if [[ -e $RULE ]] && [[ $(<"$RULE") == "$new_rule" ]]; then
    echo "already up to date"
else
    if [[ -e $RULE ]]; then diff <(cat "$RULE") <(echo "$new_rule") || true; else echo "$new_rule"; fi
    if ((dry)); then
        echo "would write $RULE (needs sudo)"
    else
        echo "$new_rule" | sudo tee "$RULE" >/dev/null
    fi
    reload_udev
fi

echo "== launcher"
run install -Dm755 "$contrib/viakeys-float" "$bin_dir/viakeys-float"
if ((dry)); then
    echo "would write $app_dir/viakeys.desktop"
else
    mkdir -p "$app_dir"
    sed "s|@HOME@|$HOME|g" "$contrib/viakeys.desktop" >"$app_dir/viakeys.desktop"
fi
command -v foot >/dev/null || echo "note: viakeys-float uses foot, which is not installed"

if is_omarchy; then
    echo "== Omarchy: floating window + SUPER + ALT + K ($hypr_mod)"
    run install -Dm644 "$contrib/viakeys.lua" "$hypr_mod"
    if ! grep -qxF "$hypr_req" "$hypr_dir/hyprland.lua"; then
        run cp "$hypr_dir/hyprland.lua" "$hypr_dir/hyprland.lua.bak.$(date +%s)"
        if ((dry)); then
            echo "would append to hyprland.lua: $hypr_req"
        else
            printf '\n-- viakeys keymap editor (installed by viakeys/install.sh)\n%s\n' "$hypr_req" \
                >>"$hypr_dir/hyprland.lua"
        fi
    fi
    hypr_validate
fi

if ((!dry)); then
    echo
    viakeys list
    echo
    echo "If a keyboard above still shows NO ACCESS, unplug it and plug it back in."
fi
