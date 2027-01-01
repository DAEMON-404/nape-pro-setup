"""The command nape: what it says, what it changes and what it leaves alone. The trackball is a pretend one, and so is the app."""
import glob, hashlib, importlib.machinery, importlib.util, json, os, pty, re, shutil, signal, struct, subprocess, time, unittest.mock

from common import ROOT, Home, read, write
import build

FILE = importlib.machinery.SourceFileLoader("nape", ROOT + "/bin/nape")      # it has no .py at its end, so a plain import doesn't find it
nape = importlib.util.module_from_spec(importlib.util.spec_from_loader("nape", FILE))
FILE.exec_module(nape)
DEFAULT = read(ROOT + "/settings.default.toml")
HOLDS, PAIRS, BALL, ANGLES, MODE = 81, 321, 471, 475, 484   # where the pretend trackball keeps things: tests/pretend.swift
AWAY = {"PRETEND_AWAY": "1"}
SWAPPED = '"04" = ["copy", "paste"]', '"04" = ["paste", "copy"]'      # a change that the trackball has to know about
LAUNCHCTL = """case $1 in
  print) [ ! -e "$HOME/stopped" ] || exit 113; echo "state = running" ;;
  bootout) touch "$HOME/stopped" ;;
  *) rm -f "$HOME/stopped" ;;
esac"""
APP = """case $2 in
  "mode "[1-9]) printf "\\\\00${2#mode }\\\\000" | dd of="$PRETEND" bs=1 seek=%d conv=notrunc 2>/dev/null ;;
esac""" % (MODE * 2)


class Mac(Home):
    """A home where everything is built, with a launchctl that knows whether the app was stopped, an app that changes the mode when it
    is asked to, and four apps of its own."""
    def setUp(self):
        super().setUp()
        self.toml, self.made, self.backups = (self.dir + name for name in ("/settings.toml", "/made", "/backups"))
        self.plist = self.home + "/Library/LaunchAgents/io.github.daemon-404.nape-pro-setup.plist"
        self.fake("launchctl", LAUNCHCTL)
        self.stand_in(self.dir + "/build/Nape.app/Contents/MacOS/Nape", APP)
        for app in ("Quillnote", "Acme Browser", "Utilities/Deepdive", "Rectangle"): os.makedirs("%s/Applications/%s.app" % (self.home, app))
        with open(self.dir + "/build/.built", "w") as f:    # what mac/build.sh writes down when it is done
            for name, sources in (("Nape.app", "app/*"), ("napectl", "napectl"), ("paint", "paint")):
                files = [self.dir + "/mac/build.sh", *sorted(glob.glob("%s/mac/%s.swift" % (self.dir, sources)))]
                f.write("%s %s\n" % (name, hashlib.sha256("".join(map(read, files)).encode()).hexdigest()))

    def asked(self): return re.findall(r"^Nape --send (.+)$", self.logged(), re.M)
    def on_it(self): return json.loads(self.napectl("dump"))

    def value(self, *path):
        """What settings.toml has there."""
        v = build.tomllib.loads(read(self.toml))
        for name in path: v = v[name]
        return v

    def by_hand(self, at, *numbers):
        """Changes the trackball as Keychron's launcher would, behind the back of all this."""
        with open(self.env["PRETEND"], "r+b") as f:
            f.seek(at * 2)
            f.write(struct.pack("<%dH" % len(numbers), *numbers))

    def hold(self, layer, col):
        """Where the hold of that button is kept."""
        with open(self.env["PRETEND"], "rb") as f: m = struct.unpack("<545H", f.read())
        return next(at + 4 for at in range(HOLDS, PAIRS, 6) if m[at:at + 3] == (1, layer, col))

    def started(self, *words, **env):
        """The command, while it runs. It has a session of its own, as in a terminal, so Ctrl-C is for all of it and not for this test."""
        return subprocess.Popen([self.dir + "/bin/nape", *words], env=dict(self.env, **env), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, encoding="utf-8", start_new_session=True)

    def stays(self, *words, says, code=1, **env):
        """The command says this, and leaves the settings, made/ and the trackball as they were."""
        now = lambda: ([read(f) for f in [self.toml, *sorted(glob.glob(self.made + "/*.json"))] if os.path.exists(f)], self.writes())
        was = now()
        self.assertIn(says, self.nape(*words, code=code, **env))
        self.assertEqual(now(), was)


