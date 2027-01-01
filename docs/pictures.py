#!/usr/bin/python3
"""Draws the README's pictures from the default settings. Only for whoever changes those settings or the look of things.

    docs/pictures/ring-*.svg     the trackball and the ring at work. It moves, unless the Mac is set to reduce motion
    docs/pictures/modes-*.svg    what the buttons that follow the app do in each kind of app
    docs/pictures/parts-*.svg    which file makes what, and what talks to what
    docs/pictures/sheet-*.png    the cheat sheet
    docs/pictures/*.png          the app's own panels, drawn by the app itself

mac/build.sh has to have run before.
"""
import base64, functools, html, os, shutil, struct, subprocess, sys, tempfile, zlib
from math import cos, pi, sin

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "lib"))
import build, sheet
from sheet import DARK, LIGHT, SHAPE, WAYS

OUT = os.path.join(HERE, "docs", "pictures")
PANELS = {"rings": "rings", "switcher-plain": "switcher", "live-pair": "live", "practice-shown": "practice"}      # what the app calls it, and what it is called here
with open(os.path.join(HERE, "settings.default.toml"), "rb") as f: LAYOUT, APP, WORDS = build.make(f.read())
SHEET = sheet.Sheet(WORDS)
RING, COLOURS = APP["ring"], ("m1", "m2", "m3", "m4", "held")
LINK = "github.com/DAEMON-404/nape-pro-setup"
# The code for that address, one number for each row of dots. The app's own, so it can be scanned.
CODE = [int(n, 16) for n in """1fca6147f 1052f8c41 175fad05d 175d0215d 174aac95d 104e5d941 1fd55557f 1cc4100 105c650ce 1f285561c 556079d5 a8d7357c 1172dfd60 1b09d9d5f 77b4a5ce 19a3ea6b1 1fd4127b1
    12162ba4c 2df8332f 1f8acc81d 126531d7b 17be1d728 1462fd382 1383446f5 1a53ff1ff 1d52315 1fc635b54 1041f031d 1748c69fb 174699fba 174d552bb 104c775fc 1fdf46466""".split()]
e = html.escape

# ---- the fonts: how wide a text is, and the font itself inside the picture (a picture on GitHub can't load anything) ----
FACES = {"text": "Archivo-Regular", "bold": "Archivo-SemiBold", "title": "Archivo-ExtraBoldCond", "mono": "DMMono-Regular"}
@functools.lru_cache(None)
def font(face):
    with open(os.path.join(HERE, "fonts", FACES[face] + ".ttf"), "rb") as f: raw = f.read()
    return raw, [struct.unpack_from(">4sLLL", raw, 12 + 16 * i) for i in range(struct.unpack_from(">H", raw, 4)[0])]      # name, checksum, offset, size
@functools.lru_cache(None)
def packed(face):                                           # WOFF: the same tables, each one squeezed with zlib. Half the size
    raw, tables = font(face)
    index, data, start = b"", b"", 44 + 20 * len(tables)
    for name, check, off, size in tables:
        small = min(raw[off:off + size], zlib.compress(raw[off:off + size], 9), key=len)        # the same length means "not squeezed"
        index += struct.pack(">4sLLLL", name, start + len(data), len(small), size, check)
        data += small + bytes(-len(small) % 4)
    whole = 12 + 16 * len(tables) + sum(t[3] + 3 & ~3 for t in tables)
    return base64.b64encode(struct.pack(">4s4sLHHLHH20x", b"wOFF", raw[:4], start + len(data), len(tables), 0, whole, 1, 0) + index + data).decode()
@functools.lru_cache(None)
def advances(face):                                         # letter -> how far it moves the pen, in ems
    raw, tables = font(face)
    at = {t[0]: t[2] for t in tables}
    u = lambda where, kind="H": struct.unpack_from(">" + kind, raw, where)[0]
    em, count, cmap = u(at[b"head"] + 18), u(at[b"hhea"] + 34), at[b"cmap"]
    glyph = lambda g: u(at[b"hmtx"] + 4 * min(g, count - 1)) / em
    sub = next(cmap + u(cmap + 8 + 8 * i, "L") for i in range(u(cmap + 2)) if u(cmap + u(cmap + 8 + 8 * i, "L")) == 4)
    n = u(sub + 6)
    ends, starts, deltas, ranges = (sub + 14 + k * n + (2 if k else 0) for k in range(4))
    out = {}
    for i in range(0, n, 2):
        for c in range(u(starts + i), min(u(ends + i), 0xFFFE) + 1):
            r = u(ranges + i)
            g = u(ranges + i + r + 2 * (c - u(starts + i))) if r else c
            out[chr(c)] = glyph((g + u(deltas + i)) % 65536 if g else 0)
    return out
