"""settings.toml: what every line turns into, and the one sentence that a slip in it gets."""
import itertools, json, os, re, unittest

from common import Home, ROOT, read
import actions, build

DEFAULT = read(ROOT + "/settings.default.toml")
BUTTONS = {"03": 0, "04": 1, "01": 2, "02": 3, "M1": 4, "M2": 5}      # and their columns
SECOND_SET = '"02" = ["spotlight", "second set"]'
SECOND = 7                                                 # the second set is the trackball's layer 7
TAPHOLD = 32297                                            # "this button has a press and a hold"
# What every name has to send, written down a second time by hand: the keyboard's own numbers, with 100 for ctrl, 200 for
# shift, 400 for option and 800 for cmd. A word is something that Nape.app does.
SENDS = {
    "copy": 0x806, "cut": 0x81B, "paste": 0x819, "paste plain": 0xE19, "select all": 0x804, "undo": 0x81D, "redo": 0xA1D, "enter": 0x28, "escape": 0x29, "tab": 0x2B, "space": 0x2C,
    "backspace": 0x2A, "delete word": 0x42A, "delete line": 0x82A, "forward delete": 0x4C, "find": 0x809, "find next": 0x80A, "save": 0x816, "print": 0x813, "emoji": 0x92C,
    "new tab": 0x817, "reopen tab": 0xA17, "next tab": 0x12B, "previous tab": 0x32B, "switch tabs": 0xE0, "close": 0x81A, "address bar": 0x80F, "back": 0x82F, "forward": 0x830, "reload": 0x815, "bookmark": 0x807,
    "zoom in": 0x82E, "zoom out": 0x82D, "actual size": 0x827, "to the top": 0x852, "to the end": 0x851, "page up": 0x4B, "page down": 0x4E, "mouse back": 212, "mouse forward": 213,
    "open copied link": "link", "qr code": "qr",
    "all windows": 0x152, "app windows": 0x151, "space left": 0x150, "space right": 0x14F, "new window": 0x811, "show desktop": 0x44, "full screen": 0x909, "minimize": 0x810, "hide": 0x80B,
    "spotlight": 0x82C, "switch apps": "switcher", "settings": 0x836, "quit app": "quit", "force quit": 0xC29,
    "screenshot area": 0xA21, "screenshot screen": 0xA20, "screenshot tools": 0xA22, "copy screen area": 0xB21, "lock screen": 0x914,
    "play / pause": 0xAE, "next track": 0xAB, "previous track": 0xAC, "mute": 0xA8, "volume up": 0xA9, "volume down": 0xAA,
    "click": 209, "right click": 210, "middle click": 211, "double click": 32302, "click lock": 32304, "ball scrolls": 21034, "ball shortcuts": 21033, "second set": 21031, "nothing": 0,
    "last command": 0x52, "stop command": 0x106, "search commands": 0x115, "clear screen": 0x10F,
    "cheat sheet": "sheet", "cheat sheet pdf": "pdf", "ring": "ring", "live view": "live", "practice": "practice", "nape settings": "edit"}
TURNS = {"scroll": (217, 218), "scroll reversed": (218, 217), "scroll sideways": (220, 219), "volume": (0xA9, 0xAA), "arrow keys": (0x51, 0x52), "zoom": (0x82E, 0x82D), "tabs": (0x12B, 0x32B), "nothing": (0, 0)}


def settings(*lines):
    """The smallest settings there are, with these lines after them: buttons of [everyday] first, then other parts."""
    return "\n".join(("[everyday]", '"M1" = "click"') + lines) + "\n"


def make(text, places=lambda name: None):
    """-> what goes on the trackball, what the app gets, what the cheat sheet gets"""
    return build.make(text.encode(), places)


def sends(layout, layer=1):
    """button -> (press, hold), or one number for a button that has no hold."""
    holds = {h["col"]: (h["tap"], h["held"]) for h in layout["tapHold"][layer]}
    return {b: holds.get(col, layout["keymap"][layer][col]["val"]) for b, col in BUTTONS.items()}


def pairs(layout):
    """two buttons -> (press, hold, how long the first waits for the second)"""
    return {"+".join(sorted(b for b, col in BUTTONS.items() if s["cols"] >> col & 1)): (s["tap"], s["held"], s["timeout"]) for s in layout["simult"]}


def does(app, number):
    """What Nape.app does for a number that the trackball sends, or None if it doesn't listen for it."""
    key = {0x68: 105, 0x6B: 106, 0x6C: 64, 0x6D: 79, 0x6E: 80, 0x6F: 90}.get(number & 0xFF)       # F13 and F16 to F20 have other numbers on the Mac
    mods = sum(mac for bit, mac in ((0x100, 0x1000), (0x200, 0x200), (0x400, 0x800), (0x800, 0x100)) if number & bit)
    return next((k for k in app["keys"] if (k["key"], k["mods"]) == (key, mods)), None)


def full(what, second=True):
    """Settings with something everywhere it can be. what: 0, 1, 2 and so on -> what goes there."""
    n = itertools.count()
    one, two = lambda: '"%s"' % what(next(n)), lambda: '["%s", "%s"]' % (what(next(n)), what(next(n)))
    others = [b for b in BUTTONS if b not in ("M1", "02" if second else "")]
    lines = ['"%s" = %s' % (b, two()) for b in others] + ([SECOND_SET] if second else [])
    for mode in "ABC": lines += ["[mode.%s]" % mode] + ['"%s" = %s' % (b, two()) for b in others] + ['"02" = ' + one()] * second
    if second: lines += ["[second_set]"] + ['"%s" = %s' % (b, two()) for b in ["M1"] + others]
    lines += ["[together]"] + ['"%s+%s" = %s' % (a, b, two()) for a, b in itertools.combinations(BUTTONS, 2) if not second or "02" not in (a, b) or "M1" in (a, b)]
    return settings(*lines, "[ball]", *("%s = %s" % (way, one()) for way in ("up", "down", "left", "right")))