class Editing(unittest.TestCase):
    """One value in settings.toml changes, and all the rest stays as somebody wrote it."""
    APPS = ("mode", "Web", "apps")

    def becomes(self, before, path, value, after): self.assertEqual(nape.put(before, path, value), after)
    def refused(self, before, path, value):
        with self.assertRaisesRegex(nape.Stop, "nape edit"): nape.put(before, path, value)
    def web(self, apps): return '[mode.Web]\napps = %s\nwheel = "tabs"\n' % apps

    def test_a_comment_behind_a_value_stays_in_its_column(self):
        text = "[speed]     # of the pointer\npointer    = 1600   # fast\nsecond_set = 600\n"
        self.becomes(text, ("speed", "pointer"), 900, "[speed]     # of the pointer\npointer    = 900    # fast\nsecond_set = 600\n")
        self.becomes(text, ("speed", "second_set"), 1200, "[speed]     # of the pointer\npointer    = 1600   # fast\nsecond_set = 1200\n")
        self.becomes("[speed]\npointer=900# slow", ("speed", "pointer"), 1000, "[speed]\npointer=1000 # slow")
        self.becomes(self.web('["A"]           # mine'), self.APPS, ["A", "B"], self.web('["A", "B"]      # mine'))

    def test_what_was_left_out_is_added(self):
        self.becomes("[speed] # of the pointer\nsecond_set = 600\n", ("speed", "pointer"), 900, "[speed] # of the pointer\npointer = 900\nsecond_set = 600\n")
        self.becomes("[speed]", ("speed", "pointer"), 900, "[speed]\npointer = 900")
        self.becomes('[everyday]\n"M1" = "click"\n', ("speed", "pointer"), 900, '[everyday]\n"M1" = "click"\n\n[speed]\npointer = 900\n')

    def test_an_app_goes_into_a_list_and_out_of_it(self):
        for before, apps, after in (
                ('["A", "B"]', "ABC", '["A", "B", "C"]'), ("[]", "A", '["A"]'), ("[ 'A', ]", "AB", "[ 'A', \"B\", ]"), ('["A"]', "", "[]"),
                ('["A", "B", "C"]', "BC", '["B", "C"]'), ('["A", "B", "C"]', "AC", '["A", "C"]'), ('["A", "B", "C"]', "AB", '["A", "B"]'),
                ('["A", "B",\n  "C"]', "ABCD", '["A", "B",\n  "C", "D"]'), ('["A", "B",\n  "C"]', "AC", '["A",\n  "C"]'), ('["A", "B",\n  "C"]', "AB", '["A", "B"]'),
                ('[\n  "A",\n  "B",\n]', "ABC", '[\n  "A",\n  "B",\n  "C",\n]'), ('[\n  "A",\n  "B",\n]', "A", '[\n  "A",\n]'), ('[\n  "A",\n  "B"\n]', "B", '[\n  "B"\n]')):
            with self.subTest(before): self.becomes(self.web(before), self.APPS, list(apps), self.web(after))

    def test_a_full_line_is_followed_by_a_new_one(self):
        names = ["Browser number %d" % n for n in range(6)]
        full = '["%s"' % '", "'.join(names[:5])
        self.becomes(self.web(full + "]"), self.APPS, names, self.web(full + ',\n        "Browser number 5"]'))

    def test_a_comment_in_a_list_never_ends_up_behind_another_app(self):
        self.becomes(self.web('[\n  "A",  # work\n  "B",\n  "C",\n]'), self.APPS, ["A", "C"], self.web('[\n  "A",  # work\n  "C",\n]'))
        self.becomes(self.web('[\n  "A",  # work\n  "B",\n]'), self.APPS, ["A"], self.web('[\n  "A",  # work\n  ]'))
        self.becomes(self.web('["A", "B",  # work\n  "C"]'), self.APPS, ["A", "C"], self.web('["A",  # work\n  "C"]'))
        self.refused(self.web('[\n  "A",\n  "B",  # work\n  "C",\n]'), self.APPS, ["A", "C"])
        self.refused(self.web('[\n  "A",  # work\n  "B",\n]'), self.APPS, ["B"])
        self.refused(self.web('[\n  "A",\n  "B"  # work\n]'), self.APPS, ["A", "B", "C"])

    def test_other_ways_to_write_it(self):
        pointer = ("speed", "pointer")
        self.becomes("speed.pointer = 1600\n", pointer, 900, "speed.pointer = 900\n")
        self.becomes("[mode . 'Web']\n\"apps\" = ['A']\n", self.APPS, ["A", "B"], "[mode . 'Web']\n\"apps\" = ['A', \"B\"]\n")
        for odd in ('"""\n[speed]\npointer = 1\n"""', '"a # [speed] \\" , ]"', "'pointer = 1 \\'"):
            self.becomes('[run]\nterminal = %s\n[speed]\npointer = 1600' % odd, pointer, 900, '[run]\nterminal = %s\n[speed]\npointer = 900' % odd)
        self.refused("speed = { pointer = 1600 }\n", pointer, 900)
        self.refused("speed.second_set = 600\n[everyday]\n", pointer, 900)

    def test_another_app_for_two_buttons(self):
        for before, how, after in (
                ('["open Safari", "open Mail"]', "04+M2", '["open Arc", "open Mail"]'), ('"open Safari"', "04+M2", '"open Arc"'),
                ('["open Safari", "open Mail"]', "04+M2 hold", '["open Safari", "open Arc"]'),
                ('["Web: open Safari", "copy"]', "04+M2", '["Web: open Arc", "copy"]'), ('["safari: open Safari.app", "copy"]', "04+M2", '["open Arc", "copy"]'),
                ('["copy", { do = "open Mail", symbol = "tray", label = "Mail" }]', "04+M2 hold", '["copy", { do = "open Arc", symbol = "tray" }]'),
                ('[\n  "open Safari",  # a press\n  "open Mail",    # a hold\n]', "04+M2 hold", '[\n  "open Safari",  # a press\n  "open Arc",    # a hold\n]')):
            with self.subTest(before): self.assertEqual(nape.opening('[together]\n"M2 + 04" = %s\n' % before, how, "Arc"), '[together]\n"M2 + 04" = %s\n' % after)
        self.assertEqual(nape.opening('[everyday]\n"02" = ["copy", "open Notes"]\n', "02 hold", "Arc"), '[everyday]\n"02" = ["copy", "open Arc"]\n')

    def test_the_jobs_of_the_buttons_trade_places(self):
        self.assertEqual(nape.trade(DEFAULT, "M1", "M2"), DEFAULT)
        for click, right in (("04", "02"), ("M2", "M1"), ("02", "04"), ("M2", "03"), ("01", "M1")):
            with self.subTest("%s %s" % (click, right)):
                roles = build.make(nape.trade(DEFAULT, click, right).encode())[2]["roles"]
                self.assertEqual((roles["click"], roles["right"]), (click, right))