def width(words, size, face="text"): return sum(advances(face).get(c, 0.6) for c in words) * size

# ---- small pieces. Every one gives back a bit of SVG ----
def say(x, y, words, size=16, face="text", ink="ink", at="start", cls=""):
    return '<text x="%.1f" y="%.1f" class="%s %s" font-size="%s" fill="var(--%s)"%s>%s</text>' % (x, y, face, cls, size, ink, "" if at == "start" else ' text-anchor="%s"' % at, e(words))
def line(x, y, parts, size=16, ink="ink"):
    """Words and [button]s in one row"""
    out = ""
    for p in parts:
        if p[0] == "[":
            w = width(p[1:-1], size * 0.9, "mono") + size * 0.72
            out += '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" fill="var(--key)" stroke="var(--line)"/>' % (x, y - size * 1.05, w, size * 1.42, size * 0.32) + say(x + size * 0.36, y - size * 0.03, p[1:-1], size * 0.9, "mono", ink)
        else:
            w = width(p, size)
            out += say(x, y, p, size, "text", ink)
        x += w + size * 0.32
    return out
def box(x, y, w, h, r=12, fill="body"): return '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="var(--%s)" stroke="var(--line)" stroke-width="1.5"/>' % (x, y, w, h, r, fill)
def bars(x, y, w, n): return "".join('<rect x="%.0f" y="%.0f" width="%.0f" height="7" rx="3.5" fill="var(--key)"/>' % (x, y + 19 * i, w * (1, .92, .97, .64, 0, .95, 1, .5)[i % 8]) for i in range(n) if i % 8 != 4)      # as if it were text
def middle(b):                                              # of the free part of a button
    columns, rows, w, h = sheet.UPRIGHT if SHEET.upright else sheet.FLAT
    x, y = sheet.TURNED[SHEET.turn](*sheet.SPOT[b])
    return columns[x] + w / 2, rows[y] + h / 2
def area(b):                                                # a button from corner to corner: x, y, width, height
    along, across = sheet.SPOT[b]
    (x1, x2), (y1, y2) = {-1: (-188, -38), 1: (38, 188), 2: (200, 314)}[along], (6 * across, 102 * across)
    (a, c), (b, d) = sheet.TURNED[SHEET.turn](x1, y1), sheet.TURNED[SHEET.turn](x2, y2)
    return min(a, b), min(c, d), abs(a - b), abs(c - d)
def trackball(x, y, k, fill={}, names=True, extra="", moves=False):
    """The trackball with the middle of its ball at x, y. fill: button -> colour"""
    bx, by, w, h = SHEET.body
    dots = "".join('<circle cx="%d" cy="%d" r="1.5"/>' % (dx + 11 * (i % 2), dy) for dx in range(-154, 67, 22) for i, dy in enumerate((-33, -20, -7, 6, 19, 32)))      # so that it can be seen to roll. The pattern repeats every 22
    return ('<g transform="translate(%.1f %.1f) scale(%s)"><rect x="%d" y="%d" width="%d" height="%d" rx="36" fill="var(--body)" stroke="var(--line)" stroke-width="%.2f"/>' % (x, y, k, bx + 1, by + 1, w - 2, h - 2, 1.5 / k)
            + '<g transform="rotate(%d)">%s</g>' % (SHEET.turn, "".join('<path d="%s" fill="var(--%s)"/>' % (d, fill.get(b, "key")) for b, d in SHAPE.items()))
            + ("".join(say(middle(b)[0], middle(b)[1] + 7, b, 21, "mono", "on" if b in fill else "dim", "middle") for b in SHAPE) if names else "") + extra
            + '<circle r="57" class="wheel"/><circle r="57" class="knurl%s"/><circle r="46" fill="url(#ball)"/>' % (" turn" if moves else "")
            + ('<g clip-path="url(#round)"><g class="roll" fill="var(--dim)" opacity=".5">%s</g></g>' % dots if moves else "") + "</g>")

