"""The viakeys terminal UI."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import ClassVar

from rich.text import Text
from textual import events, on, work
from textual.app import App, ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.message import Message
from textual.screen import ModalScreen
from textual.widget import Widget
from textual.widgets import Footer, Input, OptionList, Static
from textual.widgets.option_list import Option

from . import keycodes as kc
from . import theme as vktheme
from .device import DeviceError, HidInfo
from .profile import Key, Profile, latest_backups, load_backup
from .session import Session

ROW_H = 3  # terminal rows per key unit


def _px(v: float) -> int:
    """Round half up. round() rounds halves to even, which made some rows 2 cells tall."""
    return int(v + 0.5)


def style_for(code: int, pending: bool, selected: bool, v: dict[str, str]) -> str:
    """Key cap style from the theme variables (see theme.py)."""
    if code in kc.DANGEROUS:
        s = f"bold {v['vk-danger-text']} on {v['vk-danger']}"
    elif code == 0x01 or code == 0x00:
        s = v["vk-muted"]
    elif 0x4000 <= code < 0x5300:
        s = v["vk-layer"]
    elif code >= 0x7E00 or code in (0xE8,):
        s = v["vk-vendor"]
    elif code >= 0x7000:
        s = v["vk-setting"]
    elif code >= 0x100:
        s = v["vk-mod"]
    else:
        s = ""
    if pending:
        s = f"bold {v['vk-pending']}"
    if selected:
        s = (s + " reverse").strip()
    return s


class KeyboardView(Widget, can_focus=True):
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("left,h", "move(-1,0)", "←", show=False),
        Binding("right,l", "move(1,0)", "→", show=False),
        Binding("up,k", "move(0,-1)", "↑", show=False),
        Binding("down,j", "move(0,1)", "↓", show=False),
        Binding("enter", "app.edit", "Edit"),
        Binding("right_square_bracket,tab", "app.layer(1)", "Next layer"),
        Binding("left_square_bracket,shift+tab", "app.layer(-1)", "Prev layer"),
        Binding("t", "app.quick(1)", "▽ Trans", show=False),
        Binding("x", "app.quick(0)", "No-op", show=False),
        Binding("u", "app.undo", "Undo"),
        Binding("w", "app.write", "Write"),
        Binding("r", "app.reload", "Reload", show=False),
        Binding("R", "app.restore", "Restore", show=False),
        Binding("s", "app.switch", "Keyboard"),
        Binding("question_mark", "app.help", "Help"),
        Binding("q", "app.quit_app", "Quit"),
    ]

    def __init__(self, session: Session, **kw):
        super().__init__(**kw)
        self.session = session
        self.keys: list[Key] = sorted(session.profile.keys, key=lambda k: (k.y, k.x))
        self.cur_layer = 0
        self.selected = 0
        self._boxes: list[tuple[int, int, int, int]] = []

    @property
    def key(self) -> Key:
        return self.keys[self.selected]

    def unit(self) -> int:
        w = self.session.profile.width or 1
        return max(4, min(9, int((self.size.width - 1) // w)))

    def get_content_height(self, container, viewport, width) -> int:
        return _px(self.session.profile.height * ROW_H) + 1

    def render(self) -> Text:
        u = self.unit()
        prof = self.session.profile
        W = _px(prof.width * u) + 1
        H = _px(prof.height * ROW_H) + 1
        tv = self.app.get_css_variables()
        chars = [[" "] * W for _ in range(H)]
        styles = [[""] * W for _ in range(H)]
        self._boxes = []
        for i, k in enumerate(self.keys):
            x0, x1 = _px(k.x * u), _px((k.x + k.w) * u) - 1
            y0, y1 = _px(k.y * ROW_H), max(_px((k.y + k.h) * ROW_H) - 1, _px(k.y * ROW_H) + 1)
            self._boxes.append((x0, y0, x1, y1))
            code = self.session.code(self.cur_layer, k.row, k.col)
            pending = (self.cur_layer, k.row, k.col) in self.session.pending
            st = style_for(code, pending, i == self.selected, tv)
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    edge_y, edge_x = y in (y0, y1), x in (x0, x1)
                    if edge_y and edge_x:
                        ch = {(y0, x0): "╭", (y0, x1): "╮", (y1, x0): "╰", (y1, x1): "╯"}[(y, x)]
                    elif edge_y:
                        ch = "─"
                    elif edge_x:
                        ch = "│"
                    else:
                        ch = " "
                    chars[y][x] = ch
                    styles[y][x] = (
                        st
                        if not (edge_x or edge_y)
                        else (
                            tv["vk-pending"]
                            if pending
                            else ("reverse" if i == self.selected else tv["vk-muted"])
                        )
                    )
            text = kc.label(code, prof.customs, self.session.device.protocol)
            inner = x1 - x0 - 1
            text = text[:inner] if len(text) > inner else text
            ly = (y0 + y1) // 2
            lx = x0 + 1 + (inner - len(text)) // 2
            for j, ch in enumerate(text):
                chars[ly][lx + j] = ch
                styles[ly][lx + j] = st
        out = Text()
        for y in range(H):
            run, run_style = "", None
            for x in range(W):
                if styles[y][x] != run_style and run:
                    out.append(run, run_style or None)
                    run = ""
                run_style = styles[y][x]
                run += chars[y][x]
            out.append(run, run_style or None)
            if y < H - 1:
                out.append("\n")
        return out

    def action_move(self, dx: int, dy: int) -> None:
        cur = self.key
        cx, cy = cur.x + cur.w / 2, cur.y + cur.h / 2
        best, best_score = None, None
        for i, k in enumerate(self.keys):
            if i == self.selected:
                continue
            kx, ky = k.x + k.w / 2, k.y + k.h / 2
            ddx, ddy = kx - cx, ky - cy
            primary = ddx * dx + ddy * dy
            if primary <= 0.05:
                continue
            secondary = abs(ddy if dx else ddx)
            score = primary + 3 * secondary
            if best_score is None or score < best_score:
                best, best_score = i, score
        if best is not None:
            self.selected = best
            self.refresh()
            self.post_message(self.Selected())

    async def on_click(self, event: events.Click) -> None:
        for i, (x0, y0, x1, y1) in enumerate(self._boxes):
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                self.selected = i
                self.refresh()
                self.post_message(self.Selected())
                if event.chain == 2:
                    await self.run_action("app.edit")
                return

    class Selected(Message):
        pass


class Picker(ModalScreen[int | None]):
    """Pick a keycode: type a name (KC_A, a, MO(1), LCTL(C), 0x7e58...) or choose from the list."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "dismiss_none", "Cancel"),
        Binding("down", "focus_list", show=False),
    ]
    CSS = """
    Picker { align: center middle; }
    #box { width: 80; height: 26; border: round $accent; background: $surface; padding: 0 1; }
    #err { color: $error; height: 1; }
    OptionList { height: 1fr; }
    """

    def __init__(self, session: Session, where: str, current: int):
        super().__init__()
        self.session = session
        self.where = where
        self.current = current
        self.entries = kc.catalog(session.layers, session.profile.customs)

    def compose(self) -> ComposeResult:
        cur = kc.name(self.current, self.session.profile.customs, self.session.device.protocol)
        with Vertical(id="box"):
            yield Static(f"[b]{self.where}[/b]  now: {cur}")
            yield Input(placeholder="type a keycode, e.g. KC_ESC, a, MO(1), LCTL(KC_C), 0x7E58")
            yield Static("", id="err")
            yield OptionList(*self._options(""))

    def _options(self, q: str) -> list[Option]:
        q = q.strip().lower()
        hits = [(n, h) for n, h in self.entries if not q or q in n.lower() or q in h.lower()]
        hits.sort(
            key=lambda e: (
                not e[0].lower().startswith(q),
                not e[0].lower().removeprefix("kc_").startswith(q),
                len(e[0]),
            )
        )
        return [Option(f"{n:<22} [dim]{h}[/dim]", id=n) for n, h in hits[:300]]

    @on(Input.Changed)
    def _filter(self, ev: Input.Changed) -> None:
        ol = self.query_one(OptionList)
        ol.clear_options()
        ol.add_options(self._options(ev.value))
        self.query_one("#err", Static).update("")

    @on(Input.Submitted)
    def _submit(self, ev: Input.Submitted) -> None:
        try:
            self.dismiss(kc.parse(ev.value, self.session.profile.customs))
        except kc.ParseError as e:
            ol = self.query_one(OptionList)
            first = ol.get_option_at_index(0).id if ol.option_count else None
            if first and ev.value.strip():
                self.dismiss(kc.parse(first, self.session.profile.customs))
            else:
                self.query_one("#err", Static).update(str(e))

    @on(OptionList.OptionSelected)
    def _chosen(self, ev: OptionList.OptionSelected) -> None:
        if ev.option.id:
            self.dismiss(kc.parse(ev.option.id, self.session.profile.customs))

    def action_focus_list(self) -> None:
        self.query_one(OptionList).focus()

    def action_dismiss_none(self) -> None:
        self.dismiss(None)


