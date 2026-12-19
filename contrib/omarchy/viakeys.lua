-- Installed by viakeys/install.sh; re-running it overwrites this file.
-- The keymap editor floats, centered, at the size its launcher asks for.
o.window("^viakeys$", { float = true })
o.window("^viakeys$", { center = true })

-- K for keyboard. Opens viakeys, or focuses it if it's already open.
o.bind("SUPER + ALT + K", "Keyboard keymap editor",
  { launch = os.getenv("HOME") .. "/.local/bin/viakeys-float", focus = "viakeys" })
