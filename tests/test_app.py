"""Nape.app. Its self-test, its pictures and the press engine are the real program. What it does with the trackball, the keys and
other apps is tried in tests/app.swift, where everything it could touch is taken away."""
import glob, os, re, subprocess, unittest

from common import Home, ROOT, built, read
import actions, build

MAIN = ROOT + "/mac/app/main.swift"
REST = sorted(set(glob.glob(ROOT + "/mac/app/*.swift")) - {MAIN})
SIX = '[everyday]\n"M1" = "click"\n"M2" = "right click"\n"04" = ["copy", "paste"]\n"02" = "enter"\n"03" = "backspace"\n"01" = "undo"\n'


def app(): return built("Nape", MAIN, "-wmo", *REST)
def sealed(): return built("app-test", ROOT + "/tests/app.swift", "-wmo", *REST)


class App(Home):
    def setUp(self):
        super().setUp()
        self.setup()

    def draw(self):
        """What it said, and the names of the pictures. All of them have something on them."""
        said = self.run_(app(), "--draw", self.home + "/pictures")
        made = {os.path.basename(f)[:-4]: os.path.getsize(f) for f in glob.glob(self.home + "/pictures/*.png")}
        self.assertEqual([n for n, size in made.items() if size < 3000], [])
        return said, set(made)

    def test_it_tests_itself(self):
        said = self.run_(app(), "--self-test")
        self.assertEqual((said.count(" right\n"), said.count("WRONG")), (6, 0), said)

    def test_a_slip_in_a_flag_starts_no_second_app(self):
        self.assertIn("doesn't know --selftest", self.run_(app(), "--selftest", code=2))

    def test_every_panel_draws_and_practice_has_an_answer_for_every_question(self):
        said, made = self.draw()
        self.assertRegex(said, r"^\d\d cards for practice, 0 wrong\n$")
        self.assertLessEqual({"rings", "ring-1", "ring-4-picked", "switcher", "switcher-plain", "hint", "live", "live-hold", "live-pair", "live-second", "practice-ask", "practice", "practice-shown", "practice-end", "qr", "note", "note-long"}, made)

    def test_also_lying_the_other_ways(self):
        for side in ("right", "left", "top"):
            with self.subTest(side):
                self.settings('side     = "bottom"' if side == "right" else 'side     = "%s"' % {"left": "right", "top": "left"}[side], 'side     = "%s"' % side)
                self.make()
                self.assertIn(" 0 wrong", self.draw()[0])

    def test_also_with_six_buttons_and_nothing_else(self):
        with open(self.dir + "/settings.toml", "w") as f: f.write(SIX)
        self.make()
        said, made = self.draw()
        self.assertIn(" 0 wrong", said)
        self.assertEqual({"rings", "hint", "live-second", "live-pair"} & made, set())

    def test_every_order_that_can_be_in_the_settings_is_one_it_knows(self):
        known = set(re.findall(r'case "(\w+)":', read(ROOT + "/mac/app/Nape.swift").split("func act(_ what")[1].split("default:")[0])) | {"quit"}      # quit takes a key that stays down, so it is done elsewhere
        named = build.Reader(None, "US").named
        orders = {v["do"] for v in map(named, actions.ACTIONS) if "do" in v} | {"app", "folder", "url", "run", "shortcut", "window"}
        self.assertEqual(orders, known)

    def test_what_a_press_does(self):                       # seconds, down or up, button. The trackball's own rules, as measured on one
        for given, want in (("1 down 03, 1.1 up 03", "press 03 Quick Look"), ("1 down 03, 1.6 up 03", "hold 03 + ball: scroll"), ("1 mode 3, 2 down 03, 2.1 up 03", "press 03 backspace"), ("1 down 03, 1.45 up 03", "hold 03 + ball: scroll"),
                            ("1 down M1, 1.03 down M2, 1.2 up M1, 1.2 up M2", "press M1+M2 enter"), ("1 down M1, 1.03 down M2, 1.6 up M1, 1.6 up M2", "hold M1+M2 select all"), ("1 down 04, 1.3 down M2, 1.35 up 04, 1.35 up M2", "press 04+M2 Safari"),
                            ("1 down M1, 1.2 down M2, 1.3 up M2, 1.4 up M1", "press M1 click, press M2 right click"), ("1 down M1, 1.02 down 02, 1.7 up M1, 1.7 up 02", "hold M1+02 the ring"),
                            ("1 down 02, 1.5 down M1, 1.6 up M1, 2 up 02", "hold 02 second set, press M1 enter"), ("1 mode 4, 2 down 02, 2.5 down 01, 2.6 up 01, 3 up 02", "hold 02 second set, press 01 address bar"),
                            ("1 down 02, 1.2 down 03, 1.65 up 03, 2 up 02", "hold 02 second set, press 03 backspace"), ("1 down 02, 1.05 down 03, 1.2 up 03, 1.2 up 02", "press 02+03 backspace"), ("1 down 02, 1.6 up 02, 2 down M1, 2.1 up M1", "hold 02 second set, press M1 click"),
                            ("1 down M1, 1.02 down M2, 1.1 down 03, 1.15 up M1, 1.15 up M2, 1.3 up 03", "press M1+M2 enter, press 03 Quick Look")):
            with self.subTest(given):
                said = self.run_(app(), "--replay", input=given.replace(", ", "\n") + "\n")
                self.assertEqual(", ".join(" ".join(line.split("\t")[1:]) for line in said.splitlines()), want)


class Sealed(Home):
    def test_nothing_of_the_real_mac_is_in_it(self):
        used = subprocess.run(["nm", "-u", sealed()], stdout=subprocess.PIPE, encoding="utf-8", check=True).stdout.split()
        self.assertEqual(set(used) & {"_IOHIDDeviceSetReport", "_IOHIDManagerOpen", "_IOHIDEventSystemClientCopyServices", "_InstallEventHandler", "_RegisterEventHotKey", "_CGWarpMouseCursorPosition", "_CGWindowListCopyWindowInfo", "_NSTemporaryDirectory",
                                      "_OBJC_CLASS_$_NSPasteboard", "_OBJC_CLASS_$_NSWorkspace", "_OBJC_CLASS_$_NSTask", "_OBJC_CLASS_$_NSUserDefaults", "_OBJC_CLASS_$_NSStatusBar"}, set())

    def test_what_the_app_does(self):
        self.setup()
        self.assertEqual(self.run_(sealed()), "the app: 0 wrong\n")
        # It left the script that a terminal would have been given, for a link that tries to be a command. In place of your shell comes `true`.
        self.run_("/bin/zsh", self.dir + "/script", SHELL="/usr/bin/true")
        self.assertEqual(read(self.home + "/got"), read(self.dir + "/link") + "\n")
        self.assertFalse(os.path.exists(self.home + "/pwned"), "the link was run")
        self.assertFalse(os.path.exists(self.dir + "/script"), "the script is still there")


if __name__ == "__main__": unittest.main()