class Checks(unittest.TestCase):
    def follows_the_rules(self, layout):
        """The rules of Keychron's launcher, and what the trackball has room for."""
        for part in ("keymap", "knob", "tapHold", "angles", "speeds"): self.assertEqual(len(layout[part]), 9, part)
        mouse = lambda n: 205 <= n <= 223 or n == 32304
        for keys, holds in zip(layout["keymap"], layout["tapHold"]):
            self.assertEqual([k["col"] for k in keys], [0, 1, 2, 3, 4, 5, 6])
            self.assertEqual([k["col"] for k in keys if k["val"] == TAPHOLD], [h["col"] for h in holds])
            for h in holds:
                self.assertFalse(mouse(h["tap"]) and mouse(h["held"]), "press and hold are both a mouse button")
                self.assertFalse(21024 <= h["tap"] < 21056, "a press can't turn a layer on")
        for s in layout["simult"]: self.assertIn(bin(s["cols"]).count("1"), (2, 3, 4), "as many buttons in one press")
        self.assertEqual(len({s["cols"] for s in layout["simult"]}), len(layout["simult"]), "the same buttons twice")
        self.assertLessEqual(sum(map(len, layout["tapHold"])), 25)
        self.assertLessEqual(len(layout["simult"]), 30)
        numbers = [k["val"] for keys in layout["keymap"] for k in keys] + [n for k in layout["knob"] for n in k.values()] + layout["gestures"]
        numbers += [h[k] for holds in layout["tapHold"] + [layout["simult"]] for h in holds for k in ("tap", "held")]
        self.assertTrue(all(type(n) is int and 0 <= n < 65536 for n in numbers))

    def refused(self, text, says):
        """One sentence, and it starts like this. " ... " in it stands for anything."""
        with self.assertRaises(build.Wrong, msg=text) as e: make(text)
        said = str(e.exception)
        self.assertRegex(said, "^settings.toml: " + ".*".join(map(re.escape, says.split(" ... "))))
        self.assertNotIn("\n", said)


