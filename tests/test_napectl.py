"""napectl with the pretend trackball: what it reads and writes, what it leaves alone, and what it does when something is in the way."""
import glob, json, os, re, shutil, signal, struct, subprocess, time, unittest

from common import Home, read, write
import build

BROWSER, WRITING = 2, 3                                    # layers
B03, B04 = 0, 1                                            # columns
HOLDS, PAIRS, BALL, SPEEDS = 81, 321, 471, 494             # where the pretend trackball keeps things: tests/pretend.swift
CMD_K = 0x80E
RULE = """const {MD5, keymap, knob, tapHold, simult} = JSON.parse(require("fs").readFileSync(0))
console.log(MD5 === require("crypto").createHash("md5").update(JSON.stringify({keymap, knob, tapHold, simult})).digest("hex"))"""


class Trackball(Home):
    def setUp(self):
        super().setUp()
        self.file, self.record = self.dir + "/made/nape-layers.json", self.dir + "/backups/last-written.json"

    def apply(self, *more, **env): return self.napectl("apply", self.file, *more, **env)

    def change(self, old, new):
        self.settings(old, new)
        self.make()

    def edited(self, edit):
        """A layout file of its own, made from the one in made/ by EDIT."""
        layout = json.loads(read(self.file))
        edit(layout)
        write(self.home + "/edited.json", json.dumps(layout))
        return self.home + "/edited.json"

    def memory(self):
        with open(self.env["PRETEND"], "rb") as f: return struct.unpack("<545H", f.read())

    def by_hand(self, at, *numbers):
        """Changes it behind napectl's back, as Keychron's launcher would."""
        with open(self.env["PRETEND"], "r+b") as f:
            f.seek(at * 2)
            f.write(struct.pack("<%dH" % len(numbers), *numbers))

    def hold(self, layer, col):
        """Where the press of that button is kept. Its hold is the next one, and what says that they count is three before it."""
        m = self.memory()
        return next(at + 3 for at in range(HOLDS, PAIRS, 6) if m[at:at + 3] == (1, layer, col))

    def same(self): self.assertRegex(self.napectl("check", self.file), r"^same: \d+ settings match\n$")


