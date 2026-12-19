import copy
import json
from pathlib import Path

import pytest

from viakeys import keycodes as kc
from viakeys.profile import find_profile, parse_kle
from viakeys.session import Session

FIXTURE = json.loads((Path(__file__).parent / "fixtures/r65_keymap.json").read_text())


class FakeKeyboard:
    protocol = 12

    def __init__(self, keymap):
        self.km = copy.deepcopy(keymap)
        self.layers = len(keymap)
        self.writes = []
        self.closed = False

    def close(self):
        self.closed = True

    def read_keymap(self, rows, cols):
        return copy.deepcopy(self.km)

    def set_keycode(self, l, r, c, code):
        self.writes.append((l, r, c, code))
        self.km[l][r][c] = code

    def write_keymap(self, keymap):
        self.km = copy.deepcopy(keymap)


@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))


@pytest.fixture
def r65():
    p = find_profile(0x342D, 0xE508)
    assert p is not None
    return p


# ------------------------------------------------------------- keycodes
def test_every_code_in_the_real_keymap_round_trips(r65):
    for layer in FIXTURE:
        for row in layer:
            for code in row:
                assert kc.parse(kc.name(code, r65.customs), r65.customs) == code, hex(code)


@pytest.mark.parametrize(
    "code",
    [
        *range(0x100),
        0x082B,
        0x0950,
        0x1234,
        0x2104,
        0x4105,
        0x5021,
        0x5200,
        0x521F,
        0x5263,
        0x52A3,
        0x52E1,
        0x5703,
        0x7000,
        0x700B,
        0x7013,
        0x7821,
        0x782A,
        0x7C00,
        0x7E07,
        0x7E58,
    ],
)
def test_round_trip(code):
    assert kc.parse(kc.name(code)) == code


@pytest.mark.parametrize(
    "text,code",
    [
        ("a", 0x04),
        ("KC_A", 0x04),
        ("esc", 0x29),
        ("KC_ESCAPE", 0x29),
        ("_______", 0x01),
        ("MO(1)", 0x5221),
        ("TO(0)", 0x5200),
        ("TG(2)", 0x5262),
        ("PDF(1)", 0x52E1),
        ("LGUI(KC_TAB)", 0x082B),
        ("LCTL(LGUI(LEFT))", 0x0950),
        ("LT(1, KC_SPC)", 0x412C),
        ("LCTL_T(KC_A)", 0x2104),
        ("MT(MOD_LCTL|MOD_LSFT, a)", 0x2304),
        ("OSM(MOD_LSFT)", 0x52A2),
        ("0x7e58", 0x7E58),
        ("RK_FROW", 0x7E58),
        ("CUSTOM(7)", 0x7E07),
        ("QK_BOOT", 0x7C00),
        ("NK_TOGG", 0x7013),
        ("GU_TOGG", 0x700B),
        ("RGB_MOD", 0x7821),
    ],
)
def test_parse(text, code, r65):
    assert kc.parse(text, r65.customs) == code


@pytest.mark.parametrize("bad", ["", "nope", "MO(x)", "MO(99)", "LT(1, MO(2))", "LCTL(RGUI(a))"])
def test_parse_rejects(bad):
    with pytest.raises(kc.ParseError):
        kc.parse(bad)


def test_names_match_what_we_learned_about_the_r65(r65):
    assert kc.name(FIXTURE[0][4][10]) == "MO(1)"  # right Fn
    assert kc.name(FIXTURE[1][2][2]) == "TO(2)"  # Fn+S -> Mac
    assert kc.name(FIXTURE[3][2][1]) == "TO(0)"  # Mac Fn+A -> Win
    assert kc.name(FIXTURE[1][4][0], r65.customs) == "RK_FROW"  # Fn+LCtrl
    assert kc.name(FIXTURE[8][0][0]) == "QK_BOOT"
    assert kc.name(FIXTURE[5][0][1]) == "KC_MYCM"


# ------------------------------------------------------------- profiles
def test_r65_profile_covers_every_used_matrix_position(r65):
    placed = {(k.row, k.col) for k in r65.keys}
    used = {(r, c) for r in range(5) for c in range(16) if FIXTURE[0][r][c] != 0}
    assert used <= placed
    assert len(r65.keys) == len(placed)
    assert r65.width == 16 and r65.height == 5


def test_kle_layout_options_keep_choice_zero():
    keys = parse_kle([["0,0\n\n\n\n\n\n\n\n0,0", "0,1\n\n\n\n\n\n\n\n0,1", {"w": 2}, "0,2"]])
    assert [(k.col, k.x, k.w) for k in keys] == [(0, 0.0, 1.0), (2, 2.0, 2.0)]


# ------------------------------------------------------------- session
def test_write_backs_up_then_writes_only_changes(r65, tmp_path):
    kb = FakeKeyboard(FIXTURE)
    s = Session(kb, r65)
    s.set(0, 2, 0, 0x39)  # Esc -> Caps on layer 0
    s.set(0, 0, 1, FIXTURE[0][0][1])  # unchanged: not pending
    assert list(s.pending) == [(0, 2, 0)]
    backup = s.write()
    assert kb.writes == [(0, 2, 0, 0x39)]
    saved = json.loads(backup.read_text())
    assert saved["layers"][0][2][0] == "0x0029"  # the pre-write keymap
    assert not s.pending and s.code(0, 2, 0) == 0x39


def test_set_back_to_stored_clears_pending(r65):
    s = Session(FakeKeyboard(FIXTURE), r65)
    s.set(0, 0, 0, 0x04)
    s.set(0, 0, 0, FIXTURE[0][0][0])
    assert not s.pending


