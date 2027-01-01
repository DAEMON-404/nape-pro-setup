"""Turns settings.toml into the layout for the trackball and the orders for the Mac app. `nape apply` runs it.

Three files come out, all in made/:
    nape-layers.json     what napectl puts on the trackball, in the format of Keychron's launcher
    app.json             what Nape.app listens for and does
    sheet.json           every label, for the cheat sheet, the hint, the live view and practice

Everything is checked first: a slip in settings.toml costs one sentence and changes nothing.
The trackball's own rules, and how they were found out, are in docs/trackball.md. The file's layer N is the launcher's "Layer N-1".
"""
import ast, hashlib, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
try: import tomllib
except ModuleNotFoundError:                                 # before Python 3.11, such as Apple's own
    sys.path.insert(0, os.path.join(HERE, "vendor"))
    import tomli as tomllib
from actions import (BALL_LAYER, CLICK, CMD, CONTROL, CTRL, HOLD_LAYER, HOLD_ONLY, KEPT_DOWN, MOUSE, NOTHING, OPT, REPEATS, RIGHT_CLICK, SCROLL_LAYER, SECOND_LAYER, SHIFT, THROUGH, Reader, Wrong, near)

BUTTONS = ("03", "04", "01", "02", "M1", "M2")              # by bit, as the trackball counts them
SIDES = {"right": 270, "left": 90, "top": 180, "bottom": 0}  # where M1 and M2 are -> the angle that makes up up
EVERYDAY, MODES, TABS, SECOND, SPARE = 1, (2, 3, 4), 5, SECOND_LAYER, (6, 8)      # TABS is for its wheel only. 8 is where practice keeps the buttons quiet
TAPHOLD, HIDDEN6 = 32256 + 41, 21035                        # "this button has a press and a hold", and a column the launcher doesn't show
# How long the first of two buttons waits for the second, in ms. The click button's wait delays every click, so it is short: at 200
# dragging was broken, and 45 is enough when both are pressed at the same moment. At 200 without it the second button often came too late.
WAIT_CLICK, WAIT_SECOND, WAIT = 45, 150, 380
TAPHOLDS, PAIRS = 25, 30                                    # the most the trackball keeps
WAYS = ("up", "up right", "right", "down right", "down", "down left", "left", "up left")
NONE = {"label": "", "action": "nothing", "group": "Pointer", "keys": "", "code": NOTHING}

# Keys that no keyboard has. The trackball sends them, and only Nape.app listens. Its own things have a fixed one, so that changing
# the settings doesn't move them around. Option on its own comes last: macOS may refuse such a shortcut to an app.
FN = {"F13": 0x68, "F16": 0x6B, "F17": 0x6C, "F18": 0x6D, "F19": 0x6E, "F20": 0x6F}      # F14 and F15 are the Mac's brightness keys
ON_MAC = {0x68: 105, 0x6B: 106, 0x6C: 64, 0x6D: 79, 0x6E: 80, 0x6F: 90}                 # the Mac's own numbers for them
CARBON = {CTRL: 0x1000, SHIFT: 0x200, OPT: 0x800, CMD: 0x100}
FIXED = {"link": FN["F13"], "quit": FN["F16"], "ring": FN["F17"], "sheet": FN["F18"], "pdf": FN["F19"], "switcher": FN["F20"],
         "qr": CTRL | FN["F13"], "live": CTRL | FN["F16"], "practice": CTRL | FN["F17"], "edit": CTRL | FN["F18"]}
POOL = [m | k for m in (0, CTRL, SHIFT, CTRL | SHIFT, CTRL | OPT, CTRL | OPT | SHIFT, OPT, OPT | SHIFT) for k in FN.values() if m | k not in FIXED.values()]