class FromTheBox(Trackball):
    """A trackball that nothing was ever put on."""
    def setUp(self):
        super().setUp()
        shutil.copyfile(self.dir + "/settings.default.toml", self.dir + "/settings.toml")
        self.make()

    def test_everything_goes_on_it_and_a_dump_says_so(self):
        self.assertRegex(self.apply(), r"backup: .*\napplied: \d+ changed, all \d+ settings read back correctly\n$")
        self.same()
        dump, want = json.loads(self.napectl("dump")), json.loads(read(self.file))
        for part in ("keymap", "knob", "tapHold", "angles", "speeds"): self.assertEqual(dump[part][1:], want[part][1:], part)
        for part in ("id", "version", "simult", "gestures"): self.assertEqual(dump[part], want[part], part)

    def test_what_was_on_it_is_saved_first_and_can_be_put_back(self):
        was = json.loads(self.napectl("dump"))
        self.apply()
        backup, = glob.glob(self.dir + "/backups/device-*.json")
        self.assertEqual(json.loads(read(backup)), was)
        self.napectl("apply", backup)
        self.assertEqual(json.loads(self.napectl("dump")), was)
        self.assertEqual(len(glob.glob(self.dir + "/backups/device-*.json")), 2)      # also when both were made in the same second

    def test_a_dump_brings_everything_back(self):
        self.apply()
        was = self.memory()
        write(self.home + "/dump.json", self.napectl("dump"))
        os.remove(self.env["PRETEND"])                     # it was reset, or it is another one
        self.napectl("apply", self.home + "/dump.json")
        self.assertEqual(self.memory(), was)

    def test_nothing_is_written_without_a_backup(self):
        write(self.dir + "/backups", "a file where the folder should be")
        self.assertIn("backup failed, nothing written", self.apply(code=1))
        self.assertEqual(self.writes(), [])

    def test_the_hidden_layer_is_never_written(self):
        self.napectl("status")
        self.apply()
        self.by_hand(0, *range(4, 11))                     # its buttons, its wheel and its angle
        self.by_hand(63, 41, 42)
        self.by_hand(475, 123)
        was = self.memory()
        self.napectl("apply", self.edited(lambda layout: layout["keymap"].__setitem__(0, layout["keymap"][1])))
        os.remove(self.env["PRETEND_LOG"])
        self.change("pointer    = 1600", "pointer    = 1800")
        self.change('side     = "bottom"', 'side     = "left"')
        self.change('"04" = ["copy", "paste"]', '"04" = ["paste", "copy"]')
        self.apply()
        now = self.memory()
        self.assertEqual((now[:7], now[63:65], now[475]), (was[:7], was[63:65], 123))
        self.assertNotRegex("\n".join(self.writes()), r"(?m)^(5|21|167 (37|47|63|65|69)) 0 ")

    def test_it_goes_on_when_the_terminal_is_closed(self):  # half a layout would leave dead buttons
        for stop in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM):
            if os.path.exists(self.env["PRETEND"]): os.remove(self.env["PRETEND"])
            before = len(self.writes())
            p = subprocess.Popen([self.dir + "/build/napectl", "apply", self.file], env=dict(self.env, PRETEND_SLOW="3"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            while len(self.writes()) < before + 20 and p.poll() is None: time.sleep(0.01)
            p.send_signal(stop)
            self.assertEqual(p.wait(timeout=60), 0)
            self.same()

    def test_every_write_waits_until_no_button_is_down(self):  # one that is written while it is held can stay stuck until the cable is pulled
        for after in ("0", "20", "90", "140", "180"):      # before the first one, among the buttons, the holds, the pairs and the speeds
            if os.path.exists(self.env["PRETEND"]): os.remove(self.env["PRETEND"])
            self.apply(PRETEND_DOWN="2", PRETEND_DOWN_AFTER=after, PRETEND_DOWN_FOR="4")
            self.same()
        self.assertNotIn("STUCK", self.writes())


class InUse(Trackball):
    """The default settings are on it, and there is a record of that."""
    def setUp(self):
        super().setUp()
        self.setup()

    def check(self, code=0): return self.napectl("check", self.file, self.record, code=code)

    def test_nothing_to_do(self):
        os.remove(self.record)
        self.assertRegex(self.apply(self.record), r"^already applied: \d+ settings match\n$")
        self.assertEqual((self.writes(), read(self.record)), ([], read(self.file)))

    def test_check_names_every_difference_and_writes_nothing(self):
        self.change("pointer    = 1600", "pointer    = 1800")
        said = self.check(code=1)
        self.assertIn("speed 1: device 1600, file 1800\n", said)
        self.assertRegex(said, r"\n7 of \d+ settings differ\n$")
        self.assertEqual(self.writes(), [])

    def test_only_what_is_different_gets_written(self):
        for old, new, writes in (("pointer    = 1600", "pointer    = 1800", "167 35 "), ('side     = "bottom"', 'side     = "top"', "167 69 "), ('wheel = "volume"', 'wheel = "zoom"', "21 7 "),
                                 ('up    = "all windows"', 'up    = "copy"', "167 41 "), ('"M1+M2" = ["enter"', '"M1+M2" = ["tab"', "167 (46|39) "), ('"04" = ["cut", ', '"04" = ["copy", ', "167 (46|39|47|37 7) ")):
            self.change(old, new)
            self.apply(self.record)
            for line in self.writes(): self.assertRegex(line, "^" + writes, new)
            self.assertEqual(read(self.record), read(self.file))
            os.remove(self.env["PRETEND_LOG"])
        self.same()

    def test_the_wheel_turns_the_right_way(self):          # on the trackball 0 is anticlockwise and 1 is clockwise
        m = self.memory()
        self.assertEqual((m[63 + 2:63 + 4], m[63 + 14:63 + 16]), ((218, 217), (0xAA, 0xA9)))

    def test_a_change_made_in_the_launcher_stays(self):
        at = self.hold(BROWSER, B03)
        self.by_hand(at, CMD_K)
        self.assertRegex(self.check(), r"^KEPT tap 2 0: device 2062, file 211\nsame: ")
        self.change("pointer    = 1600", "pointer    = 1800")
        self.assertRegex(self.apply(self.record), r"^KEPT tap 2 0: device 2062, file 211\nbackup: .*\napplied: 7 changed")
        self.assertRegex(self.apply(self.record), r"^KEPT tap 2 0: device 2062, file 211\nalready applied: ")
        self.assertEqual(self.memory()[at], CMD_K)
        self.assertRegex(self.apply(), r"^backup: .*\napplied: 1 changed")      # without the record the file wins
        self.assertNotIn("KEPT", self.check())

    def test_where_both_changed_the_same_button_the_settings_win(self):
        self.by_hand(self.hold(BROWSER, B03), CMD_K)
        self.change('"03" = "middle click"', '"03" = "paste"')
        self.assertIn("OVER tap 2 0: device 2062, file 2073\n", self.apply(self.record))
        self.same()

    def test_pairs_changed_in_the_launcher_stay(self):
        pairs, m = json.loads(read(self.file))["simult"], self.memory()
        rows = [m[at:at + 5] for at in range(PAIRS, PAIRS + 5 * len(pairs), 5)]
        gone, changed = rows.pop(1), rows[0]
        rows[0] = (changed[0], CMD_K, *changed[2:])        # one with another hold, one gone, and one of three buttons that is new
        self.by_hand(PAIRS, *sum(rows, ()), CMD_K, 0, 200, 2 + 4 + 8, 0)
        self.assertEqual(set(re.findall(r"KEPT pair (\S+) ", self.check())), {"M1+M2", "03+M1", "04+01+02"})
        self.change('"01+M1" = ["undo", "redo"]', '"01+M1" = ["undo", "escape"]')
        self.apply(self.record)
        now = {p["cols"]: (p["tap"], p["held"]) for p in json.loads(self.napectl("dump"))["simult"]}
        self.assertNotIn(gone[3], now)
        self.assertEqual((len(now), now[changed[3]], now[2 + 4 + 8], now[4 + 16]), (len(pairs), (changed[0], CMD_K), (CMD_K, 0), (0x81D, 0x29)))
        self.apply()
        self.same()

    def test_the_speed_in_the_settings_can_be_asked_for_again(self):
        self.by_hand(543, 1000)                            # the trackball's own speed, which all but the second set follow
        self.by_hand(544, 4)
        self.assertEqual(self.check().count("KEPT speed"), 7)
        self.change("pointer    = 1600", "pointer    = 1800")
        self.assertEqual(self.apply(self.record).count("OVER speed"), 7)
        self.same()

    def test_an_import_in_the_launcher_takes_the_ball_shortcuts_off_and_they_come_back(self):
        self.by_hand(BALL, 0, 0, 0, 0)
        self.assertIn("applied: 4 changed", self.apply(self.record))
        self.same()

    def test_a_trackball_that_was_reset_gets_all_of_it(self):      # nothing on it is a change of yours then
        os.remove(self.env["PRETEND"])
        self.assertNotIn("KEPT", self.apply(self.record))
        self.same()

    def test_a_button_that_was_made_plain_in_the_launcher(self):    # its press and hold are left over, and still take one of the 25 places
        for before in ((), (self.record,)):
            self.by_hand(self.hold(BROWSER, B03) - 3, 2)
            self.by_hand(BROWSER * 7 + B03, CMD_K)
            for record in before: self.assertIn("KEPT key 2 0", self.apply(record))
            self.apply()
            self.same()

    def test_a_hold_that_moves_to_another_button_when_all_places_are_taken(self):
        def move(layout):
            self.assertEqual(sum(map(len, layout["tapHold"])), 25)
            moved = layout["tapHold"][BROWSER].pop(0)
            layout["keymap"][BROWSER][moved["col"]]["val"] = CMD_K
            layout["keymap"][8][B04]["val"] = 32297
            layout["tapHold"][8].append(dict(moved, col=B04))
        moved = self.edited(move)
        self.napectl("apply", moved)
        self.assertIn("same: ", self.napectl("check", moved))

    def test_it_was_unplugged_half_way(self):
        at = self.hold(BROWSER, B03)
        self.by_hand(at, CMD_K)                            # your own change has to survive this
        self.change('"01" = "undo"', '"01" = ["undo", "redo"]')
        self.change('"01" = "new tab"', '"01" = ["new tab", "close"]')
        for _ in range(2):                                 # the second time while it repairs the first
            self.assertIn("the trackball stopped answering. Is the cable in?", self.apply(self.record, code=3, PRETEND_UNPLUG_AFTER="1"))
            self.assertTrue(os.path.exists(self.dir + "/backups/half-written.json"))
            self.assertNotEqual(read(self.record), read(self.file))
        said = self.apply(self.record)
        self.assertEqual((re.findall("(KEPT|OVER) (.*):", said), self.memory()[at]), ([("KEPT", "tap 2 0")], CMD_K))
        self.assertFalse(os.path.exists(self.dir + "/backups/half-written.json"))
        self.assertIn("same: ", self.check())

    def test_unplugged_anywhere_on_the_way_it_is_finished_the_next_time(self):
        for after in ("0", "5", "40", "100", "150", "180"):
            os.remove(self.env["PRETEND"])
            self.apply(self.record, code=3, PRETEND_UNPLUG_AFTER=after)
            self.apply(self.record)
            self.same()

    def test_what_did_not_take_is_named_and_written_the_next_time(self):
        self.change("pointer    = 1600", "pointer    = 1800")
        self.assertRegex(self.apply(self.record, code=1, PRETEND_DEAF="1"), r"NOT SET speed 1: device 1600, file 1800\n(NOT SET .*\n)*7 settings did not take\n$")
        self.assertNotEqual(read(self.record), read(self.file))
        self.assertIn("applied: 7 changed", self.apply(self.record))
        self.same()


class InTheWay(Trackball):
    """Something is wrong before the first write. Then there is none."""
    def setUp(self):
        super().setUp()
        self.setup()
        self.change("pointer    = 1600", "pointer    = 1800")
        self.was = self.memory(), sorted(os.listdir(self.dir + "/backups")), read(self.record)

    def tearDown(self):
        self.assertEqual((self.memory(), sorted(os.listdir(self.dir + "/backups")), read(self.record), self.writes()), (*self.was, []))

    def test_a_button_is_down(self):
        self.assertIn("napectl: 03 + M2 has been down for 20 seconds, so it stopped.", self.apply(self.record, code=4, PRETEND_DOWN="33", PRETEND_PATIENCE="1"))

    def test_it_doesnt_say_whether_a_button_is_down(self):
        self.assertIn("the trackball stopped answering. Is the cable in?", self.apply(self.record, code=3, PRETEND_SILENT="1"))

    def test_it_isnt_plugged_in(self):
        for words in (["dump"], ["status"], ["buttons"], ["check", self.file], ["apply", self.file, self.record]):
            self.assertEqual(self.napectl(*words, code=1, PRETEND_AWAY="1"), "napectl: the trackball isn't plugged in, and this needs its cable\n")

    def test_two_are_plugged_in(self):
        self.assertIn("more than one of these trackballs is plugged in", self.napectl("apply", self.file, code=1, PRETEND_TWO="1"))

    def test_macos_doesnt_open_it(self):
        for number, says in ((0xE00002E2, "Input Monitoring"), (0xE00002C5, "another program keeps the trackball for itself"), (0xE00002BC, "macOS can't open it (e00002bc)")):
            self.assertIn(says, self.napectl("status", code=1, PRETEND_OPEN=str(number)))

    def test_it_answers_nothing(self):                     # that isn't old firmware
        for words in (["dump"], ["check", self.file], ["apply", self.file, self.record]):
            self.assertIn("the trackball stopped answering. Is the cable in?", self.napectl(*words, code=3, PRETEND_MUTE="1"))

    def test_an_answer_gets_lost(self):                    # or a pair of buttons would seem to be gone, and not be in the backup
        whole = self.napectl("dump")
        for question in ("167 40 3", "167 38 2", "18 0 0"): self.assertEqual(self.napectl("dump", PRETEND_LOST=question), whole, question)

    def test_its_firmware_is_too_old(self):
        for words in (["dump"], ["check", self.file], ["apply", self.file, self.record]):
            self.assertRegex(self.napectl(*words, code=5, PRETEND_OLD="1", PRETEND_FIRMWARE="v1.2.5"), r"firmware is too old for this \(v1\.2\.5\)\. Update it .* to 1\.3\.3 or newer")
        self.assertRegex(self.napectl("status", PRETEND_OLD="1", PRETEND_FIRMWARE="v1.2.5"), "firmware v1.2.5\nspeed -1\nangle -1\n")

    def test_the_file_isnt_a_layout(self):
        write(self.home + "/text.json", "not json")
        for path in ("/not/there", self.home + "/text.json", self.edited(lambda layout: layout.update(id=1)), self.edited(lambda layout: layout["keymap"].pop()), self.edited(lambda layout: layout["keymap"][1][0].pop("val"))):
            self.assertIn("%s is not a Nape Pro keymap" % path, self.napectl("apply", path, code=1))
        for edit in (lambda layout: layout["keymap"][3].pop(), lambda layout: layout["keymap"][3].append({"col": 7, "val": 4}), lambda layout: layout["keymap"][3][0].update(col=256),
                     lambda layout: layout["keymap"][3][0].update(col=1), lambda layout: layout["tapHold"][3].append({"col": 6, "tap": 4, "held": 5})):
            self.assertIn(" is not a Nape Pro keymap: layer 3 has too many buttons, or too few\n", self.napectl("apply", self.edited(edit), code=1))
        self.assertEqual(self.writes(), [])

    def test_the_file_asks_for_more_than_there_is(self):
        hold, pair = {"col": B04, "tap": 6, "held": 7, "tappingTerm": 200}, {"layer": 0, "cols": 3, "tap": 6, "held": 7, "timeout": 200}
        for edit, says in ((lambda layout: layout["tapHold"][8].append(hold), "26 buttons would have both a press and a hold, the trackball keeps 25"),
                           (lambda layout: layout.update(simult=[pair] * 31), "31 two-button presses, the trackball keeps 30"), (lambda layout: layout["knob"][1].update(cw=65536), "bad value for knob 1 1"),
                           (lambda layout: layout["simult"][5].update(cols=300), "bad value for pair"), (lambda layout: layout["simult"][5].update(layer=256), "bad value for pair")):
            self.assertIn(says, self.napectl("apply", self.edited(edit), code=1))

    def test_it_was_asked_wrongly(self):
        for words in ([], ["aply", self.file], ["apply"], ["check"], ["apply", self.file, self.record, "x"]): self.assertIn("usage: napectl dump | check FILE", self.napectl(*words, code=2))


class Asking(Trackball):
    def test_status_and_buttons(self):
        self.assertEqual(self.napectl("status"), "mode 1\nbattery 87\nbuttons up\nfirmware v1.3.3-ZK Nov 10 2026\nspeed 1600\nangle 0\n")
        self.assertIn("\nbuttons 03 + M1\n", self.napectl("status", PRETEND_DOWN="17"))
        self.assertEqual((self.napectl("buttons"), self.napectl("buttons", PRETEND_DOWN="17")), ("\n", "03 M1\n"))

    def test_mode(self):
        self.napectl("mode", "3")
        self.assertIn("mode 3\n", self.napectl("status"))
        for odd in ("0", "9", "x"): self.assertIn("usage: ", self.napectl("mode", odd, code=2))
        self.assertIn("has been down for 20 seconds", self.napectl("mode", "1", code=4, PRETEND_DOWN="1", PRETEND_PATIENCE="0"))
        self.assertIn("mode 3\n", self.napectl("status"))

    def test_watch(self):
        write(self.dir + "/made/app.json", json.dumps({"names": {"1": "Everyday"}, "keys": []}))
        self.assertRegex(self.napectl("watch", "0.5", PRETEND_DOWN="2", PRETEND_DOWN_FOR="5"), r"(?s)Everyday buttons\n.* 04 up  \(\d+ ms\)\n")

    @unittest.skipUnless(shutil.which("node"), "node isn't on this Mac")
    def test_keychrons_launcher_takes_a_dump(self):        # its own rule for the checksum, from its public code
        self.setup()
        r = subprocess.run(["node", "-e", RULE], input=self.napectl("dump"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
        self.assertEqual(r.stdout, "true\n")

    def test_keyboard_layouts(self):                       # macOS answers these, so the trackball needn't be there
        def ask(*name, code=0): return self.napectl("keyboard", *name, code=code, PRETEND_AWAY="1")
        for name in ("Swiss French", "SwissFrench", "swiss  french"): self.assertEqual({k: json.loads(ask(name))[k] for k in ("name", "called")}, {"name": "SwissFrench", "called": "Swiss French"}, name)
        self.assertEqual(json.loads(ask("german"))["name"], "German")
        self.assertIn("name", json.loads(ask()), "without a name it is the one in use")
        self.assertEqual(ask("Klingon", code=1), "napectl: this Mac has no keyboard layout called Klingon\n")


if __name__ == "__main__": unittest.main()