class Right(Checks):
    def test_the_default_settings(self):
        layout, app, sheet = make(DEFAULT)
        self.follows_the_rules(layout)
        self.assertEqual(app["names"], {"1": "Everyday", "2": "Browser", "3": "Writing", "4": "Terminal", "7": "Second set"})
        self.assertEqual({k: app["where"].get(k) for k in ("sheet", "pdf", "ring")}, {"sheet": "01 + 03", "pdf": "hold 01 + 03", "ring": "02 + M1"})
        self.assertEqual([p["name"] for p in app["ring"]], ["Apps", "Places", "Link", "Trackball"])

    def test_what_is_left_out_is_as_it_comes(self):
        default = build.tomllib.loads(DEFAULT)
        for part, names in build.SINGLE.items():
            for name, (_, usual) in names.items(): self.assertEqual(default[part].get(name), usual, "[%s] %s" % (part, name))

    def test_the_sheet_says_what_the_trackball_does(self):
        layout, app, sheet = make(DEFAULT)
        sign = {0x28: "↩", 0x29: "esc", 0x2A: "⌫", 0x2B: "⇥", 0x2C: "Space", 0x36: ",", 0x4F: "→", 0x50: "←", 0x51: "↓", 0x52: "↑", 0x2F: "[", **{4 + i: c for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}, **{0x1E + i: c for i, c in enumerate("1234567890")}}
        shown = lambda n: "".join(s for bit, s in ((0x100, "⌃"), (0x400, "⌥"), (0x200, "⇧"), (0x800, "⌘")) if n & bit) + sign[n & 0xFF]

        def right(words, numbers, where):
            for word, keys, n in zip((words["tap"], words["hold"]), (words["tapKeys"], words["holdKeys"]), numbers):
                if words.get("same") and word == "": continue
                own = does(app, n)
                if own: self.assertIn(word, (own["name"], actions.SAY.get(word, word), *(actions.SAY.get(name, name) for name, sends in SENDS.items() if sends == own["do"])), where)
                elif keys: self.assertEqual(keys, shown(n), where)
                else: self.assertIn(n, [n for name, n in SENDS.items() if actions.SAY.get(name, name) == word] + [21033] * word.startswith("+ ball") + [1] * (word == "held"), "%s: %s" % (where, word))
        for m in sheet["modes"]:
            for b, n in sends(layout, m["n"]).items(): right(m["buttons"][b], n if type(n) is tuple else (n, 0), "%s in %s" % (b, m["name"]))
        two = pairs(layout)
        for p in sheet["pairs"] + sheet["quick"]:
            right(p, two["+".join(p["buttons"])], " + ".join(p["buttons"]))
            self.assertEqual(p["wait"], two["+".join(p["buttons"])][2])
        for b, n in zip(sheet["ball"], layout["gestures"]): right(dict(b, hold="", holdKeys=""), (n, 0), "the ball")

    def test_every_name(self):
        self.assertEqual(set(SENDS), set(actions.ACTIONS), "write down in SENDS what a new one has to send")
        for name, want in SENDS.items():
            if name in ("click", "switch tabs"): continue  # one is on M1, the other needs two buttons
            hold = name in actions.HOLD_ONLY or name == "quit app"
            with self.subTest(name):
                layout, app, sheet = make(settings('"04" = ["space", "%s"]' % name if hold else '"04" = "%s"' % name))
                self.follows_the_rules(layout)
                sent = sends(layout)["04"]
                press, held = sent if type(sent) is tuple else (sent, 0)
                sent = held if hold else press
                self.assertEqual(does(app, sent)["do"] if type(want) is str else sent, want)
                self.assertEqual(sheet["modes"][0]["buttons"]["04"]["hold" if hold else "tap"], actions.SAY.get(name, name))
        for other, name in actions.ALSO.items(): self.assertIn(name, SENDS, other)

    def test_what_repeats_or_stays_open_does_so_while_the_button_is_down(self):
        self.assertEqual([sends(make(settings('"04" = "%s"' % what))[0])["04"] for what in ("backspace", "copy", "ring")], [(0x2A, 0x2A), (0x806, 0), (0x6C, 0x6C)])

    def test_every_way_the_wheel_can_turn(self):
        self.assertEqual(set(TURNS), set(actions.WHEEL))
        for name, want in list(TURNS.items()) + [("arrows", TURNS["arrow keys"]), ("off", (0, 0))]:
            layout, _, sheet = make(settings('wheel = "%s"' % name, SECOND_SET, "[second_set]", 'wheel = "nothing"', "[mode.A]", "[mode.B]", 'wheel = "tabs"'))
            self.assertEqual([(k["cw"], k["ccw"]) for k in layout["knob"][1:]], [want, want, TURNS["tabs"], want, want, want, (0, 0), want], name)
        layout, _, sheet = make(settings('wheel = ["cmd+right", "back"]'))
        self.assertEqual((layout["knob"][1], sheet["modes"][0]["wheel"]), ({"cw": 0x84F, "ccw": 0x82F}, "⌘→ / back"))

    def test_two_buttons_for_the_tabs(self):
        layout, app, sheet = make(settings("[together]", '"01+M2" = ["next tab", "switch tabs"]', '"01+03" = "copy"'))
        self.follows_the_rules(layout)
        self.assertEqual((pairs(layout)["01+M2"][:2], app["tabs"]), ((0x12B, 0xE0), 0b100100), "Control stays down, and the app knows which two buttons do that")
        self.assertEqual([(k["cw"], k["ccw"]) for k in layout["knob"][1:]], [TURNS["scroll"]] * 4 + [TURNS["tabs"]] + [TURNS["scroll"]] * 3)
        self.assertEqual(sends(layout, 5), {"03": 0, "04": 0, "01": 0, "02": 0, "M1": 209, "M2": 0}, "meanwhile no other button does anything")
        self.assertEqual(sheet["pairs"][0]["hold"], "+ wheel: tabs")
        self.assertEqual(make(settings("[together]", '"01+M2" = ["next tab", "Tabs: switch tabs"]'))[2]["pairs"][0]["hold"], "+ wheel: Tabs")
        layout, app, _ = make(settings("[together]", '"01+M2" = ["next tab", "previous tab"]'))
        self.assertEqual((app["tabs"], layout["knob"][5]["cw"]), (0, TURNS["scroll"][0]))

    def test_every_place_a_window_can_go(self):
        for place, (raycast, rectangle) in actions.WINDOW.items():
            _, app, _ = make(settings('"04" = "window %s"' % place, "[ring.Window]", 'up = "window %s"' % place.replace(" ", "-")))
            self.assertEqual((app["keys"][0]["do"], app["keys"][0]["name"]), ("window", raycast + "/" + rectangle))
            self.assertEqual(app["ring"][0]["places"]["up"], {"do": "window", "name": raycast + "/" + rectangle, "place": place, "label": place[0].upper() + place[1:]})
        self.assertEqual(actions.WINDOW["top left"], ("top-left-quarter", "top-left"))

    def test_shortcuts(self):
        for text, number, shown in (("cmd+n", 0x811, "⌘N"), ("Cmd + Shift + 4", 0xA21, "⇧⌘4"), ("ctrl+alt+shift+command+a", 0xF04, "⌃⌥⇧⌘A"), ("option+left", 0x450, "⌥←"), ("cmd++", 0x82E, "⌘+"), ("cmd+plus", 0x82E, "⌘+"), ("cmd+-", 0x82D, "⌘-"),
                                    ("cmd+comma", 0x836, "⌘,"), ("ctrl+backslash", 0x131, "⌃\\"), ("cmd+0", 0x827, "⌘0"), ("f5", 0x3E, "F5"), ("shift+f20", 0x26F, "⇧F20"), ("shift+a", 0x204, "⇧A"), ("cmd+page up", 0x84B, "⌘⇞")):
            layout, _, sheet = make(settings('"04" = "%s"' % text.replace("\\", "\\\\")))
            self.assertEqual((sends(layout)["04"][0], sheet["modes"][0]["buttons"]["04"]["tapKeys"]), (number, shown), text)

    def test_what_the_sheet_calls_it(self):
        for what, label, name in (('"New note: cmd+n"', "New note", None), ('"cmd+n"', "⌘N", None), ('"COPY"', "copy", None), ('{ do = "copy", label = "Mine" }', "Mine", None), ('{ do = "copy", symbol = "star" }', "copy", None),
                                  ('"open https://www.example.com:80/a: b"', "example.com:80", "https://www.example.com:80/a: b"), ('"Post: open https://example.com"', "Post", "https://example.com"), ('"open mailto:a@example.com"', "a@example.com", "mailto:a@example.com"),
                                  ('"run echo a: b"', "echo", "echo a: b"), ('"Say it: run echo a: b"', "Say it", "echo a: b"), ('"shortcut Tidy: all"', "Tidy: all", "Tidy: all"), ('"open Safari.app"', "Safari", "Safari"),
                                  ('"open ~/Downloads/"', "Downloads", "~/Downloads/"), ('"open ~"', "Home", "~"), ('"open /"', "Disk", "/"), ('"window left-half"', "left half", "left-half/left-half")):
            with self.subTest(what):
                _, app, sheet = make(settings('"04" = ' + what))
                self.assertEqual((sheet["modes"][0]["buttons"]["04"]["tap"], app["keys"][0]["name"] if app["keys"] else None), (label, name))

    def test_what_is_said_about_the_ball_starts_the_same_way(self):
        _, _, sheet = make(settings('"04" = ["copy", "ball scrolls"]', '"03" = ["copy", "desktops: ball shortcuts"]'))
        self.assertEqual([sheet["modes"][0]["buttons"][b]["hold"] for b in ("04", "03")], ["+ ball: scroll", "+ ball: desktops"])

    def test_a_mode_changes_what_it_mentions_and_nothing_else(self):
        layout, app, sheet = make(settings('"03" = ["copy", "paste"]', '"04" = "cut"', "[mode.Browser]", 'apps = ["Safari"]', '"03" = "back"', "[mode.Writing]", '"03" = ["undo", "redo"]', '"04" = "backspace"', "[mode.Empty]"))
        self.follows_the_rules(layout)
        self.assertEqual([[sends(layout, n)[b] for b in ("03", "04")] for n in (1, 2, 3, 4)],
                         [[(0x806, 0x819), (0x81B, 0)], [(0x82F, 0x819), (0x81B, 0)], [(0x81D, 0xA1D), (0x2A, 0x2A)], [(0x806, 0x819), (0x81B, 0)]])
        self.assertEqual((app["names"], sheet["follows"]), ({"1": "Everyday", "2": "Browser", "3": "Writing", "4": "Empty"}, ["03", "04"]))
        self.assertEqual(app["tells"]["3"], [["03", "undo"], ["04", "backspace"]])

    def test_apps_are_found_whatever_way_their_names_are_written(self):
        mark = "\u200e"                                    # WhatsApp's own name starts with this one, and nobody can see it
        _, app, sheet = make(settings("[mode.Writing]", 'apps = ["%sWhatsApp", "Notes.app", " TextEdit "]' % mark, "[run]", 'terminal = "%siTerm.app"' % mark))
        self.assertEqual((app["apps"], app["terminal"], sheet["modes"][1]["apps"]), ({"whatsapp": 2, "notes": 2, "textedit": 2}, "iTerm", ["WhatsApp", "Notes", "TextEdit"]))

    def test_the_second_set(self):
        layout, app, sheet = make(settings(SECOND_SET, "[second_set]", '"04" = ["cut", "paste"]', '"M1" = "enter"', "[together]", '"02+M1" = "ring"', "[speed]", "pointer = 1000", "second_set = 450"))
        self.follows_the_rules(layout)
        self.assertEqual(sends(layout, SECOND), {"03": 0, "04": (0x81B, 0x819), "01": 0, "02": 1, "M1": (0x28, 0), "M2": 0})
        self.assertEqual(pairs(layout), {"02+M1": (0x6C, 0x6C, 45), "02+04": (0x81B, 0x819, 150)}, "pressed at the same moment they do what the second set does, unless [together] has something for them")
        self.assertEqual(layout["speeds"], [0] + [1000] * 6 + [450, 1000])
        self.assertEqual(sends(make(settings(SECOND_SET, "[second_set]", '"M1" = "click"'))[0], SECOND)["M1"], 209)
        self.assertEqual(sends(make(settings(SECOND_SET))[0], SECOND)["M1"], 209, "left out, it still clicks")

    def test_two_buttons_together(self):
        layout, _, _ = make(settings("[together]", '"04+03" = ["copy", "paste"]', '" m2 + M1" = "enter"'))
        self.assertEqual(pairs(layout), {"03+04": (0x806, 0x819, 380), "M1+M2": (0x28, 0, 45)}, "with the click button the wait is short, or every click would be late")

    def test_letting_go_early_of_two_buttons_counts_as_a_press(self):
        layout, app, _ = make(settings("[together]", '"01+03" = ["open Notes", "open Mail"]', '"01+04" = ["cheat sheet", "ring"]'))
        self.assertEqual(does(app, pairs(layout)["01+03"][1])["short"], {"do": "app", "name": "Notes"})
        self.assertNotIn("short", does(app, pairs(layout)["01+04"][1]), "the ring opens while they are down")

    def test_every_side(self):
        for side, angle in (("bottom", 0), ("left", 90), ("top", 180), ("right", 270)):
            layout, _, sheet = make(settings("[trackball]", 'side = "%s"' % side))
            self.assertEqual((layout["angles"], sheet["side"]), ([0] + [angle] * 8, side))
        for angle, side in ((0, "bottom"), (5, "bottom"), (359, "bottom"), (44, "bottom"), (46, "left"), (100, "left"), (181, "top"), (280, "right")):
            layout, _, sheet = make(settings("[trackball]", 'side = "left"', "angle = %d" % angle))
            self.assertEqual((layout["angles"][1:], sheet["side"]), ([angle] * 8, side), "an exact angle counts, and the sheet is drawn for the side that is nearest")

    def test_each_setting_arrives_where_it_belongs_and_nowhere_else(self):
        before = make(settings())
        for part, line, key, want in (("follow", "on = false", "follow", False), ("follow", "announce = false", "announce", False), ("hold", "repeat_after = 0.03", "repeatAfter", 0.03), ("hold", "repeat_every = 5", "repeatEvery", 5),
                                      ("hold", "hint_after = 0", "hintAfter", 0), ("run", 'terminal = "iTerm"', "terminal", "iTerm"), ("speed", "pointer = 400", "speeds", {"pointer": 400, "second": 600}), ("speed", "second_set = 4000", "speeds", {"pointer": 1600, "second": 4000})):
            _, app, _ = make(settings("[%s]" % part, line))
            self.assertEqual((app[key], {k for k in app if app[k] != before[1][k]}), (want, {key, "madeFrom"}), line)

    def test_the_ring(self):
        _, app, sheet = make(settings("[ring.One]", 'up = "open Mail"', '"down left" = "To the phone: qr code"', 'left = { do = "open ~/Music", label = "Songs", symbol = "music.note" }', "right = \"cheat sheet\"", '[ring."Two & more"]', 'up = "run htop"'))
        self.assertEqual(app["ring"][0], {"name": "One", "places": {"up": {"do": "app", "name": "Mail", "label": "Mail"}, "right": {"do": "sheet", "name": "", "label": "Cheat sheet"}, "down left": {"do": "qr", "name": "", "label": "To the phone"},
                                                                    "left": {"do": "folder", "name": "~/Music", "symbol": "music.note", "label": "Songs"}}})
        self.assertEqual(sheet["ring"][1], {"name": "Two & more", "places": {"up": "htop"}})
        self.assertEqual(make(settings())[1]["ring"], [])

    def test_where_the_apps_own_things_are(self):
        _, app, _ = make(settings(SECOND_SET, '"04" = "ring"', "[second_set]", '"03" = ["copy", "open copied link"]', "[mode.Browser]", '"01" = ["back", "live view"]', "[together]", '"01+M1" = ["cheat sheet", "cheat sheet pdf"]'))
        self.assertEqual(app["where"], {"ring": "04", "link": "hold 02 + 03", "live": "hold 01 in Browser", "sheet": "01 + M1", "pdf": "hold 01 + M1"})

    def test_what_opens_an_app(self):
        _, app, _ = make(settings('"04" = ["open Notes", "open Mail"]', "[mode.A]", '"03" = "open Music"', "[together]", '"M2+04" = ["open Safari", "open Mail"]'))
        self.assertEqual(app["opens"], {"04": "Notes", "04 hold": "Mail", "04+M2": "Safari", "04+M2 hold": "Mail"})

    def test_what_opens_an_app_in_the_second_set_is_not_among_the_pairs(self):
        _, app, _ = make(settings(SECOND_SET, "[second_set]", '"04" = "open Safari"'))
        self.assertEqual(app["opens"], {}, "nape open 02+04 would write it into [together], where it is refused")

    def test_the_click_button_can_have_a_name_too(self):
        self.assertEqual(make('[everyday]\n"M1" = "Left: click"\n')[2]["modes"][0]["buttons"]["M1"]["tap"], "Left")

    def test_what_only_the_ball_does_has_a_place_too(self):
        _, app, _ = make(settings('"04" = ["copy", "ball shortcuts"]', "[ball]", 'up = "cheat sheet"'))
        self.assertNotEqual(app["where"].get("sheet"), "", "left out, or in words")