class Confirm(ModalScreen[bool]):
    BINDINGS: ClassVar[list[BindingType]] = [Binding("y", "yes", "Yes"), Binding("n,escape", "no", "No")]
    CSS = """
    Confirm { align: center middle; }
    #box { width: 80; height: auto; max-height: 30; border: round $warning;
           background: $surface; padding: 0 1; }
    """

    def __init__(self, title: str, body: str):
        super().__init__()
        self.title_text, self.body = title, body

    def compose(self) -> ComposeResult:
        with Vertical(id="box"):
            yield Static(f"[b]{self.title_text}[/b]\n\n{self.body}\n\n[b]y[/b] yes   [b]n[/b] no")

    def action_yes(self) -> None:
        self.dismiss(True)

    def action_no(self) -> None:
        self.dismiss(False)


class BackupPicker(ModalScreen[str | None]):
    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape", "cancel", "Cancel")]
    CSS = """
    BackupPicker { align: center middle; }
    #box { width: 70; height: 20; border: round $accent; background: $surface; }
    """

    def __init__(self, paths):
        super().__init__()
        self.paths = paths

    def compose(self) -> ComposeResult:
        with Vertical(id="box"):
            yield Static("[b]Restore which backup?[/b] (newest first)")
            yield OptionList(*[Option(p.name, id=str(p)) for p in self.paths])

    @on(OptionList.OptionSelected)
    def _chosen(self, ev: OptionList.OptionSelected) -> None:
        self.dismiss(ev.option.id)

    def action_cancel(self) -> None:
        self.dismiss(None)