class Asking(Mac):
    """nape on its own, and the commands that only look or pass something on."""
    def test_all_is_well(self):
        self.setup()
        said = self.nape()
        self.assertEqual(said, "✓ The app is running\n✓ The trackball is plugged in: Everyday buttons, battery 87%, pointer speed 1600\n"
                               "✓ Everything on the trackball is as settings.toml has it\n")
        self.assertEqual(self.nape("doctor"), said)
        self.assertEqual(self.writes(), [])

    def test_what_is_wrong_and_what_to_do_about_it(self):
        self.stays(says="✗ There is no settings.toml yet: nape setup")
        self.setup()
        self.stays(says="✗ The trackball isn't plugged in.", **AWAY)
        self.stays(says="✗ 04 is down, and the buttons don't change", PRETEND_DOWN="2")
        self.stays(says="✗ The trackball's firmware is too old for this", PRETEND_OLD="1")
        self.settings(*SWAPPED)
        self.stays(says="! settings.toml has changed and isn't in use yet: nape apply", code=0)
        self.settings('["paste", "copy"]', '["paste", "kopy"]')
        self.stays(says="✗ settings.toml: [everyday] 04 can't do kopy. Did you mean copy?")
        shutil.rmtree(self.made)
        self.settings('["paste", "kopy"]', '["copy", "paste"]')
        self.stays(says="✗ Nothing is in use yet: nape apply")
        write(self.home + "/stopped", "")
        self.stays(says="✗ The app isn't set up on this Mac. Run ~/nape-pro-setup/install.sh")
        write(self.plist, "")
        self.stays(says="✗ The app isn't running, so nothing opens and the buttons are the same in every app: nape restart")
        write(self.dir + "/mac/napectl.swift", "// newer")
        self.stays(says="✗ Not up to date: build/napectl. Run ~/nape-pro-setup/install.sh")
        os.remove(self.dir + "/build/napectl")
        for words in ((), ("setup",)): self.assertEqual(self.nape(*words, code=1), "✗ This isn't built yet. Run ~/nape-pro-setup/install.sh\n")

    def test_colours_are_for_a_terminal(self):
        def in_a_terminal(**env):
            ours, theirs = pty.openpty()
            try:
                subprocess.run([self.dir + "/bin/nape"], env=dict(self.env, **env), stdin=subprocess.DEVNULL, stdout=theirs, stderr=theirs)
                return os.read(ours, 9999).decode()
            finally: os.close(ours); os.close(theirs)
        self.assertIn("\033[32m✓\033[0m The app is running", in_a_terminal())
        self.assertIn("✓ The app is running", in_a_terminal(NO_COLOR="1"))
        self.assertNotIn("\033", self.nape(code=1))

    def test_asked_wrongly(self):
        self.setup()
        for words, says in (
                ("aply", "Did you mean nape apply?"), ("xyzzy", "There is no nape xyzzy. nape help lists"), ("use browser", "nape use MODE APP"),
                ("use office Arc", "There is Everyday, Browser, Writing and Terminal"), ("open 04+M2 hold", "nape open BUTTONS APP"),
                ("open 01+03 Arc", "These do: 04+M2, 04+M2 hold, 03+04 and 03+04 hold."), ("speed 1801", "in steps of 50"),
                ("speed second", "nape speed second 600"), ("follow maybe", "nape follow on|off"), ("apply now", "nape apply --over"),
                ("sheet now", "nape sheet"), ("setup --fast", "--fresh starts over"), ("restore a b", "nape restore [FILE]")):
            with self.subTest(words): self.stays(*words.split(), says=says, code=2)

    def test_not_with_sudo(self):
        with unittest.mock.patch("os.getuid", return_value=0), self.assertRaisesRegex(nape.Stop, "without sudo"): nape.main("help")

    def test_the_help_has_every_command_and_fits_a_terminal(self):
        said = self.nape("help")
        self.assertEqual(self.nape("use", "--help"), said)
        self.assertEqual(set(re.findall(r"^  nape (\w+)", said, re.M)), {*nape.COMMANDS, *nape.ASKED} - {"saved"})
        self.assertLessEqual(max(map(len, said.splitlines())), 80)

    def test_everything_a_button_can_do(self):
        said = self.nape("actions")
        for names in nape.GROUPS.values():
            for name in names: self.assertRegex(said, "(?m)  %s( |$)" % re.escape(name))
        self.assertLessEqual(max(map(len, said.splitlines())), 80)
        self.assertRegex(self.nape("actions", "undo"), r"^\w+\n  undo +⌘Z\n$")
        self.assertIn("Nothing here has zzz in it", self.nape("actions", "zzz", code=1))
        self.assertEqual(self.run_("/bin/sh", "-c", '"$0" actions | head -1', self.dir + "/bin/nape"), said.split("\n")[0] + "\n")

    def test_the_app_is_asked(self):
        self.setup()
        for word in nape.ASKED: self.nape(word)
        for words in (("follow", "off"), ("follow", "on"), ("mode", "auto")): self.nape(*words)
        self.assertEqual(self.asked(), [*nape.ASKED, "follow off", "follow on", "mode auto"])
        write(self.home + "/stopped", "")
        self.stays("ring", says="The app isn't set up on this Mac")
        write(self.plist, "")
        self.stays("ring", says="The app isn't running: nape restart")

    def test_other_buttons_until_the_app_changes(self):
        self.setup()
        self.assertIn("✓ Writing buttons, until you change app", self.nape("mode", "wri"))
        self.assertIn("Writing buttons, battery", self.nape())
        self.stays("mode", "second", says="There is no mode called second", code=2)
        self.stand_in(self.dir + "/build/Nape.app/Contents/MacOS/Nape")      # one that does nothing
        self.stays("mode", "browser", says="The trackball didn't change. Is one of its buttons down?")


