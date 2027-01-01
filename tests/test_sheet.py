"""lib/sheet.py: the cheat sheet, on the screen and on paper. Four of them are really drawn, and a script in the page looks at every word."""
import json, os, re, shutil, tempfile, unittest
from pathlib import Path

from common import SHARED, paint, read, write
from test_settings import DEFAULT, full, settings
import build, sheet

KEYS = ["%s+%s" % (mod, c) for mod in ("cmd", "ctrl", "opt") for c in "abcdefghijklmnopqrstuvwxyz0123456789"]
# Goes to the end of the page, so it looks when everything has been made to fit. What it complains about ends the drawing.
LOOK = """<script>addEventListener('load', () => document.fonts.ready.then(() => {
  const wrong = [];
  for (const x of document.querySelectorAll('.t, .at, .wheel'))
    if (x.scrollHeight > x.clientHeight + 1 || x.scrollWidth > x.clientWidth + 1) wrong.push('cut off: ' + x.textContent);
  for (const page of document.querySelectorAll('.in, .card')) {
    const edge = page.getBoundingClientRect(), lines = [], texts = document.createTreeWalker(page, NodeFilter.SHOW_TEXT);
    while (texts.nextNode()) for (const line of seen(texts.currentNode, page)) {
      if (line.left < edge.left - 1 || line.right > edge.right + 1 || line.top < edge.top || line.bottom > edge.bottom) wrong.push('off the page: ' + line.words);
      for (const o of lines) if (Math.min(line.right, o.right) - Math.max(line.left, o.left) > 1 && Math.min(line.bottom, o.bottom) - Math.max(line.top, o.top) > 1)
        wrong.push('on top of each other: ' + o.words + ', ' + line.words);
      lines.push(line) } }
  if (wrong.length) window.complaint = wrong.slice(0, 5).join('; ');

  function seen(text, page) {                               // where its lines are, without what three dots stand for
    const range = document.createRange(), words = text.data.trim(), lines = [];
    range.selectNodeContents(text);
    if (words) for (const line of range.getClientRects()) {
      if (line.height < 7) wrong.push('too small: ' + words);
      let { left, right, top, bottom } = line;
      for (let x = text.parentElement; x != page; x = x.parentElement) if (getComputedStyle(x).overflowX == 'hidden') {
        const box = x.getBoundingClientRect();
        [left, right, top, bottom] = [Math.max(left, box.left), Math.min(right, box.right), Math.max(top, box.top), Math.min(bottom, box.bottom)] }
      const air = line.height / 5;                          // above and below the letters
      if (right - left > 1 && bottom - top > 2 * air) lines.push({ words, left, right, top: top + air, bottom: bottom - air }) }
    return lines }
}))</script>"""


def lies(side): return '[trackball]\nside = "%s"\n' % side


def ring(pages, name="Place"):
    """That many pages of the ring, with something in every direction. The name of a page has 20 letters at most."""
    return "".join('[ring."%s %d"]\n' % (name[:16], 100 + p) + "".join('"%s" = "%s %d: open App %d"\n' % (way, name, 8 * p + i, 8 * p + i) for i, way in enumerate(build.WAYS)) for p in range(pages))


def most(name, second=True):
    """Settings with something everywhere it can be, and with this name everywhere it can be."""
    what = lambda n: "%s %d: %s" % (name, n, "ball shortcuts" if n == 1 else KEYS[n])
    text = full(what, second).replace('"M1" = "click"', '"M1" = "click"\nwheel = ["%s", "%s"]' % (what(90), what(91)))
    text = text.replace("[second_set]", '[second_set]\nwheel = ["%s", "%s"]' % (what(92), what(93)))
    for mode in "ABC": text = text.replace("[mode.%s]" % mode, '[mode."Presentation %s"]\napps = [%s]' % (mode, ", ".join('"App %s%d with a long name"' % (mode, i) for i in range(9))))
    return text + ring(7, name)


class Made(unittest.TestCase):
    """A folder made/ for each test, and next to it a script to draw with."""
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="sheet-", dir=SHARED)
        self.addCleanup(shutil.rmtree, self.dir)
        self.made, self.paint = self.dir + "/made", self.dir + "/paint"
        os.mkdir(self.made)

    def painter(self, does):
        """$1 is the web page, $2 the file that is wanted."""
        write(self.paint, "#!/bin/sh\n%s\n" % does)
        os.chmod(self.paint, 0o755)

    def draw(self, text):
        build.write(self.made, *build.make(text.encode()))
        return sheet.draw(self.made, self.paint)

    def files(self): return {f.name: f.read_bytes() for f in Path(self.made).iterdir()}