class KeyboardPicker(ModalScreen[HidInfo | None]):
    """Choose which connected VIA keyboard to edit."""

    BINDINGS: ClassVar[list[BindingType]] = [Binding("escape", "cancel", "Cancel")]
    CSS = """
    KeyboardPicker { align: center middle; }
    #box { width: 90; height: auto; max-height: 20; border: round $accent;
           background: $surface; padding: 0 1; }
    OptionList { height: auto; max-height: 14; }
    """

    def __init__(self, boards: list[tuple[HidInfo, Profile | None]], current: str):
        super().__init__()
        self.boards = boards
        self.current = current

    def compose(self) -> ComposeResult:
        opts = []
        for info, prof in self.boards:
            why = (
                "no profile: viakeys import its VIA JSON"
                if prof is None
                else "no access: run install.sh, then replug"
                if not info.accessible
                else ""
            )
            mark = "▶ " if info.path == self.current else "  "
            text = (
                f"{mark}{prof.name if prof else info.name}  [dim]{info.vid:04x}:{info.pid:04x}  "
                f"{info.path}[/dim]" + (f"  [$vk-danger]{why}[/]" if why else "")
            )
            opts.append(Option(text, id=info.path, disabled=bool(why)))
        with Vertical(id="box"):
            yield Static("[b]Edit which keyboard?[/b]")
            yield OptionList(*opts)

    def on_mount(self) -> None:
        ol = self.query_one(OptionList)
        for i, (info, _) in enumerate(self.boards):
            if info.path == self.current:
                ol.highlighted = i

    @on(OptionList.OptionSelected)
    def _chosen(self, ev: OptionList.OptionSelected) -> None:
        self.dismiss(next(i for i, _ in self.boards if i.path == ev.option.id))

    def action_cancel(self) -> None:
        self.dismiss(None)