class OwnKeys(Checks):
    """The trackball sends F13 and F16 to F20 for what Nape.app does. Somebody may use one of those for something else."""
    def test_your_own_stay_yours(self):
        for lines in (['"04" = "f18"'], ['"04" = ["copy", "f18"]'], ["[mode.A]", '"04" = "f18"'], ["[together]", '"01+04" = "f18"'], ["[ball]", 'up = "f18"']):
            layout, app, _ = make(settings('"03" = "cheat sheet"', *lines))
            self.assertIsNone(does(app, 0x6D), lines)
            self.assertEqual(does(app, sends(layout)["03"][0])["do"], "sheet", lines)

    def test_your_own_stay_yours_on_the_wheel_too(self):
        _, app, _ = make(settings('"03" = "cheat sheet"', 'wheel = ["f18", "f19"]'))
        self.assertIsNone(does(app, 0x6D), "turning the wheel would open the cheat sheet")

    def test_its_own_things_never_move(self):
        want = {"sheet": 0x6D, "pdf": 0x6E, "switcher": 0x6F, "ring": 0x6C, "link": 0x68, "quit": 0x6B, "qr": 0x168, "live": 0x16B, "practice": 0x16C, "edit": 0x16D}
        for name, does_ in SENDS.items():
            if type(does_) is not str: continue
            layout, _, _ = make(settings('"03" = ["open Notes", "open Mail"]', '"04" = ["copy", "%s"]' % name))
            self.assertEqual(sends(layout)["04"][1], want[does_], name)

    def test_the_same_thing_twice_needs_one_key(self):
        layout, app, _ = make(settings('"04" = ["open Notes", "open Mail"]', "[mode.A]", '"03" = "open Notes"'))
        self.assertEqual((sends(layout, 2)["03"][0], len(app["keys"])), (sends(layout)["04"][0], 2))