class Applying(Mac):
    """nape apply and nape check, and nape saved, which the app runs when it sees that the file has changed."""
    def setUp(self):
        super().setUp()
        shutil.copyfile(self.dir + "/settings.default.toml", self.toml)

    def test_the_first_time_and_the_second(self):
        was = self.on_it()
        said = self.nape("apply")
        self.assertRegex(said, r"(?s)To have it back one day: nape restore\n.*settings\.toml is in use\. \d+ settings on the trackball were changed\n.*Drawing the cheat sheet\n$")
        self.assertEqual(json.loads(read(self.backups + "/first.json")), was)
        self.assertEqual(self.asked(), ["reload"])
        self.assertIn("✓ Everything on the trackball is as settings.toml has it", self.nape())
        self.stays("apply", says="✓ settings.toml is in use. The trackball had all of it already", code=0)
        self.assertEqual(json.loads(read(self.backups + "/first.json")), was)

    def test_without_the_cable_it_waits(self):
        self.stays("apply", says="so this waits. Plug in its cable, then: nape apply", **AWAY)      # the app does nothing by itself before the first time
        self.nape("apply")
        self.settings(*SWAPPED)
        self.stays("apply", says="so this waits. Plug in its cable and it happens by itself.", **AWAY)
        write(self.home + "/stopped", "")
        self.stays("apply", says="so this waits. Plug in its cable, then: nape apply", **AWAY)

    def test_what_is_only_for_the_app_does_not_need_the_cable(self):
        self.nape("apply")
        self.settings("hint_after   = 0.7", "hint_after   = 0  ")
        self.assertIn("✓ settings.toml is in use. The trackball isn't plugged in, so it wasn't checked", self.nape("apply", **AWAY))
        self.assertEqual(json.loads(read(self.made + "/app.json"))["hintAfter"], 0)

    def test_the_cable_comes_out_half_way(self):
        self.nape("apply")
        self.settings(*SWAPPED)
        self.assertIn("✗ Some buttons may be wrong now. This puts them right: nape apply", self.nape("apply", code=1, PRETEND_UNPLUG_AFTER="2"))
        self.assertIn("isn't in use yet", self.nape())
        self.nape("apply")
        self.assertEqual(self.nape("check"), "✓ Everything on the trackball is as settings.toml has it\n")

    def test_it_writes_nothing_when_something_is_in_the_way(self):
        self.stays("apply", says="✗ 04 has been down for 20 seconds, so it stopped", PRETEND_DOWN="2", PRETEND_PATIENCE="0")
        self.stays("apply", says="✗ The trackball's firmware is too old for this", PRETEND_OLD="1")
        os.remove(self.backups + "/first.json")
        os.mkdir(self.backups + "/first.json.new")          # so what is on it can't be saved
        self.stays("apply", says="first.json.new: Is a directory")
        self.assertEqual(self.writes(), [])

    def test_what_was_changed_in_the_launcher_stays(self):
        self.nape("apply")
        self.by_hand(self.hold(3, 0), 0x805)                # what holding 03 does in Writing
        self.by_hand(BALL, 0)
        self.by_hand(ANGLES + 2, 30)
        kept = ("· Changed on the trackball itself, so it stays. nape apply --over puts settings.toml back:\n    the angle of the ball in Browser: 30 instead of 0\n"
                '    the ball rolled up: "nothing" instead of "all windows"\n    03 in Writing: ["backspace", "cmd+b"] instead of ["backspace", "ball scrolls"]\n')
        self.assertEqual(self.nape("check"), kept + "✓ Everything else on the trackball is as settings.toml has it\n")
        self.stays("apply", says=kept, code=0)
        self.settings('"03" = "backspace"\n"01" = "undo"', '"03" = ["backspace", "paste"]\n"01" = "undo"')      # and something newer wins
        self.assertIn('so that is on it now:\n    it was 03 in Writing: ["backspace", "cmd+b"] instead of ["backspace", "paste"]\n', self.nape("apply"))
        self.assertIn("2 settings on the trackball were changed", self.nape("apply", "--over"))
        self.assertEqual(self.nape("check"), "✓ Everything on the trackball is as settings.toml has it\n")

    def test_a_trackball_that_forgot_everything(self):
        self.nape("apply")
        os.remove(self.env["PRETEND"])
        said = self.nape(code=1)
        self.assertIn('✗ The trackball isn\'t as settings.toml has it. nape apply puts this right:\n    the angle of the ball in Browser: 45 instead of 0\n', said)
        self.assertRegex(said, r"\n    and \d+ more: nape check\n$")
        said = self.nape("check", code=1)
        for line in ('04 in Everyday, Browser, Writing and Terminal: "nothing" instead of ["copy", "paste"]',
                     '04+M2: "nothing" instead of ["open Safari", "open Mail"]',
                     'the wheel turned right in Second set: "nothing" instead of "volume up"'):
            self.assertIn("\n    %s\n" % line, said)
        self.assertNotIn(" more: ", said)
        self.nape("apply")
        self.assertIn("✓ Everything on the trackball", self.nape())

    def test_what_was_on_it_is_saved_again_after_going_back(self):
        self.nape("apply")
        self.nape("restore")
        self.by_hand(12, 0x7C10, 0x7C11)                    # new buttons of somebody's own, made in the launcher
        mine = self.on_it()
        self.assertIn("To have it back one day: nape restore", self.nape("apply"))
        self.nape("speed", "900")
        self.nape("restore")
        self.assertEqual(self.on_it(), mine)
        self.stays("restore", says="because nothing from here is on the trackball")      # so what somebody makes now is safe
        self.assertEqual(self.on_it(), mine)
        self.assertEqual(sorted(json.loads(read(f)) == mine for f in glob.glob(self.backups + "/first-until-*.json")), [False, True])
        self.stays("speed", "1200", says="✗ Nothing is in use yet: nape apply")      # one small change isn't all of it

    def test_a_first_time_that_could_not_even_begin(self):
        self.nape("apply", code=1, PRETEND_DOWN="2", PRETEND_PATIENCE="0")
        self.napectl("mode", "1")                           # the pretend trackball only has a file once something was written to it
        self.by_hand(12, 0x7C10, 0x7C11)
        mine = self.on_it()
        self.nape("apply")
        self.nape("restore")
        self.assertEqual(self.on_it(), mine)

    def test_one_setting_and_the_same_buttons_everywhere(self):
        self.nape("apply")
        self.settings("second_set = 600", "second_set = 700")
        self.assertIn("1 setting on the trackball was changed", self.nape("apply"))
        self.assertNotIn("on = false", self.nape())
        self.settings("on       = true ", "on       = false")
        self.nape("apply")
        self.assertIn("· The buttons are the same in every app, because settings.toml has on = false under [follow]\n", self.nape())

    def test_a_backup_is_never_written_over(self):
        name = self.home + "/first-until"
        for end in ("", "-2", "-3"):                        # three in the same second
            self.assertEqual(nape.free(name, ".json"), name + end + ".json")
            write(name + end + ".json", "")

    def test_a_first_time_that_was_cut_off(self):
        was = self.on_it()
        self.nape("apply", code=1, PRETEND_UNPLUG_AFTER="30")
        self.assertNotEqual(self.on_it(), was)
        self.nape("apply")
        self.nape("restore")
        self.assertEqual((self.on_it(), len(glob.glob(self.backups + "/first-until-*"))), (was, 1))

    def test_the_app_puts_a_saved_file_to_use(self):
        self.nape("apply")
        self.stays("saved", says="", code=0)
        self.settings("pointer    = 1600", "pointer    = 900 ")
        self.assertEqual(self.nape("saved", NAPE_PLAIN="1"), "The new settings are in use\n")
        self.assertEqual(self.nape("saved", NAPE_PLAIN="1"), "")
        write(self.made + "/app.json", "{")                 # broken, for whatever reason
        self.nape("saved")
        self.assertIn("✓ Everything on the trackball", self.nape())

    def test_every_line_makes_sense_alone_when_the_app_asks(self):
        self.nape("apply")
        self.by_hand(BALL, 0)
        self.settings('"open Safari", "open Mail"', '"open Zorblax", "open Mail"')
        said = self.nape("apply", NAPE_PLAIN="1")
        self.assertIn("\nChanged on the trackball itself, so it stays. nape apply --over puts settings.toml back\n", said)
        self.assertNotRegex(said, r"(?m)^[ ✓!✗·]|:$")

    def test_ctrl_c_waits_until_the_trackball_is_done(self):
        p = self.started("apply", PRETEND_SLOW="3")
        while len(self.writes()) < 20 and p.poll() is None: time.sleep(0.01)
        os.killpg(p.pid, signal.SIGINT)                     # as a terminal does it: everything that runs in it gets the signal
        self.assertIn("✓ settings.toml is in use", p.communicate(timeout=60)[0])
        self.assertEqual(p.returncode, 0)

    def test_the_terminal_is_closed_while_it_writes(self):
        p = self.started("apply", PRETEND_SLOW="10")
        while len(self.writes()) < 20 and p.poll() is None: time.sleep(0.01)
        os.killpg(p.pid, signal.SIGHUP)
        p.communicate(timeout=60)
        self.assertEqual(p.returncode, -signal.SIGHUP)
        said = self.nape("apply")                           # napectl goes on, and this one waits for it
        self.assertIn("Waiting for another nape command to finish", said)
        self.assertIn("The trackball had all of it already", said)

    def test_several_at_once_lose_nothing(self):
        self.nape("apply")
        three = [self.started(*words) for words in (("use", "browser", "Quillnote"), ("speed", "900"), ("open", "03+04", "Deepdive"))]
        for p in three:
            said = p.communicate(timeout=60)[0]
            self.assertEqual(p.returncode, 0, said)
        self.assertIn("Quillnote", self.value("mode", "Browser", "apps"))
        self.assertEqual((self.value("speed", "pointer"), self.value("together", "03+04")), (900, ["open Deepdive", "open Messages"]))
        self.assertIn("✓ Everything on the trackball", self.nape())


