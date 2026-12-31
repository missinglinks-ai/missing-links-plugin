"""Tests for the look of the page: the band, the chain with its one missing link, and the person's own colours."""
import copy
import json
import re
import tempfile
import unittest
from html import unescape
from pathlib import Path

from _util import CA, FP, LA, run

import arc_render as ar
import look
import series_build

DAY = ":root{--bg:#ffffff;--ink:#101418}"
NIGHT = "@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--ink:#e6edf3}}"


class Look(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.d, cls.docs = Path(tmp.name), {}
        for name, at, more in (("person", LA, ("--fx", LA / "fx.example.json")), ("company", CA, ())):
            out = cls.d / f"{name}.json"
            code, _, err = run("series_build.py", "--rows", at / f"{name}.rows.example.jsonl", "--meta", at / f"{name}.meta.example.json", "--out", out, *more)
            assert code == 0, err
            cls.docs[name] = json.loads(out.read_text(encoding="utf-8"))

    def example(self, name="person", **more):
        return dict(copy.deepcopy(self.docs[name]), **more)

    def settled(self, **more):
        """The made-up person with nothing left to settle today, and no paper missing unless `more` says so."""
        d = self.example(**{"gaps": [], **more})
        d["confidence"]["today"].update(stale=[], moves_most=None)
        for c in d["series"][-1]["lines"].values():
            c["stale"] = False
        return d

    def chain(self, d):
        """The links of the chain as [name, what it says], the names of the missing ones, and the sentence below."""
        drawn = re.search(r'<figure class="ml-chain".*?</figure>', ar.build(d, ""), re.S)
        if not drawn:
            return [], [], ""
        plain = lambda x: unescape(re.sub(r"<[^>]+>", "", x)).replace("\u2060", "")  # noqa: E731
        links = [(dress, plain(name), plain(says)) for dress, name, says in re.findall(r"<li([^>]*)><span>(.*?)</span><small>(.*?)</small>", drawn[0])]
        say = re.search(r"<figcaption>(.*?)</figcaption>", drawn[0])
        return [[n, s] for _, n, s in links], [n for dress, n, _ in links if "miss" in dress], plain(say[1]) if say else ""

    def test_the_chain_names_the_line_that_moves_today_most(self):
        links, missing, say = self.chain(self.example())
        self.assertEqual(links, [["Cash", "1.00, confirmed"], ["Home", "1.50, confirmed, read 153 days ago"], ["Mortgage", "-0.30, confirmed"],
                                 ["Funds", "1.40, confirmed"], ["Own business", "0.50, confirmed"]])
        self.assertEqual((missing, say), (["Home"], "To settle it: a dated balance for Home from the last 45 days."))

    def test_once_today_is_settled_the_chain_ends_in_the_first_paper_asked_for(self):
        links, missing, say = self.chain(self.example("company"))
        self.assertEqual((len(links), links[-1], missing), (4, ["Cash in 2021", "not on paper yet"], ["Cash in 2021"]))
        self.assertEqual(say, "To settle it: the year-end statement for Cash, 2021.")
        links, missing, say = self.chain(self.settled())
        self.assertEqual((len(links), missing, say), (5, [], ""))  # nothing is missing: the chain is whole

    def test_a_line_with_no_figure_is_the_missing_link(self):
        """The paper that is asked for is one of today: the list names the first year without a figure, and a valuation of 2019 settles 2019."""
        d = self.settled(gaps=[{"tier": 0, "line": "home", "year": 2019, "effect": "Not known:", "what": "Home: no figure for 2019 to 2025", "handover": "", "changes": "",
                                "document": series_build.default_document("home", "Home", False) + ", 2019; or the year it was opened or closed (register.py line --key home --opened YEAR)"}])
        d["confidence"]["today"]["moves_most"] = {"line": "home"}
        d["series"][-1]["lines"]["home"].update(grade="open", mid=0, low=0, high=0)
        links, missing, say = self.chain(d)
        self.assertEqual((links[1], missing), (["Home", "no figure"], ["Home"]))
        self.assertEqual(say, "To settle it: a dated figure for Home.")
        d["gaps"][0].update(year=d["series"][-1]["year"], document=d["gaps"][0]["document"].replace("2019", "2025"))
        self.assertEqual(self.chain(d)[2], "To settle it: a valuation for Home, 2025; or the year it was opened or closed.")

    def test_the_sentence_never_names_a_paper_that_would_not_settle_the_link(self):
        paper = {"tier": 2, "line": "home", "year": 2015, "effect": "Largest:", "what": "Home in 2015", "handover": "", "changes": "", "document": "the deed, 2015"}
        d = self.settled(gaps=[paper])
        d["confidence"]["today"]["moves_most"] = {"line": "home"}
        self.assertEqual(self.chain(d)[1:], (["Home"], "To settle it: a dated figure for Home."))  # the paper of 2015 says nothing about today
        d["gaps"][0]["tier"] = 0  # nor does it when 2015 has no figure at all and today has one
        self.assertEqual(self.chain(d)[1:], (["Home"], "To settle it: a dated figure for Home."))
        d["gaps"].append(dict(paper, year=d["series"][-1]["year"], document="the letter of the bank (statement, joint account), page 2"))
        self.assertEqual(self.chain(d)[2], "To settle it: the letter of the bank (statement, joint account), page 2.")  # what they wrote in brackets stays
        d = self.settled(gaps=[dict(paper, document="already in hand: deed (2).pdf; read the Home figure for 2015 from it and record it as confirmed with --document")])
        self.assertEqual(self.chain(d)[0][-1], ["Home in 2015", "in hand, not read yet"])
        self.assertEqual(self.chain(d)[2], "The paper is already in hand: deed (2).pdf.")
        d = self.settled(gaps=[dict(paper, document=series_build.default_document("home", "Flat (Lisbon)", False) + ", 2015")])
        d["lines"][1]["label"] = "Flat (Lisbon)"
        self.assertEqual(self.chain(d)[2], "To settle it: a valuation for Flat (Lisbon), 2015.")

    def test_a_small_figure_is_never_shown_as_nothing(self):
        d = self.settled()
        for key, mid in (("cash", 0.004), ("mortgage", -0.004), ("funds", 0)):
            d["series"][-1]["lines"][key]["mid"] = mid
        says = dict(map(tuple, self.chain(d)[0]))
        self.assertEqual([says[k].split(",")[0] for k in ("Cash", "Mortgage", "Funds")], ["under 0.01", "under 0.01 owed", "0.00"])

    def test_a_series_changed_by_hand_still_draws(self):
        for at, value in ((("confidence", "today", "stale"), "2025-13-45"), (("confidence", "today", "stale", 0), "Home"), (("confidence", "today", "stale", 0, "why"), ["old"]),
                          (("confidence", "today", "stale", 0, "line"), ["home"]), (("gaps", 0, "line"), ["home"]), (("gaps", 0, "document"), 1.5), (("lines", 2, "colour"), {}), (("lines", 2, "label"), 0)):
            d = self.example()
            *way, last = at
            inner = d
            for step in way:
                inner = inner[step]
            inner[last] = value
            with self.subTest(at):
                self.assertEqual(len(self.chain(d)[0]), 5)

    def test_many_lines_never_make_more_than_seven_links(self):
        for n in (7, 8, 12):
            for gaps in ([], self.docs["company"]["gaps"]):
                d = self.settled(gaps=[dict(g, line="k0") for g in gaps[:1]])
                d["lines"] = [{"key": f"k{i}", "label": f"Line {i}", "colour": 1 + i % 5} for i in range(n)]
                for o in d["series"]:
                    o["lines"] = {f"k{i}": dict(o["lines"]["cash"], mid=1 + i, low=1 + i, high=1 + i) for i in range(n)}
                links, missing, _ = self.chain(d)
                with self.subTest(lines=n, missing=missing):
                    self.assertEqual(len(links), 7)
                    self.assertEqual(len(missing), len(gaps[:1]))
                    named = [x for x, _ in links if x.startswith("Line") and " in " not in x]
                    self.assertEqual(["The smaller lines", f"{n - len(named)} more, in the year table"] in links, n > len(named))
                    self.assertIn(f"Line {n - 1}", named)  # the largest line is among those that are named

    def test_the_page_wears_the_look_or_their_own_colours_never_both(self):
        for name, tool in (("person", "Life Arc"), ("company", "Company Arc")):
            for css, mark, button in (("", True, True), (DAY, False, False), (DAY + NIGHT, False, True)):
                more = ()
                if css:
                    (self.d / "their.css").write_text(css, encoding="utf-8")
                    more = ("--tokens", self.d / "their.css")
                code, _, err = run("arc_render.py", self.d / f"{name}.json", self.d / "page.html", *more)
                page = (self.d / "page.html").read_text(encoding="utf-8")
                with self.subTest(name, css=css):
                    self.assertEqual(code, 0, err)
                    self.assertIn(f"<b>{tool}</b>", page)
                    self.assertEqual([x in page for x in (look.MARK, '<p class="ml-foot">', "--bg:#ffffff;--ink:#101418" if css else "--bg:#f3ecdc")],
                                     [mark, mark, True])
                    self.assertEqual('id="theme">Light / dark</button></header>' in page, button)  # no colours for the night: a page that stays light
        # On a phone the date and the switch each broke into two lines: where there is a switch, the date makes room for it.
        self.assertIn("@media (max-width:480px){.ml-band span:not(:last-child){display:none}", (LA / "arc.css").read_text(encoding="utf-8"))

    def test_every_word_is_in_plain_ink_on_a_plain_ground(self):
        """look.py checks their colours for words in ink on the page, a card or the band, and for nothing else. Here a label wore the colour
        of its line and a heading stood on a tint, where colours that pass that check could be too faint to read."""
        inks, plain = ("fg1", "fg2", "fg3", "primary"), ("bg", "surface")
        names = dict(re.findall(r"--([\w-]+):([^;]+);", (LA / "tokens.css").read_text(encoding="utf-8")))
        self.assertEqual([names[x] for x in inks + plain[1:]], ["var(--ink)", "var(--ink2)", "var(--fg2)", "var(--ink)", "var(--card)"])
        css = re.sub(r"/\*.*?\*/", "", (LA / "arc.css").read_text(encoding="utf-8"), flags=re.S)
        inks, plain = ([f"var(--{x})" for x in some] for some in (inks, plain))
        rules = [(s.strip(), dict(x.split(":", 1) for x in body.split(";") if ":" in x)) for s, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]
        swatch = re.compile(r"\.lg i[.\w-]*|\.k\d")  # a mark of colour beside a word
        for at, says in rules:
            on_the_band = at in (".btn-outline", ".kpi.hero", ".kpi.hero .k,.kpi.hero .v,.kpi.hero .d")
            with self.subTest(at):
                self.assertIn(says.get("color", inks[0]), ["var(--band-ink)", "var(--primary-foreground)"] if on_the_band and "color" in says else inks)
                self.assertTrue(says.get("background", "transparent") in ("transparent", *plain) or on_the_band or swatch.fullmatch(at), says)
        plan = json.loads((FP / "forward-plan.example.json").read_text(encoding="utf-8"))
        pages = ar.build(self.docs["person"], "", plan) + ar.build(self.docs["company"], "")
        drawn = {c for words in re.findall(r"""<text[^>]* class=["']([^"']+)""", pages) for c in words.split()}
        self.assertGreater(len(drawn), 9)
        for at, says in rules:  # in a chart the colour of a word is its fill, and a line of the ground's own colour round it keeps it readable
            if says.get("fill") and drawn & {c for one in at.split(",") for c in re.findall(r"\.([\w-]+)$", one.strip())}:
                self.assertIn(says["fill"], inks, at)
        self.assertIn((".chart text", "stroke", "var(--surface)"), [(at, "stroke", says.get("stroke")) for at, says in rules])
        paper = re.sub(r"@media screen\{(?:[^{}]*\{[^{}]*\})*\s*\}", "", css)
        self.assertNotIn("var(--primary-foreground)", paper)  # light letters: a printer leaves out the dark ground they stand on

    def test_a_colours_file_may_hold_nothing_but_colours_it_knows(self):
        for css, says in ((":root{--primary:#0a4d68}", "--band-ink"), (":root{--bg:#fff} @import 'x.css';", "only colours"), (":root{--bg:#777777;--ink:#888888}", "read")):
            (self.d / "bad.css").write_text(css, encoding="utf-8")
            code, _, err = run("arc_render.py", self.d / "person.json", self.d / "bad.html", "--tokens", self.d / "bad.css")
            with self.subTest(css):
                self.assertEqual((code, (self.d / "bad.html").exists()), (2, False))
                self.assertIn(says, err)


if __name__ == "__main__":
    unittest.main()
