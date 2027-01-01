"""README.md and docs/: every block of settings in them is accepted, the tables say what the default settings do, the commands exist
and the links lead somewhere."""
import os, re, unittest

from common import ROOT, read
import build

PAGES = ("README.md", "docs/recipes.md", "docs/trackball.md")
DEFAULT = read(ROOT + "/settings.default.toml")


def parts(text):
    """{"everyday": {'"M1"': '"click"', ...}, ...}: the settings in pieces, every value as it was written. A list can be over several lines."""
    found = {name: dict(re.findall(r'^("[^"]+"|\w+) *= *(\[(?:"[^"]*"|[^\]"])*\]|[^\n]+)', lines, re.M))
             for name, lines in re.findall(r"^\[([^\]]+)\](.*?)(?=^\[|\Z)", text, re.M | re.S)}
    if build.tomllib.loads(whole(found)) != build.tomllib.loads(text): raise AssertionError("this test can't take these settings to pieces:\n" + text)
    return found


def whole(found):
    return "\n".join("[%s]\n%s\n" % (name, "\n".join("%s = %s" % line for line in lines.items())) for name, lines in found.items())


def blocks(page):
    """Each block of settings, with the heading that it is under."""
    under = ""
    for heading, block in re.findall(r"^#+ ([^\n]+)|^```toml\n(.*?)^```", read(ROOT + "/" + page), re.M | re.S):
        if heading: under = heading
        else: yield under, block


def anchors(page):
    """What GitHub makes of the headings, to link to."""
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in re.findall(r"^#+ (.+)$", re.sub(r"^```.*?^```", "", read(page), flags=re.M | re.S), re.M)}


class Docs(unittest.TestCase):
    def test_every_block_of_settings_is_accepted(self):
        for page, least in (("README.md", 1), ("docs/recipes.md", 21)):
            count = 0
            for heading, block in blocks(page):
                count += 1
                with self.subTest("%s: %s" % (page, heading)):      # it goes into the default settings, the way a person would paste it
                    settings = parts(DEFAULT)
                    for name in re.findall(r"\[([^\]]+)\]", "".join(re.findall(r"^# instead of .*", block, re.M))):
                        gone = [part for part in settings if part == name or part.startswith(name + ".")]
                        self.assertTrue(gone, "it goes instead of [%s], and the default settings have no such part" % name)
                        for part in gone: del settings[part]
                    for name, lines in parts(block).items(): settings.setdefault(name, {}).update(lines)
                    self.assertNotEqual(settings, parts(DEFAULT), "it changes nothing")
                    build.make(whole(settings).encode())
            self.assertGreaterEqual(count, least, "most of the blocks weren't found")

    def test_the_tables_in_the_readme_say_what_the_default_settings_do(self):
        words = build.make(DEFAULT.encode())[2]
        first, second = (next(m for m in words["modes"] if m["n"] == n) for n in (1, words["held"]))
        want = [[b, v["tap"], v["hold"]] + (["", ""] if b == words["roles"]["second"] else [second["buttons"][b]["tap"], second["buttons"][b]["hold"]]) for b, v in first["buttons"].items()]
        want += [["the wheel", first["wheel"], "", second["wheel"], ""]] + [[" + ".join(p["buttons"]), p["tap"], p["hold"]] for p in words["pairs"]]
        inside = read(ROOT + "/README.md").split("<details>")[1].split("</details>")[0]
        rows = [[cell.strip(" *") for cell in row.split("|")] for row in re.findall(r"^\|(.*)\|$", inside, re.M)]
        self.assertEqual(sorted(row for row in rows if re.match(r"0|M|the wheel", row[0])), sorted(want))

    def test_every_command_exists(self):
        known = set(re.findall(r"^  nape ([a-z]+)", read(ROOT + "/bin/nape").split('"""')[1], re.M))
        for page in PAGES:
            named = set(re.findall(r"(?:`|^)nape ([a-z]+)", read(ROOT + "/" + page), re.M))
            self.assertEqual(named - known, set(), page)
            self.assertTrue(named, page)

    def test_the_links_lead_somewhere(self):
        for page in PAGES:
            text = read(ROOT + "/" + page)
            for link in re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|srcset|href)="([^"]+)"', text):
                if "://" in link: continue
                with self.subTest("%s: %s" % (page, link)):
                    file, _, anchor = link.partition("#")
                    target = os.path.normpath(os.path.join(ROOT, os.path.dirname(page), file)) if file else ROOT + "/" + page
                    self.assertTrue(os.path.exists(target), "there is no such file")
                    if anchor: self.assertIn(anchor, anchors(target))

    def test_every_picture_has_words_for_those_who_cannot_see_it(self):
        for page in PAGES:
            for tag in re.findall(r"<img [^>]*>", read(ROOT + "/" + page)): self.assertRegex(tag, r'alt="[^"]{40,}"')


if __name__ == "__main__": unittest.main()
