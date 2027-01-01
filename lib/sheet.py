"""Draws the cheat sheet from made/sheet.json, unless it is the current one already. `nape apply` runs it.

    made/card-N.pdf                    what "cheat sheet" shows on the screen, one for each mode
    made/cheat-sheet-dark.pdf, -light  the same on paper: the buttons, everything by what you want to do, and the ring
    made/cards.json                    where on a card the buttons are that don't count while the second set is on
    made/drawn-from                    which sheet.json they were drawn from. Written last, so half a drawing never counts

Every word on it comes from build.py, so it always says what the trackball really does, and it is drawn lying the way yours does.
build/paint makes the files, with the WebKit that every Mac has.
"""
import hashlib, html, json, os, re, shutil, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from math import asin, cos, pi, sin, sqrt
from pathlib import Path

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
e = html.escape
DARK = dict(base="#25232b", body="#2e2b35", key="#3b3743", line="#575060", ink="#e9dcc5", dim="#b8abb3", on="#25232b", ball1="#5b5464", ball2="#322e39",
            m1="#e9b86b", m2="#a7b879", m3="#8fbfc7", m4="#c4a7e7", held="#e09f70", tint="24%")
LIGHT = dict(base="#fbf1c7", body="#f3e6b5", key="#fffbe8", line="#cbb98f", ink="#3c3836", dim="#6a5e54", on="#fffbe8", ball1="#fffdf2", ball2="#dccb98",
             m1="#8a560a", m2="#5f5b0b", m3="#2a6571", m4="#69538a", held="#9c4513", tint="17%")
WAYS = ("up", "up right", "right", "down right", "down", "down left", "left", "up left")

# ---- the trackball from above, with M1 and M2 on the right. The ball is at 0,0; sizes are in the drawing's own units. ----
# mac/app/Trackball.swift draws the same with the same numbers.
def beside_ball(sx, sy, outer):                             # one of the four buttons the wheel cuts into
    xin, yin, xout, yout, R, r = 38, 6, 188, 102, 71, 7
    yq, xq, f = sqrt(R * R - xin * xin), sqrt(R * R - yin * yin), int(sx * sy > 0)
    p = lambda x, y: "%.1f %.1f" % (sx * x, sy * y)
    return ("M%s L%s A%d %d 0 0 %d %s L%s A%d %d 0 0 %d %s " % (p(xq, yin), p(xout - r, yin), r, r, f, p(xout, yin + r), p(xout, yout - outer), outer, outer, f, p(xout - outer, yout))
            + "L%s A%d %d 0 0 %d %s L%s A%d %d 0 0 %d %s Z" % (p(xin + r, yout), r, r, f, p(xin, yout - r), p(xin, yq), R, R, 1 - f, p(xq, yin)))
def at_the_end(sy):                                         # M1 and M2
    x0, x1, yin, yout, r, big, f = 200, 314, 6, 102, 7, 24, int(sy > 0)
    p = lambda x, y: "%d %d" % (x, sy * y)
    return ("M%s L%s A%d %d 0 0 %d %s L%s A%d %d 0 0 %d %s " % (p(x0 + r, yin), p(x1 - r, yin), r, r, f, p(x1, yin + r), p(x1, yout - big), big, big, f, p(x1 - big, yout))
            + "L%s A%d %d 0 0 %d %s L%s A%d %d 0 0 %d %s Z" % (p(x0 + r, yout), r, r, f, p(x0, yout - r), p(x0, yin + r), r, r, f, p(x0 + r, yin)))
SHAPE = {"04": beside_ball(-1, -1, 24), "03": beside_ball(-1, 1, 24), "02": beside_ball(1, -1, 7), "01": beside_ball(1, 1, 7), "M2": at_the_end(-1), "M1": at_the_end(1)}
SPOT = {"04": (-1, -1), "03": (-1, 1), "02": (1, -1), "01": (1, 1), "M2": (2, -1), "M1": (2, 1)}      # along it (2: the end), across it
# side M1 and M2 are on -> degrees clockwise, what is drawn (x, y, width, height), and where words can go: by column, by row, width, height
LIES = {"right": (0, (-202, -116, 530, 232)), "bottom": (90, (-116, -202, 232, 530)), "left": (180, (-328, -116, 530, 232)), "top": (270, (-116, -328, 232, 530))}
TURNED = {0: lambda x, y: (x, y), 90: lambda x, y: (-y, x), 180: lambda x, y: (-x, -y), 270: lambda x, y: (y, -x)}
FLAT = ({-2: -302, -1: -176, 1: 84, 2: 212}, {-1: -96, 1: 13}, 97, 84)
UPRIGHT = ({-1: -93, 1: 15}, {-2: -304, -1: -179, 1: 79, 2: 208}, 84, 102)