class Full(Checks):
    def test_there_is_room_for_everything_that_can_be_on_the_buttons(self):
        keys = ["%s+%s" % (mod, c) for mod in ("cmd", "ctrl") for c in "abcdefghijklmnopqrstuvwxyz0123456789"]
        for second, holds in ((True, 25), (False, 20)):
            layout, app, _ = make(full(lambda n: keys[n % len(keys)], second))
            self.follows_the_rules(layout)
            self.assertEqual((sum(map(len, layout["tapHold"])), len(layout["simult"]), app["keys"]), (holds, 15, []))

    def test_more_things_for_the_app_than_there_are_keys(self):
        own = [name for name, sends in SENDS.items() if type(sends) is str and name not in ("quit app", "ring", "switch apps")]
        most = 0
        for many in range(1, 60):
            text = full(lambda n: (own + ["open App %d" % i for i in range(60)])[n % many])
            try: layout, app, _ = make(text)
            except build.Wrong: continue
            self.follows_the_rules(layout)
            self.assertEqual(len({(k["key"], k["mods"]) for k in app["keys"]}), len(app["keys"]), "two things on one key")
            most = max(most, len(app["keys"]))
        self.assertTrue(30 < most <= 48, most)
        self.refused(text, "%d different things for Nape.app are on the buttons, and it has keys for no more than %d" % (46, 45))


