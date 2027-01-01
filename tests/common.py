"""What the tests share. Each test has a home folder and a copy of this repo to itself, and both are thrown away.

napectl is built with a pretend trackball in it (tests/pretend.swift), and launchctl, open and the like are small scripts that
only write down what they were asked to do. So no test reaches your trackball, your settings, your clipboard or the app that is running.
"""
import atexit, fcntl, os, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.dont_write_bytecode = True                              # the repo stays as clean as it was
sys.path.insert(0, os.path.join(ROOT, "lib"))
import build, sheet

# Everything of one run is in here. tests/run makes it, the test files it starts find it in their environment, and it goes at the end.
if "NAPE_TESTS" not in os.environ:
    os.environ["NAPE_TESTS"] = os.path.realpath(tempfile.mkdtemp(prefix="nape-tests-"))
    atexit.register(shutil.rmtree, os.environ["NAPE_TESTS"], ignore_errors=True)
SHARED = os.environ["NAPE_TESTS"]
NOT_COPIED = shutil.ignore_patterns(".git", "build", "made", "backups", "docs", "settings.toml", "__pycache__")


def built(name, main, *more):
    """A program made from MAIN and MORE (files and flags for swiftc). The first test that wants it builds it, the others wait."""
    program, source = os.path.join(SHARED, name), os.path.join(SHARED, name + "-source")
    with open(program + ".log", "a+") as log:
        fcntl.flock(log, fcntl.LOCK_EX)
        if not os.path.getsize(log.name):
            os.mkdir(source)
            shutil.copyfile(main, source + "/main.swift")   # the file that starts a program has to be called that
            r = subprocess.run(["swiftc", "-Onone", source + "/main.swift", *more, "-o", program], stdin=subprocess.DEVNULL, stdout=log, stderr=log)
            log.write("exit code %d\n" % r.returncode)
            log.flush()
        log.seek(0)
        said = log.read()
    if not said.endswith("exit code 0\n"): raise AssertionError("%s can't be built\n%s" % (name, said))
    return program


def napectl(): return built("napectl", ROOT + "/mac/napectl.swift", "-D", "PRETEND", ROOT + "/tests/pretend.swift")
def paint(): return built("paint", ROOT + "/mac/paint.swift")


def read(path):
    with open(path, encoding="utf-8") as f: return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f: f.write(text)


class Home(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="home-", dir=SHARED)
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        self.dir, self.log = self.home + "/nape-pro-setup", self.home + "/log"
        shutil.copytree(ROOT, self.dir, ignore=NOT_COPIED)
        os.makedirs(self.dir + "/build")
        os.mkdir(self.home + "/tmp")
        shutil.copy(napectl(), self.dir + "/build/napectl")
        self.stand_in(self.dir + "/build/Nape.app/Contents/MacOS/Nape")
        self.stand_in(self.dir + "/build/paint", 'echo drawn > "$2"\necho "[0, 0, 1, 1]"')
        for name in ("open", "pbcopy", "osascript", "defaults"): self.fake(name)
        self.fake("launchctl", '[ "$1" != print ] || echo "state = running"')
        self.fake("swiftc", 'echo "a napectl built here would reach the real trackball" >&2; exit 1')
        # A Mac program asks macOS for the home folder and doesn't look at HOME, so there is a second name for it.
        self.env = {"HOME": self.home, "CFFIXED_USER_HOME": self.home, "TMPDIR": self.home + "/tmp", "NAPE_DIR": self.dir, "LANG": "en_GB.UTF-8", "SHELL": "/bin/zsh",
                    "PATH": self.home + "/fake:/usr/bin:/bin:/usr/sbin:/sbin", "PRETEND": self.home + "/trackball", "PRETEND_LOG": self.home + "/writes"}

    def stand_in(self, path, does=""):
        """A script that writes its name and its words to the log, and then does this."""
        write(path, '#!/bin/sh\necho "${0##*/} $*" >> "%s"\n%s\n' % (self.log, does))
        os.chmod(path, 0o755)

    def fake(self, name, does=""):
        """A stand-in for one of the Mac's own commands."""
        self.stand_in(self.home + "/fake/" + name, does)

    def run_(self, *cmd, code=0, input=None, **env):
        """Everything it said. Without input there is nobody to answer. More names and values go into its environment."""
        r = subprocess.run(cmd, env=dict(self.env, **env), input=input or "", stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", timeout=100)
        self.assertEqual(r.returncode, code, "%s\n%s%s" % (" ".join(cmd), r.stdout, r.stderr))
        return r.stdout + r.stderr

    def nape(self, *words, code=0, input=None, **env): return self.run_(self.dir + "/bin/nape", *words, code=code, input=input, **env)
    def napectl(self, *words, code=0, **env): return self.run_(self.dir + "/build/napectl", *words, code=code, **env)

    def logged(self):
        """What the stand-ins were asked to do, a line each."""
        return read(self.log) if os.path.exists(self.log) else ""

    def writes(self):
        """What was written to the pretend trackball, a line each."""
        return read(self.env["PRETEND_LOG"]).splitlines() if os.path.exists(self.env["PRETEND_LOG"]) else []

    def settings(self, old, new):
        path = self.dir + "/settings.toml"
        text = read(path)
        self.assertEqual(text.count(old), 1, "%r has to be in settings.toml once" % old)
        write(path, text.replace(old, new))

    def make(self):
        """made/, from the settings.toml that is there now."""
        with open(self.dir + "/settings.toml", "rb") as f: layout, app, words = build.make(f.read())
        os.makedirs(self.dir + "/made", exist_ok=True)
        build.write(self.dir + "/made", layout, app, words)

    def setup(self):
        """As it is once everything is set up: the default settings, and a trackball, an app and a cheat sheet that agree with them."""
        shutil.copyfile(self.dir + "/settings.default.toml", self.dir + "/settings.toml")
        self.make()
        self.napectl("apply", self.dir + "/made/nape-layers.json", self.dir + "/backups/last-written.json")
        self.assertEqual(sheet.draw(self.dir + "/made", self.dir + "/build/paint"), "")
        for said in (self.log, self.env["PRETEND_LOG"]):    # preparing doesn't count
            if os.path.exists(said): os.remove(said)
