"""Everything a button, the wheel or a place on the ring can do. `nape actions` prints this list.

What isn't on it can still be a shortcut (cmd+shift+n) or a sentence (open Safari, run htop, window left half).
Runs on the Python 3.9 that comes with Apple's Command Line Tools, so nothing here is newer than that.
"""
import difflib, os, re

# ---- the trackball's own numbers for keys: QMK's, protocol 12 ----
CTRL, SHIFT, OPT, CMD = 0x0100, 0x0200, 0x0400, 0x0800
CLICK, RIGHT_CLICK, NOTHING, THROUGH = 209, 210, 0, 1            # THROUGH: whatever the button does otherwise
CONTROL = 0xE0                                             # the key on its own. It stays down for as long as the buttons are
HOLD_LAYER = lambda n: 21024 + n
SECOND_LAYER, BALL_LAYER, SCROLL_LAYER = 7, 9, 10          # 9 and 10 are the trackball's: roll for four shortcuts, roll to scroll
MODS = {"ctrl": CTRL, "control": CTRL, "shift": SHIFT, "opt": OPT, "option": OPT, "alt": OPT, "cmd": CMD, "command": CMD}
BY_NAME = {"enter": 0x28, "return": 0x28, "escape": 0x29, "esc": 0x29, "backspace": 0x2A, "delete": 0x2A, "tab": 0x2B, "space": 0x2C,
           "forward delete": 0x4C, "home": 0x4A, "page up": 0x4B, "end": 0x4D, "page down": 0x4E, "right": 0x4F, "left": 0x50, "down": 0x51, "up": 0x52}
