"""Tests for look.py as Plugin Creator uses it: the storyboard sample draws, loads nothing, and refuses a broken storyboard."""
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from html import unescape
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
SKILL = Path(__file__).resolve().parents[1] / "skills" / "create-plugin"
sys.path.insert(0, str(SKILL / "scripts"))
import look  # noqa: E402

SAMPLE = SKILL / "assets" / "storyboard.example.json"


class Storyboard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name).resolve()  # on a Mac the way to a temporary folder leads through a link
        here = mock.patch.object(look, "WINDOWS", False)  # draw on Windows too
        here.start()
        self.addCleanup(here.stop)
        self.board = json.loads(SAMPLE.read_text(encoding="utf-8"))

    def draw(self, *more, agreed=("--agreed",)):
        """(exit code, what it said on the error line, the page or ""). The page is read beside the storyboard, under the number it said."""
        src = self.d / "storyboard.json"
        src.write_text(json.dumps(self.board), encoding="utf-8")
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = look.main([str(src), *agreed, *more])
        self.assertEqual(src.read_text(encoding="utf-8"), json.dumps(self.board))  # the storyboard stays as it was
        return code, err.getvalue(), (self.d / f"storyboard-{out.getvalue()[5:-1]}.html").read_text(encoding="utf-8") if out.getvalue() else ""

    def test_the_sample_draws_every_step_with_one_missing(self):
        code, err, html = self.draw()
        self.assertEqual((code, err), (0, ""))
        for bad in ("http:", "https:", "@import", "url(", "<script", "<link", "<img", 'src="'):
            self.assertNotIn(bad, html.lower())
        text = unescape(re.sub(r"<[^>]+>", " ", html))
        chain = re.search(r'<figure class="ml-chain".*?</figure>', html, re.S)[0]  # the table under it names the steps too
        self.assertEqual([unescape(re.sub(r"<[^>]+>", "", t)) for t in re.findall(r"<li[^>]*><span>(.*?)</span><small>", chain)],
                         [link["t"] for link in self.board["chain"]["links"]])
        self.assertEqual(html.count("class=miss"), 1)
        self.assertIn("A fictional example.", text)

    def test_a_page_lies_beside_the_storyboard_and_a_fault_leaves_none(self):
        first, again = self.draw()[2], self.draw()[2]
        self.assertTrue(first == again and first.endswith("</html>\n"))
        there = ["storyboard-1.html", "storyboard-2.html", "storyboard.json"]
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), there)
        self.board["title"] = " "
        code, err, html = self.draw()  # a storyboard with a fault in it gives no page, only the words on what is wrong
        self.assertEqual((code, html, sorted(p.name for p in self.d.iterdir())), (2, "", there))
        self.assertIn("Bad input: title is empty", err)
        code, err, html = self.draw(agreed=())  # nobody was told where the page goes, so none is made
        self.assertEqual((code, html, sorted(p.name for p in self.d.iterdir())), (2, "", there))
        self.assertIn("whoever can open the folder can open the page: look who can, tell the person, and add --agreed when they say yes", err)

    def test_a_storyboard_that_cannot_be_right_is_refused(self):
        def two_missing(b): b["chain"]["links"][0]["missing"] = True
        def one_step(b): b["chain"]["links"] = b["chain"]["links"][:1]
        def eight_steps(b): b["chain"]["links"] = [{"t": str(i)} for i in range(8)]
        def no_title(b): b["title"] = " "
        def short_row(b): b["sections"][0]["table"]["rows"][0].pop()
        def unsure(b): b["sure"] = {"level": "fairly"}
        def misspelt(b): b["sectoins"] = b.pop("sections")  # without this the page would come out short and nobody would know
        for change in (two_missing, one_step, eight_steps, no_title, short_row, unsure, misspelt):
            with self.subTest(change.__name__):
                self.board = json.loads(SAMPLE.read_text(encoding="utf-8"))
                change(self.board)
                code, err, html = self.draw()
                self.assertEqual((code, html), (2, ""))
                self.assertTrue(err.startswith("Bad input: "))
                self.assertNotIn("Traceback", err)

    def test_words_stay_words(self):
        self.board["title"] = "Check <script>alert(1)</script> & more"
        _, _, html = self.draw()
        self.assertNotIn("<script", html)
        self.assertIn("Check &lt;script&gt;alert(1)&lt;/script&gt; &amp; more", html)

    def test_their_colours_win_or_are_refused(self):
        css = self.d / "their.css"
        css.write_text(":root{--ink:#101010}", encoding="utf-8")
        code, _, html = self.draw("--tokens", str(css))
        self.assertEqual(code, 0)
        self.assertIn(":root{--ink:#101010;}", html)
        self.assertNotIn("<svg", html)  # their page carries no second brand
        css.write_text("@import 'x.css';", encoding="utf-8")
        self.assertEqual(self.draw("--tokens", str(css))[0], 2)


if __name__ == "__main__":
    unittest.main()