text = lambda v: type(v) is str and v.strip() != ""
number = lambda v: type(v) in (int, float)
yes = ("true or false, without quotes", lambda v: type(v) is bool)
speed = ("a whole number from 400 to 4000, in steps of 50", lambda v: type(v) is int and 400 <= v <= 4000 and v % 50 == 0)
seconds = ("seconds, from 0.03 to 5", lambda v: number(v) and 0.03 <= v <= 5)
SINGLE = {  # table: {name: ((what it has to be, is it?), what it is when left out)}
    "trackball": {"side": (('"right", "left", "top" or "bottom"', lambda v: type(v) is str and v in SIDES), "bottom"),
                  "angle": (("a whole number from 0 to 359", lambda v: type(v) is int and 0 <= v < 360), None),
                  "keyboard": (('the name of a keyboard layout, such as "US" or "German"', text), "US")},
    "speed": {"pointer": (speed, 1600), "second_set": (speed, 600)},
    "follow": {"on": (yes, True), "announce": (yes, True)},
    "hold": {"repeat_after": (seconds, 0.6), "repeat_every": (seconds, 0.08), "hint_after": (("seconds, up to 5, or 0 for never", lambda v: number(v) and 0 <= v <= 5), 0.7)},
    "run": {"terminal": (("the name of an app in quotes", text), "Terminal")}}
TABLES = (*SINGLE, "everyday", "second_set", "ball", "together", "mode", "ring")


def plain(name):
    """An app's name without .app and without invisible marks. (WhatsApp's starts with one.) An é can be written in two ways, and the Mac
    uses the other one than your keyboard, so here it is always the same."""
    name = unicodedata.normalize("NFC", "".join(c for c in name if unicodedata.category(c) != "Cf")).strip()
    return name[:-4] if name.lower().endswith(".app") else name


def wrong(why): raise Wrong("settings.toml: %s" % why)


# How the slips that are easy to make begin in the words of tomllib, and what to do about them in the words of this page.
SLIPS = {"Cannot overwrite a value": "sets something for the second time, or ends a list that does. Keep only one of the two",
         "Invalid value": "has something in it that needs quotes. Only numbers, true and false go without, and those two in small letters",
         "Expected '=' after a key": "has no = where one should be, or a quote is missing before it. Two buttons go in quotes, such as \"04+M2\" = \"open Mail\"",
         "Expected ']' at the end of a table": "has no ] at its end, or a name that needs quotes, such as [mode.\"My apps\"]",
         "Illegal character": "has a quote too few",
         "Unescaped": "has a \\ in it. In the name of a folder, leave it out, even before a space. In a command, write \\\\ for it",
         "": "can't be read. A quote, a comma or a ] is missing there, or in a line above it"}


def read(raw):
    if raw.startswith(b"\xef\xbb\xbf"): wrong("it starts with an invisible mark, a BOM. Save it as UTF-8 without one")
    try: return tomllib.loads(raw.decode())
    except UnicodeDecodeError: wrong("it has to be saved as UTF-8 text")
    except tomllib.TOMLDecodeError as e:
        said, at = str(e), re.search(r"line (\d+)", str(e))
        if not at: wrong("its end can't be read. A quote or a ] is missing there. (%s)" % said)
        line = raw.decode().splitlines()[int(at[1]) - 1].strip()
        if set(line) & set("“”„‘’"): wrong('line %s has a curly quote in it, and it takes straight ones: ". In TextEdit, switch off Edit > Substitutions > Smart Quotes' % at[1])
        if re.match(r"[^=]*=\s*\.\d", line): wrong("line %s has a number that begins with a point, and it needs a 0 before that, such as 0.7" % at[1])
        if re.match(r"[^=]*=\s*\d+,\d", line): wrong("line %s has a number with a comma in it, and it takes a point, such as 0.7, or nothing at all, such as 1600" % at[1])
        twice = re.match(r"Cannot declare (\(.+\)) twice", said)
        if twice: wrong("[%s] is in there twice, the second time in line %s. A part can be there only once, so put its lines into the first one" % (".".join(ast.literal_eval(twice[1])), at[1]))
        wrong("line %s %s" % (at[1], next(what for how, what in SLIPS.items() if said.startswith(how))))