DEFS = '<svg width="0" height="0" style="position:absolute"><radialGradient id="ball" cx=".36" cy=".3" r=".8"><stop offset="0" stop-color="var(--ball1)"/><stop offset="1" stop-color="var(--ball2)"/></radialGradient></svg>'
# What is too much for its place gets smaller, as long as it can still be read on paper. If that isn't enough it gets "tight": lists and words
# may break where they normally wouldn't. After that it is "cut": names end in three dots. A card is as high as it has to be, and a page isn't.
FIT = """<script>addEventListener('load', () => document.fonts.ready.then(() => {
  const all = q => document.querySelectorAll(q);
  const full = x => x.scrollHeight > x.clientHeight + 1 || [x, ...x.querySelectorAll('td, th, p')].some(y => y.scrollWidth > y.clientWidth + 1);      // a cell can be too full while the page isn't
  const fits = (x, how, what, step, least) => {
    x.className += ' ' + how;
    for (let n = 100; n >= least; n -= step) { x.style.setProperty(what, n / 100); if (!full(x)) return true } };
  for (const x of all('.pairs')) {
    x.style.setProperty('--widest', Math.max(...[...x.children].map(y => y.offsetWidth)) + 'px');
    if (full(x)) x.classList.add('many') }
  for (const x of all('.in'))
    if (!fits(x, '', 'zoom', 2, 80) && !fits(x, 'tight', 'zoom', 2, 60) && !fits(x, 'cut', 'zoom', 2, 60)) window.complaint = 'there is more on it than fits on a page';
  for (const x of all('.t, .at, .wheel')) {
    const page = x.closest('.in'), least = page ? Math.min(100, 61 / page.style.zoom) : 61;
    if (fits(x, '', '--size', 3, least) || fits(x, 'tight', '--size', 3, least)) continue;
    x.classList.add('cut');
    for (let n = 6; n && full(x); n--) x.style.setProperty('--lines', n) }
  const card = document.querySelector('.card');
  if (card) {
    const c = card.getBoundingClientRect(), d = document.querySelector('.now .device').getBoundingClientRect();
    window.box = [c.width, c.height];
    window.note = JSON.stringify([d.x / c.width, d.y / c.height, d.width / c.width, d.height / c.height].map(v => +v.toFixed(4))) }
}))</script>"""
CSS = """
*{box-sizing:border-box;margin:0;padding:0} em,i{font-style:normal} body{font:400 13px/1.35 Archivo,sans-serif;color:var(--ink);background:var(--bg)}
kbd,.device i,.pairs i,.keys,code{font-family:'DM Mono',-apple-system,sans-serif} h1{font:800 42px/1 ArchivoC} h2{font:800 20px/1.1 ArchivoC} em{color:var(--dim)}
.device{position:relative;flex:none} .device svg{position:absolute;inset:0;width:100%;height:100%}
.body{fill:var(--body);stroke:var(--line);stroke-width:1.5} .key{fill:var(--key)} .ring{fill:none;stroke:var(--key);stroke-width:14} .knurl{fill:none;stroke:var(--line);stroke-width:12;stroke-dasharray:2 3.426}
.key.app{fill:color-mix(in srgb,var(--mode) var(--tint),var(--key))} .key.pressed{fill:var(--held)} .key.varies{stroke:var(--line);stroke-width:1.5;stroke-dasharray:4 3}
.t{position:absolute;overflow:hidden;font-size:calc(var(--size)*1em);line-height:1.12} .t>*{display:block} .t b,.hold,.wheel span{text-wrap:balance} .t i{font-size:.8em;line-height:1;color:var(--dim);margin-bottom:.42em}
.t b{font-weight:600;font-size:1.04em} .t .hold{font-size:.86em;margin-top:.32em;line-height:1.16} .t.app i,.t.app em{color:color-mix(in srgb,var(--ink) 60%,var(--mode))}
.t.pressed,.t.pressed i{color:var(--on)} .t.lead .hold,.t.lead .hold em{color:var(--held)}
.wheel{position:absolute;display:flex;align-items:center;justify-content:center;text-align:center;overflow:hidden;font-size:calc(var(--size)*.8em);line-height:1.15} .wheel em{display:block}
.pairs{list-style:none;display:grid;grid-template-columns:COLUMNS;justify-content:space-between;justify-items:start;gap:14px 12px} .pairs.many,.tight .pairs{grid-template-columns:repeat(auto-fill,minmax(min(100%,var(--widest)),1fr))} .pairs li{display:flex;gap:10px;align-items:center;line-height:1.22;white-space:nowrap}
.pairs i{font-size:11px;color:var(--dim);display:block} .pairs b{font-weight:600;font-size:14px;display:block} .pairs .hold{font-size:12.5px} .pairs .roll{display:block;font-size:12.5px;line-height:1.24}
.glyph{flex:none} .gbody{fill:var(--body);stroke:var(--line);stroke-width:7} .goff{fill:var(--key)} .gball{fill:var(--line)} .gon{fill:var(--ink)} .arrow{fill:none;stroke:var(--body);stroke-width:9;stroke-linecap:round;stroke-linejoin:round}
kbd{display:inline-block;font-size:.88em;font-weight:500;line-height:1;padding:.24em .42em .26em;border-radius:5px;background:var(--key);box-shadow:inset 0 0 0 1px var(--line)} kbd.h{background:var(--held);color:var(--on);box-shadow:none} code{font-size:.92em;color:var(--held)}
.top{display:flex;justify-content:space-between;align-items:flex-end;gap:24px} .open{text-align:right;line-height:1.75} .side{display:flex} .stack{display:flex;flex-direction:column;min-width:0} .head{margin-bottom:12px} .head p{margin-top:5px;max-width:70ch;text-wrap:balance} .head span{margin-left:12px;color:var(--dim)}
.page{width:1122.5px;height:793px;padding:34px 42px 26px;overflow:hidden;background:var(--bg)} .in{height:100%;display:flex;flex-direction:column;justify-content:space-between}
.card{padding:26px 34px 30px;border-radius:26px;background:var(--base);box-shadow:inset 0 0 0 1.5px var(--line);--mode:var(--m)} .card h1{color:var(--mode);margin-bottom:20px} .card .open{margin-bottom:18px}
table{border-collapse:collapse;width:100%;table-layout:fixed} th{text-align:left;font:800 var(--th,19px)/1 ArchivoC;color:var(--c);padding:0 12px 8px;border-bottom:3px solid var(--c)} td{padding:7px 12px 0;vertical-align:top;line-height:1.25} td b{font-weight:600;font-size:14.5px;display:block}
th:first-child,td:first-child{width:46px;padding-left:0;border:0} td.apps{color:var(--dim);font-size:11.5px;padding-top:8px}
.tasks{column-count:3;column-gap:36px;margin-top:6px} .tasks section{break-inside:avoid;padding-bottom:17px} .tasks h2{padding-bottom:6px;border-bottom:1.5px solid var(--line);margin-bottom:5px}
.tasks div,.tasks p{break-inside:avoid} .tasks p{display:flex;justify-content:space-between;align-items:baseline;gap:10px;padding:2.2px 0;line-height:1.46} .tasks p>span:first-child{font-weight:600} .tasks .keys{font-weight:400;font-size:11.5px;color:var(--dim);margin-left:7px;white-space:nowrap} .how{flex:none;text-align:right;font-size:12.2px} .how span{white-space:nowrap}
.notes{display:grid;grid-template-columns:repeat(3,1fr);gap:0 34px;border-top:1.5px solid var(--line);padding-top:14px;line-height:1.45} .notes b{font-weight:600}
.rings{display:grid;grid-template-columns:repeat(3,auto);justify-content:space-between;gap:16px 0} .wheelring{position:relative} .wheelring svg{position:absolute;inset:0;width:100%;height:100%} .seg{fill:var(--key);stroke:var(--key);stroke-width:18;stroke-linejoin:round} .seg.none{fill:var(--body);stroke:var(--body)}
.at{position:absolute;display:flex;align-items:center;justify-content:center;text-align:center;overflow:hidden;font-weight:600;font-size:calc(var(--size)*1em);line-height:1.16;text-wrap:balance} .at.name{font:800 calc(var(--size)*17px)/1 ArchivoC}
.t.tight,.at.tight,.wheel.tight,.tight td,.tight th,.tight p>span,.tight li{overflow-wrap:anywhere} .tight li,.tight .how span{white-space:normal} .tight .how{max-width:60%} .tight section{break-inside:auto}
.in.tight{gap:18px} .tight .side{flex-wrap:wrap} .tight .stack{display:contents} .tight .stack>div{flex:1} .tight .stack>div:last-child{flex:0 0 100%}
.cut td>b,.cut td>span,.cut li>div>*,.cut p>span:first-child{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap} .cut li,.cut li>div{min-width:0;max-width:100%} .cut .pairs{grid-template-columns:repeat(4,1fr)}
.t.cut>*,.at.cut>*,.wheel.cut>*{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:var(--lines);overflow:hidden;text-wrap:wrap}
.more{display:grid;grid-template-columns:auto 1fr;gap:9px 14px;align-content:center;line-height:1.4}
"""