# ------------------------------------------------------------- TUI
async def test_tui_edit_and_write(r65):
    from viakeys.tui import KeyboardView, ViakeysApp

    kb = FakeKeyboard(FIXTURE)
    app = ViakeysApp(Session(kb, r65))
    async with app.run_test(size=(140, 40)) as pilot:
        view = app.query_one(KeyboardView)
        assert (view.key.row, view.key.col) == (0, 0)
        await pilot.press("down", "down")  # Caps position
        assert (view.key.row, view.key.col) == (2, 0)
        await pilot.press("enter")
        await pilot.press(*"caps", "enter")  # picker: type and submit
        assert app.session.pending == {(0, 2, 0): 0x39}
        await pilot.press("]")
        assert view.cur_layer == 1
        await pilot.press("w", "y")
        assert kb.writes == [(0, 2, 0, 0x39)]
        await pilot.press("q")
    assert app.return_code in (0, None)


async def test_tui_typing_brackets_in_picker_does_not_switch_layers(r65):
    from viakeys.tui import KeyboardView, ViakeysApp

    app = ViakeysApp(Session(FakeKeyboard(FIXTURE), r65))
    async with app.run_test(size=(140, 40)) as pilot:
        await pilot.press("enter", "[", "]", "escape")
        assert app.query_one(KeyboardView).cur_layer == 0
        assert not app.session.pending


# ------------------------------------------------------------- keyboard switcher
def _two_boards(r65):
    from viakeys.device import HidInfo
    from viakeys.profile import grid

    other_prof = grid(0x1234, 0x5678, "Test Pad", 2, 3)
    other_km = [[[0x04 + r * 3 + c for c in range(3)] for r in range(2)] for _ in range(2)]
    a = HidInfo("/dev/fakeA", r65.vid, r65.pid, "R65")
    b = HidInfo("/dev/fakeB", 0x1234, 0x5678, "Test Pad")
    opened = []

    def open_board(info, prof):
        kb = FakeKeyboard(other_km if info is b else FIXTURE)
        opened.append(kb)
        return Session(kb, prof)

    boards = lambda: [(a, r65), (b, other_prof)]  # noqa: E731
    return a, b, boards, open_board, opened


async def test_switch_keyboard(r65, monkeypatch):
    from viakeys.device import HidInfo
    from viakeys.tui import KeyboardView, ViakeysApp

    monkeypatch.setattr(HidInfo, "accessible", property(lambda self: True))
    a, b, boards, open_board, opened = _two_boards(r65)
    first = FakeKeyboard(FIXTURE)
    app = ViakeysApp(Session(first, r65), boards, open_board, path=a.path)
    async with app.run_test(size=(140, 40)) as pilot:
        await pilot.press("s")
        await pilot.pause()
        await pilot.press("down", "enter")  # pick the second keyboard
        await pilot.pause()
        assert app.path == b.path
        assert app.session.profile.name == "Test Pad"
        assert first.closed
        assert len(app.query(KeyboardView)) == 1
        assert app.query_one(KeyboardView).session is app.session
        await pilot.press("right")  # the new view is focused and works
        assert app.query_one(KeyboardView).key.col == 1


async def test_switch_with_pending_changes_asks_first(r65, monkeypatch):
    from viakeys.device import HidInfo
    from viakeys.tui import ViakeysApp

    monkeypatch.setattr(HidInfo, "accessible", property(lambda self: True))
    a, b, boards, open_board, opened = _two_boards(r65)
    app = ViakeysApp(Session(FakeKeyboard(FIXTURE), r65), boards, open_board, path=a.path)
    async with app.run_test(size=(140, 40)) as pilot:
        await pilot.press("x")  # a pending change
        await pilot.press("s")
        await pilot.pause()
        await pilot.press("down", "enter")
        await pilot.pause()
        await pilot.press("n")  # keep my changes
        await pilot.pause()
        assert app.path == a.path and app.session.pending and not opened


# ------------------------------------------------------------- Omarchy themes
def _write_theme(state, name, bg, magenta, gen):
    d = state / "omarchy/current"
    (d / "theme").mkdir(parents=True, exist_ok=True)
    (d / "theme/colors.toml").write_text(
        f'mode = "dark"\naccent = "#112233"\nbackground = "{bg}"\nforeground = "#eeeeee"\n'
        f'magenta = "{magenta}"\nred = "#ff0000"\nyellow = "#ffff00"\n'
    )
    (d / "theme.name").write_text(name)
    (d / "theme.generation").write_text(gen)


async def test_follows_omarchy_theme_switch(r65, tmp_path, monkeypatch):
    from viakeys.tui import ViakeysApp

    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    _write_theme(tmp_path / "state", "First", "#101010", "#aa00aa", "1")
    app = ViakeysApp(Session(FakeKeyboard(FIXTURE), r65))
    async with app.run_test(size=(140, 40)) as pilot:
        assert app.theme_label == "First"
        v = app.get_css_variables()
        assert v["vk-layer"].lower() == "#aa00aa" and v["background"].lower() == "#101010"
        first = app.theme
        _write_theme(tmp_path / "state", "Second", "#202020", "#00aa00", "2")
        app.check_theme()
        await pilot.pause()
        v = app.get_css_variables()
        assert app.theme_label == "Second" and app.theme != first
        assert v["vk-layer"].lower() == "#00aa00" and v["background"].lower() == "#202020"
        assert first not in app.available_themes  # old one cleaned up


async def test_without_omarchy_uses_builtin_palette(r65, tmp_path, monkeypatch):
    from viakeys.tui import ViakeysApp

    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "nothing"))
    app = ViakeysApp(Session(FakeKeyboard(FIXTURE), r65))
    async with app.run_test(size=(140, 40)):
        assert app.theme == "viakeys" and app.theme_label == "built-in"