class Drawn(Made):
    def looks_right(self, text, pages, cards):
        write(self.dir + "/look.html", LOOK)
        self.painter("cat '%s/look.html' >> \"$1\" && exec '%s' \"$@\"" % (self.dir, paint()))
        self.assertEqual(self.draw(text), "")
        files = self.files()
        for theme in ("dark", "light"): self.assertIn(b"/Count %d" % pages, files["cheat-sheet-%s.pdf" % theme])
        _, _, w, h = sheet.LIES[json.loads(files["sheet.json"])["side"]][1]
        places = json.loads(files["cards.json"])
        self.assertEqual("".join(sorted(places)), cards)
        for mode, (left, top, width, height) in places.items():     # in parts of the card
            size = [float(n) for n in re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", files["card-%s.pdf" % mode]).groups()]
            self.assertTrue(0 < left < left + width < 1 and 0 < top < top + height < 1, places)
            self.assertAlmostEqual(width * size[0] / (height * size[1]) / (w / h), 1, 1, "that isn't the shape of the trackball")

    def test_the_default_settings(self): self.looks_right(DEFAULT, 3, "1234")
    def test_a_click_and_nothing_else(self): self.looks_right(settings() + lies("left"), 2, "1")
    def test_everything_there_can_be_with_long_names(self): self.looks_right(most("Donaudampfschifffahrtsgesellschaften") + lies("right"), 4, "1234")
    def test_everything_there_can_be_in_the_widest_letters(self): self.looks_right(most("W" * 36, second=False) + lies("top"), 4, "1234")


class Pretended(Made):
    """When it draws and what it leaves behind, with a script that only says it has drawn."""
    def setUp(self):
        super().setUp()
        self.painter('echo "${2##*/}" >> "%s/drawn"; echo drawn > "$2"; echo "[0, 0, 1, 1]"' % self.dir)

    def test_it_draws_only_when_something_changed(self):
        for text, drawn in ((DEFAULT, 6), (DEFAULT, 6), (settings(), 6 + 3)):
            self.assertEqual(self.draw(text), "")
            self.assertEqual(len(read(self.dir + "/drawn").splitlines()), drawn)
            self.assertTrue(sheet.current(self.made))

    def test_a_mode_that_is_gone_takes_its_card_along(self):
        for text, modes in ((DEFAULT, "1234"), (settings(), "1")):
            self.assertEqual(self.draw(text), "")
            self.assertEqual(sorted(name for name in self.files() if name.startswith("card-")), ["card-%s.pdf" % n for n in modes])
            self.assertEqual(json.loads(self.files()["cards.json"]), {n: [0, 0, 1, 1] for n in modes})

    def test_when_it_fails_everything_stays_as_it_was(self):
        self.assertEqual(self.draw(DEFAULT), "")
        before = self.files()
        self.painter('echo new > "$2"; case "$2" in *light*) echo "paint: nothing came out" >&2; exit 1; esac')
        self.assertEqual(self.draw(settings()), "the cheat sheet can't be drawn: nothing came out")
        self.assertFalse(sheet.current(self.made))
        drawn = lambda files: {name: what for name, what in files.items() if not name.endswith(".json") or name == "cards.json"}
        self.assertEqual(drawn(self.files()), drawn(before))

    def test_without_anything_to_draw_with(self):
        self.paint = "/nowhere/paint"
        self.assertEqual(self.draw(settings()), "the cheat sheet can't be drawn. /nowhere/paint: No such file or directory")


class Words(unittest.TestCase):
    """What is written on it. Nothing is drawn for these."""
    def sheet(self, text): return sheet.Sheet(build.make(text.encode())[2])

    def test_everything_is_on_it(self):
        text, named = most("Thing"), lambda s: set(re.findall(r"Thing \d+", s))
        buttons, on_the_ring = map(named, text.split("[ring", 1))
        s = self.sheet(text)
        self.assertEqual(named(s.map_page()), buttons)
        self.assertEqual(named(s.task_page()), buttons - {"Thing 1"})       # that is what the ball's shortcuts are called, all of them together
        self.assertEqual(named("".join(s.ring_pages())), on_the_ring)

    def test_six_pages_of_the_ring_are_on_each_of_paper(self):
        for pages, paper in ((0, 0), (1, 1), (6, 1), (7, 2), (12, 2)): self.assertEqual(len(self.sheet(settings() + ring(pages)).ring_pages()), paper)

    def test_two_buttons_for_the_tabs(self):
        s = self.sheet(settings("[together]", '"01+M2" = ["copy", "switch tabs"]'))
        self.assertIn("<em>hold</em> + wheel: tabs", s.card(s.modes[0]))
        self.assertEqual([re.sub("<.*?>", "", how) for how in s.ways()["tabs"]["how"]], ["hold 01 + M2, turn the wheel"])

    def test_a_name_is_never_taken_for_html(self):
        s = self.sheet(most("a<b>&"))
        for page in s.pages() + [s.card(m) for m in s.modes]:
            self.assertIn("a&lt;b&gt;&amp;", page)
            self.assertNotIn("a<b>", page)

    def test_a_name_without_an_end_gets_one(self):
        page = self.sheet(settings('"04" = "open %s"' % ("a" * 300))).map_page()
        self.assertEqual(set(re.findall("a{9,}.?", page)), {"a" * 49 + "…"})


if __name__ == "__main__": unittest.main()