def chip(b, cls=""): return '<kbd class="%s">%s</kbd>' % (cls, b)
def chips(how): return re.sub(r"0[1-4]|M[12]", lambda m: chip(m.group()), e(how))      # "hold 01 + 03", with the buttons as little keys
def doc(theme, body, bg, columns):
    fonts = "".join("@font-face{font-family:'%s';font-weight:%d;src:url('%s/fonts/%s.ttf')}" % (family, w, Path(HERE).as_uri(), f) for family, w, f in
                    (("Archivo", 400, "Archivo-Regular"), ("Archivo", 600, "Archivo-SemiBold"), ("ArchivoC", 800, "Archivo-ExtraBoldCond"), ("DM Mono", 400, "DMMono-Regular"), ("DM Mono", 500, "DMMono-Medium")))
    colours = "".join("--%s:%s;" % kv for kv in theme.items())
    return '<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Nape Pro cheat sheet</title><style>%s:root{%s--bg:%s}%s</style><body>%s%s%s' % (fonts, colours, bg, CSS.replace("COLUMNS", columns), DEFS, body, FIT)


def short(v):
    """v, with every name in it cut to 50 letters. The wheel can have two names, with a slash between them."""
    if type(v) is dict: return {short(k): short(x) for k, x in v.items()}
    if type(v) is list: return [short(x) for x in v]
    return " / ".join(name if len(name) <= 50 else name[:49] + "…" for name in v.split(" / ")) if type(v) is str else v