def table(cfg, name):
    t = cfg.get(name, {})
    if type(t) is not dict: wrong("%s has to be a part of its own: [%s]" % (name, name))
    return t


def pair_name(word):
    """"04 + m1" -> ("04", "M1"), or None"""
    two = [w.strip().upper() for w in word.split("+")]
    return tuple(sorted(two)) if len(two) == 2 and two[0] != two[1] and all(b in BUTTONS for b in two) else None


def make(raw, places=lambda name: None):
    """raw: settings.toml as bytes. places: keyboard layout -> {sign: key}, for any but the American one. -> layout, app, sheet"""
    cfg = read(raw)
    for t in cfg:
        if t not in TABLES: wrong("there is no [%s].%s" % (t, near(t, TABLES, 20)))
    one = {}
    for t, names in SINGLE.items():
        have = table(cfg, t)
        for k in have:
            if k not in names: wrong("[%s] has no %s.%s" % (t, k, near(k, names)))
        for k, ((say, ok), usual) in names.items():
            if k in have and not ok(have[k]): wrong("[%s] %s has to be %s" % (t, k, say))
            one[k] = have.get(k, usual)
    angle = one["angle"] if one["angle"] is not None else SIDES[one["side"]]
    keyboard = one["keyboard"].strip()
    where = None if keyboard in ("US", "ABC") else places(keyboard)
    if where is None and keyboard not in ("US", "ABC"): wrong("[trackball] keyboard: this Mac has no layout called %s. `nape keyboard` says what yours is called" % keyboard)
    reader = Reader(where, keyboard)

    # ---- what each button does: (press, hold) ----
    def action(v, at):
        try: t = reader.action(v)
        except Wrong as e: wrong("%s %s" % (at, e))
        turns = {"ball scrolls": "ball", "ball shortcuts": "ball", "switch tabs": "wheel"}.get(t["action"])
        if t.get("own") and turns: t["label"] = "+ %s: %s" % (turns, t["label"])
        return t

    def both(v, at, keep=None, where="alone"):
        """One action is the press; the hold is then what it was (keep), or nothing, or the same for things that repeat or stay open."""
        vs = v if type(v) is list else [v]
        if not 1 <= len(vs) <= 2: wrong('%s has to be one thing, or two: ["press", "hold"]' % at)
        press = action(vs[0], at)
        hold = action(vs[1], at) if len(vs) == 2 else keep or (press if press["action"] in REPEATS + KEPT_DOWN else NONE)
        if press["action"] in HOLD_ONLY or press.get("do") == "quit": wrong('%s: "%s" is for keeping a button down, so it goes second: ["press", "%s"]' % (at, press["action"], press["action"]))
        if hold["action"] == "switch tabs" and where != "together": wrong('%s: "switch tabs" needs two buttons, so it goes in [together], second: ["next tab", "switch tabs"]' % at)
        if hold["action"] in HOLD_ONLY and hold["action"] != "switch tabs" and where != "alone": wrong('%s: "%s" can only be the hold of a single button, in [everyday] or in a mode' % (at, hold["action"]))
        if CLICK in (press.get("code"), hold.get("code")): wrong('%s: only one button can be "click", or dragging would stop working. "double click" and "click lock" can go anywhere' % at)
        if MOUSE(press.get("code", 0)) and MOUSE(hold.get("code", 0)): wrong("%s: press and hold can't both be a mouse button. The trackball doesn't allow it" % at)
        return press, hold

    def buttons(t, name, extra):
        for k in t:
            if k not in BUTTONS and k not in extra: wrong("[%s] has no %s. The buttons are 01, 02, 03, 04, M1 and M2%s" % (name, k, ", and there is " + " and ".join(extra)))
        return [b for b in BUTTONS if b in t]

    def wheel(t, name, usual):
        if "wheel" not in t: return usual
        try: return reader.wheel(t["wheel"])
        except Wrong as e: wrong("[%s] wheel %s" % (name, e))

    t = table(cfg, "everyday")
    if not t: wrong('there is no [everyday], and that is where the buttons are')
    named = buttons(t, "everyday", ("wheel",))
    says = lambda v, at: action(v[0] if type(v) is list and v else v, at)
    clicks = [b for b in named if says(t[b], "[everyday] " + b).get("code") == CLICK]
    if len(clicks) != 1: wrong('[everyday] has to have one button that does "click"' + (", and only one: %s both do" % " and ".join(clicks) if clicks else ""))
    click = clicks[0]
    if type(t[click]) is list and len(t[click]) > 1: wrong("[everyday] %s is the click button, so nothing can be on its hold: every click would have to wait for it, and dragging would stop working" % click)
    CLICKS = (says(t[click], "[everyday] " + click), NONE)
    everyday, kept = {click: CLICKS}, {}
    for b in named:
        if b == click: continue
        everyday[b] = both(t[b], "[everyday] " + b)
        kept[b] = everyday[b][1] if type(t[b]) is list and len(t[b]) == 2 else None
    for b in BUTTONS: everyday.setdefault(b, (NONE, NONE))
    seconds_ = [b for b in BUTTONS if everyday[b][1]["action"] == "second set"]
    if len(seconds_) > 1: wrong('[everyday] only one button can open the second set, and %s both do' % " and ".join(seconds_))
    second = seconds_[0] if seconds_ else None
    names, layers, wheels, apps = {EVERYDAY: "Everyday"}, {EVERYDAY: everyday}, {EVERYDAY: wheel(t, "everyday", reader.wheel("scroll"))}, {}

    modes = table(cfg, "mode")
    if len(modes) > len(MODES): wrong("there are %d modes besides [everyday], and the trackball has room for %d" % (len(modes), len(MODES)))
    for n, (name, t) in zip(MODES, modes.items()):
        at = "mode.%s" % name
        if type(t) is not dict: wrong("mode has to be made of parts of their own, such as [mode.Browser]")
        if not re.match(r"[\w][\w &-]{0,13}$", name) or name.lower() in [o.lower() for o in names.values()] + ["second set", "auto", "follow"]: wrong("[%s] needs another name: up to 14 letters, and not one that is taken" % at)
        layers[n] = dict(everyday)
        for b in buttons(t, at, ("wheel", "apps")):
            if b == click: wrong("[%s] %s is the click button, and that is the same everywhere" % (at, b))
            if b == second and type(t[b]) is list and len(t[b]) > 1: wrong("[%s] holding %s opens the second set in every app, so here it takes one action, for the press" % (at, b))
            layers[n][b] = both(t[b], "[%s] %s" % (at, b), kept.get(b))
            if layers[n][b][1]["action"] == "second set" and b != second: wrong('[%s] %s: "second set" belongs in [everyday]' % (at, b))
        names[n], wheels[n] = name, wheel(t, at, wheels[EVERYDAY])
        listed = t.get("apps", [])
        if type(listed) is not list or not all(map(text, listed)): wrong('[%s] apps has to be a list of app names, such as ["Safari", "Firefox"]' % at)
        apps[n] = [plain(a) for a in listed]
        for a in apps[n]:
            for other in range(MODES[0], n):
                if a.lower() in [o.lower() for o in apps[other]]: wrong("%s is in both %s and %s" % (a, names[other], name))

    t = table(cfg, "second_set")
    if t and not second: wrong('[second_set] has something in it, but no button opens it. In [everyday], put "second set" on a hold, such as "02" = ["spotlight", "second set"]')
    if second:
        names[SECOND], wheels[SECOND] = "Second set", wheel(t, "second_set", wheels[EVERYDAY])
        layers[SECOND] = {b: (NONE, NONE) for b in BUTTONS}
        layers[SECOND][click] = CLICKS                      # left out, it still clicks
        for b in buttons(t, "second_set", ("wheel",)):
            at = "[second_set] " + b
            if b == second: wrong("%s is the button that is down for it, so it can't do anything else there" % at)
            if b == click and (type(t[b]) is not list or len(t[b]) == 1) and says(t[b], at).get("code") == CLICK: continue
            layers[SECOND][b] = both(t[b], at, where="second set")

    # ---- two buttons together: the same in every mode. The trackball keeps one entry for each two. ----
    together = {}
    for k, v in table(cfg, "together").items():
        two, at = pair_name(k), "[together] " + k
        if not two: wrong('%s has to be two different buttons, such as "01+03"' % at)
        if two in together: wrong("%s is there twice" % at)
        if second in two and click not in two: wrong("%s: %s opens the second set, so what these two do is in [second_set], at %s" % (at, second, [b for b in two if b != second][0]))
        together[two] = both(v, at, where="together")
    # A hold can keep Control down or change the wheel, not both. So the trackball only does the first. Nape.app sees Control and these two
    # buttons, and turns TABS on: the list of tabs that ctrl+tab opens then stays open while the wheel goes through it.
    turned = [two for two, (_, hold) in together.items() if hold["action"] == "switch tabs"]
    if len(turned) > 1: wrong('[together] %s: only two buttons can have "switch tabs", and %s have it already' % tuple("+".join(two) for two in turned[1::-1]))
    if turned: wheels[TABS] = reader.wheel("tabs")
    # The second set takes 0.4 s to come on. Two buttons pressed at the same moment are a pair before that, so those do the same as the second set.
    quick = {tuple(sorted((second, b))): layers[SECOND][b] for b in BUTTONS if second and b != second and layers[SECOND][b] not in ((NONE, NONE), CLICKS)}
    quick = {two: v for two, v in quick.items() if two not in together}
    wait = lambda two: WAIT_CLICK if click in two else WAIT_SECOND if second in two else WAIT

    t = table(cfg, "ball")
    for k in t:
        if k not in ("up", "down", "left", "right"): wrong("[ball] has no %s. There is up, down, left and right" % k)
    ball = [action(t[k], "[ball] " + k) if k in t else NONE for k in ("up", "down", "left", "right")]
    for k, b in zip(("up", "down", "left", "right"), ball):
        if b["action"] in HOLD_ONLY or b.get("do") == "quit" or MOUSE(b.get("code", 0)): wrong("[ball] %s can't do %s" % (k, b["action"]))

    ring = []
    for page, spots in table(cfg, "ring").items():
        if type(spots) is not dict or not spots: wrong("ring has to be made of pages with something in them, such as [ring.Apps]")
        if len(page) > 20: wrong("[ring.%s] has a name of %d letters, and 20 is the most: it has to fit on the ball in the middle" % (page, len(page)))
        for way in spots:
            if way not in WAYS: wrong("[ring.%s] has no %s.%s" % (page, way, near(way, WAYS)))
        out = {}
        for way in WAYS:
            if way not in spots: continue
            v = action(spots[way], "[ring.%s] %s" % (page, way))
            if v.get("do", "ring") in ("ring", "switcher", "quit"): wrong("[ring.%s] %s: %s can't be on the ring. It can open and run things, but not press keys" % (page, way, v["action"]))
            out[way] = {k: v[k] for k in ("do", "name", "symbol", "place") if k in v}
            out[way]["label"] = v["label"] if v.get("own") or v["do"] in ("app", "folder", "url", "run", "shortcut") else v["label"][:1].upper() + v["label"][1:]
        ring.append({"name": page, "places": out})

    # ---- keys for what Nape.app does ----
    order = [v for n in sorted(layers) for b in BUTTONS for v in layers[n][b]] + [v for two in together.values() for v in two] + ball
    typed = {n for n in [v.get("code", 0) for v in order] + [n for both_ways, _ in wheels.values() for n in both_ways] if n & 0xFF in ON_MAC}      # somebody's own F18 stays theirs
    keys = {}                                               # number on the trackball -> what it means

    def code(v, short=None):
        if "code" in v: return v["code"]
        me = {"do": v["do"], "name": v["name"]}
        if short and "do" in short and short is not v and v["do"] not in ("switcher", "ring", "quit"): me["short"] = {"do": short["do"], "name": short["name"]}
        for k, it in keys.items():
            if it == me: return k
        free = [k for k in [FIXED.get(v["do"])] + POOL if k and k not in keys and k not in typed]
        if not free: wrong("%d different things for Nape.app are on the buttons, and it has keys for no more than %d" % (len(keys) + 1, len(keys)))
        keys[free[0]] = me
        return free[0]

    # ---- in the launcher's format ----
    empty = lambda v: v.get("code") == NOTHING
    def layer(n):
        row, holds = [], []
        for col, b in enumerate(BUTTONS):
            if n not in layers: row.append({"col": col, "val": CLICK if b == click else NOTHING}); continue
            press, hold = layers[n][b]
            if n == SECOND and b == second: row.append({"col": col, "val": THROUGH})
            elif (press, hold) == CLICKS: row.append({"col": col, "val": CLICK})
            elif empty(press) and empty(hold): row.append({"col": col, "val": NOTHING})
            else:                                           # seen on the trackball: apart from the click a plain button sends nothing at all once there are pairs
                row.append({"col": col, "val": TAPHOLD})
                holds.append({"col": col, "tap": code(press), "held": code(hold), "tappingTerm": 200})
        both_ways = wheels.get(n, wheels[EVERYDAY])[0]
        return row + [{"col": 6, "val": HIDDEN6}], {"cw": both_ways[0], "ccw": both_ways[1]}, holds
    made = [layer(n) for n in (-1, *range(1, 9))]           # the first is the hidden layer 0, which napectl leaves as it is
    simult = [{"layer": 0, "cols": sum(1 << BUTTONS.index(b) for b in two), "tap": code(press), "held": code(hold, press if two in together else None), "timeout": wait(two)}
              for two, (press, hold) in {**together, **quick}.items() if not (empty(press) and empty(hold))]
    layout = {"id": 0x34340440, "version": 2, "keymap": [m[0] for m in made], "knob": [m[1] for m in made], "tapHold": [m[2] for m in made], "simult": simult}
    layout.update(angles=[0] + [angle] * 8, gestures=[code(b) for b in ball], speeds=[0] + [one["second_set"] if second and n == SECOND else one["pointer"] for n in range(1, 9)])
    assert sum(map(len, layout["tapHold"])) <= TAPHOLDS and len(simult) <= PAIRS

    # ---- the labels ----
    def words(press, hold):
        same = hold is press
        out = {"tap": press["label"], "hold": "" if same else hold["label"], "tapKeys": press["keys"], "holdKeys": "" if same else hold["keys"]}
        if press.get("code") == CLICK: out["plain"] = True  # no press and hold: the click goes out as soon as no second button can join it
        if same: out["same"] = True                         # keeping it down does the same: again and again, or for as long as it is down
        opens = {HOLD_LAYER(n): n for n in (SECOND_LAYER, BALL_LAYER, SCROLL_LAYER)}.get(hold.get("code"))
        return dict(out, layer=opens) if opens else out
    def loud(v): return v["action"] in ("spotlight", "force quit", "all windows", "app windows", "space left", "space right", "show desktop") or v["group"] in ("Screen", "Sound") or v["group"] == "Yours" and "code" in v
    pair = lambda two, v: {"buttons": list(two), **words(*v), "wait": wait(two), "loud": loud(v[0]) or loud(v[1])}      # loud: the Mac or another app may listen for it anywhere
    shown = [n for n in sorted(layers) if n != SECOND]
    follows = [b for b in BUTTONS if len({layers[n][b][0]["label"] for n in shown}) > 1 or len({layers[n][b][1]["label"] for n in shown}) > 1]
    at, opens, groups = {}, {}, {}
    def note(v, how, key=None):
        if v is NONE: return
        groups.setdefault(v["label"], v["group"])
        if how and "do" in v and v["do"] not in ("app", "url", "folder", "run", "shortcut", "window"): at.setdefault(v["do"], how)
        if v.get("do") == "app" and key: opens[key] = v["name"]
    for two, v in {**together, **quick}.items():
        for i, x in enumerate(v):
            if not (i and x is v[0]): note(x, "hold " * i + " + ".join(two), "+".join(two) + " hold" * i if two in together else None)
    for n in sorted(layers):
        for b in BUTTONS:
            for i, x in enumerate(layers[n][b]):
                if i and x is layers[n][b][0] or n != EVERYDAY and x is everyday[b][i]: continue
                note(x, ("%s held, " % second if n == SECOND else "") + "hold " * i + b + (" in " + names[n] if n in MODES else ""), b + " hold" * i if n == EVERYDAY else None)
    for way, v in zip(("up", "down", "left", "right"), ball): note(v, "")
    roles = {"click": click, "second": second, "right": next((b for b in BUTTONS if everyday[b][0].get("code") == RIGHT_CLICK), None)}
    speeds = {"pointer": one["pointer"], "second": one["second_set"]}
    app = {"madeFrom": hashlib.sha256(raw).hexdigest(), "names": {str(n): name for n, name in names.items()}, "follow": one["on"], "announce": one["announce"], "tabs": sum(1 << BUTTONS.index(b) for two in turned for b in two),
           "repeatAfter": one["repeat_after"], "repeatEvery": one["repeat_every"], "hintAfter": one["hint_after"], "opens": opens, "speeds": speeds, "ring": ring, "where": at,
           "tells": {str(n): [[b, layers[n][b][0]["label"]] for b in follows if layers[n][b][0]["label"]][:3] for n in shown}, "apps": {a.lower(): n for n in apps for a in apps[n]},
           "keys": [{"key": ON_MAC[k & 0xFF], "mods": sum(c for m, c in CARBON.items() if k & m), **v} for k, v in keys.items()], "terminal": plain(one["terminal"])}
    sheet = {"side": one["side"] if one["angle"] is None else min(SIDES, key=lambda s: min((SIDES[s] - angle) % 360, (angle - SIDES[s]) % 360)), "roles": roles, "follows": follows, "held": SECOND, "speeds": speeds, "where": at, "groups": groups,
             "modes": [{"n": n, "name": names[n], "wheel": wheels[n][1], "apps": apps.get(n, []), "buttons": {b: words(*layers[n][b]) for b in BUTTONS}} for n in sorted(layers)],
             "pairs": [pair(two, v) for two, v in together.items() if v[0]["label"] or v[1]["label"]], "quick": [pair(two, v) for two, v in quick.items()],
             "ball": [{"tap": b["label"], "tapKeys": b["keys"]} for b in ball] if any(b is not NONE for b in ball) else [],
             "ring": [{"name": p["name"], "places": {way: v["label"] for way, v in p["places"].items()}} for p in ring]}
    if second: sheet["modes"][-1]["buttons"][second] = {"tap": "held", "hold": "", "tapKeys": "", "holdKeys": ""}
    return layout, app, sheet


def write(folder, layout, app, sheet):
    for name, doc in (("nape-layers.json", layout), ("app.json", app), ("sheet.json", sheet)):
        with open(os.path.join(folder, name), "w") as f: json.dump(doc, f, ensure_ascii=False, indent=None if name == "nape-layers.json" else 1, separators=(",", ":") if name == "nape-layers.json" else None)