HELP = """\
[b]Move[/b]     arrows / hjkl, or click a key      [b]Layer[/b]  [ and ]  (or tab / shift+tab)
[b]Edit[/b]     enter (or double-click)            [b]Quick[/b]  t = transparent ▽, x = no-op
[b]Undo[/b]     u = drop the pending change on this key
[b]Write[/b]    w = write pending changes (a backup of the keyboard is saved first)
[b]Reload[/b]   r = re-read the keyboard, dropping pending changes
[b]Restore[/b]  R = put a saved backup back on the keyboard
[b]Keyboard[/b] s = switch to another connected VIA keyboard
[b]Quit[/b]     q

Colours: [$vk-pending]pending[/]  [$vk-layer]layer keys[/]  [$vk-vendor]vendor keys[/]  \
[$vk-mod]modifier combos[/]  [$vk-setting]settings/lighting[/]
         [$vk-danger-text on $vk-danger]danger[/]  [$vk-muted]▽ transparent[/]
Changes are not sent to the keyboard until you press w."""


class ViakeysApp(App):
    TITLE = "viakeys"
    CSS = """
    #layers { height: auto; padding: 0 1; }
    KeyboardView { height: auto; padding: 0 0; }
    #info { height: auto; padding: 0 1; border-top: solid $panel; }
    #help { display: none; height: auto; padding: 0 1; border: round $accent; }
    #help.shown { display: block; }
    """

    def __init__(
        self,
        session: Session,
        list_boards: Callable[[], list[tuple[HidInfo, Profile | None]]] | None = None,
        open_board: Callable[[HidInfo, Profile], Session] | None = None,
        path: str = "",
    ):
        super().__init__()
        self.session = session
        self.path = path
        self.list_boards = list_boards or list
        self.open_board = open_board
        self._boards: list[tuple[HidInfo, Profile | None]] = []
        self.sub_title = session.profile.name
        self._theme_gen: str | None = None
        self._theme_serial = 0
        self.theme_label = ""

    def compose(self) -> ComposeResult:
        yield Static(id="layers")
        yield KeyboardView(self.session)
        yield Static(id="info")
        yield Static(HELP, id="help")
        yield Footer()

    def check_theme(self) -> None:
        """Follow Omarchy theme changes (polled; cheap stat of one file)."""
        gen = vktheme.generation()
        if gen == self._theme_gen:
            return
        self._theme_gen = gen
        self._theme_serial += 1
        new, self.theme_label = vktheme.current(self._theme_serial)
        old = self.theme
        self.register_theme(new)
        self.theme = new.name
        if old.startswith("omarchy-") and old != new.name:
            self.unregister_theme(old)
        if self._boards is not None and self.query(KeyboardView):
            for view in self.query(KeyboardView):
                view.refresh()
            self.refresh_panels()

    def on_mount(self) -> None:
        self.check_theme()
        self.set_interval(1.0, self.check_theme)
        self._boards = self.list_boards()
        self.query_one(KeyboardView).focus()
        self.refresh_panels()
        if self.session.device.protocol < 12:
            self.notify(
                "Old VIA protocol: names above the basic keys may be wrong.", severity="warning", timeout=8
            )

    @property
    def view(self) -> KeyboardView:
        return self.query_one(KeyboardView)

    def refresh_panels(self) -> None:
        s, v = self.session, self.view
        parts = []
        for i in range(s.layers):
            nm = s.profile.layer_name(i)
            dirty = any(k[0] == i for k in s.pending)
            label = f"{i}{':' + nm if nm else ''}{'*' if dirty else ''}"
            parts.append(f"[reverse b]{label}[/]" if i == v.cur_layer else label)
        self.query_one("#layers", Static).update(" ".join(parts))
        k = v.key
        code = s.code(v.cur_layer, k.row, k.col)
        cust, proto = s.profile.customs, s.device.protocol
        lines = [
            f"[b]Layer {v.cur_layer}  row {k.row} col {k.col}[/b]   "
            f"{kc.name(code, cust, proto)}  [dim]0x{code:04X}[/dim]"
            + (
                f"  — {kc.describe(code, cust, proto)}"
                if kc.describe(code, cust, proto) != kc.name(code, cust, proto)
                else ""
            )
        ]
        if (v.cur_layer, k.row, k.col) in s.pending:
            old = s.stored(v.cur_layer, k.row, k.col)
            lines.append(
                f"[$vk-pending]pending: on the keyboard now: {kc.name(old, cust, proto)}  (u to undo)[/]"
            )
        if v.cur_layer:
            base = s.code(0, k.row, k.col)
            lines.append(f"[dim]layer 0 has {kc.name(base, cust, proto)} here[/dim]")
        n = len(s.pending)
        lines.append(
            f"[b $vk-pending]{n} unwritten change{'s' if n != 1 else ''} — w to write[/]"
            if n
            else "[dim]no pending changes[/dim]"
        )
        others = sum(1 for i, p in self._boards if p and i.path != self.path)
        if others:
            lines.append(
                f"[dim]{others} other keyboard{'s' if others != 1 else ''} connected — s to switch[/dim]"
            )
        self.query_one("#info", Static).update("\n".join(lines))

    @on(KeyboardView.Selected)
    def _sel(self) -> None:
        self.refresh_panels()

    def action_layer(self, d: int) -> None:
        self.view.cur_layer = (self.view.cur_layer + d) % self.session.layers
        self.view.refresh()
        self.refresh_panels()

    def action_edit(self) -> None:
        v, k = self.view, self.view.key
        cur = self.session.code(v.cur_layer, k.row, k.col)
        where = f"Layer {v.cur_layer} row {k.row} col {k.col}"

        def done(code: int | None) -> None:
            if code is None:
                return
            if code in kc.DANGEROUS:
                self.notify(
                    f"Placed {kc.name(code)}: pressing it will "
                    f"{'enter the bootloader' if code == 0x7C00 else 'wipe the keymap'}.",
                    severity="warning",
                )
            self.session.set(v.cur_layer, k.row, k.col, code)
            v.refresh()
            self.refresh_panels()

        self.push_screen(Picker(self.session, where, cur), done)

    def action_quick(self, code: int) -> None:
        v, k = self.view, self.view.key
        self.session.set(v.cur_layer, k.row, k.col, code)
        v.refresh()
        self.refresh_panels()

    def action_undo(self) -> None:
        v, k = self.view, self.view.key
        self.session.revert(v.cur_layer, k.row, k.col)
        v.refresh()
        self.refresh_panels()

    def _changes_text(self) -> str:
        s = self.session
        cust, proto = s.profile.customs, s.device.protocol
        rows = [
            f"layer {l} r{r}c{c}:  {kc.name(s.stored(l, r, c), cust, proto)}  →  "
            f"[$vk-pending]{kc.name(code, cust, proto)}[/]"
            for (l, r, c), code in sorted(s.pending.items())
        ]
        return "\n".join(rows[:20]) + (f"\n… and {len(rows) - 20} more" if len(rows) > 20 else "")

    def action_write(self) -> None:
        if not self.session.pending:
            self.notify("Nothing to write.")
            return

        def go(ok: bool | None) -> None:
            if not ok:
                return
            try:
                backup = self.session.write()
            except (DeviceError, OSError) as e:  # unplugged keyboard, write refused
                self.notify(f"Write failed: {e}", severity="error", timeout=10)
            else:
                self.notify(f"Written and verified. Backup of the old keymap: {backup}", timeout=8)
            self.view.refresh()
            self.refresh_panels()

        self.push_screen(Confirm("Write these changes to the keyboard?", self._changes_text()), go)

    def action_reload(self) -> None:
        def go(ok: bool | None) -> None:
            if ok:
                self.session.reload()
                self.view.refresh()
                self.refresh_panels()
                self.notify("Re-read the keymap from the keyboard.")

        if self.session.pending:
            self.push_screen(
                Confirm("Drop pending changes and re-read the keyboard?", self._changes_text()), go
            )
        else:
            go(True)

    def action_restore(self) -> None:
        p = self.session.profile
        paths = latest_backups(p.vid, p.pid, 30)
        if not paths:
            self.notify("No backups yet for this keyboard.")
            return

        def chosen(path: str | None) -> None:
            if not path:
                return
            data = load_backup(Path(path))
            if (data["vid"], data["pid"]) != (p.vid, p.pid) or len(data["layers"]) != self.session.layers:
                self.notify("That backup is for a different keyboard.", severity="error")
                return

            def go(ok: bool | None) -> None:
                if not ok:
                    return
                try:
                    pre = self.session.restore(data["layers"])
                except (DeviceError, OSError) as e:
                    self.notify(f"Restore failed: {e}", severity="error", timeout=10)
                else:
                    self.notify(f"Restored. The keymap it replaced is saved at {pre}", timeout=8)
                self.view.refresh()
                self.refresh_panels()

            self.push_screen(
                Confirm(
                    "Restore this backup onto the keyboard?",
                    f"{path}\n{data.get('note', '')} {data.get('saved', '')}",
                ),
                go,
            )

        self.push_screen(BackupPicker(paths), chosen)

    @work(exclusive=True)
    async def action_switch(self) -> None:
        boards = self.list_boards()
        self._boards = boards
        if not self.open_board or not any(i.path != self.path for i, _ in boards):
            self.notify("No other VIA keyboard is connected.")
            return
        info = await self.push_screen_wait(KeyboardPicker(boards, self.path))
        if info is None or info.path == self.path:
            return
        if self.session.pending and not await self.push_screen_wait(
            Confirm(
                f"Drop {len(self.session.pending)} unwritten change(s) on {self.session.profile.name}?",
                self._changes_text(),
            )
        ):
            return
        profile = next(p for i, p in boards if i.path == info.path)
        if profile is None:  # the picker disables these, but be safe
            return
        try:
            new = self.open_board(info, profile)
        except (DeviceError, OSError) as e:
            self.notify(f"Could not open {profile.name}: {e}", severity="error", timeout=10)
            return
        old = self.session
        close = getattr(old.device, "close", None)
        if close:
            close()
        self.session, self.path = new, info.path
        self.sub_title = profile.name
        await self.view.remove()
        view = KeyboardView(new)
        await self.mount(view, before="#info")
        view.focus()
        self.refresh_panels()
        self.notify(f"Now editing {profile.name}")

    def action_help(self) -> None:
        self.query_one("#help").toggle_class("shown")

    def action_quit_app(self) -> None:
        if not self.session.pending:
            self.exit()
            return
        self.push_screen(
            Confirm("Quit without writing?", self._changes_text()), lambda ok: self.exit() if ok else None
        )