class Sheet:
    def __init__(self, data):
        self.data = data = short(data)
        self.turn, self.body = LIES[data["side"]]
        self.upright = self.turn in (90, 270)
        self.modes = [m for m in data["modes"] if m["n"] != data["held"]]
        self.second = next((m for m in data["modes"] if m["n"] == data["held"]), None)
        self.role, self.where = data["roles"], data["where"]

    # ---- pieces ----
    def words(self, v):
        """What pressing and holding do, for one button or two."""
        hold = v.get("hold", "").replace("+ ball", "+\u00a0ball")
        return "<b>%s</b>" % e(v["tap"]) + ('<span class="hold"><em>hold</em> %s</span>' % e(hold) if hold else "")

    def device(self, buttons, wheel, scale, fill):
        """buttons: name -> what is written on it. fill: name -> css class."""
        x, y, w, h = self.body
        columns, rows, tw, th = UPRIGHT if self.upright else FLAT
        texts = ""
        for b, spot in SPOT.items():
            cx, cy = TURNED[self.turn](*spot)
            texts += ('<div class="t %s" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx"><i>%s</i>%s</div>'
                      % (fill.get(b, ""), (columns[cx] - x) * scale, (rows[cy] - y) * scale, tw * scale, th * scale, b, buttons[b]))
        keys = "".join('<path d="%s" class="key %s"/>' % (d, fill.get(b, "")) for b, d in SHAPE.items())
        return ('<div class="device" style="width:%.0fpx;height:%.0fpx;font-size:%.2fpx"><svg viewBox="%d %d %d %d"><rect x="%d" y="%d" width="%d" height="%d" rx="36" class="body"/><g transform="rotate(%d)">%s</g>'
                % (w * scale, h * scale, scale * 15, x, y, w, h, x + 1, y + 1, w - 2, h - 2, self.turn, keys)
                + '<circle r="57" class="ring"/><circle r="57" class="knurl"/><circle r="46" fill="url(#ball)"/></svg>%s' % texts
                + '<div class="wheel" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx"><span>%s</span></div></div>'
                % ((-42 - x) * scale, (-36 - y) * scale, 84 * scale, 72 * scale, "<em>wheel</em>" + e(wheel) if wheel else ""))

    def glyph(self, on, size, roll=False):
        """A small trackball with some buttons lit, `size` along. roll: the ball is lit too, with a way to go on every side."""
        x, y, w, h = self.body
        k = size / 530.0
        arrows = "".join('<path d="M-15 -30 L0 -44 L15 -30" class="arrow" transform="rotate(%d)"/>' % a for a in (0, 90, 180, 270)) if roll else ""
        return ('<svg class="glyph" viewBox="%d %d %d %d" style="width:%.0fpx;height:%.0fpx"><rect x="%d" y="%d" width="%d" height="%d" rx="40" class="gbody"/><g transform="rotate(%d)">%s</g><circle r="57" class="%s"/>%s</svg>'
                % (x, y, w, h, w * k, h * k, x + 5, y + 5, w - 10, h - 10, self.turn, "".join('<path d="%s" class="%s"/>' % (d, "gon" if b in on else "goff") for b, d in SHAPE.items()), "gon" if roll else "gball", arrows))

    def pairs(self, size):
        rows = ["<li>%s<div><i>%s</i>%s</div></li>" % (self.glyph(p["buttons"], size), " + ".join(p["buttons"]), self.words(p)) for p in self.data["pairs"]]
        b = self.opens(9)
        if b and self.data["ball"]:
            ways = "".join('<span class="roll"><em>%s</em> %s</span>' % (arrow, e(g["tap"])) for arrow, g in zip("↑↓←→", self.data["ball"]) if g["tap"])
            rows.append("<li>%s<div><i>hold %s + ball</i>%s</div></li>" % (self.glyph([b], size, roll=True), b, ways))
        return '<ul class="pairs">%s</ul>' % "".join(rows) if rows else ""
    def opens(self, layer):
        """The button that turns a layer on while it is held: 7 the second set, 9 the ball's shortcuts, 10 the ball scrolls."""
        return next((b for b, v in self.modes[0]["buttons"].items() if v.get("layer") == layer), None)

    def pairs_head(self):
        if not self.data["pairs"]: return ""
        tip = "<p>With %s, press both at the very same moment. A little apart, each does its own thing.</p>" % chip(self.role["click"]) if any(self.role["click"] in p["buttons"] for p in self.data["pairs"]) else ""
        return '<div class="head"><h2>Two buttons together, in every app</h2>%s</div>' % tip

    def second_head(self):
        s = self.data["speeds"]
        slow = '<span>with a slower pointer</span>' if s["second"] < s["pointer"] else ""
        return '<div class="head"><h2 style="display:inline">While %s is held</h2>%s</div>' % (self.role["second"], slow)

    def opening(self, this, closes):
        """How to get at the sheet on the screen and at the PDF, whatever they are on."""
        sheet, pdf = self.where.get("sheet"), self.where.get("pdf")
        first = "%s %s" % (chips(sheet), "closes this." if closes else "shows this on the screen.") if sheet else "A click closes this." if closes else "<code>nape sheet</code> shows this on the screen."
        then = "" if not pdf else "Keep them down for the PDF." if sheet and pdf == "hold " + sheet else "%s opens the PDF." % chips(pdf[:1].upper() + pdf[1:])
        return '<div class="open">%s%s%s</div>' % (first, " " if closes else "<br>", then)

    # ---- on the screen: the buttons as they are right now ----
    def card(self, m):
        now = {b: self.words(v) for b, v in m["buttons"].items()}
        fill = {b: "app" for b in self.data["follows"]}
        if self.role["second"]: fill[self.role["second"]] = fill.get(self.role["second"], "") + " lead"
        scale, top = (1.1, 0) if self.upright else (1.045, 0)
        first = '<div class="now"><div class="head"><h2 style="display:inline">Right now</h2></div>%s</div>' % self.device(now, m["wheel"], scale, fill)
        second = "<div>%s%s</div>" % (self.second_head(), self.device({b: self.words(v) for b, v in self.second["buttons"].items()}, self.second["wheel"], scale, {self.role["second"]: "pressed"})) if self.second else ""
        both = '<div style="flex:1;min-width:%dpx">%s%s</div>'
        if not self.pairs(62): body = '<div class="side" style="gap:34px;align-items:flex-end">%s%s</div>' % (first, second)
        elif self.upright: body = '<div class="side" style="gap:34px">%s%s%s</div>' % (first, second, both % (460, self.pairs_head(), self.pairs(62)))
        elif second: body = '<div class="side" style="gap:24px;align-items:flex-end">%s%s</div><div style="margin-top:26px">%s%s</div>' % (first, second, self.pairs_head(), self.pairs(62))
        else: body = '<div class="side" style="gap:40px">%s%s</div>' % (first, both % (540, self.pairs_head(), self.pairs(62)))
        width = "max-content" if self.upright or not second or not self.pairs(62) else "1200px"
        return '<div class="card" style="--m:var(--m%d);width:%s"><div class="top"><h1>%s</h1>%s</div>%s</div>' % (m["n"], width, e(m["name"]), self.opening(m, True), body)

    # ---- the PDF, page 1: the buttons ----
    def map_page(self):
        differ = lambda b, k: len({m["buttons"][b][k] for m in self.modes}) > 1
        everywhere, fill = {}, {}
        for b, v in self.modes[0]["buttons"].items():
            if b in self.data["follows"]: v, fill[b] = dict(v, tap="follows the app" if differ(b, "tap") else v["tap"], hold="" if differ(b, "hold") else v["hold"]), "varies"
            everywhere[b] = self.words(v)
        if self.role["second"]: fill[self.role["second"]] = fill.get(self.role["second"], "") + " lead"
        scale = 1.0 if self.upright else 0.955
        first = '<div><div class="head"><h2 style="display:inline">In every app</h2></div>%s</div>' % self.device(everywhere, self.modes[0]["wheel"], scale, fill)
        second = "<div>%s%s</div>" % (self.second_head(), self.device({b: self.words(v) for b, v in self.second["buttons"].items()}, self.second["wheel"], scale, {self.role["second"]: "pressed"})) if self.second else ""
        table = ""
        if self.data["follows"]:
            names = lambda m: ", ".join(m["apps"][:7]) + (" and more" if len(m["apps"]) > 7 else "") if m["apps"] else "every other app" if m["n"] == 1 else "nothing yet"
            head = "<tr><th></th>" + "".join('<th style="--c:var(--m%d)">%s</th>' % (m["n"], e(m["name"])) for m in self.modes) + "</tr>"
            for b in self.data["follows"]:
                head += "<tr><td>%s</td>" % chip(b) + "".join("<td><b>%s</b>%s</td>" % (e(m["buttons"][b]["tap"]), "<span><em>hold</em> %s</span>" % e(m["buttons"][b]["hold"]) if differ(b, "hold") and m["buttons"][b]["hold"] else "") for m in self.modes) + "</tr>"
            head += "<tr><td></td>" + "".join('<td class="apps"><span>%s</span></td>' % e(names(m)) for m in self.modes) + "</tr>"
            one = len(self.data["follows"]) == 1
            small = ' style="--th:16px"' if max(len(m["name"]) for m in self.modes) > 10 and self.upright else ""
            table = '<div><div class="head"><h2>%s %s the app in front</h2></div><table%s>%s</table></div>' % (" and ".join([", ".join(self.data["follows"][:-1]), self.data["follows"][-1]] if not one else self.data["follows"]), "follows" if one else "follow", small, head)
        two = "<div>%s%s</div>" % (self.pairs_head(), self.pairs(52)) if self.pairs(52) else ""
        title = '<div class="top"><h1>Nape Pro</h1>%s</div>' % self.opening(None, False)
        if not (second or table or two): body = '<div class="side" style="flex:1;align-items:center;justify-content:center;zoom:1.2">%s</div>' % first
        elif self.upright: body = '<div class="side" style="gap:26px;margin-top:22px;flex:1">%s%s<div class="stack" style="flex:1;gap:30px">%s%s</div></div>' % (first, second, table, two)
        elif second: body = '<div class="side" style="justify-content:space-between;align-items:flex-end">%s%s</div>%s%s' % (first, second, table, two)
        else: body = '<div class="side" style="gap:40px">%s<div style="flex:1">%s</div></div>%s' % (first, table, two)
        return '<div class="page"><div class="in">%s%s</div></div>' % (title, body)

    # ---- the PDF, page 2: by what you want to do ----
    def ways(self):
        out, held = {}, "%s held, " % chip(self.role["second"], "h") if self.second else ""
        def add(label, group, keys, how):
            w = out.setdefault(label, {"group": group, "keys": "", "how": []})
            w["keys"] = w["keys"] or keys
            if how not in w["how"]: w["how"].append(how)
        group = lambda label: self.data["groups"].get(label, "Yours")
        for k, pre in (("tap", ""), ("hold", "hold ")):
            for p in self.data["pairs"]:
                two = pre + " + ".join(map(chip, p["buttons"]))
                if p[k].startswith("+ wheel: "): add(p[k][9:], "Tabs and links", "", two + ", turn the wheel")
                elif p[k]: add(p[k], group(p[k]), p[k + "Keys"], two)
            for b, v in (self.second or {"buttons": {}})["buttons"].items():
                if b != self.role["second"] and v[k]: add(v[k], group(v[k]), v[k + "Keys"], held + pre + chip(b))
            for b in self.modes[0]["buttons"]:
                by = {}
                for m in self.modes:
                    v = m["buttons"][b]
                    if v[k] and not (k == "hold" and "layer" in v): by.setdefault(v[k], []).append(m)
                for label, ms in by.items(): add(label, group(label), ms[0]["buttons"][b][k + "Keys"], pre + chip(b) + ("" if len(ms) == len(self.modes) else " in " + " and ".join(e(m["name"]) for m in ms)))
        for g, way in zip(self.data["ball"], ("up", "down", "left", "right")):
            if g["tap"] and self.opens(9): add(g["tap"], group(g["tap"]), g["tapKeys"], "hold %s, roll %s" % (chip(self.opens(9)), way))
        turning = {"scroll": "Pointer", "scroll sideways": "Pointer", "volume": "Sound", "zoom": "Tabs and links", "tabs": "Tabs and links", "arrow keys": "Text"}
        for m, pre in ((self.modes[0], ""), (self.second, held)):
            if m and m["wheel"]: add(m["wheel"], turning.get(m["wheel"], "Yours"), "", pre + "turn the wheel")
        if self.opens(10): add("scroll", "Pointer", "", "hold %s, roll the ball" % chip(self.opens(10)))
        return out
    def task_page(self):
        found, body = self.ways(), ""
        for name in ("Text", "Tabs and links", "Apps", "Windows", "Screen", "Pointer", "Sound", "Terminal", "Nape", "Yours"):
            rows = ['<p><span>%s<span class="keys">%s</span></span><span class="how">%s</span></p>' % (e(l), e(w["keys"]) if w["keys"] != l else "", "<br>".join("<span>%s</span>" % h for h in w["how"])) for l, w in found.items() if w["group"] == name]
            if rows: body += "<section><div><h2>%s</h2>%s</div>%s</section>" % (name, rows[0], "".join(rows[1:]))      # the heading stays with the first
        return ('<div class="page"><div class="in"><h1>I want to</h1><div class="tasks">%s</div>'
                '<div class="notes"><p><b>Press or hold.</b> A hold starts after 0.4 seconds. For two buttons, press them together and let go for the first thing, or keep them down for the second.</p>'
                '<p><b>Change anything.</b> <code>nape edit</code> opens the settings. Save the file and it is in use, and this sheet is drawn again.</p>'
                '<p><b>Something off?</b> <code>nape</code> says what is running and whether the trackball matches. <code>nape live</code> shows each press and what it does.</p></div></div></div>' % body)

    # ---- the PDF, from page 3 on: the ring, six of its pages on each ----
    def segment(self, i):                                   # the same as in mac/app/Ring.swift; the round corners come from the thick outline
        r1, r2, a = 74 + 9, 194 - 9, i * pi / 4 - pi / 2
        h1, h2 = pi / 8 - asin(12 / r1), pi / 8 - asin(12 / r2)
        p = lambda r, t: "%.1f %.1f" % (r * cos(t), r * sin(t))
        return "M%s A%d %d 0 0 1 %s L%s A%d %d 0 0 0 %s Z" % (p(r1, a - h1), r1, r1, p(r1, a + h1), p(r2, a + h2), r2, r2, p(r2, a - h2))
    def ring(self, page, number, of, scale):
        size, turn, here = 408 * scale, 2 * pi / of, page["places"]
        at = lambda x, y, w, h, text, cls="": '<div class="at %s" style="left:%.1fpx;top:%.1fpx;width:%.1fpx;height:%.1fpx"><span>%s</span></div>' % (cls, (x + 204 - w / 2) * scale, (y + 204 - h / 2) * scale, w * scale, h * scale, e(text))
        a, b, dial = turn * number - pi / 2, turn * (number + 1) - pi / 2, ""
        if of > 1: dial = '<path d="M%.1f %.1f A57 57 0 %d 1 %.1f %.1f" class="knurl" style="stroke:var(--%s)"/>' % (57 * cos(a), 57 * sin(a), int(turn > pi), 57 * cos(b), 57 * sin(b), ("m1", "m2", "m3", "m4", "held")[number % 5])
        return ('<div class="wheelring" style="width:%.0fpx;height:%.0fpx;font-size:%.1fpx"><svg viewBox="-204 -204 408 408"><circle r="203" class="body"/>' % (size, size, 15.2 * scale)
                + "".join('<path d="%s" class="seg%s"/>' % (self.segment(i), "" if w in here else " none") for i, w in enumerate(WAYS))
                + '<circle r="57" class="ring"/><circle r="57" class="knurl"/>%s<circle r="46" fill="url(#ball)"/></svg>' % dial
                + "".join(at(137 * cos(i * pi / 4 - pi / 2), 137 * sin(i * pi / 4 - pi / 2), 92 if w in ("left", "right") else 88, 60, here[w]) for i, w in enumerate(WAYS) if w in here) + at(0, 0, 88, 40, page["name"], "name") + "</div>")
    def ring_pages(self):
        rings, s, how = self.data["ring"], self.data["speeds"], self.where.get("ring", "")
        slower = ", and %d while %s is held" % (s["second"], self.role["second"]) if self.second and s["second"] != s["pointer"] else ""
        more = [("nape live", "The trackball on the screen. It lights up as you press and says what each press does."), ("nape practice", "It names something, you press the buttons for it."),
                ("nape edit", "What is on the ring, on the buttons, and which app gets which buttons."), ("nape speed", "The pointer: %d now%s." % (s["pointer"], slower)), ("nape undo", "Back to the settings before the last change.")]
        cells = [self.ring(p, i, len(rings), 0.79) for i, p in enumerate(rings)]
        if len(rings) % 6: cells.append('<div class="more" style="width:322px">%s<span></span><em>All of these are in the menu bar too.</em></div>' % "".join("<code>%s</code><span>%s</span>" % (c, e(t)) for c, t in more))
        first, _, then = how.replace("hold ", "").rpartition(" held, ")
        start = ("With %s held, keep %s down" % (chips(first), chips(then)) if first else "Keep %s down" % chips(then)) if how else "<code>nape ring</code> opens it"
        turn = " The wheel turns to the next page." if len(rings) > 1 else ""
        head = ('<div class="top"><h1>The ring</h1><div class="open">%s, roll the ball towards something, let go.%s<br>Let go without rolling and it stays open for a click. A click in the middle, or Esc, closes it.</div></div>' % (start, turn))
        return ['<div class="page"><div class="in" style="justify-content:flex-start;gap:20px">%s<div class="rings">%s</div></div></div>' % (head, "".join(cells[i:i + 6])) for i in range(0, len(cells), 6)]

    def pages(self): return [self.map_page(), self.task_page()] + self.ring_pages()
    def columns(self): return "repeat(2,1fr)" if self.upright else "repeat(%d,auto)" % (6 if self.second else 3)