class Changing(Mac):
    """nape use, open, speed and undo."""
    def setUp(self):
        super().setUp()
        self.setup()
        self.nape("apply")

    def new(self):
        """The lines of settings.toml that weren't there at the start."""
        return [line for line in read(self.toml).splitlines() if line not in DEFAULT.splitlines()]

    def test_an_app_gets_other_buttons(self):
        self.assertIn("✓ Slack gets the Everyday buttons from now on\n", self.nape("use", "everyday", "slack"))
        self.assertIn("✓ Notes gets the Browser buttons from now on\n", self.nape("use", "br", "notes.app"))
        self.nape("use", "terminal", "visual", "studio", "code")
        self.assertNotIn("isn't in Applications", self.nape("use", "browser", "deepdive"))
        self.assertIn("✓ Acme Browser gets the Browser buttons from now on\n", self.nape("use", "browser", "acme"))
        self.assertEqual(self.nape("use", "browser", "Acme", NAPE_PLAIN="1"), "Acme gets the Browser buttons from now on\n")      # picked in the menu, so there is one
        modes = build.make(read(self.toml).encode())[1]["apps"]
        self.assertEqual([modes.get(name) for name in ("slack", "notes", "visual studio code", "deepdive", "acme browser", "bear")], [None, 2, 4, 2, 2, 3])
        self.assertEqual(self.value("mode", "Terminal", "apps")[-1], "Visual Studio Code")
        self.assertTrue(all(line.startswith(("apps = ", "        ")) for line in self.new()), self.new())
        for words in (("use", "writing", "Quilnote"), ()): self.assertIn("! Quilnote isn't in Applications, so check its name. Did you mean Quillnote?", self.nape(*words))

    def test_two_buttons_open_another_app(self):
        self.assertIn("✓ 04+M2 opens Quillnote from now on\n", self.nape("open", "m2", "+", "04", "quillnote", **AWAY))      # the trackball sends the same key for it
        self.assertIn("✓ 03+04 hold opens Zorblax from now on\n! Zorblax isn't in Applications, so that does nothing until it is.", self.nape("open", "03+04", "hold", "Zorblax"))
        self.assertEqual(self.new(), ['"04+M2" = ["open Quillnote", "open Mail"]      # press again and you are back where you were', '"03+04" = ["open Notes", "open Zorblax"]'])
        self.assertEqual(self.writes(), [])
        self.assertIn("! Zorblax isn't in Applications, so a button can't open it.", self.nape())
        for other in ("~/Downloads", "https://example.com"): self.stays("open", "03+04", other, says="For a folder or a web address: nape edit", code=2)

    def test_the_speed_of_the_pointer(self):
        self.assertIn("is 1600, and 600 while the second set is on", self.nape("speed"))
        self.nape("speed", "900")
        self.nape("speed", "second", "450")
        self.assertEqual([re.sub(" *#.*", "", line) for line in self.new()], ["pointer    = 900", "second_set = 450"])
        self.assertIn("pointer speed 900\n✓ Everything on the trackball is as settings.toml has it", self.nape())
        self.stays("speed", "900", says="settings.toml has 900 already", code=0)

    def test_undo_and_undo_again(self):
        self.stays("undo", says="There is nothing to go back to yet")
        self.nape("speed", "900")
        self.nape("speed", "1200")
        self.stays("undo", says="Nothing was changed: the trackball isn't plugged in", **AWAY)
        for n in (900, 1200, 900):
            self.assertIn("✓ Back to pointer = %d\n" % n, self.nape("undo"))
            self.assertIn("✓ Everything on the trackball", self.nape())
        self.settings("pointer    = 900", "pointer    = 901")      # saved, but not in use: that is the last change then
        self.assertIn("✓ Back to pointer = 900\n", self.nape("undo"))
        self.stays("undo", says="[speed] pointer has to be a whole number")

    def test_a_change_that_does_not_work_leaves_the_file_as_it_was(self):
        self.stays("speed", "900", says="Nothing was changed: the trackball isn't plugged in, and this is kept on it. Plug in its cable and try again.", **AWAY)
        was = read(self.toml)
        self.assertIn("This puts them right: nape apply", self.nape("speed", "900", code=1, PRETEND_UNPLUG_AFTER="0"))
        self.assertEqual(read(self.toml), was)
        self.nape("apply")
        self.settings('"04" = ["copy", "paste"]', '"04" = ["kopy", "paste"]')
        for words in (("speed", "900"), ("use", "browser", "Quillnote"), ("open", "04+M2", "Quillnote")): self.stays(*words, says="can't do kopy. Did you mean copy?")

    def test_something_else_saved_the_file_just_then(self):
        with unittest.mock.patch.multiple(nape, settings=lambda: b"theirs", in_use=lambda: True, write=unittest.mock.DEFAULT) as patched:
            with self.assertRaisesRegex(nape.Stop, "nothing was changed. Try again"): nape.change(b"mine", b"new", "")
        patched["write"].assert_not_called()

    def test_an_app_whose_name_can_be_written_in_two_ways(self):      # the menu gives the Mac's spelling, a keyboard the other
        self.settings('"Safari", ', '"Aper\u00e7u", "Safari", ')
        self.nape("apply")
        self.nape("use", "Writing", "Aperc\u0327u", NAPE_PLAIN="1")
        self.assertNotIn("Aper\u00e7u", self.value("mode", "Browser", "apps"))
        self.assertIn("Aper\u00e7u", self.value("mode", "Writing", "apps"))

    def test_a_link_to_a_file_elsewhere_stays_one(self):
        os.rename(self.toml, self.home + "/mine.toml")
        os.symlink(self.home + "/mine.toml", self.toml)
        self.nape("speed", "900")
        self.assertTrue(os.path.islink(self.toml))
        self.assertIn("pointer    = 900\n", read(self.home + "/mine.toml"))


