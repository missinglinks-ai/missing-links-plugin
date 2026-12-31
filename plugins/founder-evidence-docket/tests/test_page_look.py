"""The look of the docket page: the band, the chain with its one missing link, and the person's own colours. Every name
and paper here is made up (fictional)."""
import contextlib
import io
import json
import re
import subprocess
import sys
import unittest
from html import unescape
from unittest import mock

from _paths import EXAMPLE, MD
from test_page_hearing_ledger_rules import Tmp, base

sys.path.insert(0, str(MD))
import build_docket as bd  # noqa: E402
import look  # noqa: E402

DAY = ":root{--bg:#ffffff;--ink:#101418}"
NIGHT = "@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--ink:#e6edf3}}"


class PageLook(Tmp):
    def docket(self, **more):
        """Two papers that are here, and one line that only a person said."""
        said = {"id": "E1", "date": "2033-04-03", "who": "A", "what": "the keys were handed over", "basis": "user-stated", "grade": "inferred"}
        return dict(base(), chronology=[said], **more)

    def chain(self, d, *extra):
        """The links of the chain as [name, what it says], and the names of the missing ones."""
        r, page = self.build(d, *extra)
        self.assertEqual(r.returncode, 0, r.stderr)
        drawn = re.search(r'<figure class="ml-chain".*?</figure>', page, re.S)
        found = re.findall(r"<li([^>]*)><span>(.*?)</span><small>(.*?)</small>", drawn[0]) if drawn else []
        return [[unescape(n), unescape(s)] for _, n, s in found], [unescape(n) for dress, n, _ in found if "miss" in dress]

    def test_the_chain_ends_in_the_paper_that_would_move_it_most(self):
        d = self.docket(gaps=[{"item": "An old photo", "priority": "now"}, {"item": "The receipt for the keys", "moves": ["E1"], "priority": "later"}])
        links, missing = self.chain(d)
        self.assertEqual(links, [["Papers", "2 listed"], ["Dates and decisions", "1 listed, 0% confirmed"],
                                 ["The receipt for the keys", "missing: it would settle the most"]])
        self.assertEqual(missing, ["The receipt for the keys"])
        self.assertIn("The one paper that would move it most: <b>The receipt for the keys</b>", self.build(d)[1])

    def test_when_no_paper_would_move_a_line_the_first_one_not_here_is_missing(self):
        links, missing = self.chain(self.docket(gaps=[{"item": "A letter that has come in", "priority": "now", "grade": "confirmed"}, {"item": "An old photo"}]))
        self.assertEqual((links[-1], missing), (["An old photo", "still missing"], ["An old photo"]))
        links, missing = self.chain(self.docket())
        self.assertEqual((len(links), missing), (2, []))  # nothing is asked for: the chain is whole
        self.assertEqual(self.chain(dict(base(), documents=[], gaps=[{"item": "An old photo"}])), ([], []))  # one link is no chain
        settled = self.docket(gaps=[{"item": "An old photo", "closed_by": ["D1"], "closed_on": "2033-05-02"}])
        settled["documents"][0]["read_on"] = "2033-05-02"
        links, missing = self.chain(settled)
        self.assertEqual((len(links), missing), (2, []))  # it came in and was read: the chain is whole again

    def test_a_cited_paper_that_is_not_here_goes_by_its_title(self):
        for part, paper, says in (("documents", {"id": "D3", "title": "The deed of 1998", "file": "gone.pdf"}, "The deed of 1998"),
                                  ("documents", {"id": "D3", "title": "The deed of 1998"}, "The deed of 1998"),
                                  ("documents", {"id": "D3", "file": "gone.pdf"}, "gone.pdf"),
                                  ("voice", {"id": "V1", "summary": "Says who has the keys", "file": "gone.opus"}, "Voice note: Says who has the keys")):
            d = self.docket()
            d[part].append(dict(paper, basis="record"))
            d["chronology"][0].update(evidence=[paper["id"]], basis="record")
            links, missing = self.chain(d)
            with self.subTest(paper):
                self.assertEqual((links[-1], missing), ([says, "missing: it would settle the most"], [says]))

    def test_a_file_named_like_a_number_never_takes_a_papers_place(self):
        conf = {"lines": 2, "weight_by_grade": {"confirmed": 0.5}, "moves_most": "D3"}
        papers = [{"id": "D3", "title": "The deed of 1998"}, {"id": "D4", "title": "A photo", "file": "D3"}]
        for order in (papers, papers[::-1]):
            self.assertIn("<span>The deed of 1998</span>", bd.rests_on({"documents": order}, conf, []))

    def test_what_is_withheld_on_the_page_is_withheld_in_the_chain_too(self):
        d = self.docket(gaps=[{"item": "The receipt, call 555 010 " + "9876", "moves": ["E1"]}])
        self.assertIn("withheld", self.chain(d)[1][0])
        self.assertNotIn("9876", self.build(d)[1])
        # what the detection engine masked, text by text (see prime_engine), stays masked in the chain
        conf = {"lines": 2, "weight_by_grade": {"confirmed": 0.5}, "moves_most": "V1"}
        d = {"documents": [{"id": "D1", "title": "A deed"}], "voice": [{"id": "V1", "summary": "Ask Ann for the keys"}]}
        masks = {"Ask Ann for the keys": "Ask [name 1] for the keys", "A deed": "A [kind] deed"}
        with mock.patch.object(bd, "_masked", lambda text: masks.get(text, text)):
            for item, says in (("V1", "Voice note: Ask [name 1] for the keys"), ("D1", "A [kind] deed")):
                self.assertIn(f"<span>{says}</span>", bd.rests_on(d, dict(conf, moves_most=item), []))

    def test_the_page_wears_the_look_or_their_own_colours_never_both(self):
        for css in ("", DAY, DAY + NIGHT):
            (self.root / "their.css").write_text(css, encoding="utf-8")
            r, page = self.build(self.docket(), *(("--tokens", str(self.root / "their.css")) if css else ()))
            with self.subTest(css=css):
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("<b>Affairs in Order</b><span>4 May 2033</span>", page)
                self.assertEqual([x in page for x in (look.MARK, '<p class="ml-foot">', "--bg:#ffffff;--ink:#101418")], [not css, not css, bool(css)])
                self.assertEqual("prefers-color-scheme:dark" in page, css != DAY)  # no colours for the night: a page that stays light

    def test_every_word_is_in_plain_ink_on_a_plain_ground(self):
        """look.py checks their colours for words in ink on the page or a card, and for nothing else. The boxes here stood on tints, where
        colours that pass that check could be too faint to read."""
        may = {"color": ("var(--ink)", "var(--ink2)", "inherit"), "background": ("var(--bg)", "var(--card)", "none")}
        for at, body in re.findall(r"([^{}]+)\{([^{}]*)\}", bd.CSS):
            for what, value in re.findall(r"(?:^|;)(color|background):([^;]+)", body):
                self.assertIn(value, may[what], at.strip())

    def test_a_colours_file_may_hold_nothing_but_colours_and_an_earlier_page_stays(self):
        _, before = self.build(self.docket())
        for css, says in (("@import 'x.css';", "only colours"), (":root{--bg:url(x.png)}", "may only set"), (":root{--bg:#777777;--ink:#888888}", "read")):
            (self.root / "bad.css").write_text(css, encoding="utf-8")
            r, page = self.build(self.docket(), "--tokens", str(self.root / "bad.css"))
            with self.subTest(css):
                self.assertEqual((r.returncode, page), (2, before))
                self.assertIn(says, r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_the_page_never_goes_into_their_colours_file(self):
        css = self.root / "their.css"
        css.write_text(DAY, encoding="utf-8")
        (self.root / "d.json").write_text(json.dumps(self.docket()), encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(bd.main([str(self.root / "d.json"), str(self.root / "." / "their.css"), "--today", "2033-05-04", "--tokens", str(css)]), 2)
        self.assertIn("give the page another name", err.getvalue())
        self.assertEqual(css.read_text(encoding="utf-8"), DAY)

    def test_the_one_command_build_takes_their_colours_too(self):
        css, out = self.root / "their.css", self.root / "docket"

        def make(day, colours):
            css.write_text(colours, encoding="utf-8")
            return subprocess.run([sys.executable, "-B", str(MD / "make_docket.py"), str(self.root / "case"), str(EXAMPLE), str(out), "--date-order", "dmy",
                                   "--today", day, "--tokens", str(css)], capture_output=True, text=True)
        r = make("2033-05-04", DAY)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("--bg:#ffffff;--ink:#101418", (out / "docket-2033-05-04.html").read_text(encoding="utf-8"))
        before = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
        r = make("2033-05-05", DAY + ".x{display:none}")
        self.assertEqual(r.returncode, 2)
        self.assertIn("only colours", r.stderr)
        self.assertEqual({p: p.read_bytes() for p in out.rglob("*") if p.is_file()}, before)  # the page of the day before is where it was

    def test_on_a_phone_every_cell_carries_its_heading(self):
        page = self.build(json.loads(EXAMPLE.read_text(encoding="utf-8")))[1]
        for table in re.findall(r'<table class="ml-cards">.*?</table>', page, re.S):
            heads = [unescape(h) for h in re.findall(r"<th>(.*?)</th>", table)]
            for row in re.findall(r"<tr>(.*?)</tr>", table.split("<tbody>")[1], re.S):
                self.assertEqual([unescape(k) for k in re.findall(r'<td class="\w*" data-k="(.*?)">', row)], heads)
        self.assertGreater(page.count('<table class="ml-cards">'), 10)
        self.assertIn("<div>2</div>", bd.table(["One"], [["1", "2"]]))  # a cell more than there are headings is shown all the same


if __name__ == "__main__":
    unittest.main()
