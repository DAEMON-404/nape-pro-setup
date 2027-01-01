"""mac/build.sh, install.sh and uninstall.sh, in a home of their own: what they need, what they put where, and that they leave alone
what isn't theirs. The compiler is a script that hands out programs that are there already."""
import glob, os, plistlib, pty, re, shutil, signal, subprocess, time, unittest

from common import read, write
from test_command import MODE, Mac

SWIFTC = """[ "$1" != --version ] || { echo "Swift version 6"; exit; }
for out; do :; done
case "$*" in *${NO_GOOD:-nothing}*) echo "mac/$NO_GOOD.swift:1:1: error: a slip" >&2; exit 1 ;; esac
name="${out##*/}"; cp "$HOME/programs/${name%.new}" "$out" """


class Scripts(Mac):
    def setUp(self):
        super().setUp()
        self.bin = self.home + "/.local/bin"
        os.makedirs(self.bin)
        self.env["PATH"] = self.bin + ":" + self.env["PATH"]
        os.mkdir(self.home + "/programs")
        for program in ("napectl", "paint", "Nape.app/Contents/MacOS/Nape"): shutil.copy(self.dir + "/build/" + program, self.home + "/programs/")
        self.fake("swiftc", SWIFTC)

    def build(self, *options, **more): return self.run_(self.dir + "/mac/build.sh", *options, **more)
    def install(self, *options, **more): return self.run_(self.dir + "/install.sh", *options, **more)
    def uninstall(self, *options, **more): return self.run_(self.dir + "/uninstall.sh", *options, **more)
    def compiled(self): return re.findall(r"^swiftc -O .*/(\w+)(?:\.new)?$", self.logged(), re.M)
    def program(self): return plistlib.loads(read(self.plist).encode())["ProgramArguments"][0]

    def typing(self, script, *answers, code=0, **env):
        """With a person there who types these lines. \x04 is Ctrl-D."""
        ours, theirs = pty.openpty()
        try:
            os.write(ours, "".join(answer + "\n" * (answer != "\x04") for answer in answers).encode())
            r = subprocess.run([self.dir + "/" + script], env=dict(self.env, **env), stdin=theirs, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", timeout=100)
        finally: os.close(ours); os.close(theirs)
        self.assertEqual(r.returncode, code, r.stdout)
        return r.stdout


class Building(Scripts):
    def test_only_what_has_changed_is_compiled(self):
        self.assertEqual(self.build("--check"), "")
        self.assertEqual(self.build(), "ready     build/Nape.app\nready     build/napectl\nready     build/paint\n")
        self.assertEqual(self.build(NAPE_NO_APP="1"), "ready     build/napectl\nready     build/paint\n")
        write(self.dir + "/mac/paint.swift", "// newer")
        self.assertEqual(self.build("--check", code=1), "build/paint\n")
        self.assertEqual(self.build(), "ready     build/Nape.app\nready     build/napectl\nbuilt     build/paint\n")
        self.assertEqual((self.compiled(), self.build("--check")), (["paint"], ""))

    def test_from_nothing(self):
        shutil.rmtree(self.dir + "/build")
        self.assertEqual(self.build("--check", code=1), "build/Nape.app\nbuild/napectl\nbuild/paint\n")
        self.assertEqual(sorted(self.build().splitlines()), ["built     build/Nape.app", "built     build/napectl", "built     build/paint"])
        self.assertEqual(sorted(self.compiled()), ["Nape", "napectl", "paint"])
        self.assertIn("Nape --self-test", self.logged())
        with open(self.dir + "/build/Nape.app/Contents/Info.plist", "rb") as f: self.assertEqual(plistlib.load(f)["CFBundleIdentifier"], "io.github.daemon-404.nape-pro-setup")
        self.assertEqual(sorted(os.listdir(self.dir + "/build")), [".built", "Nape.app", "napectl", "paint"])

    def test_what_cannot_be_compiled_stays_as_it_was(self):
        for source in ("napectl.swift", "paint.swift", "app/Nape.swift"): write(self.dir + "/mac/" + source, "// newer")
        was = read(self.dir + "/build/Nape.app/Contents/MacOS/Nape")
        self.stand_in(self.home + "/programs/Nape", 'echo "the ring is upside down"; exit 1')      # this one doesn't pass its own test
        r = subprocess.run([self.dir + "/mac/build.sh"], env=dict(self.env, NO_GOOD="napectl"), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
        said = r.stdout
        self.assertNotEqual(r.returncode, 0, said)          # the number is that of xargs, and it isn't the same everywhere
        self.assertIn("mac/napectl.swift:1:1: error: a slip", said)
        self.assertIn("the ring is upside down\nNape.app didn't pass its own test", said)
        self.assertIn("built     build/paint", said)
        self.assertEqual(read(self.dir + "/build/Nape.app/Contents/MacOS/Nape"), was)
        self.assertEqual(sorted(os.listdir(self.dir + "/build")), [".built", "Nape.app", "napectl", "paint"])
        self.assertEqual(self.build("--check", code=1), "build/Nape.app\nbuild/napectl\n")


class Installing(Scripts):
    def test_everything_and_all_of_it_again(self):
        said = self.install("--yes")
        self.assertEqual(os.readlink(self.bin + "/nape"), self.dir + "/bin/nape")
        self.assertIn("✓ Everything on the trackball is as settings.toml has it", self.run_("nape"))
        with open(self.plist, "rb") as f: item = plistlib.load(f)
        self.assertEqual((item["Label"], item["KeepAlive"]), ("io.github.daemon-404.nape-pro-setup", {"SuccessfulExit": False}))
        self.assertEqual(item["ProgramArguments"], [self.dir + "/build/Nape.app/Contents/MacOS/Nape"])
        self.assertRegex(self.logged(), r"launchctl bootout gui/\d+/io\.github\.daemon-404\.nape-pro-setup\nlaunchctl bootstrap gui/\d+ %s\n" % re.escape(self.plist))
        end = said.split("\n\n")[-1]
        self.assertIn("Ready. For the cheat sheet: 01 + 03. For the ring: 02 + M1.\n", end)
        self.assertLessEqual(end.count("\n"), 6)
        self.settings("pointer    = 1600", "pointer    = 900 ")
        mine = read(self.toml)
        self.assertIn("Ready. ", self.install())            # nobody is there, but these settings were chosen by somebody
        self.assertEqual((read(self.toml), self.compiled()), (mine, []))

    def test_the_questions(self):
        said = self.typing("install.sh", "right", "2", "", "", "", "", "y")
        self.assertEqual((self.value("trackball", "side"), self.value("everyday", "04")), ("right", "click"))
        self.assertIn("Ready. For the cheat sheet: 01 + 03. For the ring: 04 + M2.", said)      # as they are now

    def test_it_asks_before_the_first_write_also_the_second_time(self):
        for answers in ([*[""] * 6, "n"], ["n"]):      # setup's own questions come first, and then only this one
            said = self.typing("install.sh", *answers)
            self.assertIn("on the trackball now? What is on it is saved first. [Y/n]", said)
            self.assertIn("The buttons aren't on the trackball yet: make sure its cable is in and run  nape apply", said)
        self.assertEqual(self.writes(), [])
        self.typing("install.sh", "\x04", code=1)
        self.assertEqual(self.writes(), [])
        self.assertIn("Ready. ", self.typing("install.sh", "y"))
        self.assertNotIn("[Y/n]", self.typing("install.sh"))      # and now that it is on it, a newer version goes on it too
        self.run_("nape", "backup", self.home + "/mine.json")
        for file in ([], [self.home + "/mine.json"]):             # somebody took it off again, or put something else on it
            self.run_("nape", "restore", *file)
            self.assertIn("[Y/n]", self.typing("install.sh", "n"))

    def test_no_to_everything_changes_nothing(self):
        self.install("--yes")
        os.remove(self.toml)
        self.assertTrue(self.typing("install.sh", *[""] * 6, "n", code=1).endswith("Nothing was changed\n"))

    def test_what_went_wrong_is_what_it_says_at_the_end(self):
        self.install("--yes")
        self.settings("pointer    = 1600", "pointer    = 16000")
        said = self.install("--yes")
        self.assertIn("✗ settings.toml: [speed] pointer has to be a whole number", said)
        self.assertIn("One thing is left. The line with the ✗ above says what. After that, run  nape apply\n", said)
        self.assertNotIn("make sure its cable is in", said)
        self.settings("pointer    = 16000", "pointer    = 900")
        self.assertIn("The line with the ✗ above says what.", self.install("--yes", PRETEND_DOWN="2", PRETEND_PATIENCE="0"))

    def test_ctrl_c_ends_all_of_it(self):
        self.stand_in(self.home + "/programs/paint", "sleep 20")
        os.remove(self.dir + "/build/paint")
        p = subprocess.Popen([self.dir + "/install.sh", "--yes"], env=self.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", start_new_session=True)
        said = ""
        while "Drawing the cheat sheet" not in said:
            line = p.stdout.readline()
            self.assertTrue(line, said)
            said += line
        time.sleep(0.3)
        os.killpg(p.pid, signal.SIGINT)
        self.assertNotIn("started", p.communicate(timeout=20)[0])
        self.assertEqual(p.returncode, -signal.SIGINT)
        self.assertFalse(os.path.exists(self.plist))

    def test_the_trackball_is_left_alone(self):
        for options in ((), ("--no-device",), ("--yes", "--no-device")):      # the first: nobody is there to ask
            with self.subTest(options):
                said = self.install(*options)
                self.assertIn("One thing is left. The buttons aren't on the trackball yet: make sure its cable is in and run  nape apply\n", said)
                self.assertTrue(os.path.exists(self.toml))
                self.assertFalse(os.path.exists(self.env["PRETEND"]))
                self.assertIn("launchctl bootstrap", self.logged())
                os.remove(self.toml)

    def test_the_trackball_is_not_plugged_in(self):
        self.assertIn("One thing is left. ", self.install("--yes", PRETEND_AWAY="1"))
        self.assertIn("One thing is left. ", self.install("--yes", PRETEND_AWAY="1"))      # and once more, with settings.toml there
        self.assertIn("Ready. ", self.install("--yes"))

    def test_firmware_that_is_too_old_is_the_end_of_it(self):
        self.assertRegex(self.install("--yes", code=1, PRETEND_OLD="1"), r"✗ The trackball's firmware is too old for this .*\n$")
        self.assertFalse(os.path.exists(self.plist))

    def test_what_it_needs(self):
        for name, does, says in (
                ("uname", "echo Linux", "this is for a Mac"), ("id", "echo 0", "run this without sudo"),
                ("sw_vers", "echo 13.6.1", "this needs macOS 14 or newer, and you have 13.6.1"),
                ("xcode-select", "exit 2", "Run  xcode-select --install  and then this again"),
                ("swiftc", "echo 'You have not agreed to the licence.'; exit 69", "swiftc doesn't work. It says: You have not agreed")):
            with self.subTest(name):
                self.fake(name, does)
                self.assertRegex(self.install("--yes", code=1), "^Stopped: .*" + re.escape(says))
                os.remove("%s/fake/%s" % (self.home, name))
        self.assertEqual((os.listdir(self.bin), os.path.exists(self.toml), os.path.exists(self.plist)), ([], False, False))

    def test_options(self):
        self.assertIn("./install.sh --no-device", self.install("--help"))
        self.assertIn("./install.sh --no-device", self.install("--yes", "--fast", code=2))
        self.assertIn("./uninstall.sh --keep", self.uninstall("--help"))
        self.assertIn("./uninstall.sh --keep", self.uninstall("--fast", code=2))
        self.assertEqual((os.listdir(self.bin), os.path.exists(self.toml), self.logged()), ([], False, ""))

    def test_a_folder_where_the_app_would_not_work(self):
        for place in ("Downloads", "documents", "Desktop/tools", "Library/Mobile Documents/com~apple~CloudDocs"):
            with self.subTest(place):
                there = "%s/%s/nape pro" % (self.home, place)
                shutil.copytree(self.dir, there)
                said = self.run_(there + "/install.sh", "--yes", code=1)
                self.assertIn("Stopped: macOS keeps programs in the background out of this folder", said)
                self.assertFalse(os.path.exists(self.plist))
                move = said.splitlines()[-1]
                self.assertTrue(move.endswith(" ~/nape-pro-setup-2 && ~/nape-pro-setup-2/install.sh"), move)      # there is a ~/nape-pro-setup already
        self.run_("/bin/bash", "-c", move, NAPE_DIR="")      # what it says works
        self.assertEqual(self.program(), self.home + "/nape-pro-setup-2/build/Nape.app/Contents/MacOS/Nape")

    def test_another_program_called_nape_stays(self):
        for place in (self.bin, self.home + "/fake"):
            with self.subTest(place):
                self.stand_in(place + "/nape", "echo another one")
                said = self.install("--no-device")
                self.assertIn("nape. That is another program, so the one for the trackball is ~/nape-pro-setup/bin/nape\n", said)
                self.assertIn("and run  ~/nape-pro-setup/bin/nape apply\n", said)
                self.assertEqual(self.run_("nape"), "another one\n")
                self.uninstall("--keep")
                self.assertEqual(self.run_("nape"), "another one\n")
                os.remove(place + "/nape")
        self.assertEqual(os.listdir(self.bin), [])

    def test_a_link_to_another_copy_or_to_nowhere_is_replaced(self):
        shutil.copytree(self.dir, self.home + "/older")
        for to in ("/older/bin/nape", "/gone/bin/nape"):
            os.symlink(self.home + to, self.bin + "/nape")
            self.assertIn("linked    ~/.local/bin/nape\n", self.install("--no-device"))
            self.assertEqual(os.readlink(self.bin + "/nape"), self.dir + "/bin/nape")
            os.remove(self.bin + "/nape")

    def test_no_place_for_a_link(self):
        self.env["PATH"] = self.env["PATH"].replace(self.bin + ":", "")
        said = self.install("--no-device")
        self.assertIn("and run  ~/nape-pro-setup/bin/nape apply\n", said)
        says, hint = said.splitlines()[-2:]
        self.assertEqual(says, "To type only nape, run the next line once and open a new window:")
        self.run_("/bin/zsh", "-c", hint)
        self.assertIn("nape setup", self.run_("/bin/zsh", "-c", "source ~/.zshrc; nape help"))      # it does what it says
        self.assertTrue(self.install("--no-device", SHELL="/opt/homebrew/bin/fish").endswith("\nTo type only nape, put ~/nape-pro-setup/bin into your PATH\n"))
        self.env["PATH"] += ":" + self.dir + "/bin"
        self.assertIn("and run  nape apply\n", self.install("--no-device"))

    def test_a_folder_with_an_odd_name(self):
        odd = self.home + "/tools & <things>/it's here, Übung Łódź 開発"
        self.env["PATH"] = self.env["PATH"].replace(self.bin + ":", "")      # so that it has to say all of its paths
        os.makedirs(os.path.dirname(odd))
        os.rename(self.dir, odd)
        self.dir = self.env["NAPE_DIR"] = odd
        said = self.install("--yes")
        self.assertEqual(self.program(), odd + "/build/Nape.app/Contents/MacOS/Nape")
        self.run_("/bin/zsh", "-c", said.splitlines()[-1])
        self.assertIn("✓ The app is running", self.run_("/bin/zsh", "-c", "source ~/.zshrc; nape"))
        command = re.search(r"To take all of this away again: (.*)", said)[1]
        self.assertIn("stopped   the app", self.run_("/bin/bash", "-c", command + " --yes"))
        self.assertEqual((os.listdir(self.bin), os.path.exists(self.plist)), ([], False))

    def test_the_app_may_need_a_moment(self):
        self.fake("launchctl", '[ "$1" = bootstrap ] || exit 113\necho x >> "$HOME/tries"; [ "$(wc -l < "$HOME/tries")" -ge ${WHEN:-3} ]')
        self.assertIn("started   build/Nape.app", self.install("--no-device"))
        os.remove(self.home + "/tries")
        said = self.install("--no-device", code=1, WHEN="9")
        self.assertRegex(said, r"Stopped: the app doesn't start\. This may say why: launchctl bootstrap gui/\d+ ~/Library/LaunchAgents/.*\.plist\n$")


class Uninstalling(Scripts):
    def setUp(self):
        super().setUp()
        self.was = self.on_it()
        self.install("--yes")

    def gone(self):
        self.assertEqual((os.listdir(self.bin), os.path.exists(self.plist), os.path.exists(self.home + "/stopped")), ([], False, True))
        self.assertTrue(glob.glob(self.backups + "/first*.json"))      # the folder is still there with all that is in it
        self.assertTrue(os.path.exists(self.toml))

    def test_all_of_it_is_gone_and_the_trackball_is_as_it_was(self):
        said = self.uninstall("--yes")
        self.gone()
        self.assertEqual(self.on_it(), self.was)
        self.assertIn("defaults delete io.github.daemon-404.nape-pro-setup\n", self.logged())
        self.assertIn("You can throw away ~/nape-pro-setup now.", said)
        self.assertNotIn("still on the trackball", said)
        self.assertNotIn("nape restart", said)             # that is for somebody who wants to keep it
        self.by_hand(12, 0x7C10)                           # new buttons of somebody's own stay, when it is done once more
        now = self.on_it()
        self.uninstall("--yes")
        self.assertEqual(self.on_it(), now)
        self.assertIn("Ready. ", self.install("--yes"))    # and back again

    def test_the_buttons_stay_when_you_want_that(self):
        now = self.on_it()
        for how in (lambda: self.typing("uninstall.sh", "n").replace("\r", ""), lambda: self.uninstall("--keep"), self.uninstall):      # the last: nobody is there to ask
            self.by_hand(MODE, 4)                          # as it is while this terminal is in front
            said = how()
            self.assertIn("To put back what was on it before: ~/nape-pro-setup/bin/nape restore\nKeep ~/nape-pro-setup until then", said)
            self.assertNotIn("throw away", said)
            self.assertIn("mode 1\n", self.napectl("status"))
        self.gone()
        self.assertEqual(self.on_it(), now)
        self.run_(self.dir + "/bin/nape", "restore")       # what it says works
        self.assertEqual(self.on_it(), self.was)

    def test_ctrl_d_changes_nothing(self):
        now = self.on_it()
        self.typing("uninstall.sh", "\x04", code=1)
        self.assertEqual((self.on_it(), os.listdir(self.bin), os.path.exists(self.plist), os.path.exists(self.home + "/stopped")), (now, ["nape"], True, False))

    def test_enter_puts_the_trackball_back(self):
        self.assertIn("Put back what was on the trackball before? [Y/n] ", self.typing("uninstall.sh", ""))
        self.gone()
        self.assertEqual(self.on_it(), self.was)

    def test_without_the_cable(self):
        said = self.uninstall("--yes", PRETEND_AWAY="1")
        self.assertIn("What was on the trackball can't be put back now: the trackball isn't plugged in, and this needs its cable\n", said)
        self.assertIn("To put back what was on it before: ", said)
        self.gone()

    def test_with_two_trackballs(self):
        self.assertIn("can't be put back now: more than one of these trackballs is plugged in. Leave only the one you mean\n", self.uninstall("--yes", PRETEND_TWO="1"))

    def test_a_link_of_another_program_stays(self):        # also while the disk it leads to isn't there
        os.mkdir(self.home + "/bin")
        os.symlink("/Volumes/Tools/other/bin/nape", self.home + "/bin/nape")
        self.uninstall("--yes")
        self.gone()
        self.assertTrue(os.path.islink(self.home + "/bin/nape"))

    def test_when_the_trackball_cannot_be_put_back_nothing_is_taken_away(self):
        said = self.uninstall("--yes", code=1, PRETEND_DOWN="2", PRETEND_PATIENCE="0")
        self.assertIn("Stopped: nothing was taken away. To go on without that: ~/nape-pro-setup/uninstall.sh --keep\n", said)
        self.assertEqual((os.listdir(self.bin), os.path.exists(self.plist), os.path.exists(self.home + "/stopped"), os.path.exists(self.made + "/app.json")), (["nape"], True, False, True))
        self.assertIn("✓ The app is running\n", self.run_("nape"))

    def test_another_copy_of_all_this_goes_on(self):
        newer = self.home + "/build/newer"
        shutil.copytree(self.dir, newer)
        self.run_(newer + "/install.sh", "--no-device", NAPE_DIR=newer)
        self.assertIn("✗ The app belongs to another folder, ~/build/newer. Run ~/nape-pro-setup/install.sh\n", self.nape(code=1))
        now = self.on_it()
        for how in ("--keep", "--yes"):
            said = self.uninstall(how)
            self.assertIn("left      the trackball and the app as they are. They belong to ~/build/newer now\n", said)
            self.assertIn("Keep ~/nape-pro-setup until then", said)      # nowhere else is what was on the trackball at the very beginning
            self.assertNotIn("without the app", said)
            self.assertEqual((os.readlink(self.bin + "/nape"), os.path.exists(self.home + "/stopped"), self.on_it()), (newer + "/bin/nape", False, now))
        shutil.rmtree(newer)                               # that one was thrown away, and its login item can't start anything
        self.uninstall("--keep")
        self.assertEqual((os.listdir(self.bin), os.path.exists(self.plist)), ([], False))

    def test_this_folder_was_moved(self):
        os.rename(self.dir, self.home + "/tools")
        self.dir = self.env["NAPE_DIR"] = self.home + "/tools"
        said = self.nape(code=1)
        self.assertIn("✗ The app belongs to another folder, ~/nape-pro-setup. Run ~/tools/install.sh\n", said)
        for words in (("sheet",), ("mode", "browser"), ("restart",)): self.assertIn("Run ~/tools/install.sh\n", self.nape(*words, code=1))
        self.install("--yes")
        self.assertIn("✓ The app is running\n", self.run_("nape"))
        os.rename(self.dir, self.home + "/again")
        self.dir = self.env["NAPE_DIR"] = self.home + "/again"
        self.uninstall("--yes")                            # without an install.sh in the new place
        self.assertEqual((os.listdir(self.bin), os.path.exists(self.plist), self.on_it()), ([], False, self.was))


if __name__ == "__main__": unittest.main()