def jobs(sheet):
    """name in made/ -> (web page, width, height, pages)"""
    out = {"card-%d.pdf" % m["n"]: (doc(DARK, sheet.card(m), "transparent", sheet.columns()), 1400, 1400, 0) for m in sheet.modes}
    pages = sheet.pages()
    for name, theme in (("dark", DARK), ("light", LIGHT)): out["cheat-sheet-%s.pdf" % name] = (doc(theme, "".join(pages), theme["base"], sheet.columns()), 1122.5, 793, len(pages))
    return out


def source(made):
    with open(os.path.join(made, "sheet.json"), "rb") as f, open(os.path.abspath(__file__), "rb") as me: raw = f.read(); return raw, hashlib.sha256(raw + me.read()).hexdigest()


def current(made):
    """Is what is in made/ drawn from the sheet.json that is there?"""
    try:
        with open(os.path.join(made, "drawn-from")) as f: return f.read() == source(made)[1]
    except OSError: return False


def draw(made, paint=os.path.join(HERE, "build", "paint")):
    """Draws all of it again, unless it is current. -> "" or, in a sentence, what went wrong. Then what is in made/ stays as it was."""
    if current(made): return ""
    try:
        raw, now = source(made)
        with tempfile.TemporaryDirectory(prefix="nape-sheet-") as tmp:
            def one(job):
                name, (page, w, h, pages) = job
                out = os.path.join(tmp, name)
                with open(out + ".html", "w", encoding="utf-8") as f: f.write(page)
                return name, subprocess.run([paint, out + ".html", out, str(w), str(h), str(pages)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", timeout=60)
            with ThreadPoolExecutor(2) as pool:             # all at once would be a second faster, and felt in everything else
                done = dict(pool.map(one, jobs(Sheet(json.loads(raw))).items()))
            for p in done.values():
                if p.returncode: return "the cheat sheet can't be drawn: %s" % (p.stderr.strip().split("\n")[-1].replace("paint: ", "") or "nothing came out")
            with open(os.path.join(tmp, "cards.json"), "w") as f: json.dump({name[5:-4]: json.loads(p.stdout) for name, p in done.items() if name.startswith("card-")}, f)
            with open(os.path.join(tmp, "drawn-from"), "w") as f: f.write(now)
            for name in os.listdir(made):                   # a mode that is gone
                if re.match(r"card-\d+\.pdf$", name) and name not in done: os.remove(os.path.join(made, name))
            for name in (*done, "cards.json", "drawn-from"): shutil.move(os.path.join(tmp, name), os.path.join(made, name))
    except subprocess.TimeoutExpired: return "the cheat sheet can't be drawn: it took longer than a minute"
    except OSError as err: return "the cheat sheet can't be drawn. %s: %s" % (err.filename, err.strerror)
    return ""