def svg(name, w, h, about, css, body):
    for theme, colours in (("dark", DARK), ("light", LIGHT)):
        used = [f for f in FACES if 'class="%s ' % f in body]
        style = "".join("@font-face{font-family:%s;src:url(data:font/woff;base64,%s)}.%s{font-family:%s,%s}" % (f, packed(f), f, f, "Menlo,monospace" if f == "mono" else "Helvetica Neue,Arial,sans-serif") for f in used)
        style += "svg{%s}" % "".join("--%s:%s;" % kv for kv in colours.items() if kv[0] != "tint")
        style += ".wheel{fill:none;stroke:var(--key);stroke-width:14}.knurl{fill:none;stroke:var(--line);stroke-width:12;stroke-dasharray:2 3.426}" + css
        balls = "".join('<radialGradient id="%s" cx=".36" cy=".3" r=".8"><stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></radialGradient>' % (i, c["ball1"], c["ball2"]) for i, c in (("ball", colours), ("dark", DARK)))
        with open(os.path.join(OUT, "%s-%s.svg" % (name, theme)), "w", encoding="utf-8") as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s"><style>%s</style><defs>%s<clipPath id="round"><circle r="45"/></clipPath></defs>%s</svg>\n' % (w, h, w, h, e(about), style, balls, body))

# ---- the ring at work: an app from its first page, then the copied link from a page further on ----
PAGE = next(i for i, p in enumerate(RING) if p["places"].get("right", {}).get("do") == "qr")
FIRST, SECOND = RING[0]["places"]["right"]["label"], RING[PAGE]["places"]["right"]["label"]
T = 13.0                                                    # one round, in seconds
DOWN, OPEN, ROLL, UP = 0.9, 1.3, 2.1, 3.1
DOWN2, OPEN2 = 5.2, 5.6
TURNS = [6.3 + 0.55 * i for i in range(PAGE)]
ROLL2, UP2, END = TURNS[-1] + 0.9, TURNS[-1] + 1.9, 12.4
def track(cls, prop, *steps, ease="ease-out"):
    """How one property goes over the round: (second, value), ... Between two steps it glides, so a jump is two steps close together"""
    steps = [(0, steps[0][1]), *steps, (T, steps[-1][1])]
    return "@keyframes %s{%s}.%s{animation:%s %gs %s infinite}" % (cls, "".join("%.2f%%{%s:%s}" % (100 * t / T, prop, v) for t, v in steps), cls, cls, T, ease)
def shown(cls, *spans, fade=0.12, most="1"):                # there from one second to another, else not
    return track(cls, "opacity", *[p for a, b in spans for p in ((a, 0), (a + fade, most), (b, most), (b + fade, 0))])