class Wrong(Checks):
    def test_the_file_itself(self):
        with self.assertRaises(build.Wrong) as e: build.make((settings() + "# Büro\n").encode("latin-1"), None)
        self.assertEqual(str(e.exception), "settings.toml: it has to be saved as UTF-8 text")
        for text, says in (("", "there is no [everyday]"), ("[everyday]\n", "there is no [everyday]"), (settings("[follow", "on = true"), " ... line 3"), (settings('"04" = copy'), " ... line 3"), (settings('"04" = "copy'), " ... line 3"),
                           (settings('"04" = "copy"', '"04" = "cut"'), " ... line 4"), (settings("[mode.My apps]"), " ... line 3 ... needs quotes, such as [mode.\"My apps\"]"), (settings("[ring.R&D]"), " ... line 3 ... needs quotes"),
                           (settings("[togehter]"), "there is no [togehter]. Did you mean together?"), (settings("[buttons]"), "there is no [buttons]. It can be trackball, "), ("speed = 800\n" + settings(), "speed has to be a part of its own: [speed]"),
                           ('everyday = "click"', "everyday has to be a part of its own: [everyday]")):
            with self.subTest(text): self.refused(text, says)

    def test_an_umlaut_in_the_name_of_a_mode_gets_the_hint_about_quotes(self):
        self.refused(settings("[mode.Büro]"), " ... line 3 ... needs quotes")

    def test_slips_that_are_easy_to_make(self):
        for line, says in (('"04" = ["copy", "paste]', "line 3 has a quote too few"), ('"04" = ["copy" "paste"]', "line 3 can't be read. A quote, a comma or a ] is missing there"), ('"04" = ["copy", "paste"\n"03" = "enter"', " ... line 4 can't be read"),
                           ('04+M2 = "copy"', 'line 3 has no = where one should be, or a quote is missing before it. Two buttons go in quotes, such as "04+M2" ='), ("[follow]\nannounce = True", "line 4 has something in it that needs quotes. Only numbers, true and false go without"),
                           ("[hold]\nhint_after = 0,7", "line 4 has a number with a comma in it, and it takes a point"), ('"04" = "copy"\n"04" = "paste"', "line 4 sets something for the second time, or ends a list that does. Keep only one of the two"),
                           ("[mode.\"It's\"]\n[mode.\"It's\"]", "[mode.It's] is in there twice, the second time in line 4. A part can be there only once, so put its lines into the first one"),
                           ('"04 = "copy"', "line 3 has no = where one should be, or a quote is missing before it"), ('04" = "copy"', "line 3 has no = where one should be, or a quote is missing before it"),
                           ('"04" = "open ~/My\\ Folder"', "line 3 has a \\ in it. In the name of a folder, leave it out, even before a space. In a command, write \\\\ for it"),
                           ("[hold]\nhint_after = .7", "line 4 has a number that begins with a point, and it needs a 0 before that, such as 0.7"), ("[speed]\npointer = 1,600", "line 4 has a number with a comma in it, and it takes a point, such as 0.7, or nothing at all, such as 1600"),
                           ('"04" = "open https://example.com/?q=48,2', "line 3 has a quote too few"), ('"04" = copy   # x=1,2', "line 3 has something in it that needs quotes")):
            with self.subTest(line): self.refused(settings(line), says)
        self.refused(settings('[mode.X]\napps = ["Mail"'), "its end can't be read. A quote or a ] is missing there. ")
        with self.assertRaisesRegex(build.Wrong, "it starts with an invisible mark, a BOM"): build.make(b"\xef\xbb\xbf" + settings().encode(), None)

    def test_a_name_that_is_written_in_two_ways_is_one_app(self):      # a keyboard gives one é, the Mac gives programs the other
        self.assertEqual(build.plain("Aperc\u0327u.app"), build.plain("Aper\u00e7u"))

    def test_curly_quotes_from_a_text_editor(self):
        for line in ('"04" = “copy”', '“04” = "copy"', '"04" = "copy”', "[mode.“My apps”]", '"04" = [‘copy’, "paste"]'):
            with self.subTest(line): self.refused(settings(line), "line 3 has a curly quote in it, and it takes straight ones: ")
        make(settings('"04" = "say it: open https://example.com/?q=“hi”"'))        # inside straight ones they are only text

    def test_single_settings(self):
        for line, says in (("[trackball]\nsides = 'left'", "[trackball] has no sides. Did you mean side?"), ("[trackball]\nside = 'botom'", '[trackball] side has to be "right", "left", "top" or "bottom"'), ("[trackball]\nside = ['left']", "[trackball] side has to be"),
                           ("[trackball]\nangle = 360", "[trackball] angle has to be a whole number from 0 to 359"), ("[trackball]\nangle = 5.5", "[trackball] angle"), ("[trackball]\nangle = true", "[trackball] angle"),
                           ("[trackball]\nkeyboard = 'Klingon'", "[trackball] keyboard: this Mac has no layout called Klingon. `nape keyboard`"), ("[trackball]\nkeyboard = ''", "[trackball] keyboard has to be the name of a keyboard layout"),
                           *(("[speed]\npointer = %s" % n, "[speed] pointer has to be a whole number from 400 to 4000, in steps of 50") for n in ("350", "4050", "1610", "1600.0", "'1600'", "true")), ("[speed]\nsecond_set = 399", "[speed] second_set has to be"),
                           ("[speed]\npinter = 800", "[speed] has no pinter. Did you mean pointer?"), ("[follow]\non = 'yes'", "[follow] on has to be true or false, without quotes"), ("[follow]\nannounce = 1", "[follow] announce has to be"),
                           ("[hold]\nrepeat_after = 0.02", "[hold] repeat_after has to be seconds, from 0.03 to 5"), ("[hold]\nrepeat_every = nan", "[hold] repeat_every"), ("[hold]\nrepeat_after = true", "[hold] repeat_after"),
                           ("[hold]\nhint_after = 5.1", "[hold] hint_after has to be seconds, up to 5, or 0 for never"), ("[run]\nterminal = ''", "[run] terminal has to be the name of an app in quotes")):
            with self.subTest(line): self.refused(settings(line), says)

    def test_the_click_button(self):
        for text, says in (('[everyday]\n"M1" = "copy"', '[everyday] has to have one button that does "click"'), (settings('"04" = "click"'), '[everyday] has to have one button that does "click", and only one: 04 and M1 both do'),
                           ('[everyday]\n"M1" = ["click", "copy"]', "[everyday] M1 is the click button, so nothing can be on its hold"), (settings('"04" = ["copy", "click"]'), '[everyday] 04: only one button can be "click"'),
                           (settings("[mode.A]", '"M1" = "copy"'), "[mode.A] M1 is the click button, and that is the same everywhere"), (settings("[mode.A]", '"04" = "click"'), '[mode.A] 04: only one button can be "click"'),
                           (settings(SECOND_SET, "[second_set]", '"04" = "click"'), '[second_set] 04: only one button can be "click"'), (settings("[together]", '"01+04" = "click"'), '[together] 01+04: only one button can be "click"')):
            with self.subTest(text): self.refused(text, says)

    def test_the_buttons(self):
        for lines, says in ((['"05" = "copy"'], "[everyday] has no 05. The buttons are 01, 02, 03, 04, M1 and M2"), (['"04" = ["copy", "paste", "cut"]'], '[everyday] 04 has to be one thing, or two: ["press", "hold"]'), (['"04" = ["copy", 5]'], "[everyday] 04 has to be something in quotes"),
                            (['"04" = ["copy", "pasta"]'], "[everyday] 04 can't do pasta. Did you mean paste?"), (['"04" = ["copy", { label = "x" }]'], "[everyday] 04 has to be { do = "),
                            (['"04" = { do = "copy", label = "%s" }' % ("x" * 41)], "[everyday] 04 has a label of 41 letters, and 40 is the most"),
                            (["[ring.%s]" % ("x" * 21), 'up = "qr code"'], "[ring.%s] has a name of 21 letters, and 20 is the most" % ("x" * 21)), (['"04" = ["copy", "a"]'], "[everyday] 04 can't do a. "),
                            (['"04" = ["copy", "cdm+c"]'], "[everyday] 04 can't do cdm+c. "), (['"04" = ["copy", "cmd+ö"]'], "[everyday] 04 can't send cmd+ö: a US keyboard has no ö on a key of its own"), (['"04" = ["copy", "window left hlaf"]'], "[everyday] 04 can't move a window to left hlaf. Did you mean left half?"),
                            (['"04" = "second set"'], '[everyday] 04: "second set" is for keeping a button down, so it goes second'), (['"04" = "ball scrolls"'], '[everyday] 04: "ball scrolls" is for keeping'), (['"04" = "quit app"'], '[everyday] 04: "quit app" is for keeping'), (['"04" = ["copy", "switch tabs"]'], '[everyday] 04: "switch tabs" needs two buttons, so it goes in [together]'),
                            (['"04" = ["right click", "middle click"]'], "[everyday] 04: press and hold can't both be a mouse button"), (['"03" = ["copy", "middle click"]', "[mode.A]", '"03" = "right click"'], "[mode.A] 03: press and hold can't both be a mouse button"),
                            (["[mode.A]", '"04" = "coppy"'], "[mode.A] 04 can't do coppy. Did you mean copy? `nape actions` lists what there is")):
            with self.subTest(lines): self.refused(settings(*lines), says)

    def test_a_slip_in_what_a_button_does_everyday_names_the_button(self):
        self.refused(settings('"03" = "copy"', '"04" = "coppy"'), "[everyday] 04 can't do coppy")

    def test_the_wheel(self):
        for line, says in (('wheel = "scrol"', "[everyday] wheel has to be one of scroll, "), ('wheel = ["up"]', "[everyday] wheel has to be one of"), ('wheel = ["up", "dwon"]', "[everyday] wheel can't do dwon. "), ('wheel = ["open Mail", "up"]', "[everyday] wheel can only press keys, and open Mail isn't one"),
                           ('wheel = ["second set", "up"]', "[everyday] wheel can only press keys"), ('[mode.A]\nwheel = "volum"', "[mode.A] wheel has to be one of")):
            with self.subTest(line): self.refused(settings(line), says)

    def test_the_second_set(self):
        for lines, says in ((['"03" = ["copy", "second set"]', SECOND_SET], "[everyday] only one button can open the second set, and 03 and 02 both do"), (["[second_set]", '"04" = "copy"'], "[second_set] has something in it, but no button opens it"),
                            ([SECOND_SET, "[second_set]", '"02" = "copy"'], "[second_set] 02 is the button that is down for it"), ([SECOND_SET, "[second_set]", '"04" = ["copy", "ball scrolls"]'], '[second_set] 04: "ball scrolls" can only be the hold of a single button'),
                            ([SECOND_SET, "[second_set]", 'apps = ["Safari"]'], "[second_set] has no apps"), ([SECOND_SET, "[mode.A]", '"02" = ["copy", "paste"]'], "[mode.A] holding 02 opens the second set in every app"),
                            ([SECOND_SET, "[mode.A]", '"04" = ["copy", "second set"]'], '[mode.A] 04: "second set" belongs in [everyday]')):
            with self.subTest(lines): self.refused(settings(*lines), says)

    def test_two_buttons_together(self):
        for line, says in (('"01+05" = "copy"', "[together] 01+05 has to be two different buttons"), ('"01+01" = "copy"', "[together] 01+01 has to be two"), ('"01+03+04" = "copy"', "[together] 01+03+04 has to be two"), ('"01+03" = "copy"\n"03+01" = "cut"', "[together] 03+01 is there twice"),
                           ('"02+03" = "copy"', "[together] 02+03: 02 opens the second set, so what these two do is in [second_set], at 03"), ('"01+03" = ["copy", "ball scrolls"]', '[together] 01+03: "ball scrolls" can only be the hold of a single button'),
                           ('"01+03" = ["right click", "mouse back"]', "[together] 01+03: press and hold can't both be a mouse button"), ('"01+03" = "switch tabs"', '[together] 01+03: "switch tabs" is for keeping a button down, so it goes second'),
                           ('"01+03" = ["copy", "switch tabs"]\n"01+04" = ["copy", "switch tabs"]', '[together] 01+04: only two buttons can have "switch tabs", and 01+03 have it already')):
            with self.subTest(line): self.refused(settings(SECOND_SET, "[together]", line), says)

    def test_the_ball(self):
        for line, says in (('"up right" = "copy"', "[ball] has no up right. There is up, down, left and right"), ('up = "right click"', "[ball] up can't do right click"), ('up = "ball scrolls"', "[ball] up can't do ball scrolls"), ('up = "quit app"', "[ball] up can't do quit app"), ('up = "al windows"', "[ball] up can't do al windows. Did you mean all windows?")):
            with self.subTest(line): self.refused(settings("[ball]", line), says)

    def test_the_modes(self):
        for lines, says in ((["[mode.%s]" % m for m in "ABCD"], "there are 4 modes besides [everyday], and the trackball has room for 3"), (["[mode]", 'apps = ["Safari"]'], "mode has to be made of parts of their own, such as [mode.Browser]"),
                            (["[mode.everyday]"], "[mode.everyday] needs another name"), (["[mode.auto]"], "[mode.auto] needs another name"), (["[mode.Browser]", "[mode.browser]"], "[mode.browser] needs another name"), (["[mode.FifteenLetters1]"], "[mode.FifteenLetters1] needs another name: up to 14 letters"),
                            (["[mode.A]", 'apps = "Safari"'], "[mode.A] apps has to be a list of app names"), (["[mode.A]", 'apps = ["Safari", 5]'], "[mode.A] apps has to be a list"), (["[mode.A]", 'app = ["Safari"]'], "[mode.A] has no app. "),
                            (["[mode.A]", 'apps = ["Safari"]', "[mode.B]", 'apps = ["Mail", "\u200esafari.app"]'], "safari is in both A and B")):
            with self.subTest(lines): self.refused(settings(*lines), says)

    def test_the_ring(self):
        for lines, says in ((["[ring.A]", 'up = "copy"'], "[ring.A] up: copy can't be on the ring. It can open and run things, but not press keys"), (["[ring.A]", 'up = "ring"'], "[ring.A] up: ring can't be on the ring"), (["[ring.A]", '"up rihgt" = "open Mail"'], "[ring.A] has no up rihgt. Did you mean up right?"),
                            (["[ring.A]", 'middle = "open Mail"'], "[ring.A] has no middle. It can be up, up right, "), (["[ring.A]"], "ring has to be made of pages with something in them"), (["[ring]", 'up = "open Mail"'], "ring has to be made of pages"),
                            (["[ring.A]", 'up = ["open Mail", "open Notes"]'], "[ring.A] up has to be something in quotes")):
            with self.subTest(lines): self.refused(settings(*lines), says)