class GoingBack(Mac):
    """nape backup, nape restore and nape restart."""
    def setUp(self):
        super().setUp()
        self.was = self.on_it()
        shutil.copyfile(self.dir + "/settings.default.toml", self.toml)
        self.nape("apply")

    def test_as_it_was_before_all_this_and_back(self):
        write(self.plist, "")
        self.nape("mode", "writing")
        self.assertIn("To have both back: nape apply, then nape restart", self.nape("restore"))
        self.assertEqual(self.on_it(), self.was)
        self.assertIn("mode 1\n", self.napectl("status"))
        self.assertTrue(os.path.exists(self.home + "/stopped"))
        self.assertFalse(os.path.exists(self.made))         # or the app would go by it at the next login
        self.assertFalse(os.path.exists(self.backups + "/last-written.json"))
        self.nape("saved")                                  # one that was still waiting for its turn doesn't undo it
        self.assertEqual(self.on_it(), self.was)
        self.nape("apply")
        self.nape("restart")
        self.assertIn("✓ Everything on the trackball is as settings.toml has it", self.nape())

    def test_a_backup_of_your_own(self):
        self.nape("backup")
        backup, = glob.glob(self.backups + "/nape-*.json")
        self.assertEqual(json.loads(read(backup)), self.on_it())
        self.nape("speed", "900")
        self.stays("backup", backup, says="is there already. Give it another name")
        self.nape("restore", backup)
        self.assertEqual(self.on_it(), json.loads(read(backup)))
        self.nape("apply")
        self.assertIn("✓ Everything on the trackball is as settings.toml has it\n", self.nape("check"))
        self.nape("restore")                                # and what was there at the very beginning is still to be had
        self.assertEqual(self.on_it(), self.was)

    def test_what_was_there_first_outlives_other_files(self):
        self.nape("backup", self.home + "/ours.json")
        self.nape("restore")
        for _ in range(2): self.nape("restore", self.home + "/ours.json")      # the first saves what is there, the second has nothing of yours to save
        self.assertNotEqual(self.on_it(), self.was)
        self.nape("restore")
        self.assertEqual(self.on_it(), self.was)

    def test_once_the_app_is_gone(self):                    # after uninstall.sh and an n
        self.nape("backup", self.home + "/ours.json")
        self.assertRegex(self.nape("restore", self.home + "/ours.json"), r"\n· To have all of it back: ~/nape-pro-setup/install\.sh\n$")
        self.assertIn("· You can throw away ~/nape-pro-setup now. To have all of it back: ~/nape-pro-setup/install.sh\n", self.nape("restore"))

    def test_the_app_goes_on_when_nothing_can_be_put_back(self):
        self.stays("restore", says="The trackball isn't plugged in", **AWAY)
        self.stays("restore", self.toml, says="settings.toml is not a Nape Pro keymap")
        self.stays("restore", self.home + "/nothing.json", says="There is no ~/nothing.json")
        os.remove(self.backups + "/first.json")
        self.stays("restore", says="because nothing from here is on the trackball")
        self.assertFalse(os.path.exists(self.home + "/stopped"))

    def test_the_app_goes_on_when_it_did_not_get_that_far(self):
        write(self.plist, "")
        self.stays("restore", says="04 has been down for 20 seconds", PRETEND_DOWN="2", PRETEND_PATIENCE="0")
        self.assertFalse(os.path.exists(self.home + "/stopped"))
        self.assertIn("✓ Everything on the trackball is as settings.toml has it", self.nape())

    def test_without_the_app(self):                         # somebody quit it, and the trackball is on the buttons of the app that was in front then
        write(self.home + "/stopped", "")
        self.by_hand(MODE, 4)
        self.nape("restore")
        self.assertIn("mode 1\n", self.napectl("status"))

    def test_the_app_starts_again(self):
        self.stays("restart", says="The app isn't set up on this Mac. Run ~/nape-pro-setup/install.sh")
        write(self.plist, "")
        self.nape("restart")
        write(self.home + "/stopped", "")
        self.nape("restart")
        me = "gui/%d" % os.getuid()
        self.assertEqual(re.findall("^launchctl (?!print)(.*)$", self.logged(), re.M), ["kickstart -k %s/%s" % (me, nape.LABEL), "bootstrap %s %s" % (me, self.plist)])
        self.fake("launchctl", 'echo "Bootstrap failed: 5: Input/output error" >&2; exit 5')
        self.stays("restart", says="✗ The app didn't start: Bootstrap failed: 5: Input/output error")


