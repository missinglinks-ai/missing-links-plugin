"""Tests for `pack_confidence.py --page`: the status page says what the check found in this plugin's own words, loads nothing, and never
looks like part of the filing pack. All content here is fictional (application numbers are labelled fictional)."""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from html import unescape
from pathlib import Path
from unittest import mock

from test_filing_status import AS_OF, ROOT, pc, receipt

sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "skills" / "patent-filing" / "scripts"))
import look  # noqa: E402

TEMPLATE = ROOT / "skills" / "patent-filing" / "assets" / "register.json"
OURS = {it["id"]: it["label"] for it in json.loads(TEMPLATE.read_text(encoding="utf-8"))["items"]}
# What a register says in words has PRIVATE in it here, and page() looks for that on every page it draws.
READY = [{"id": "claims-final", "label": "PRIVATE claims", "kind": "pack", "grade": "confirmed", "basis": "document", "checked": "2027-01-04"},
         {"id": "uk-fee-application", "label": "PRIVATE fee", "kind": "office_fact", "grade": "confirmed", "basis": "official-page",
          "source": "https://example.org/PRIVATE", "checked": "2027-01-05", "limit_days": 90}]


class StatusPage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name).resolve()  # on a Mac the way to a temporary folder leads through a link
        here = mock.patch.object(look, "WINDOWS", False)  # draw on Windows too
        here.start()
        self.addCleanup(here.stop)

    def page(self, register, *more, tokens=()):
        """(exit code, what the check says without a page, or what stopped the page, the page or "", its words)."""
        src = self.d / "register.json"
        src.write_text(json.dumps(register), encoding="utf-8")
        said, before = [], len(list(self.d.glob("*.html")))
        for page in ([], ["--page", "--agreed", *tokens]):
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                code = pc.main([str(src), "--as-of", AS_OF, *page, *more])
            said.append((code, out.getvalue(), err.getvalue()))
        (plain, answer, _), (code, at, stopped) = said
        html = (self.d / f"register-{at[5:-1]}.html").read_text(encoding="utf-8") if at else ""  # beside the register, under the number it said
        self.assertEqual((code, bool(html)), (plain if html else 2, not stopped))  # one of the two, and the page changes no exit code
        self.assertEqual(len(list(self.d.glob("*.html"))) - before, int(bool(html)))  # what stops a page leaves none
        self.assertNotIn(str(self.d), stopped)  # nor where a file lies
        self.assertNotRegex(html + stopped, "PRIVATE|FICTIONAL")  # no text of the register, and no filing number
        return code, json.loads(answer if html else stopped), html, unescape(re.sub(r"<[^>]+>", " ", html))

    def test_the_template_draws_and_names_the_first_missing_item(self):
        code, said, html, text = self.page(json.loads(TEMPLATE.read_text(encoding="utf-8")))
        self.assertEqual(code, 0)
        for bad in ("http:", "https:", "@import", "url(", "<script", "<link", "<img", 'src="'):
            self.assertNotIn(bad, html.lower())
        self.assertIn("Not ready to file yet", text)
        self.assertEqual(html.count("class=miss"), 1)
        self.assertIn(said["what_would_make_this_real"][0]["label"], text)
        self.assertIn(said["run_id"], text)
        self.assertIn("This page is no part of the filing pack.", text)
        self.assertIn("Not reviewed by an attorney, as far as this register shows.", text)
        self.assertIn("The 24-rule grade of your text is not counted here.", text)

    def test_ready_only_when_the_check_says_high(self):
        polish = dict(READY[0], id="claims-count", grade="open", required=False)
        code, said, html, text = self.page({"items": READY + [polish]}, "--min-level", "high")
        self.assertEqual((code, said["confidence"]["level"]), (0, "high"))
        self.assertIn("Every needed item in the register is confirmed.", text)
        self.assertIn("File only when that grade says ready to lodge.", text)  # the check does not read the 24-rule grade
        self.assertIn("The 24-rule grade of your text is not counted here", text)
        self.assertNotIn("submit and pay.", text)
        self.assertNotIn("class=miss", html)  # what is not needed is never the missing link
        self.assertNotIn("Next:", text)
        self.assertIn("Number of claims: missing", text)
        self.assertIn("Also in the register, not counted above", text)
        stale = [READY[0], dict(READY[1], checked="2026-09-01")]
        code, _, html, text = self.page({"items": stale}, "--min-level", "high")
        self.assertEqual(code, 3)  # the gate still holds, and the page is drawn all the same
        self.assertIn("Not ready to file yet: 1 of 2 needed items is not confirmed.", text)
        self.assertIn("Next: UK application fee.", text)
        self.assertEqual(html.count("class=miss"), 1)

    def test_an_empty_register_is_not_a_count_of_nothing(self):
        code, said, _, text = self.page({"items": []})
        self.assertEqual((code, said["confidence"]["level"]), (0, "low"))
        self.assertIn("Nothing is on the list yet.", text)
        self.assertIn("Next: a first dated paper or office fact.", text)
        self.assertNotIn("0 needed", text)
        self.assertNotIn("0 of 0", text)
        _, _, _, text = self.page({"items": [dict(READY[0], required=False)]})
        self.assertIn("Nothing that is needed is on the list yet.", text)
        self.assertIn("Claims passed the final gate: confirmed", text)
        self.assertNotIn("How sure this is", text)  # with nothing needed there is nothing to be sure of
        self.assertIn("The 24-rule grade of your text is not counted here and can hold this lower. Not reviewed by an attorney,", text)

    def test_what_moved_since_an_earlier_check_is_on_the_page(self):
        before = self.d / "before.json"
        later = [dict(READY[0], id="gate-record", grade="open"), dict(READY[1], checked="2026-09-01")]
        own = [dict(READY[0], id="PRIVATE %d" % n, grade="open", required=False) for n in range(3)]
        with contextlib.redirect_stdout(io.StringIO()) as out:
            (self.d / "register.json").write_text(json.dumps({"items": [dict(READY[0], grade="inferred"), READY[1], *own[:2]]}), encoding="utf-8")
            pc.main([str(self.d / "register.json"), "--as-of", AS_OF])
        before.write_text(out.getvalue(), encoding="utf-8")
        listed = lambda html: re.findall(r"<li>(.*?)</li>", re.search(r"<h2>Since the check before</h2><ul>(.*?)</ul>", html)[1])  # noqa: E731
        _, said, html, _ = self.page({"items": [READY[0], own[2]] + later}, "--before", str(before))
        self.assertEqual(listed(html), ["The level was medium, now it is " + said["confidence"]["level"], "Off the list: Claims passed the final gate",
                                        "Off the list: 2 of your own", "New on the list: Foreign-filing gate record, chosen by the user",
                                        "New on the list: UK application fee", "New on the list: 1 of your own"])
        _, _, html, _ = self.page({"items": [dict(READY[0], grade="inferred"), READY[1], *own[:2]]}, "--before", str(before))
        self.assertEqual(listed(html), ["The level was medium, as now"])
        self.assertNotIn("Since the check before", self.page({"items": READY})[2])
        for bad in ({"what_would_make_this_real": []}, {"what_would_make_this_real": [], "confidence": {"level": "fair"}}, {"what_would_make_this_real": 1}, []):
            before.write_text(json.dumps(bad), encoding="utf-8")
            code, said, html, _ = self.page({"items": READY}, "--before", str(before))
            self.assertEqual((code, html), (2, ""))
            self.assertIn("bad --before file", said["error"])

    def test_reviewed_by_an_attorney_only_with_the_day_it_happened(self):
        for given in ({}, {"attorney_reviewed_on": ""}, {"attorney_review": "taken"}):  # taking the offer is not a review
            _, _, _, text = self.page({"items": READY, **given})
            self.assertIn("Not reviewed by an attorney, as far as this register shows.", text)
        _, _, _, text = self.page({"items": READY, "attorney_reviewed_on": "2027-01-04"})
        self.assertIn("Reviewed by an attorney on 4 January 2027, by your own record. What changed since is not reviewed.", text)
        self.assertNotIn("Not reviewed", text)
        for bad in ("2027-02-01", "PRIVATE", True, 0, []):
            code, said, html, _ = self.page({"items": READY, "attorney_reviewed_on": bad})
            self.assertEqual((code, html), (2, ""))
            self.assertIn("attorney_reviewed_on", said["error"])

    def test_filed_only_on_the_offices_own_receipt(self):
        _, _, _, text = self.page({"items": READY + [receipt("uk")], "claims": ["filed:uk"]})
        self.assertIn("Filed at UK IPO on 4 January 2027.", text)
        _, _, html, text = self.page({"items": READY + [receipt("uk", receipt_type="draft")], "claims": ["filed:uk"]})
        self.assertNotIn("Filed at", text)
        self.assertIn("Not shown as filed yet at UK IPO: the office's own receipt is missing or not complete.", text)
        self.assertEqual(html.count("class=miss"), 1)

    def test_one_offices_receipt_never_hides_that_the_others_is_missing(self):
        _, said, html, text = self.page({"items": READY + [receipt("uk")], "claims": ["filed:uk", "filed:sg"]})
        self.assertEqual(said["confidence"]["level"], "low")
        self.assertIn("Filed at UK IPO on 4 January 2027. Not shown as filed yet at IPOS Singapore:", text)
        self.assertEqual(html.count("class=miss"), 1)
        self.assertIn("Next: IPOS Singapore filing receipt or acknowledgement.", text)

    def test_a_receipt_in_the_register_never_reads_as_still_to_submit(self):
        _, said, _, text = self.page({"items": READY + [receipt("uk")]})  # nobody made the filing claim
        self.assertEqual(said["confidence"]["level"], "high")
        self.assertIn("Filed at UK IPO on 4 January 2027", text)
        self.assertNotIn("File only when", text)

    def test_every_item_is_on_the_page_with_its_state(self):
        some = ("inventors", "page-count", "drawings-pdf", "claims-count", "frozen-pack", "gate-record")
        items = [dict(READY[0], id=i, required=n < 3, grade=("open", "inferred", "confirmed")[n % 3]) for n, i in enumerate(some)]
        items += [dict(READY[0], id="PRIVATE %d" % n, required=n < 2, grade="confirmed") for n in range(5)]
        _, _, html, text = self.page({"items": items + [receipt("sg")]})  # nobody claims that filing
        lists = {h: re.findall(r"<li>(.*?)</li>", part) for h, part in re.findall(r"<h2>(.*?)</h2><ul>(.*?)</ul>", html)}
        paper = [OURS[i] for i in some]
        self.assertEqual(lists, {
            "Still open": [paper[0] + ": 4 January 2027"],
            "Said or worked out, not shown on paper yet": [paper[1] + ": a document, 4 January 2027"],
            "Confirmed": [paper[2] + ": a document, 4 January 2027", "2 of your own"],
            "Also in the register, not counted above": [paper[3] + ": open, 4 January 2027", paper[4] + ": said or worked out, a document, 4 January 2027",
                                             paper[5] + ": confirmed, a document, 4 January 2027",
                                             "IPOS Singapore filing receipt or acknowledgement: confirmed, a document, 5 January 2027", "3 of your own"]})
        self.assertIn("What you added to the list yourself is counted here and named in the register.", text)

    def test_the_page_lies_beside_the_register_and_a_fault_leaves_none(self):
        code, _, html, _ = self.page({"items": READY})
        self.page({"items": READY})  # a new file each time
        self.assertEqual(json.loads((self.d / "register.json").read_text(encoding="utf-8")), {"items": READY})
        self.assertEqual(self.page({"items": 1})[0], 2)
        self.assertEqual(code, 0)
        self.assertTrue(html.startswith("<!doctype html>") and html.endswith("</html>\n"))
        self.assertTrue(html.isascii())
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), ["register-1.html", "register-2.html", "register.json"])
        self.page({"items": READY})
        (self.d / "door.json").symlink_to(self.d / "register.json")  # beside the link is not beside the register
        for name, windows, agreed, why in (("gone.json", False, ["--agreed"], "register not found"),
                                           ("door.json", False, ["--agreed"], "the page was not drawn: the way to that file leads through a link"),
                                           ("gone.json", False, [], "the page was not drawn: a page is a new file beside that one, and whoever can open the folder"),
                                           ("gone.json", True, ["--agreed"], "the page was not drawn: on Windows no page is made"),  # said before the register is looked at
                                           ("register.json", True, ["--agreed"], "the page was not drawn: on Windows no page is made")):
            with mock.patch.object(look, "WINDOWS", windows), contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(pc.main([str(self.d / name), "--as-of", AS_OF, "--page", *agreed]), 2)
            self.assertEqual((out.getvalue(), json.loads(err.getvalue())["error"][:len(why)]), ("", why))
        self.assertEqual(len(list(self.d.iterdir())), 5)

    def test_a_command_that_is_not_right_is_not_said_back(self):
        """Others may read along where a page is asked for, and what was typed can name whose register it is."""
        for wrong in (["Mia.json", "--page", "--save", "Mia.html"], ["Mia.json", "--pag", "--min-level", "Mia"], ["Mia.json", "Mia", "--page"], ["Mia.json", "--page", "--agree"]):
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as end:
                pc.main(wrong)
            self.assertEqual((end.exception.code, out.getvalue()), (2, ""))
            self.assertEqual(json.loads(err.getvalue()), {"error": "that is not how this command goes, and --help shows it"})

    @unittest.skipIf(os.name == "nt", "the script itself makes no page on Windows")
    def test_words_written_into_the_shipped_list_never_reach_a_page(self):
        def filled_in(it): it.update(grade="confirmed", basis="document", checked="2027-01-04", source="PRIVATE")
        def reworded(it): it.update(hand_over="PRIVATE: ask Mia")
        for change, drawn in ((filled_in, True), (reworded, False)):
            here = self.d / change.__name__
            shutil.copytree(ROOT / "skills" / "patent-filing", here, ignore=shutil.ignore_patterns("__pycache__"))
            register = here / "assets" / "register.json"  # filled in where it lies, in place of a copy
            data = json.loads(register.read_text(encoding="utf-8"))
            change(data["items"][0])
            register.write_text(json.dumps(data), encoding="utf-8")
            done = subprocess.run([sys.executable, "-B", "-I", str(here / "scripts" / "pack_confidence.py"), str(register), "--as-of", AS_OF, "--page", "--agreed"], capture_output=True, text=True)
            pages = [p.read_text(encoding="utf-8") for p in here.glob("assets/*.html")]
            self.assertEqual((done.returncode, len(pages), "PRIVATE" in "".join(pages) + done.stdout + done.stderr), (0 if drawn else 2, int(drawn), False), done.stderr)
            self.assertEqual("has other words in it than it came with" in done.stderr, not drawn)

    def test_a_long_list_says_where_it_ends(self):
        for n, says in ((5, False), (7, True)):
            _, said, html, text = self.page({"items": [dict(READY[0], id=i, grade="open") for i in [*OURS][:n]]})
            self.assertEqual((len(said["what_would_make_this_real"]), html.count("<li><b>")), (n, 5))
            self.assertEqual("The list above ends after 5 of 7: ask for the rest." in text, says)

    def test_colours_and_the_yes_go_with_the_page(self):
        for more in (["--tokens", "their.css"], ["--tokens", ""], ["--agreed"]):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(pc.main([str(self.d / "register.json"), *more]), 2)
            self.assertIn("they go with --page", json.loads(out.getvalue())["error"])

    def test_no_text_of_the_register_is_on_the_page(self):
        """Somebody else may read the page: it says what is ours, and counts what is theirs."""
        register = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        free = dict.fromkeys(("label", "source", "settles_with", "hand_over", "changes", "note", "words"), "PRIVATE, ask Mia: scans/mia/deed.pdf")
        own = {"kind": "office_fact", "grade": "open", "impact": 9}  # the first gap there is, and open by rule, so the reason names it
        for more in ([], [dict(own, id="x; capped at low: PRIVATE")]):
            items = [{**it, **free} for it in [*register["items"], receipt("uk"), *more]]
            code, said, html, text = self.page({**register, "items": items, "about": "PRIVATE", "claims": ["filed:uk", "filed:sg"][:1 + (not more)]})
            self.assertEqual((code, html.count("class=miss")), (0, 1))
            self.assertIn("PRIVATE, ask Mia", json.dumps(said["what_would_make_this_real"]))  # the answer without a page has them
            self.assertIn("Next: an item of your own." if more else "Next: IPOS Singapore filing receipt or acknowledgement.", text)
            self.assertIn("Settled by: company registry extract or certificate of incorporation", text)

    def test_what_stops_a_page_is_said_without_the_words_of_the_register(self):
        for bad, why in (({"items": [dict(READY[0], id="PRIVATE", checked="2027-02-01")]}, "bad register: the same command without --page says"),
                         ({"items": [dict(READY[0], id="PRIVATE", grade="PRIVATE")]}, "bad register: the same command without --page says"),
                         ({"items": READY, "claims": ["filed:PRIVATE"]}, "bad register: the same command without --page says")):
            code, said, html, _ = self.page(bad)
            self.assertEqual((code, html), (2, ""))
            self.assertIn(why, said["error"])
            with contextlib.redirect_stdout(io.StringIO()) as out:
                pc.main([str(self.d / "register.json"), "--as-of", AS_OF])
            self.assertIn("PRIVATE", out.getvalue())  # there it says what
        _, said, _, _ = self.page({"items": READY}, tokens=["--tokens", str(self.d / "PRIVATE.css")])
        self.assertIn("the file with the colours or this plugin's own list cannot be read", said["error"])

    def test_their_colours_win_or_are_refused(self):
        css = self.d / "their.css"
        css.write_text(":root{--ink:#101010}", encoding="utf-8")
        code, _, html, _ = self.page({"items": READY}, tokens=["--tokens", str(css)])
        self.assertEqual(code, 0)
        self.assertIn(":root{--ink:#101010;}", html)
        self.assertNotIn("<svg", html)
        for bad, why in ((":root{--ink:#101010} main p{display:none}", "may hold only colours"), (":root{--ink:#fff;--bg:#fff}", "too faint to read")):
            css.write_text(bad, encoding="utf-8")
            code, said, html, _ = self.page({"items": READY}, tokens=["--tokens", str(css)])
            self.assertEqual((code, html), (2, ""))
            self.assertIn(why, said["error"])


if __name__ == "__main__":
    unittest.main()