class Keyboards(Checks):
    """The trackball sends a place on the keyboard, and the Mac decides what is there. So undo is another number on a German Mac."""
    GERMAN = dict({c: actions.US[c] for c in "abcdefghijklmnopqrstuvwx,."}, y=0x1D, z=0x1C, **{"-": 0x38, "+": 0x30, "ö": 0x33, "ä": 0x34, "ü": 0x2F, "ß": 0x2D})
    FRENCH = dict({c: actions.US[c] for c in "bcdefghijklnoprstuvxy"}, a=0x14, q=0x04, z=0x1A, w=0x1D, m=0x33, **{",": 0x10, "-": 0x2E, "=": 0x38})

    def on(self, keyboard, places, what):
        """What 04 sends for WHAT, on that keyboard."""
        asked = []
        layout, _, _ = make(settings('"04" = "%s"' % what, "[trackball]", 'keyboard = "%s"' % keyboard), lambda name: asked.append(name) or places)
        self.assertEqual(asked, [keyboard])
        return sends(layout)["04"][0]

    def test_german_and_french(self):
        for what, us, german, french in (("copy", 0x806, 0x806, 0x806), ("undo", 0x81D, 0x81C, 0x81A), ("select all", 0x804, 0x804, 0x814), ("close", 0x81A, 0x81A, 0x81D), ("minimize", 0x810, 0x810, 0x833), ("settings", 0x836, 0x836, 0x810), ("back", 0x82F, 0x850, 0x850),
                                         ("forward", 0x830, 0x84F, 0x84F), ("zoom in", 0x82E, 0x830, 0x838), ("zoom out", 0x82D, 0x838, 0x82E), ("cmd+4", 0x821, 0x821, 0x821), ("enter", 0x28, 0x28, 0x28)):
            self.assertEqual((sends(make(settings('"04" = "%s"' % what))[0])["04"][0], self.on("German", self.GERMAN, what), self.on("French", self.FRENCH, what)), (us, german, french), what)
        self.assertEqual(self.on("German", self.GERMAN, "cmd+ö"), 0x833)

    def test_a_sign_without_a_key_of_its_own(self):
        with self.assertRaises(build.Wrong) as e: self.on("German", self.GERMAN, "cmd+[")
        self.assertIn("can't send cmd+[: a German keyboard has no [ on a key of its own", str(e.exception))

    def test_american_keyboards_need_no_looking_up(self):
        for name in ("US", "ABC", " US "): make(settings("[trackball]", 'keyboard = "%s"' % name), lambda name: self.fail("it asked for " + name))


