"""The running docket: an ask fills a gap, an answer comes in, the gap closes or a smaller one is left. Invented data."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import DU, FIX, MD


class Wheel(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        self.rec, self.out = self.dir / "docket.json", self.dir / "stands.md"
        shutil.copy(FIX / "update" / "docket.json", self.rec)

    def py(self, script, *args):
        r = subprocess.run([sys.executable, "-B", str(script), str(self.rec), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
        self.assertNotIn("Traceback", r.stderr)
        return r

    def log(self, *args, code=0):
        r = self.py(DU / "hearing_log.py", *args)
        self.assertEqual(r.returncode, code, r.stderr)
        return r

    def page(self, today="2033-05-04"):
        r = self.py(DU / "where_it_stands.py", self.out, "--today", today)
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.out.read_text(encoding="utf-8")

    def says(self, there, gone=(), today="2033-05-04"):
        page = self.page(today)
        self.assertEqual([[x for x in there if x not in page], [x for x in gone if x in page]], [[], []], page)

    def ask(self, *gaps, to="notary", due="2033-05-10", sent="2033-05-01", code=0):
        return self.log("add-ask", "--ask", "Please send the full will", "--to", to, "--channel", "mail", "--sent-on", sent, "--follow-up-by", due, "--gap", *gaps, code=code)

    def record(self):
        return json.loads(self.rec.read_text(encoding="utf-8"))

    def test_one_whole_turn(self):
        self.ask("G01")                                       # the older gaps get their numbers in the order written
        self.assertEqual([g["id"] for g in self.record()["gaps"]], ["G01", "G02", "G03"])
        page = self.page()
        self.assertIn("| G01 | Full will, all 5 pages | waiting | asked notary on 2033-05-01, no answer in the record", page)
        self.assertIn("| G02 | Certified death certificate | not asked |", page)
        self.assertNotIn("G01:", page.split("## Ask next")[1])          # it is out: do not ask twice
        self.assertIn("| G01 | Full will, all 5 pages | late |", self.page("2033-05-11"))

        self.log("add-evidence", "--kind", "document", "--title", "Will, pages 1 to 4", "--received-from", "notary", "--read-on", "2033-05-03")
        self.assertIn("- D004: Will, pages 1 to 4. Read, not used yet: which gap", self.page())
        self.answer(1, "2033-05-03", "four pages", "--source", "D004", "--left", "page 5 of the will")
        page = self.page()
        self.assertIn("rest open | notary answered on 2033-05-03 (D004); still open: page 5 of the will", page)
        self.assertIn("G01: page 5 of the will", page.split("## Ask next")[1])   # the smaller gap is the next ask
        self.assertNotIn("D004: Will", page)

        self.log("add-evidence", "--kind", "document", "--title", "Will, page 5", "--received-from", "notary", "--read-on", "2033-05-04")
        self.log("close-gap", "--gap", "G01", "--by", "D004", "D005", "--on", "2033-05-04")
        self.log("add-gap", "--item", "Who signed as second witness", "--who", "notary", "--settled-by", "The notary's register")
        self.says(["| closed | closed on 2033-05-04 by D004, D005 |", "G04: The notary's register"], ["G01:"])

    def test_a_closed_gap_leaves_the_missing_list_and_raises_no_grade(self):
        html = self.dir / "page.html"
        def build():
            r = self.py(MD / "build_docket.py", html, "--today", "2033-05-04")
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout), html.read_text(encoding="utf-8")
        first, page = build()
        self.assertNotIn("Settled since the first build", page)
        self.log("close-gap", "--gap", "G01", "--by", "D002", "--on", "2033-05-04")
        second, page = build()
        self.assertIn("Settled since the first build", page)
        self.assertNotIn("A copy of the full will from the notary", page)
        self.assertEqual(first["confidence"]["weight_by_grade"], second["confidence"]["weight_by_grade"])
        d = self.record()
        d["gaps"][0]["closed_by"] = ["D099"]                  # a closing by hand that names nothing in the register
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        self.assertIn("A copy of the full will from the notary", build()[1])
        self.assertIn("closed by D099, which is not in the register", self.page())
        self.log("close-gap", "--gap", "G01", "--by", "D002", "--on", "2033-05-04")
        self.assertEqual(self.record()["gaps"][0]["taken_back"][0]["closed_by"], ["D099"])

    def test_what_closing_refuses(self):
        self.log("close-gap", "--gap", "G01", "--by", "D099", "--on", "2033-05-04", code=3)
        self.log("close-gap", "--gap", "G09", "--by", "D001", "--on", "2033-05-04", code=2)
        self.log("close-gap", "--gap", "G01", "--by", "D001", "--on", "2033-01-01", code=3)    # before it was read
        d = self.record()
        d["documents"][0].pop("read_on")
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        before = self.rec.read_bytes()
        self.log("close-gap", "--gap", "G01", "--by", "D001", "--on", "2033-05-04", code=3)    # nobody read it
        self.assertEqual(self.rec.read_bytes(), before)
        self.log("close-gap", "--gap", "G01", "--by", "D002", "--on", "2033-05-04")
        self.log("close-gap", "--gap", "G01", "--by", "D003", "--on", "2033-05-04", code=3)    # a closing is not rewritten
        self.ask("G01", code=3)

    def test_an_answer_alone_closes_nothing(self):
        self.ask("G01", "G02")
        self.answer(1, "2033-05-03", "I will send it", "--source", "V009", code=2)
        both = ("--gap", "G01", "G02")
        self.assertIn("V009", self.answer(1, "2033-05-03", "I will send it", "--source", "V009", *both, code=3).stderr)
        self.answer(1, "2033-05-03", "I will send it", "--source", "V001", *both)
        self.assertEqual(self.page().count("| answer in |"), 2)

    def test_a_reminder_takes_the_place_of_the_ask_it_repeats(self):
        self.ask("G01", due="2033-05-02")
        self.ask("G01", to="Notary", due="2033-05-20", sent="2033-05-03")
        self.assertIn("| G01 | Full will, all 5 pages | waiting | asked notary on 2033-05-03", self.page())
        self.answer(2, "2033-05-04", "office closed until June", "--left", "the will")
        self.assertIn('| waiting | Notary answered on 2033-05-04 (words only); still', self.page("2033-05-10"))

    def test_a_follow_up_on_the_day_of_the_answer_is_out(self):
        self.ask("G01")
        self.answer(1, "2033-05-03", "a", "--source", "D002", "--left", "page 5")
        self.ask("G01", due="2033-05-12", sent="2033-05-03")
        self.says(["| waiting | notary answered on 2033-05-03 (D002); still open: page 5; asked notary on 2033-05-03"], ["G01:"])
        self.assertIn("**notary**: G01: page 5 (asked before, no answer in the record).", self.page("2033-05-20"))
        self.answer(2, "2033-05-03", "b", "--source", "D003")
        self.answer(2, "2033-05-04", "c", "--source", "D001", "--more")
        self.assertIn("still open: page 5; notary answered on 2033-05-03 (D003); notary answered on 2033-05-04 (D001); read it", self.page("2033-05-20"))
        self.answer(2, "2033-05-05", "that is all", "--nothing-more", "--more")
        self.assertIn("(D003); notary answered on 2033-05-04 (D001); notary answered on 2033-05-05 (words only); nothing", self.page("2033-05-20"))

    def test_a_new_ask_says_the_earlier_answer_was_read(self):
        self.ask("G01")
        self.answer(1, "2033-05-02", "a", "--source", "D002")
        self.ask("G01", due="2033-05-12", sent="2033-05-03")
        self.assertIn("| waiting |", self.page())
        self.assertIn("| late |", self.page("2033-05-20"))

    def test_words_alone_are_refused_and_on_an_older_record_they_are_a_promise(self):
        self.ask("G01")
        self.assertIn("say what the answer means", self.answer(1, "2033-05-02", "I will send it", code=2).stderr)
        self.log("add-ask", "--ask", "The will?", "--to", "Omar", "--channel", "mail", "--sent-on", "2033-05-01", "--follow-up-by", "2033-05-10")
        self.answer(2, "2033-05-02", "I will send it")                             # it names no gap, as older ones do
        self.log("link-ask", "--row", "2", "--gap", "G01")
        self.assertIn('Omar answered on 2033-05-02 (words only); still open: ', self.page())
        self.ask("G01", to="aunt", sent="2033-05-03", due="2033-05-04")
        self.answer(3, "2033-05-04", "not me", "--nothing-more")
        self.assertIn("**Omar**: G01: A copy of the full will from the notary (answered on 2033-05-02, follow up was due", self.page("2033-05-20"))

    def test_an_answer_older_than_the_reminder_does_not_answer_it(self):
        self.ask("G01")
        self.answer(1, "2033-05-02", "soon", "--left", "the will")
        self.ask("G01", due="2033-05-05", sent="2033-05-03")
        self.assertIn('| late | notary answered on 2033-05-02 (words only); still open: the will; asked notary', self.page("2033-05-20"))
        self.assertIn("**notary**: G01: the will (asked before, no answer in the record).", self.page("2033-05-20"))

    def test_nobody_is_chased_while_somebody_else_has_answered(self):
        self.ask("G01", due="2033-05-02")
        self.ask("G01", to="cousin Mei", due="2033-05-02")
        self.answer(2, "2033-05-03", "here", "--source", "D002")
        page = self.page("2033-05-20")
        self.assertIn("| answer in | cousin Mei answered on 2033-05-03 (D002); read it, then close the gap, or say what is left "
                      "and who has it; asked notary on 2033-05-01, no answer in the record", page)
        self.assertNotIn("**notary**: G01", page)

    def test_a_later_answer_about_one_gap_keeps_what_the_other_still_needs(self):
        self.ask("G01", "G02")
        base = ["answer-ask", "--row", "1", "--answered-on"]
        self.log(*base, "2033-05-02", "--answer", "a", "--left", "page 5", "--gap", "G01")
        self.log(*base, "2033-05-03", "--answer", "b", "--left", "the stamped copy", "--gap", "G02", "--more")
        page = self.page("2033-05-20")
        self.assertIn("**notary**: G01: page 5 (answered on 2033-05-02, follow up was due by 2033-05-10); G02: the stamped copy (", page)
        self.log(*base, "2033-05-04", "--answer", "c", "--source", "D002", "--gap", "G01", "--more")
        self.says(["still open: page 5; notary answered on 2033-05-04 (D002); read it"], ["G01:"], "2033-05-20")

    def paper(self, title, who, read=None):
        out = self.log("add-evidence", "--kind", "document", "--title", title, "--received-from", who, *(["--read-on", read] if read else []))
        return json.loads(out.stdout)["id"]

    def answer(self, row, on, words, *more, code=0):
        return self.log("answer-ask", "--row", str(row), "--answered-on", on, "--answer", words, *more, code=code)

    def word(self, who, gap, on, words, *more, code=0):
        return self.log("add-word", "--from", who, "--gap", gap, "--answered-on", on, "--answer", words, *more, code=code)

    def test_what_is_left_goes_to_the_one_who_said_it_while_another_ask_is_out(self):
        self.ask("G01", due="2033-05-05")
        self.ask("G01", to="brother", due="2033-05-30")
        self.answer(1, "2033-05-03", "four pages", "--source", "D002", "--left", "page 5 of the will")
        page = self.page()
        self.assertIn("| rest open |", page)
        self.assertIn("asked brother on 2033-05-01", page)
        self.assertIn("**notary**: G01: page 5 of the will (follow up by 2033-05-05).", page)
        self.assertNotIn("**brother**", page)
        nxt = self.page("2033-06-02").split("## Ask next")[1]
        self.assertIn("**notary**: G01: page 5 of the will", nxt)
        self.assertIn("**brother**: G01: page 5 of the will (asked before, no answer in the record)", nxt)

    def test_not_me_ask_the_registry(self):
        self.ask("G01")
        self.answer(1, "2033-05-03", "I do not hold it", "--left-with", "registry", code=2)
        self.answer(1, "2033-05-03", "I do not hold it", "--left", "the deed", "--left-with", "a" + "@b.example", code=3)
        self.answer(1, "2033-05-03", "I do not hold it", "--left", "the deed", "--left-with", "registry")
        self.says(["**registry**: G01: the deed (notary named them on 2033-05-03)."], ["**notary**"], "2033-05-20")
        self.ask("G01", to="registry", due="2033-06-01")
        self.assertIn("| G01 | Full will, all 5 pages | waiting |", self.page("2033-05-20"))

    def test_a_gap_never_waits_for_nobody(self):
        self.ask("G01")
        self.answer(1, "2033-05-02", "soon", "--left", "page 5")
        self.ask("G01", "G02", due="2033-05-05", sent="2033-05-03")
        self.answer(2, "2033-05-04", "the certificate is with the registry", "--left", "the certificate", "--left-with", "registry", "--gap", "G02")
        page = self.page()                                       # the words are about G02: for G01 the ask is still out
        self.assertIn("| G01 | Full will, all 5 pages | waiting |", page)
        self.assertNotIn("registry", page.split("| G02 |")[0])
        self.assertIn("**notary**: G01: page 5 (asked before, no answer in the record)", self.page("2033-05-20"))

    def test_a_promise_after_the_follow_up_date_is_not_late_the_same_day(self):
        self.ask("G01", "G02", due="2033-05-05")
        self.answer(1, "2033-05-12", "I will send both", "--left", "the will", "--gap", "G01", "--left-by", "2033-05-11", code=2)
        self.answer(1, "2033-05-12", "I will send both", "--gap", "G01", "--left-by", "2033-05-20", code=2)
        self.answer(1, "2033-05-12", "the will next week", "--left", "the will", "--gap", "G01", "--left-by", "2033-05-20")
        self.answer(1, "2033-05-12", "the certificate some day", "--left", "the certificate", "--gap", "G02", "--more")
        page = self.page("2033-05-12")
        self.assertIn('| waiting | notary answered on 2033-05-12 (words only); still open: the will; ' "notary has until 2033-05-20 |", page)
        self.assertNotIn("G01:", page)
        self.assertIn("| rest open |", page)
        self.assertIn("G02: the certificate (answered on 2033-05-12, no day was named)", page)
        self.assertIn("G01: the will (answered on 2033-05-12, follow up was due by 2033-05-20)", self.page("2033-05-21"))

    def test_a_promise_for_somebody_else_has_its_day_too(self):
        self.ask("G01", to="sister")
        self.answer(1, "2033-05-02", "Uncle Omar sends it on 1 June", "--left", "the will", "--left-with", "Uncle Omar", "--left-by", "2033-06-01")
        self.says(["still open: the will (Uncle Omar has it); Uncle Omar has until 2033-06-01 |"], ["G01:"], "2033-05-20")
        self.assertIn("**Uncle Omar**: G01: the will (sister named them on 2033-05-02, follow up was due by 2033-06-01)", self.page("2033-06-02"))

    def test_i_do_not_have_it_does_not_wipe_out_a_promise(self):
        self.ask("G01")
        self.ask("G01", to="brother")
        self.answer(1, "2033-05-02", "you get it on the 10th", "--left", "the will", "--left-by", "2033-05-10")
        self.answer(2, "2033-05-03", "sorry, I do not have it", "--left", "x", "--nothing-more", code=2)
        self.answer(2, "2033-05-03", "sorry, I do not have it", "--nothing-more")
        page = self.page()
        self.assertRegex(page, r"\| waiting \| .*brother answered on 2033-05-03 \(words only\); nothing more from them")
        nxt = self.page("2033-05-20").split("## Ask next")[1]
        self.assertIn("**notary**: G01: the will", nxt)
        self.assertNotIn("brother", nxt)

    def test_newer_word_overtakes_words_but_never_a_paper(self):
        for source, state in (("--left", "the will"), "waiting"), (("--source", "D002"), "answer in"):
            self.setUp()
            self.ask("G01", to="registry")
            self.answer(1, "2033-05-02", "see what we have", *source)
            self.word("aunt", "G01", "2033-05-03", "they send it on the 20th", "--left", "the will", "--left-with", "registry", "--left-by", "2033-05-20")
            page = self.page("2033-05-12")
            self.assertIn(f"| G01 | Full will, all 5 pages | {state} |", page)
            self.assertNotIn("G01:", page)

    def test_who_was_named_stays_when_the_one_who_named_them_is_done(self):
        self.ask("G01", to="lawyer")
        self.answer(1, "2033-05-02", "ask the registry", "--left", "certified copy", "--left-with", "registry", "--left-by", "2033-05-10")
        self.answer(1, "2033-05-03", "that is all from me", "--nothing-more", "--more")
        self.says(["registry has until 2033-05-10"], ["G01:"])
        self.answer(1, "2033-05-04", "and the notary has a draft", "--left", "the draft", "--left-with", "notary", "--more")
        nxt = self.page("2033-05-20").split("## Ask next")[1]
        self.assertRegex(nxt, r"(?s)notary\*\*: G01: the draft \(lawyer named.*registry\*\*: G01: certified copy \(lawyer named them on 2033-05-02, follow up was due by 2033-05-10\)")
        self.word("registry", "G01", "2033-05-21", "not with us", "--nothing-more")
        self.assertNotIn("registry", self.page("2033-05-22").split("## Ask next")[1])

    def test_not_the_registry_after_all(self):
        self.ask("G01", to="lawyer")
        self.answer(1, "2033-05-02", "ask the registry", "--left", "the will", "--left-with", "registry")
        self.answer(1, "2033-05-03", "my mistake, the notary", "--left", "the will", "--left-with", "notary", "--not-with", "the registry", "--more")
        page = self.page()
        self.assertRegex(page, r"(?s)\(notary has it\); not with the registry.*\*\*notary\*\*: G01: the will")
        self.assertNotIn("**registry**", page)
        self.ask("G02", to="aunt", due="2033-05-02")                              # an ask that is out ends the same way, on both pages
        self.word("lawyer", "G02", "2033-05-03", "she lost it", "--nothing-more", "--not-with", "aunt")
        self.assertNotIn("**aunt**", self.page("2033-05-20"))
        self.assertEqual(self.py(MD / "build_docket.py", self.dir / "p.html", "--today", "2033-05-20").returncode, 0)
        self.assertNotIn("No answer yet", (self.dir / "p.html").read_text(encoding="utf-8"))

    def test_a_closing_and_an_ask_can_be_taken_back(self):
        back = ("--on", "2033-05-04", "--why", "she needs it after all")
        self.log("take-back", "--gap", "G01", *back, code=2)
        self.ask("G01", due="2033-05-02")
        new = self.paper("Lawyer: not needed", "lawyer", read="2033-05-03")
        self.log("close-gap", "--gap", "G01", "--by", new, "--on", "2033-05-03", "--not-needed")
        self.log("take-back", "--gap", "G01", *back)
        self.assertIn("| G01 | Full will, all 5 pages | late |", self.page())
        self.assertEqual(self.record()["gaps"][0]["taken_back"][0]["closed_by"], [new])
        self.assertIn(f"- {new}: ", self.page())                                     # the paper behind the closing is unused again
        self.log("take-back", "--row", "0", *back, code=2)
        self.log("take-back", "--row", "1", *back)                                 # it was never sent
        self.assertIn("| G01 | Full will, all 5 pages | not asked |", self.page())
        self.answer(1, "2033-05-04", "x", code=3)
        self.ask("G01")
        self.answer(2, "2033-05-04", "x", "--nothing-more")
        self.log("take-back", "--row", "2", *back, code=2)                         # an answered ask was sent

    def test_records_from_before_gaps_had_ids(self):
        self.word("aunt", "G01", "2033-05-03", "I have it", "--left", "the will")
        self.assertEqual([g["id"] for g in self.record()["gaps"]], ["G01", "G02", "G03"])
        self.log("add-ask", "--ask", "the certificate", "--to", "Omar", "--channel", "mail", "--sent-on", "2033-05-01", "--follow-up-by", "2033-05-10")
        self.assertIn("link-ask --row 2", self.answer(2, "2033-05-03", "here", "--gap", "G02", "--source", "D002", code=2).stderr)
        self.log("link-ask", "--row", "2", "--gap", "G02")
        self.answer(2, "2033-05-03", "here", "--source", "D002")
        self.assertIn("| G02 | Certified death certificate | answer in | Omar answered", self.page())
        self.assertIn("add-word --from 'Omar'", self.answer(2, "2033-05-03", "and", "--gap", "G03", "--more", code=2).stderr)

    def test_a_later_word_without_a_day_keeps_the_promised_day(self):
        self.ask("G01", due="2033-05-08")
        self.answer(1, "2033-05-02", "on the 20th", "--left", "the will", "--left-by", "2033-05-20")
        self.answer(1, "2033-05-05", "still coming", "--left", "the will", "--more")
        self.assertIn("notary has until 2033-05-20", self.page("2033-05-10"))
        self.answer(1, "2033-05-22", "sorry, still coming", "--left", "the will", "--more")
        self.assertIn("(answered on 2033-05-22, no day was named)", self.page("2033-05-23"))

    def test_word_from_somebody_who_was_not_asked(self):
        html = self.dir / "page.html"
        self.log("add-gap", "--item", "lease file", "--who", "Joss", "--settled-by", "the lease file")
        word = ("add-word", "--from", "Tamsin", "--gap", "G04", "--answered-on", "2033-05-03", "--answer", "I post it on the 20th")
        self.assertIn('"row": 1', self.log(*word, "--left", "the lease file", "--left-by", "2033-05-20").stdout.replace('"answered"', '"row"'))
        self.says(['| waiting | Tamsin answered on 2033-05-03 (words only)'], ["G04:"])
        self.assertIn("**Tamsin**: G04: the lease file", self.page("2033-05-21"))
        self.answer(1, "2033-05-22", "lost it", "--nothing-more", "--more")
        self.assertIn("**Joss**: G04: the lease file (who else could have it?)", self.page("2033-05-23"))
        self.assertEqual(self.py(MD / "build_docket.py", html, "--today", "2033-05-23").returncode, 0)
        self.assertNotIn("Asks you sent", html.read_text(encoding="utf-8"))
        self.word("x", "G09", "2033-05-03", "y", code=2)

    def test_one_person_written_in_two_ways_is_refused_and_a_wrong_word_can_go(self):
        self.ask("G01", to="Tamsin Fennimore")
        out = self.answer(1, "2033-05-02", "my cousin has it", "--left", "it", "--left-with", "Tamsin", code=2).stderr
        self.assertIn("if Tamsin is Tamsin Fennimore, write that name; if it is somebody else, add Tamsin to the cast first", out)
        self.ask("G02", to="tamsin fennimore")
        self.word("Bell", "G01", "2033-05-03", "pages 1 to 4", "--left", "the will")
        self.log("take-back", "--row", "3", "--on", "2033-05-03", "--why", "she is Ms Bellamy")
        self.assertNotIn("Bell", self.page("2033-06-01"))
        self.log("take-back", "--row", "3", "--on", "2033-05-04", "--why", "again", code=2)

    def test_an_ask_of_the_same_day_does_not_show_that_a_paper_was_looked_at(self):
        self.ask("G01", to="cousin Mei", due="2033-05-05")
        self.ask("G01", due="2033-05-05")
        self.answer(1, "2033-05-01", "a photo of it", "--source", "D002")
        self.says(["| G01 | Full will, all 5 pages | answer in |"], ["G01:"], "2033-05-20")

    def test_a_promise_ends_when_the_same_person_names_another_that_day(self):
        self.ask("G01")
        self.answer(1, "2033-05-02", "I will send it", "--left", "the will", "--left-by", "2033-05-05")
        self.answer(1, "2033-05-02", "it is at the registry", "--left", "the will", "--left-with", "registry", "--more")
        self.assertNotIn("**notary**", self.page("2033-05-20"))
        self.word("Joss Amberly", "G02", "2033-05-02", "not me", "--nothing-more")
        self.assertIn("| G02 | Certified death certificate | not asked | Joss Amberly answered", self.page())

    def test_a_gap_that_is_open_again_does_not_wait_for_what_was_read_before(self):
        self.ask("G01", to="tenant")
        self.answer(1, "2033-05-02", "here", "--source", "D002")
        self.log("close-gap", "--gap", "G01", "--by", "D002", "--on", "2033-05-02")
        self.log("take-back", "--gap", "G01", "--on", "2033-05-03", "--why", "the lawyer wants the stamped one")
        page = self.page()
        self.assertIn("| rest open | opened again on 2033-05-03: the lawyer wants the stamped one; tenant answered", page)
        self.assertIn("G01: A copy of the full will from the notary (opened again on 2033-05-03)", page)

    def test_a_paper_that_comes_after_the_closing_is_in_sight(self):
        self.ask("G01")
        self.log("close-gap", "--gap", "G01", "--by", "D002", "--on", "2033-05-02")
        new = self.paper("Codicil", "notary", read="2033-05-03")
        self.answer(1, "2033-05-03", "one more page", "--source", new)
        self.assertIn(f"- {new}: Codicil. Read, not used yet", self.page())

    def test_both_pages_know_a_person_by_role_and_name(self):
        html, d = self.dir / "page.html", self.record()
        d["cast"] = [{"name": "Neema Okafor", "role": "Lawyer"}]
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        self.ask("G01", to="the lawyer", due="2033-05-02")
        self.ask("G01", to="Neema Okafor", due="2033-05-02")
        self.answer(2, "2033-05-03", "not here", "--nothing-more")
        self.assertNotIn("no answer in the record", self.page("2033-05-20"))
        self.assertEqual(self.py(MD / "build_docket.py", html, "--today", "2033-05-20").returncode, 0)
        self.assertNotIn("No answer yet", html.read_text(encoding="utf-8"))

    def test_when_nobody_has_it_the_page_says_so(self):
        self.ask("G02", to="Lena Fennimore")
        self.answer(1, "2033-05-02", "I do not have it", "--nothing-more")
        self.assertRegex(self.page(), r"(?s)\| G02 \| Certified death certificate \| rest open \|.*\*\*nobody named yet\*\*: G02: .*\(who else could have it\?\)")
        self.log("add-gap", "--item", "Title deed", "--who", "registry", "--settled-by", "The deed")
        self.ask("G04", to="lawyer")
        self.answer(2, "2033-05-02", "neither of us", "--nothing-more", "--not-with", "registry")
        self.assertNotIn("**registry**", self.page())

    def test_one_message_about_two_gaps(self):
        self.ask("G01", "G03", to="lawyer")
        msg = self.paper("message", "lawyer", read="2033-05-02")
        first = self.answer(1, "2033-05-02", "the notary has the will", "--gap", "G01", "--source", msg, "--left", "the will", "--left-with", "notary")
        self.assertIn("G03", first.stdout)
        self.answer(1, "2033-05-02", "the notice next week", "--gap", "G03", "--source", msg, "--left", "the notice", "--left-by", "2033-05-09", "--more")
        page = self.page()
        self.assertIn("| rest open | lawyer answered on 2033-05-02", page.split("| G02 |")[0])
        self.assertIn("**notary**: G01: the will (lawyer named them on 2033-05-02)", page)
        self.assertIn("lawyer has until 2033-05-09", page)
        self.assertIn("**lawyer**: G03: the notice", self.page("2033-05-12"))

    def test_two_halves_with_two_people(self):
        self.ask("G01", to="lawyer")
        self.answer(1, "2033-05-02", "the archive has pages 1 to 3", "--left", "pages 1 to 3", "--left-with", "archive")
        self.answer(1, "2033-05-02", "your brother has the rest", "--left", "pages 4 and 5", "--left-with", "brother", "--more")
        self.assertRegex(self.page(), r"(?s)\*\*archive\*\*: G01: pages 1 to 3.*\*\*brother\*\*: G01: pages 4 and 5")
        self.ask("G01", to="The Archive", due="2033-05-30")                       # sent on 1 May: before he said so, but it is out
        self.assertNotIn("**archive**", self.page())

    def test_a_message_before_the_promised_day_does_not_shorten_it(self):
        self.ask("G01")
        self.answer(1, "2033-05-02", "on 1 June", "--left", "the will", "--left-by", "2033-06-01")
        self.ask("G01", due="2033-05-05", sent="2033-05-03")
        self.assertIn("follow up by 2033-06-01", self.page("2033-05-20"))
        self.assertNotIn("G01:", self.page("2033-05-20"))
        self.assertIn("G01:", self.page("2033-06-02"))

    def test_what_is_left_of_a_closed_gap_is_a_new_gap(self):
        self.ask("G01")
        self.answer(1, "2033-05-02", "here", "--source", "D002")
        self.log("close-gap", "--gap", "G01", "--by", "D002", "--on", "2033-05-02")
        self.answer(1, "2033-05-04", "that was the wrong one", "--left", "the right will", "--more", code=3)
        self.answer(1, "2033-05-04", "best wishes", "--more")

    def test_closing_says_who_is_still_out_for_it(self):
        self.ask("G01")
        self.ask("G01", to="brother")
        self.answer(1, "2033-05-02", "here", "--source", "D002")
        self.assertIn("brother (2033-05-01)", self.log("close-gap", "--gap", "G01", "--by", "D002", "--on", "2033-05-02").stdout)

    def test_nobody_is_chased_while_a_partial_paper_is_unread(self):
        self.ask("G01")
        new = self.paper("scan", "notary")
        self.answer(1, "2033-05-03", "part of it", "--source", new, "--left", "page 5", "--left-with", "registry")
        self.says(["| answer in |", "still open: page 5 (registry has it)"], ["**registry**"])
        self.log("mark-read", "--id", new, "--on", "2033-05-04")
        self.assertIn("**registry**: G01: page 5 (notary named them on 2033-05-03)", self.page())

    def test_a_reminder_to_somebody_else_does_not_hide_the_one_who_has_it(self):
        self.ask("G01")
        self.ask("G01", to="brother", due="2033-05-05")
        self.answer(1, "2033-05-03", "ask the registry", "--left", "the deed", "--left-with", "registry")
        self.ask("G01", to="brother", due="2033-05-25", sent="2033-05-10")
        self.assertIn("**registry**: G01: the deed", self.page("2033-05-11"))
        self.ask("G01", to="Registry ", due="2033-05-30", sent="2033-05-11")
        self.assertNotIn("**registry**", self.page("2033-05-12"))

    def test_an_unread_paper_named_in_some_text_is_still_unread(self):
        self.log("add-gap", "--item", "The stamp on D004 is unreadable: a clean copy", "--who", "registry", "--settled-by", "a copy")
        new = self.paper("Court letter", "registry")
        self.assertIn(f"- {new}: Court letter. Not read yet", self.page())

    def test_a_read_paper_that_changes_nothing_leaves_the_list_by_an_update_line(self):
        new = self.paper("Water bill", "cousin Mei", read="2033-05-03")
        self.assertIn(f"- {new}: Water bill. Read, not used yet", self.page())
        d = self.record()
        d.setdefault("updates", []).append({"date": "2033-05-03", "what": "Water bill: read, changes nothing", "evidence": [new]})
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        self.assertNotIn(new, self.page())

    def test_a_paper_the_lawyer_no_longer_needs(self):
        html = self.dir / "page.html"
        self.ask("G01")
        new = self.paper("Lawyer: the full will is not needed", "lawyer", read="2033-05-03")
        self.answer(1, "2033-05-03", "not needed", "--source", new)
        self.log("close-gap", "--gap", "G01", "--by", new, "--on", "2033-05-03", "--not-needed")
        self.assertIn(f"| closed | not needed any more since 2033-05-03 by {new} |", self.page())
        self.assertEqual(self.py(MD / "build_docket.py", html, "--today", "2033-05-04").returncode, 0)
        self.assertIn(f"not needed any more: {new}", html.read_text(encoding="utf-8"))

    def test_a_gap_taken_out_by_hand_does_not_give_its_number_away(self):
        self.log("add-gap", "--item", "deed", "--who", "aunt", "--settled-by", "the deed")
        self.ask("G04", to="aunt")
        d = self.record()
        d["gaps"].pop()
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        self.assertIn('"G05"', self.log("add-gap", "--item", "meter", "--who", "water company", "--settled-by", "the form").stdout)

    def test_what_another_gap_still_needs_does_not_lift_the_guard(self):
        self.ask("G01", "G02")
        self.answer(1, "2033-05-02", "part", "--source", "D001", "--left", "page 5", "--gap", "G01")
        self.answer(1, "2033-05-03", "later", "--source", "D001", "--left", "the certificate", "--gap", "G02", "--more")
        self.log("close-gap", "--gap", "G01", "--by", "D001", "--on", "2033-05-04", code=3)

    def test_what_is_left_of_an_ask_that_names_no_gap_is_shown(self):
        self.log("add-ask", "--ask", "Send the full will", "--to", "notary", "--channel", "mail", "--sent-on", "2033-05-01", "--follow-up-by", "2033-05-10")
        self.answer(1, "2033-05-03", "four pages", "--source", "D002", "--left", "page 5 of the will")
        self.assertIn("Send the full will - notary answered on 2033-05-03 (D002); still open: page 5 of the will", self.page())

    def test_an_unread_paper_is_never_out_of_sight(self):
        self.ask("G01", to="lawyer", due="2033-05-08")
        self.ask("G01", to="brother", due="2033-05-10", sent="2033-05-03")
        new = self.paper("certificate scan", "lawyer")
        self.answer(1, "2033-05-02", "attached", "--source", new)
        self.says([f"| answer in | lawyer answered on 2033-05-02 ({new}), not read yet: {new}; read it", f"- {new}: certificate scan. Not read yet"], ["**brother**"], "2033-05-20")
        self.log("mark-read", "--id", new, "--on", "2033-05-20")
        page = self.page("2033-05-20")
        self.assertIn("**brother**: G01:", page)                                 # read, and brother was asked after it came
        self.assertNotIn(f"- {new}:", page)

    def test_an_answer_dated_before_its_ask_is_refused(self):
        self.ask("G01")
        self.assertIn("before the day this ask was sent", self.answer(1, "2033-04-04", "here", "--nothing-more", code=2).stderr)

    def test_the_item_that_left_a_gap_open_does_not_close_it_alone(self):
        for gap, row, *says in ("G01", 1, "--left", "the will"), ("G02", 2, "--nothing-more"):
            self.ask(gap)
            new = self.paper("Notary: a message", "notary", read="2033-05-02")
            self.answer(row, "2033-05-02", "I will send it, or I do not have it", "--source", new, *says)
            self.log("close-gap", "--gap", gap, "--by", new, "--on", "2033-05-03", code=3)
            self.answer(row, "2033-05-03", "the lawyer says it is enough", "--source", new, "--more")
            self.log("close-gap", "--gap", gap, "--by", new, "--on", "2033-05-03")

    def test_the_shareable_page_warns_as_the_private_one_does(self):
        html = self.dir / "page.html"
        self.ask("G01", due="2033-05-02")
        self.ask("G01", due="2033-05-05", sent="2033-05-03")
        def warned():
            self.assertEqual(self.py(MD / "build_docket.py", html, "--today", "2033-05-20").returncode, 0)
            return html.read_text(encoding="utf-8").count("No answer yet to your ask")
        self.assertEqual(warned(), 2)
        self.answer(1, "2033-05-04", "here", "--source", "D002")
        self.assertEqual(warned(), 0)
        self.answer(2, "2033-05-06", "I post it on the 20th", "--left", "the will", "--left-by", "2033-05-20")
        self.ask("G01", due="2033-05-15", sent="2033-05-10")            # a reminder before the promised day
        self.assertEqual(warned(), 0)
        self.answer(2, "2033-05-06", "no, on the 18th", "--more", "--left", "the will", "--left-by", "2033-05-18")
        self.assertEqual(warned(), 1)

    def test_a_damaged_record_says_what_to_do(self):
        self.rec.write_text('{"meta":{', encoding="utf-8")
        self.assertIn("last good copy", self.log("mark-read", "--id", "D001", "--on", "2033-05-04", code=2).stderr)
        self.assertIn("last good copy", self.py(DU / "where_it_stands.py", self.out).stderr)

    def test_the_person_who_was_asked_gets_the_follow_up(self):
        self.ask("G02", to="cousin Mei", due="2033-05-02")                       # the gap itself names Lena
        later = self.page().split("## Ask next")[1]
        self.assertIn("**cousin Mei**: G02:", later)
        self.assertNotIn("**Lena**", later)

    def test_what_is_left_belongs_to_one_gap_and_more_can_follow(self):
        self.ask("G01", "G02")
        answer = ["answer-ask", "--row", "1", "--answered-on", "2033-05-03", "--answer", "the certificate; the will later", "--source", "D002", "--left", "the will"]
        self.log(*answer, code=2)                                                # for which of the two?
        self.log(*answer, "--gap", "G03", code=2)
        self.log(*answer, "--gap", "G01", "G02", code=2)
        self.log(*answer, "--more", "--gap", "G01", code=2)
        self.assertIn("G02", self.log(*answer, "--gap", "G01").stdout)                 # it says that G02 has no answer yet
        self.answer(1, "2033-05-03", "the certificate", "--source", "D002", "--gap", "G02", "--more")
        page = self.page()
        self.assertEqual(page.count("still open: the will"), 1)
        self.assertIn("| G02 | Certified death certificate | answer in |", page)
        self.assertIn("G01: the will (follow up by 2033-05-10).", page)
        self.assertNotIn("G02:", page)
        new = self.paper("Will", "notary", read="2033-05-04")
        first = self.record()["asks"][0]["answer"]
        self.answer(1, "2033-05-04", "here it is", "--gap", "G01", "--source", new, code=3)
        self.answer(1, "2033-05-04", "here it is", "--gap", "G01", "--source", new, "--more")
        self.assertEqual(self.record()["asks"][0]["answer"], first)
        self.assertIn(f"still open: the will; notary answered on 2033-05-04 ({new}); read it", self.page())

    def test_ids_are_kept_and_new_ones_follow(self):
        d = self.record()
        d["gaps"][1]["id"] = "G07"
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        self.log("add-gap", "--item", "x", "--who", "you", "--settled-by", "y")
        self.assertEqual([g["id"] for g in self.record()["gaps"]], ["G08", "G07", "G09", "G10"])
        d["gaps"][0]["id"] = "G07"
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        self.log("add-gap", "--item", "x", "--who", "you", "--settled-by", "y", code=2)
        d["gaps"][0]["id"] = 1                                                    # numbered by hand
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        self.page()

    def test_a_contact_is_refused(self):
        self.log("add-gap", "--item", "call 020 7946 0958", "--who", "you", "--settled-by", "y", code=3)
        self.ask("G01")
        self.log("answer-ask", "--row", "1", "--answered-on", "2033-05-03", "--answer", "ok", "--left", "mail a" + "@b.example", code=3)

    def test_an_ask_without_a_gap_may_have_been_for_one(self):
        self.log("add-ask", "--ask", "Any news?", "--to", "Omar", "--channel", "mail", "--sent-on", "2033-05-01", "--follow-up-by", "2033-05-10")
        page = self.page()
        self.assertNotIn("nobody asked yet", page)            # nobody knows that while this ask is open
        self.assertIn("notary (first see below whether an ask was already for it)", page)
        self.assertIn("follow up by 2033-05-10 (row 1)", page.split("## Asks that name no gap")[1])
        self.answer(1, "2033-05-02", "here", "--source", "D002")                    # answered, and still nobody knows for which gap
        self.assertIn("link-ask --row N", self.page())
        self.log("link-ask", "--row", "1", "--gap", "G02")
        self.says(["| G02 | Certified death certificate | answer in | Omar answered on 2033-05-02 (D002)", "| G01 | Full will, all 5 pages | not asked | nobody asked yet |"])
        self.log("link-ask", "--row", "1", "--gap", "G01")                          # it was for that one too
        self.assertNotIn("nobody asked yet |\n| G02", self.page())

    def test_a_message_settles_a_gap_only_by_its_words(self):
        new = json.loads(self.log("add-evidence", "--kind", "chat", "--title", "Lawyer", "--received-from", "lawyer", "--read-on", "2033-05-02").stdout)["id"]
        close = ("close-gap", "--gap", "G03", "--by", new, "--on", "2033-05-03")
        self.assertIn("quote them with --words", self.log(*close, code=3).stderr)
        self.log(*close, "--words", " ", code=3)
        self.log(*close, "--words", "the case number is 44 of 2033")
        self.assertIn(f"| closed | closed on 2033-05-03 by {new} |", self.page())

    def test_a_paper_nobody_read_stays_in_sight_when_a_line_cites_it(self):
        new = self.paper("Court notice", "lawyer")
        d = self.record()
        d["chronology"].append({**d["chronology"][0], "id": "E99", "evidence": [new]})
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        self.assertIn(f"- {new}: Court notice. Not read yet", self.page())
        self.log("mark-read", "--id", new, "--on", "2033-05-04")
        self.assertNotIn(f"- {new}: ", self.page())

    def test_on_one_day_the_later_ask_decides_what_is_left(self):
        new = self.paper("Will", "notary", read="2033-05-03")
        self.ask("G01")
        self.ask("G01")
        self.answer(1, "2033-05-03", "will send", "--left", "the will")
        self.answer(1, "2033-05-03", "here it is", "--source", new, "--more")
        self.answer(2, "2033-05-03", "page 5 is missing", "--source", new, "--left", "page 5")
        self.log("close-gap", "--gap", "G01", "--by", new, "--on", "2033-05-04", code=3)

    def test_the_page_never_overwrites_the_record_or_a_strange_file(self):
        other = self.dir / "other.md"
        self.page()
        self.paper("first paper", "x")
        self.page()                                                  # the same case with one more paper
        self.out.write_text(self.out.read_text(encoding="utf-8") + "my own line\n", encoding="utf-8")
        self.py(DU / "where_it_stands.py", other)
        self.rec.write_text(json.dumps({**self.record(), "meta": {**self.record()["meta"], "case_id": "another"}}), encoding="utf-8")
        for out in (self.out, self.rec, self.dir / "x.html", other):
            before = out.read_bytes() if out.exists() else b""
            self.assertEqual(self.py(DU / "where_it_stands.py", out).returncode, 3, out)
            self.assertEqual(out.read_bytes() if out.exists() else b"", before)

    def test_a_change_waits_for_the_one_being_saved(self):
        lock = Path(str(self.rec.resolve()) + ".saving")
        lock.write_text("", encoding="utf-8")
        before = self.rec.read_bytes()
        self.assertIn("run this again", self.log("mark-read", "--id", "D001", "--on", "2033-05-04", code=3).stderr)
        self.assertEqual(self.rec.read_bytes(), before)
        lock.unlink()
        self.log("mark-read", "--id", self.paper("scan", "x"), "--on", "2033-05-04")
        self.log("mark-read", "--id", "D001", "--on", "2033-05-04", code=2)          # it was read before
        self.assertFalse(lock.exists())

    def test_the_two_copies_of_the_saving_code_are_the_same(self):
        cut = lambda p: p.read_text(encoding="utf-8").split("@contextlib.contextmanager\n")[1].split("def signed(")[0].strip()  # noqa: E731
        self.assertEqual(cut(DU / "safe_files.py"), cut(MD / "people_papers.py"))

    def test_bad_shapes_exit_2(self):
        for body in ("[]", "7", "{", '{"gaps": 5}', '{"asks": [3]}', '{"asks": [{"sent_on": "3 May"}]}'):
            self.rec.write_text(body, encoding="utf-8")
            r = self.py(DU / "where_it_stands.py", self.out)
            self.assertEqual(r.returncode, 2, body)
            self.assertTrue(r.stderr.strip())


if __name__ == "__main__":
    unittest.main()