PIC = {                                                     # drawn here, 24 by 24: Apple's own symbols may not leave a Mac
    "Finder": "M4.500 5h15v14h-15zM12.500 5c-1.700 2.800-2.300 5.300-2.300 8h2.600c0 2 .3 4 .9 6M8 9v1.700M16 9v1.700M7.500 15c2.700 1.900 6.300 1.900 9 0", "Safari": "M12 3.500a8.500 8.500 0 1 0 0 17a8.500 8.500 0 1 0 0-17M16 8l-2.800 5.200L8 16l2.800-5.200z",
    "Mail": "M3.500 6h17v12.500h-17zM3.800 6.500l8.200 6.500l8.200-6.500", "Messages": "M12 4.500c-4.900 0-8.500 3-8.500 6.800c0 2.300 1.300 4.200 3.300 5.500c0 1.200-.5 2.200-1.300 3c1.800-.1 3.300-.7 4.400-1.600c.7.100 1.400.2 2.100.2c4.900 0 8.500-3.100 8.500-7.100c0-3.800-3.600-6.800-8.500-6.800z",
    "Notes": "M5.500 3.500h13v17h-13zM5.500 8h13M8.500 12h7M8.500 15.500h4.500", "Calendar": "M4.500 5.500h15v14h-15zM4.500 10h15M8.500 3.500v3.500M15.500 3.500v3.500M13.500 14.700h2.500", "Music": "M9 17.500V6.200l9.500-2v11.300M9 17.500a2.500 2.500 0 1 1-5 0a2.500 2.500 0 1 1 5 0M18.500 15.500a2.500 2.500 0 1 1-5 0a2.500 2.500 0 1 1 5 0",
    "System Settings": "M4 7.500h8.500M17.500 7.500h2.500M15 5a2.500 2.500 0 1 0 0 5a2.500 2.500 0 1 0 0-5M4 16.500h2.500M11.500 16.500h8.500M9 14a2.500 2.500 0 1 0 0 5a2.500 2.500 0 1 0 0-5", "folder": "M3.500 6h6.200l2 2.500h8.800v10h-17z",
    "Open it": "M10 5H6.500A1.500 1.500 0 0 0 5 6.500v11A1.500 1.500 0 0 0 6.500 19h11a1.500 1.500 0 0 0 1.500-1.500V14M14 5h5v5M19 5l-7.500 7.500", "To the phone": "M4.500 4.500h5.500v5.500h-5.500zM14 4.500h5.500v5.500h-5.500zM4.500 14h5.500v5.500h-5.500zM14 14h1.500M19 14h.5M16.500 16.700h1M14 19.500h1M19 19.500h.5",
    "Older copies": "M4.300 12.500a7.800 7.800 0 1 0 2.200-6L4.500 8.700M4.500 4.500v4.200h4.200M12 8v4.500l3.200 1.900", "In English": "M4 4.500h16v11.500h-8.500l-4 3.500V16H4zM9.300 13.200L12 6.800l2.700 6.400M10.200 11.200h3.600"}
def place(way, p, ink):                                     # what stands on one eighth of the ring: the same measures as in mac/app/Ring.swift
    a = WAYS.index(way) * pi / 4 - pi / 2
    x, y = 136 * cos(a), 136 * sin(a) - 27
    pic = PIC.get("folder" if p["do"] == "folder" else p["label"])
    pic = ('<path transform="translate(%.1f %.1f) scale(1.17)" d="%s" fill="none" stroke="var(--%s)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>' % (x - 14, y + 3, pic, ink) if pic
           else '<circle cx="%.1f" cy="%.1f" r="4" fill="var(--%s)"/>' % (x, y + 17, ink))
    size = min(12.5, 12.5 * 84 / width(p["label"], 12.5, "bold"))
    return pic + say(x, y + 50, p["label"], "%.1f" % size, "bold", ink, "middle")
def page(n, cls):
    """One page of the ring, with the place on its right lit up as a second drawing on top"""
    p, colour, of = RING[n], COLOURS[n % 5], len(RING)
    a, b = (2 * pi / of * k - pi / 2 for k in (n, n + 1))
    dial = '<path d="M%.1f %.1fA57 57 0 %d 1 %.1f %.1f" class="knurl" style="stroke:var(--%s)"/>' % (57 * cos(a), 57 * sin(a), int(of == 1), 57 * cos(b), 57 * sin(b), colour)
    seg = lambda i, c: '<path d="%s" fill="var(--%s)" stroke="var(--%s)" stroke-width="18" stroke-linejoin="round"/>' % (SHEET.segment(i), c, c)
    out = "".join(seg(i, "key" if w in p["places"] else "body") + (place(w, p["places"][w], "ink") if w in p["places"] else "") for i, w in enumerate(WAYS))
    out += '<g class="%s-lit">%s%s</g>' % (cls, seg(2, colour), place("right", p["places"]["right"], "on")) + '<circle r="57" class="wheel"/><circle r="57" class="knurl"/>' + dial
    out += '<g class="lean"><circle r="44" fill="url(#dark)"/>%s</g>' % say(0, 4.8, p["name"], 13.5, "bold", "ink", "middle")
    parts = [("wheel", "text", 12.5, "dim")] + [(q["name"], "bold" if i == n else "text", 13.5, COLOURS[i % 5] if i == n else "dim") for i, q in enumerate(RING)]       # the row under it: which page this is
    wide = sum(width(t, s, f) + 18 for t, f, s, _ in parts) + 14
    x = -wide / 2 + 16
    out += '<rect x="%.1f" y="214" width="%.1f" height="32" rx="16" fill="var(--base)" stroke="var(--line)"/>' % (-wide / 2, wide)
    for t, f, s, ink in parts:
        out += say(x, 234.6, t, s, f, ink)
        x += width(t, s, f) + 18
    return '<g class="%s">%s</g>' % (cls, out)