class OnTheTrackball(Home):
    """The same settings, put on the pretend trackball."""
    def put_on(self, text):
        with open(self.dir + "/settings.toml", "w", encoding="utf-8") as f: f.write(text)
        self.make()
        return self.napectl("apply", self.dir + "/made/nape-layers.json")

    def test_everything_that_can_be_on_a_button_goes_on_it(self):
        names = [name for name, sends in SENDS.items() if name not in ("click", "second set", "ball scrolls", "ball shortcuts", "switch tabs", "quit app", "nothing") and not 210 <= (sends if type(sends) is int else 0) <= 226]
        for much in (names, names[::-1]): self.assertIn("read back correctly", self.put_on(full(lambda n: much[n % len(much)])))
        self.assertIn("read back correctly", self.put_on(DEFAULT))

    def test_a_button_can_do_nothing(self):
        self.assertIn("read back correctly", self.put_on(settings('"04" = "nothing"')))

    def test_the_macs_own_keyboard_layouts(self):         # this asks macOS, not the trackball
        def places(name): return json.loads(self.napectl("keyboard", name))["keys"]
        german = places("German")
        self.assertEqual({c: german.get(c) for c in Keyboards.GERMAN}, Keyboards.GERMAN)
        self.assertEqual({c: places("French").get(c) for c in Keyboards.FRENCH}, Keyboards.FRENCH)
        self.assertEqual(places("US"), actions.US)
        layout, _, _ = make(DEFAULT.replace('"US"', '"German"', 1), places)
        self.follows_the_rules(layout)

    follows_the_rules = Checks.follows_the_rules


if __name__ == "__main__": unittest.main()