BY_NAME.update({"f%d" % (i + 1): 0x3A + i for i in range(12)}, **{"f%d" % (i + 13): 0x68 + i for i in range(8)})
SIGN = {"plus": "+", "minus": "-", "equals": "=", "comma": ",", "period": ".", "dot": ".", "slash": "/", "backslash": "\\", "semicolon": ";", "quote": "'"}
DIGITS = {c: 0x1E + i for i, c in enumerate("1234567890")}
# A key is sent by its place on the keyboard, and the Mac decides which letter that is. This is the American keyboard;
# for any other one `napectl keyboard NAME` looks the places up. Without that, "select all" on a French Mac would be cmd+Q.
US = dict({c: 0x04 + i for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")}, **{"-": 0x2D, "=": 0x2E, "[": 0x2F, "]": 0x30, "\\": 0x31, ";": 0x33, "'": 0x34, "`": 0x35, ",": 0x36, ".": 0x37, "/": 0x38})
SHOWN = {0x28: "↩", 0x29: "esc", 0x2A: "⌫", 0x2B: "⇥", 0x2C: "Space", 0x4C: "⌦", 0x4A: "↖", 0x4B: "⇞", 0x4D: "↘", 0x4E: "⇟", 0x4F: "→", 0x50: "←", 0x51: "↓", 0x52: "↑"}

# ---- the list. A text is a shortcut (more than one: the first that this keyboard has), a number is a key of the
#      trackball's own, and @ is something Nape.app does, because the Mac has no shortcut for it. ----
GROUPS = {
    "Text": {"copy": "cmd+c", "cut": "cmd+x", "paste": "cmd+v", "paste plain": "opt+shift+cmd+v", "select all": "cmd+a", "undo": "cmd+z", "redo": "shift+cmd+z",
             "enter": "enter", "escape": "escape", "tab": "tab", "space": "space", "backspace": "backspace", "delete word": "opt+backspace", "delete line": "cmd+backspace",
             "forward delete": "forward delete", "find": "cmd+f", "find next": "cmd+g", "save": "cmd+s", "print": "cmd+p", "emoji": "ctrl+cmd+space"},
    "Tabs and links": {"new tab": "cmd+t", "reopen tab": "shift+cmd+t", "next tab": "ctrl+tab", "previous tab": "ctrl+shift+tab", "switch tabs": CONTROL, "close": "cmd+w", "address bar": "cmd+l",
                       "back": ("cmd+[", "cmd+left"), "forward": ("cmd+]", "cmd+right"), "reload": "cmd+r", "bookmark": "cmd+d", "zoom in": ("cmd+=", "cmd+plus"), "zoom out": "cmd+-",
                       "actual size": "cmd+0", "to the top": "cmd+up", "to the end": "cmd+down", "page up": "page up", "page down": "page down",
                       "mouse back": 212, "mouse forward": 213, "open copied link": "@link", "qr code": "@qr"},
    "Windows": {"all windows": "ctrl+up", "app windows": "ctrl+down", "space left": "ctrl+left", "space right": "ctrl+right", "new window": "cmd+n",
                "show desktop": "f11", "full screen": "ctrl+cmd+f", "minimize": "cmd+m", "hide": "cmd+h"},
    "Apps": {"spotlight": "cmd+space", "switch apps": "@switcher", "settings": "cmd+,", "quit app": "@quit", "force quit": "opt+cmd+escape"},
    "Screen": {"screenshot area": "shift+cmd+4", "screenshot screen": "shift+cmd+3", "screenshot tools": "shift+cmd+5", "copy screen area": "ctrl+shift+cmd+4", "lock screen": "ctrl+cmd+q"},
    "Sound": {"play / pause": 0xAE, "next track": 0xAB, "previous track": 0xAC, "mute": 0xA8, "volume up": 0xA9, "volume down": 0xAA},
    "Pointer": {"click": CLICK, "right click": RIGHT_CLICK, "middle click": 211, "double click": 32302, "click lock": 32304,
                "ball scrolls": HOLD_LAYER(SCROLL_LAYER), "ball shortcuts": HOLD_LAYER(BALL_LAYER), "second set": HOLD_LAYER(SECOND_LAYER), "nothing": NOTHING},
    "Terminal": {"last command": "up", "stop command": "ctrl+c", "search commands": "ctrl+r", "clear screen": "ctrl+l"},
    "Nape": {"cheat sheet": "@sheet", "cheat sheet pdf": "@pdf", "ring": "@ring", "live view": "@live", "practice": "@practice", "nape settings": "@edit"},
}
ACTIONS = {name: (does, group) for group, names in GROUPS.items() for name, does in names.items()}
ALSO = {"return": "enter", "esc": "escape", "delete": "backspace", "play/pause": "play / pause", "play pause": "play / pause", "play": "play / pause", "pause": "play / pause", "mission control": "all windows",
        "app expose": "app windows", "refresh": "reload", "address": "address bar", "search": "spotlight", "app switcher": "switch apps", "close tab": "close", "quit": "quit app", "delete words": "delete word",
        "the ring": "ring", "pdf": "cheat sheet pdf", "drag lock": "click lock", "roll to scroll": "ball scrolls", "off": "nothing", "none": "nothing"}
SAY = {"cheat sheet pdf": "the PDF", "ring": "the ring", "ball scrolls": "+ ball: scroll", "ball shortcuts": "+ ball", "switch tabs": "+ wheel: tabs", "app windows": "this app's windows", "nothing": ""}
HOLD_ONLY = ("ball scrolls", "ball shortcuts", "second set", "switch tabs")
KEPT_DOWN = ("ring", "switch apps")                        # open for as long as the buttons are down, so on their own these are the press and the hold
# With only one thing on a button, holding it does nothing, except for these: they repeat
REPEATS = ("backspace", "delete word", "forward delete", "page up", "page down", "zoom in", "zoom out", "volume up", "volume down")
MOUSE = lambda code: 209 <= code <= 226 or code == 32304     # Keychron's launcher refuses two of these on one button, so press and hold can't both be one
# What turning the wheel can be: clockwise, anticlockwise
WHEEL = {"scroll": (217, 218), "scroll reversed": (218, 217), "scroll sideways": (220, 219), "volume": (0xA9, 0xAA), "arrow keys": ("down", "up"), "zoom": ("zoom in", "zoom out"), "tabs": ("next tab", "previous tab"), "nothing": (NOTHING, NOTHING)}
WHEEL_ALSO = {"arrows": "arrow keys", "off": "nothing"}
# Moving the window in front needs another app: a Mac lets no program do it without the Accessibility permission, and Nape
# doesn't ask for that. Raycast and Rectangle (and Rectangle Pro) take orders by link; these are what each of them calls the same thing.
# Raycast makes the link from the command's title, and version 2 has new titles for two of these: "version 1|version 2".
WINDOW = {"maximize": ("maximize", "maximize"), "almost maximize": ("almost-maximize", "almost-maximize"), "restore": ("restore", "restore"), "center": ("center", "center"),
          "left half": ("left-half", "left-half"), "right half": ("right-half", "right-half"), "top half": ("top-half", "top-half"), "bottom half": ("bottom-half", "bottom-half"),
          "top left": ("top-left-quarter", "top-left"), "top right": ("top-right-quarter", "top-right"), "bottom left": ("bottom-left-quarter", "bottom-left"), "bottom right": ("bottom-right-quarter", "bottom-right"),
          "first third": ("first-third", "first-third"), "center third": ("center-third", "center-third"), "last third": ("last-third", "last-third"),
          "first two thirds": ("first-two-thirds", "first-two-thirds"), "last two thirds": ("last-two-thirds", "last-two-thirds"),
          "larger": ("make-larger", "larger"), "smaller": ("make-smaller", "smaller"), "next display": ("next-display|move-to-next-display", "next-display"), "previous display": ("previous-display|move-to-previous-display", "previous-display")}
SENTENCES = [("open APP", "an app by its name, a folder such as ~/Downloads, or a web address. $LINK in an address is the link you copied"),
             ("run COMMAND", 'in a new terminal window. "$LINK" in it, with the quotes, is the link you copied'),
             ("shortcut NAME", "one of yours from Apple's Shortcuts app. It gets the link you copied"),
             ("window PLACE", "moves the window in front, if you have Raycast, Rectangle or Rectangle Pro: " + ", ".join(WINDOW))]
APP_DOES = ("open", "run", "shortcut", "window")


class Wrong(Exception): """One sentence for the person who wrote the settings."""


def near(word, known, many=8):
    m = difflib.get_close_matches(word.lower(), list(known), 1, 0.6)
    return " Did you mean %s?" % m[0] if m else " It can be %s." % ", ".join(known) if len(known) <= many else ""


class Reader:
    """Turns what somebody wrote in settings.toml into what the trackball sends and what Nape.app does."""
    def __init__(self, places=None, keyboard="American"):
        self.places, self.keyboard = places or US, keyboard

    def shortcut(self, text):
        """cmd+shift+n -> its number and how a menu shows it. None if it isn't a shortcut at all."""
        parts = [p.strip().lower() for p in re.sub(r"\+\s*\+$", "+plus", text.strip()).split("+")]
        *mods, key = parts
        if any(m not in MODS for m in mods): return None
        code = 0
        for m in mods: code |= MODS[m]
        signs = "".join(s for m, s in ((CTRL, "⌃"), (OPT, "⌥"), (SHIFT, "⇧"), (CMD, "⌘")) if code & m)
        if key in BY_NAME: return code | BY_NAME[key], signs + SHOWN.get(BY_NAME[key], key.upper())
        key = SIGN.get(key, key)
        if len(key) != 1: return None
        place = DIGITS.get(key) or self.places.get(key) or (self.places.get("=") if key == "+" else None)
        if place is None: raise Wrong("can't send %s: a %s keyboard has no %s on a key of its own. Use the shortcut that the app's menu shows on your Mac." % (text, self.keyboard, key))
        return code | place, signs + key.upper()

    def named(self, name):
        does = ACTIONS[name][0]
        out = {"label": SAY.get(name, name), "action": name, "group": ACTIONS[name][1], "keys": ""}
        if type(does) is int: return dict(out, code=does)
        if does[0] == "@": return dict(out, do=does[1:], name="")
        for one in (does,) if type(does) is str else does:
            try: out["code"], out["keys"] = self.shortcut(one)
            except Wrong as e: why = e
            else: return out
        raise why

    def action(self, v):
        """`what`, `label: what` or { do = what, label = ..., symbol = ... }"""
        label = symbol = ""
        if type(v) is dict:
            if set(v) - {"do", "label", "symbol"} or type(v.get("do")) is not str or not all(type(x) is str for x in v.values()): raise Wrong('has to be { do = "...", label = "...", symbol = "..." }')
            label, symbol, v = v.get("label", "").strip(), v.get("symbol", ""), v["do"]
            if len(label) > 40: raise Wrong("has a label of %d letters, and 40 is the most" % len(label))
        if type(v) is not str or not v.strip(): raise Wrong('has to be something in quotes, such as "copy", "cmd+shift+n" or "open Safari"')
        what = v.strip()
        m = re.match(r"([^:]{1,40}):\s+(.+)$", what)
        if m and not label:                          # `label: what`, unless the colon is just part of a command
            try: out = self.what(m.group(2))
            except Wrong:
                if what.partition(" ")[0].lower() not in APP_DOES: raise
                out = self.what(what)
            else: label = m.group(1).strip()
        else: out = self.what(what)
        if label: out.update(label=label, own=True)
        if symbol: out["symbol"] = symbol
        return out

    def what(self, what):
        what = what.strip()
        low = ALSO.get(what.lower(), what.lower())
        verb, _, rest = what.partition(" "); verb, rest = verb.lower(), rest.strip()
        if low in ACTIONS: return self.named(low)
        if verb in APP_DOES and rest: return getattr(self, "_" + verb)(rest)
        s = self.shortcut(what)
        if s is None or not (s[0] & 0xFF00 or s[0] in BY_NAME.values()): raise Wrong("can't do %s.%s `nape actions` lists what there is." % (what, near(low, ACTIONS)))
        return {"label": s[1], "action": what, "group": "Yours", "keys": s[1], "code": s[0]}

    def _open(self, what):
        what = what.strip()
        if re.match(r"[A-Za-z][A-Za-z0-9+.-]*:(//)?.", what) and " " not in what.split(":")[0]:
            return {"label": re.sub(r"^[a-z]+:/*(www\.)?", "", what).split("/")[0][:24], "do": "url", "name": what, "action": "open " + what, "group": "Yours", "keys": ""}
        if what[0] in "~/": return {"label": os.path.basename(what.rstrip("/")) if what.rstrip("/") not in ("~", "") else "Home" if what[0] == "~" else "Disk", "do": "folder", "name": what, "action": "open " + what, "group": "Yours", "keys": ""}
        app = what[:-4] if what.lower().endswith(".app") else what
        return {"label": app, "do": "app", "name": app, "action": "open " + app, "group": "Apps", "keys": ""}

    def _run(self, command): return {"label": command.split()[0][:24], "do": "run", "name": command, "action": "run " + command, "group": "Yours", "keys": ""}
    def _shortcut(self, name): return {"label": name, "do": "shortcut", "name": name, "action": "shortcut " + name, "group": "Yours", "keys": ""}
    def _window(self, place):
        place = place.lower().replace("-", " ")
        if place not in WINDOW: raise Wrong("can't move a window to %s.%s" % (place, near(place, WINDOW, 40)))
        return {"label": place, "do": "window", "name": "/".join(WINDOW[place]), "place": place, "action": "window " + place, "group": "Windows", "keys": ""}

    def wheel(self, v):
        """A name from WHEEL, or [clockwise, anticlockwise] -> two numbers and what to call it"""
        if type(v) is str and WHEEL_ALSO.get(v.lower(), v.lower()) in WHEEL: name = WHEEL_ALSO.get(v.lower(), v.lower()); pair, label = WHEEL[name], {"nothing": "", "scroll reversed": "scroll"}.get(name, name)
        elif type(v) is list and len(v) == 2: pair, label = v, None
        else: raise Wrong('has to be one of %s, or ["what it does turned right", "turned left"]' % ", ".join(WHEEL))
        both = [{"code": p, "label": ""} if type(p) is int else self.action(p) for p in pair]
        for b in both:
            if "code" not in b or b.get("action") in HOLD_ONLY: raise Wrong("can only press keys, and %s isn't one" % b["action"])
        return [b["code"] for b in both], label if label is not None else " / ".join(b["label"] for b in both)