SX, SY, SW, SH = 628, 64, 568, 352                          # the Mac's screen. The ring is drawn larger than life, so it reaches past it
CX, CY = SX + SW / 2, SY + SH / 2
def window(x, y, w, h, title="", inside=""):
    return (box(x, y, w, h, 9, "base") + '<path d="M%s %sh%s" stroke="var(--line)"/>' % (x, y + 25, w) + "".join('<circle cx="%s" cy="%s" r="3.7" fill="var(--line)"/>' % (x + 14 + 13 * i, y + 12.5) for i in range(3))
            + (say(x + w / 2, y + 17.5, title, 13, "bold", "dim", "middle") if title else "") + inside)
def moving():
    mx, my = SX + 70, SY + 40                               # the window of the first app, with a link in it that gets copied
    mail = "".join('<rect x="%d" y="%d" width="128" height="44" rx="6" fill="var(--%s)"/><rect x="%d" y="%d" width="%d" height="7" rx="3.5" fill="var(--%s)"/><rect x="%d" y="%d" width="%d" height="6" rx="3" fill="var(--%s)" opacity=".6"/>'
                   % (mx + 8, my + 33 + 49 * i, "key" if i == 0 else "base", mx + 18, my + 44 + 49 * i, (66, 82, 54, 74, 60)[i], "ink" if i == 0 else "line", mx + 18, my + 59 + 49 * i, (100, 88, 104, 70, 96)[i], "dim" if i == 0 else "line") for i in range(5))
    mail += '<path d="M%d %dv255" stroke="var(--line)"/>' % (mx + 144, my + 25) + bars(mx + 162, my + 48, 250, 2)
    mail += '<rect x="%d" y="%d" width="%.0f" height="20" rx="4" fill="var(--m3)" opacity=".22"/>' % (mx + 158, my + 90, width(LINK, 11.6, "mono") + 8) + say(mx + 162, my + 104, LINK, 11.6, "mono", "m3") + bars(mx + 162, my + 130, 250, 7)
    side = 33 * 4                                           # the code, on a panel like the app's
    qx, qy = CX - side / 2, SY + 74
    dots = "".join("M%d %dh1v1h-1z" % (x, y) for y, row in enumerate(CODE) for x in range(33) if row >> 32 - x & 1)
    code = (box(qx - 34, qy - 34, side + 68, side + 102, 16, "base") + '<rect x="%.0f" y="%.0f" width="%d" height="%d" rx="9" fill="#fff"/>' % (qx - 16, qy - 16, side + 32, side + 32)
            + '<path transform="translate(%.0f %.0f) scale(4)" d="%s" fill="#000" shape-rendering="crispEdges"/>' % (qx, qy, dots) + say(CX, qy + side + 42, "The link you copied", 14, "bold", "ink", "middle"))
    screen = (box(SX, SY, SW, SH, 16) + '<path d="M%d %dh%d" stroke="var(--line)" stroke-opacity=".6"/>' % (SX, SY + 22, SW)
              + "".join('<rect x="%d" y="%d" width="%d" height="6" rx="3" fill="var(--line)"/>' % (x, SY + 8, w) for x, w in ((SX + 18, 12), (SX + 40, 34), (SX + 84, 26), (SX + 120, 30), (SX + SW - 104, 14), (SX + SW - 80, 14), (SX + SW - 56, 38)))
              + window(SX + 128, SY + 70, 312, 236, "", bars(SX + 146, SY + 118, 276, 9)) + '<g class="first">%s</g>' % window(mx, my, 430, 280, FIRST, mail)
              + '<path class="arrow" d="M%s %sv19l4.700-4.300l3 7l3.600-1.500l-3-6.900h6.300z" fill="var(--ink)" stroke="var(--base)" stroke-width="1.2"/><g class="second">%s</g><rect x="%d" y="%d" width="%d" height="%d" rx="16" class="shade"/>' % (CX, CY, code, SX, SY, SW, SH))
    ring = '<g transform="translate(%s %s) scale(1.1)"><g class="ring"><circle r="204" fill="var(--base)" stroke="var(--line)" stroke-width="1.2"/>%s</g></g>' % (CX, CY, "".join(page(i, "p%d" % i) for i in range(PAGE + 1)))
    two = WORDS["where"]["ring"].split(" + ")
    rising = "".join('<clipPath id="c%s"><path d="%s" transform="rotate(%d)"/></clipPath><g clip-path="url(#c%s)" class="down"><rect x="%s" y="%s" width="%s" height="%s" fill="var(--held)" class="rise"/></g>' % ((b, SHAPE[b], SHEET.turn, b) + area(b))
                     + say(middle(b)[0], middle(b)[1] + 7, b, 21, "mono", "on", "middle", "full") for b in two)
    says, y = "", 176
    for cls, rows in (("hold", (["Press", "[%s]" % two[0], "+", "[%s]" % two[1], "together"], ["and keep them down"])), ("spin", (["Turn the wheel"], ["for another page"])), ("move", (["Roll the ball"], ["towards something"])), ("done", (["Let go"],))):
        for parts in rows:
            says += line(256, y, parts, 22, "dim") + '<g class="%s">%s</g>' % (cls, line(256, y, parts, 22))
            y += 29
        y += 17
    really = "".join("--%s:%s;" % kv for kv in DARK.items() if kv[0] != "tint")          # the app is dark on a light page too
    bx, by, w, h = SHEET.body
    body = trackball(4 - bx * .94, 262 - (by + h / 2) * .94, .94, extra=rising, moves=True) + says + '<g style="%s">%s%s</g>' % (really, screen, ring)
    last = "p%d" % PAGE
    css = ("".join((
        shown("down", (DOWN, UP), (DOWN2, UP2), fade=0.05), shown("full", (OPEN - .1, UP), (OPEN2 - .1, UP2), fade=0.05),
        track("rise", "transform", (DOWN, "translateY(100%)"), (OPEN, "none"), (UP + .3, "none"), (UP + .31, "translateY(100%)"), (DOWN2, "translateY(100%)"), (OPEN2, "none"), (UP2 + .3, "none"), (UP2 + .31, "translateY(100%)"), ease="linear"),
        shown("ring", (OPEN, UP), (OPEN2, UP2)), shown("shade", (OPEN, UP), (OPEN2, UP2), most=".22"), track("p0", "opacity", (TURNS[0], 1), (TURNS[0] + .1, 0), (END, 0), (END + .1, 1)),
        *(shown("p%d" % (i + 1), (t, TURNS[i + 1]), fade=.1) for i, t in enumerate(TURNS[:-1])), track(last, "opacity", (TURNS[-1], 0), (TURNS[-1] + .1, 1), (END, 1), (END + .1, 0)),
        shown("p0-lit", (ROLL, UP + .3)), shown(last + "-lit", (ROLL2, UP2 + .3)),
        track("lean", "transform", *[s for r, u in ((ROLL, UP), (ROLL2, UP2)) for s in ((r - .1, "none"), (r + .15, "translate(7px)"), (u + .3, "translate(7px)"), (u + .4, "none"))]),
        track("roll", "transform", (ROLL - .25, "none"), (ROLL + .3, "translate(44px)"), (ROLL2 - .25, "translate(44px)"), (ROLL2 + .3, "translate(88px)")),
        track("turn", "transform", (TURNS[0] - .3, "none"), *[s for i, t in enumerate(TURNS) for s in ((t + .08, "rotate(%.2fdeg)" % (360 / 66 * 13 * (i + 1))), (t + .25, "rotate(%.2fdeg)" % (360 / 66 * 13 * (i + 1))))]),      # whole marks, so the next round starts the same
        track("arrow", "opacity", *[s for o, u in ((OPEN, UP), (OPEN2, UP2)) for s in ((o, 1), (o + .1, 0), (u, 0), (u + .12, 1))]), shown("first", (UP + .2, END), fade=.18), shown("second", (UP2 + .2, END), fade=.18),
        shown("hold", (DOWN, UP), (DOWN2, UP2)), shown("spin", (TURNS[0] - .4, ROLL2 - .3)), shown("move", (ROLL - .3, UP), (ROLL2 - .3, UP2)), shown("done", (UP, UP + 1.3), (UP2, UP2 + 1.3))))
        + ".rise{transform-box:fill-box}.shade{fill:#000;opacity:.22}.first,.second,.arrow,.spin,.done,%s,.%s-lit{opacity:0}" % (",".join(".p%d" % i for i in range(1, PAGE + 1)), last)         # what is there when nothing moves: the ring, open, with a place picked
        + "".join(".p%d-lit{opacity:0}" % i for i in range(1, PAGE)) + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    svg("ring", 1200, 524, "Press %s and %s on the trackball together and keep them down: a ring opens round the pointer. Roll the ball towards a place on it and let go, and %s opens. Turn the wheel for another page, where the link you copied turns into a code for the phone's camera." % (*two, FIRST), css, body)

# ---- the buttons that follow the app in front ----
def modes():
    out, wide, tall, k = "", 300, 0, .43
    bx, by, w, h = SHEET.body
    follows = WORDS["follows"]
    for i, m in enumerate(SHEET.modes):
        x, colour = 4 + wide * i, "m%d" % m["n"]
        out += say(x, 34, m["name"], 34, "title", colour) + trackball(x - bx * k, 58 - by * k, k, {b: colour for b in follows}, names=False)
        for b in follows:                                   # beside its button
            y = 58 + (middle(b)[1] - by) * k
            out += line(x + w * k + 20, y - 4, ["[%s]" % b], 15) + say(x + w * k + 20, y + 22, m["buttons"][b]["tap"], 19, "bold")
        rows, y, apps = [""], 58 + h * k + 32, m["apps"] or ["every other app"]
        for j, n in enumerate(apps):
            more = "%s, %s" % (rows[-1], n) if rows[-1] else n
            if width(more + ("" if len(rows) < 3 else " and 99 more"), 14.5) > wide - 34:
                if len(rows) == 3:
                    rows[-1] += " and %d more" % (len(apps) - j)
                    break
                rows[-1] += ","
                rows.append("")
                more = n
            rows[-1] = more
        for r in rows:
            out += say(x, y, r, 14.5, "text", "dim")
            y += 20
        tall = max(tall, y)
    svg("modes", 1200, round(tall), "; ".join("%s: %s" % (m["name"], ", ".join("%s is %s" % (b, m["buttons"][b]["tap"]) for b in follows)) for m in SHEET.modes), "", out)

# ---- how the parts hang together ----
def parts():
    file = lambda x, y, name, about="", w=196: box(x, y, w, 66 if about else 44, 9, "key") + say(x + 14, y + 27.5, name, 15, "mono") + (say(x + 14, y + 49, about, 14, "text", "dim") if about else "")
    def arrow(x1, y1, x2, y2, words="", bend=None, ink="line"):
        d = "M%s %s" % (x1, y1) + ("L%s %s" % (x2, y2) if bend is None else "H%sV%sH%s" % (bend, y2, x2))
        turn = 90 * (1 if y2 > y1 else -1) if x1 == x2 else 0 if x2 > x1 else 180
        return ('<path d="%s" fill="none" stroke="var(--%s)" stroke-width="2.2" stroke-linejoin="round"/><path d="M-9 -5.5L0 0L-9 5.5" transform="translate(%s %s) rotate(%d)" fill="none" stroke="var(--%s)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>' % (d, ink, x2, y2, turn, ink)
                + (say((x1 + x2) / 2, y1 - 10, words, 14, "mono", "dim", "middle") if words else ""))
    rows, k = (92, 246, 430), .5
    bx, by, w, h = SHEET.body
    left = 1196 - w * k                                     # of the trackball
    out = file(4, rows[1] - 33, "settings.toml", "yours to change", 160) + arrow(166, rows[1], 206, rows[1]) + file(212, rows[1] - 33, "lib/build.py", "checks it first", 150)
    for y, n in zip(rows, ("nape-layers.json", "app.json", "sheet.json")): out += arrow(364, rows[1], 424, y, bend=394) + file(430, y - 22, "made/" + n, w=214)
    out += (arrow(646, rows[0], left - 6, rows[0], "napectl") + arrow(646, rows[1], 766, rows[1]) + arrow(646, rows[2], 766, rows[2], "lib/sheet.py") + trackball(left - bx * k, 24 - by * k, k, names=False)
            + box(772, rows[1] - 44, 180, 88, 14) + say(790, rows[1] - 9, "Nape.app", 19, "bold") + say(790, rows[1] + 13, "ring, switcher, menu,", 14, "text", "dim") + say(790, rows[1] + 31, "live view, practice", 14, "text", "dim"))
    for i, m in enumerate(SHEET.modes):                     # a card for each mode
        x = 772 + 46 * i
        out += box(x, rows[2] - 24, 42, 48, 7, "base") + '<rect x="%s" y="%s" width="16" height="5" rx="2.5" fill="var(--m%d)"/>' % (x + 7, rows[2] - 15, m["n"]) + "".join('<rect x="%s" y="%s" width="12" height="17" rx="3" fill="var(--key)"/>' % (x + 7 + 15 * j, rows[2] - 3) for j in range(2))
    right, below, middle_ = left - 6, 24 + h * k, left + w * k / 2
    out += (arrow(right, rows[1] - 20, 958, rows[1] - 20, ink="held") + say((958 + right) / 2, rows[1] - 30, "keys of its own", 14, "text", "dim", "middle")
            + arrow(958, rows[1] + 20, right, rows[1] + 20, ink="held") + say((958 + right) / 2, rows[1] + 43, "the mode for the", 14, "text", "dim", "middle") + say((958 + right) / 2, rows[1] + 61, "app in front", 14, "text", "dim", "middle")
            + arrow(middle_, below + 6, middle_, rows[2] - 44, ink="held") + say(middle_ - 12, (below + rows[2] - 32) / 2, "shortcuts", 14, "text", "dim", "end")
            + box(left, rows[2] - 38, w * k, 76, 14) + say(middle_, rows[2] - 5, "the app", 15.5, "bold", at="middle") + say(middle_, rows[2] + 15, "in front", 15.5, "bold", at="middle")
            + arrow(862, rows[2] - 32, 862, rows[1] + 50) + say(874, (rows[1] + rows[2]) / 2 + 12, "shown on " + WORDS["where"]["sheet"], 14, "text", "dim") + say(772, rows[2] + 48, "a card for each mode, and the PDF", 14, "text", "dim")
            + say(4, rows[1] + 58, "by hand, from the menu, or", 14, "text", "dim") + say(4, rows[1] + 77, "with nape use, open and speed", 14, "text", "dim"))
    svg("parts", 1200, 492, "lib/build.py checks settings.toml and makes three files of it. napectl writes made/nape-layers.json to the trackball. Nape.app reads made/app.json. lib/sheet.py draws made/sheet.json as a card for each mode and as a PDF. "
        "The trackball sends shortcuts to the app in front, and keys of its own to Nape.app, which tells the trackball the mode for the app in front.", "", out)

# ---- drawn by the programs themselves, in a home of their own ----
def painted():
    with tempfile.TemporaryDirectory(prefix="nape-pictures-") as tmp:
        os.makedirs(tmp + "/made")
        for name in ("Desktop", "Downloads", "Documents", "Pictures", "Movies", "Music"): os.mkdir(os.path.join(tmp, name))
        os.symlink(HERE + "/fonts", tmp + "/fonts")
        shutil.copyfile(HERE + "/settings.default.toml", tmp + "/settings.toml")
        build.write(tmp + "/made", LAYOUT, APP, WORDS)
        def run(*words):
            r = subprocess.run(words, env=dict(os.environ, NAPE_DIR=tmp, CFFIXED_USER_HOME=tmp), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", timeout=120)
            if r.returncode: sys.exit("%s: %s" % (os.path.basename(words[0]), r.stdout.strip()))
        for name, theme in (("dark", DARK), ("light", LIGHT)):
            with open(tmp + "/sheet.html", "w", encoding="utf-8") as f: f.write(sheet.doc(theme, SHEET.card(SHEET.modes[0]), "transparent", SHEET.columns()))
            run(HERE + "/build/paint", tmp + "/sheet.html", "%s/sheet-%s.png" % (OUT, name), "1400", "1400", "2")
        run(HERE + "/build/Nape.app/Contents/MacOS/Nape", "--draw", tmp + "/panels", "-AppleIconAppearanceTintColor", "Automatic")      # folders in Apple's own colour
        for p, name in PANELS.items(): shutil.copyfile("%s/panels/%s.png" % (tmp, p), "%s/%s.png" % (OUT, name))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    moving(); modes(); parts()
    if "--svg" not in sys.argv: painted()
    print("drawn: " + " ".join(sorted(os.listdir(OUT))))