class SettingUp(Mac):
    """nape setup. The answers come through a pipe, and when there are no more it is Enter for the rest."""
    def setUp(self):
        super().setUp()
        self.keyboard("US")

    def keyboard(self, name):
        """The Mac has this keyboard layout now."""
        real = self.dir + "/build/real-napectl"
        if not os.path.exists(real): os.rename(self.dir + "/build/napectl", real)
        self.stand_in(self.dir + "/build/napectl", '[ "$*" != keyboard ] || exec "%s" keyboard "%s"\nexec "%s" "$@"' % (real, name, real))

    def answers(self, *lines, more=(), code=0, **env): return self.nape("setup", *more, input="\n".join(lines) + "\n", code=code, **env)

    def test_enter_to_everything(self):
        said = self.answers()
        self.assertEqual(read(self.toml), DEFAULT.replace("[ring.Trackball]", nape.WINDOWS + "[ring.Trackball]"))      # Rectangle is there, so the ring gets a page for it
        self.assertLessEqual(max(map(len, said.split("Your settings are in")[0].splitlines())), 100)
        self.assertLessEqual(max(map(len, nape.LIES.splitlines())), 80)
        self.assertTrue(os.path.exists(self.backups + "/first.json"))
        self.assertIn("✓ Everything on the trackball is as settings.toml has it", self.nape())

    def test_other_answers(self):
        said = self.answers("right", "2", "quillnote", "Deepdve", "y", "", "Zorblax")
        self.assertIn("Did you mean Deepdive? [Y/n]", said)
        self.assertIn("! Zorblax isn't in Applications", said)
        self.assertIn("M1 and M2 are on the right, 04 clicks and 02 is the right click", said)
        self.assertEqual((self.value("trackball", "side"), self.value("everyday", "04"), self.value("everyday", "02")), ("right", "click", ["right click", "switch apps"]))
        self.assertEqual((self.value("together", "02+M1"), self.value("together", "03+M1")), (["open Quillnote", "open Deepdive"], ["open Notes", "open Zorblax"]))
        self.assertIn("✓ Everything on the trackball is as settings.toml has it", self.nape())

    def test_answers_that_make_no_sense(self):
        said = self.answers("5", "left right", "sideways", "3", "04", "04 04", "m2 01", "", "", "", "", "perhaps", "n")
        self.assertEqual((said.count("Type 1, 2, 3 or 4."), said.count("Then it is 1\n"), said.count("Type two of 01"), said.count("Type y or n.")), (3, 1, 2, 1))
        self.assertIn("M1 and M2 are towards you, M2 clicks and 01 is the right click", said)
        self.assertIn("To put them on the trackball: nape apply", said)
        self.assertEqual((self.value("everyday", "M2"), self.writes()), ("click", []))

    def test_it_guesses_how_the_trackball_lies(self):
        self.nape("setup", "--yes")
        self.by_hand(ANGLES + 1, 265)
        self.assertIn("Which one is it? [4]", self.answers(more=["--fresh"]))
        self.assertEqual(self.value("trackball", "side"), "right")

    def test_the_settings_you_had_are_kept(self):
        write(self.toml, "mine = 1")
        self.stays("setup", says="settings.toml stays as it is. To put it to use: nape apply", code=0)
        self.assertIn("The settings you had are in ~/nape-pro-setup/settings.toml.before\n", self.answers("y", *[""] * 6, "n"))
        self.assertIn("The settings you had are in ~/nape-pro-setup/settings.toml.before-2\n", self.answers(*[""] * 6, "n", more=["--fresh"]))
        self.assertEqual((read(self.toml + ".before"), read(self.toml + ".before-2")), ("mine = 1", read(self.toml)))

    def test_no_means_no(self):
        self.answers()
        self.stays("setup", "--fresh", says="Nothing was changed", code=0, input="\n" * 6 + "n\n")      # the app would put new settings on the trackball by itself

    def test_without_questions_and_without_the_trackball(self):
        said = self.nape("setup", "--yes", "--no-device")
        self.assertNotIn("?", said)
        self.assertIn("Plug in the trackball's cable, then: nape apply", said)
        self.assertIn("is 1600, and 600 while the second set is on", self.nape("speed"))      # there is no cheat sheet to draw yet
        self.assertFalse(os.path.exists(self.env["PRETEND"]))      # nobody asked it for anything
        self.assertIn("settings.toml is in use", self.nape("setup", "--yes", "--fresh"))
        said = self.answers("left", more=["--fresh"], **AWAY)
        self.assertNotIn("on the trackball now?", said)
        self.assertIn("Plug in the trackball's cable and they go on it by themselves", said)
        self.assertEqual(self.value("trackball", "side"), "left")

    def test_firmware_that_is_too_old_comes_before_the_questions(self):
        said = self.answers(code=1, PRETEND_OLD="1")
        self.assertRegex(said, r"^✗ The trackball's firmware is too old for this .*\n$")
        self.assertFalse(os.path.exists(self.toml))

    def test_other_keyboards(self):
        self.keyboard("German")
        self.assertIn("Your keyboard layout is called German, so the settings go by that", self.nape("setup", "--yes"))
        self.assertEqual(self.value("trackball", "keyboard"), "German")
        self.assertIn("✓ settings.toml has the same", self.nape("keyboard"))
        self.keyboard("US")
        self.assertIn('! settings.toml has German. To change that: nape edit, and in [trackball] write keyboard = "US"', self.nape("keyboard"))
        self.stand_in(self.dir + "/build/napectl", '[ "$1" = keyboard ] || exec "$0-gone"\necho \'{"name": "Tiny", "called": "Tiny", "keys": {"a": 4}}\'')
        self.assertIn("Your keyboard layout, Tiny, has no keys for some of the shortcuts", self.nape("setup", "--yes", "--fresh", "--no-device"))
        self.assertEqual(self.value("trackball", "keyboard"), "US")


if __name__ == "__main__": unittest.main()
