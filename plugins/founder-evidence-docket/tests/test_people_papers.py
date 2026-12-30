"""People and papers: each point the check makes, and each near miss it must stay quiet on. Invented data."""
import contextlib
import copy
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _paths import MD

sys.path.insert(0, str(MD))
import people_papers  # noqa: E402

GOOD = {"documents": [{"id": "D007"}, {"id": "D008"}, {"id": "D009"}], "people": [{"role": "sister", "name": "Hilde Quill", "lives_in": "NO", "must_sign": True, "papers": [
             {"kind": "passport", "doc": "D007", "opened_on": "2033-05-01", "valid_to": "2038-01-03", "name_as_printed": "QUILL, Hilde Anna", "held_by": "Hilde Quill"},
             {"kind": "identity card", "doc": "D008", "opened_on": "2033-05-01", "valid_to": "2036-01-03",
              "name_as_printed": "Quill Hilde Anna", "address_is": "current"}], "needed": ["passport", "identity card"]}], "searches": []}


def whole(person, paper, *where, **more):
    return {"person": person, "for": paper, "where": list(where), "from": "2019-01-01", "to": "2033-05-04", "from_first_message": True, "everywhere": True, **more}


class PeoplePapers(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.docket, self.rec, self.out = (Path(t.name) / x for x in ("docket.json", "people.json", "people.md"))
        self.d = copy.deepcopy(GOOD)
        self.sister = self.d["people"][0]
        self.passport, self.card = self.sister["papers"]

    def save(self, d):
        """The register goes into the docket record, the rows into the people file."""
        rows = {k: d[k] for k in ("people", "searches") if k in d}
        self.docket.write_text(json.dumps({k: v for k, v in d.items() if k not in rows}), encoding="utf-8")
        self.rec.write_text(json.dumps({"people": [], "searches": [], **rows}), encoding="utf-8") if rows else self.rec.unlink(missing_ok=True)

    def add(self, *args):
        r = subprocess.run([sys.executable, "-B", str(MD / "people_papers.py"), str(self.docket), str(self.rec), *args], capture_output=True, text=True, encoding="utf-8")
        self.assertNotIn("Traceback", r.stderr)
        return r

    def go(self, d=None, *extra):
        self.save(d or self.d)
        return self.add("page", str(self.out), "--today", "2033-05-04", *extra), (self.out.read_text(encoding="utf-8") if self.out.exists() else "")

    def page(self):
        r, page = self.go()
        self.assertEqual(r.returncode, 0, r.stderr)
        return page

    def test_clean_record_is_quiet(self):
        # comma, case and order of family name differ between the two papers: none of that is a difference
        self.assertRegex(self.page(), "(?s)- Nothing to look at.*- Nothing to ask for")
        self.sister["papers"] = [{"kind": "library book", "doc": "D009", "opened_on": "2033-05-01"}, {"kind": "library card", "promised_on": "2033-05-01"}]
        page = self.page()
        self.assertNotIn("No last valid day", page)
        self.assertIn("Must sign, and no identity paper is written here", page)

    def test_a_name_makes_no_link_or_picture_in_the_page(self):
        self.sister["name"] = self.passport["held_by"] = "Hilde ![x](http://a.example/x.png)<img> www.a.example"
        page = self.page().split("<!--")[0]
        self.assertFalse(set("[]<>") & set(page) or "://" in page or "www." in page)

    def test_ended_and_ending_soon(self):
        self.card["valid_to"], self.passport["valid_to"] = "2033-05-03", "2033-10-31"  # exactly 180 days
        page = self.page()
        for says in ("identity card ended on 2033-05-03", "passport ends on 2033-10-31, in 180 days", "**Hilde Quill**: the new identity card, if there is one"):
            self.assertIn(says, page)

    def test_last_valid_day_and_the_day_after_the_window_are_quiet(self):
        for end in ("2033-11-01", "2033-05-04"):          # 181 days; still valid today
            self.card["valid_to"] = end
            self.assertNotIn("identity card end" + ("ed" if end < "2033-06" else "s"), self.page())

    def test_names_order_and_spelling(self):
        for printed, says in ("Anna Hilde Quill", "the same words in another order"), ("Hilda Anna Quill", "is written differently"):
            self.card["name_as_printed"] = printed
            self.assertIn(says, self.page())

    def test_an_old_address_is_said_and_never_stored(self):
        self.card["address_is"] = "old"
        self.assertIn("The address on the identity card is not where they live now", self.page())
        self.card["address_is"] = "unknown"
        self.assertIn("Ask whether the address on the identity card is where they live now", self.page())
        self.card.update(address_is="4 Lake Row, Norby", opened_on=None)
        r, _ = self.go()
        self.assertTrue(r.returncode == 2 and "Lake" not in r.stderr, r.stderr)

    def test_not_opened_unregistered_and_one_file_under_two_people(self):
        self.passport.pop("opened_on")
        self.card["doc"] = "D099"
        self.d["people"].append({"role": "brother", "papers": [{"kind": "passport", "doc": "D007"}]})
        page = self.page()
        for says in ("Open D007 before saying whose passport it is", "D099 (identity card) is not in the register",
                     "D007 is also listed under brother", "D007 is also listed under Hilde Quill"):
            self.assertIn(says, page)

    def test_nobody_is_asked_while_one_scan_stands_under_two_people(self):
        self.passport.update(valid_to="2033-05-03", still_to_come="page 2")
        self.d["people"].append({"role": "brother", "papers": [dict(self.passport, name_as_printed="Joss"), {**self.card, "doc": "D009"}]})
        page = self.page()
        self.assertIn("- Nothing to ask for.", page)
        self.assertEqual(page.count("A scan of two papers: register each."), 2)
        self.assertNotRegex(page, "The name on|held, D007|new one")

    def two_passports(self, **second):
        self.d["documents"].append({"id": "D010"})
        self.passport.update(valid_to="2033-06-01", country="Norland")
        self.sister["papers"].insert(0, {"kind": "passport", "country": "Westria", "doc": "D010", "opened_on": "2033-05-01",
                                         "valid_to": "2040-01-03", "name_as_printed": "Hilda Quill", **second})

    def test_passports_of_two_countries_are_both_checked(self):
        self.two_passports()
        page = self.page()
        self.assertNotIn("replaced", page)
        self.assertIn("The passport (Norland) ends on 2033-06-01", page)
        self.assertIn("name on the passport (Norland), D007, is written differently than on the passport (Westria), D010", page)

    def test_a_paper_is_set_aside_only_when_its_row_names_the_opened_paper_that_replaced_it(self):
        self.two_passports(country="Norland")
        self.passport["replaced_by"] = "D010"
        page = self.page()
        self.assertIn("held, D007, replaced by D010", page)
        self.assertNotIn("ends on 2033-06-01", page)
        self.d["people"].append({"role": "brother", "papers": [{"kind": "passport", "doc": "D010"}]})
        self.assertIn("ends on 2033-06-01", self.page())                                      # whose is the new one?
        self.d["people"].pop()
        self.passport.pop("opened_on")
        self.assertIn("NOT opened, replaced by D010 | not checked |", self.page())
        for bad in ({"country": "Westria"}, {"country": "Norland", "kind": "deed"}, {"kind": "passport", "opened_on": None}, {"opened_on": "2033-05-01", "doc": "D099"}):
            self.sister["papers"][0].update(bad)
            self.assertEqual(self.go()[0].returncode, 2, bad)

    def test_two_papers_that_replace_each_other_are_refused(self):
        self.two_passports(country="Norland", replaced_by="D007")
        self.passport["replaced_by"] = "D010"
        self.assertIn("is replaced by a paper that it replaces itself", self.go()[0].stderr)
        self.sister["papers"].append({**self.passport, "doc": "D008", "replaced_by": "D007"})       # one more that leads into the ring
        self.assertIn("is replaced by a paper that it replaces itself", self.go()[0].stderr)

    def test_a_needed_paper_is_met_by_its_words(self):
        self.sister["needed"] = ["passport", "Norland passport"]
        self.passport["country"] = "Norland"
        self.assertIn("- Nothing to look at.", self.page())
        self.sister["needed"] = ["Westria passport"]       # a passport of another country does not meet it
        self.assertIn("| Westria passport | NOT LOOKED FOR yet", self.page())
        self.passport["country"] = "Westria"
        self.assertIn("- Nothing to look at.", self.page())
        self.passport.pop("country")
        self.assertIn("If D007 is the Westria passport, write its country (--country); if not", self.page())
        self.passport.pop("doc")
        self.passport["promised_on"] = "2033-04-01"
        self.assertIn("If the promised one is the Westria passport", self.page())
        self.passport["doc"], self.sister["needed"] = "D007", ["birth certificate"]
        self.passport["kind"] = "application for birth certificate"          # asking for it is not having it
        self.assertIn("| birth certificate | NOT LOOKED FOR yet", self.page())
        self.sister["needed"], self.passport["kind"] = ["transfer from mother to son"], "transfer from son to mother"
        self.d["searches"] = [whole("sister", "transfer from son to mother", "mail")]                      # the order of the words counts
        self.assertIn("| transfer from mother to son | NOT LOOKED FOR yet", self.page())

    def test_a_row_without_a_file_is_looked_for_before_anyone_is_asked(self):
        self.sister["papers"].append({"kind": "birth certificate"})
        for needed in ([], ["birth certificate"]):
            self.sister["needed"] = needed
            page = self.page()
            self.assertEqual(page.count("| birth certificate | NOT LOOKED FOR yet"), 1)
            self.assertIn("- Nothing to ask for.", page)

    def test_names_in_other_scripts(self):
        same = [("O'Neil Quill", "ONeil Quill"), ("\u738b\u5c0f\u660e", "\u738b \u5c0f\u660e"), ("Jos\u00e9 Quill", "JOSE Quill"),
                ("\u0639\u0644\u06cc", "\u0639\u0644\u064a"), ("\u0645\u064f\u062d\u0645\u062f", "\u0645\u062d\u0645\u062f")]
        other = [("\u0938\u0940\u0924\u093e", "\u0938\u0942\u0924\u0940"), ("\u0930\u0940\u092e\u093e", "\u0930\u0942\u092e\u093e"),
                 ("\u0410\u043d\u0434\u0440\u0435\u0438", "\u0410\u043d\u0434\u0440\u0435\u0439"), ("\u304c", "\u304b"), ("\u09b0\u09bf\u09a8\u09be", "\u09b0\u09be\u09a8\u09c1")]
        for a, b in same + other:
            self.passport["name_as_printed"], self.card["name_as_printed"] = a, b
            self.assertEqual("The name on the" in self.page(), (a, b) in other, (a, b))

    def test_two_people_with_one_label_are_refused_and_a_search_names_one_person(self):
        self.d["people"] += [{"role": "brother", "name": "Joss"}, {"role": "brother", "name": "Piet", "needed": ["will"]}]
        self.d["searches"] = [whole("Piet", "will", "C1")]
        self.assertIn("| will | not found in C1", self.page())
        for person in ("brother", "Pete"):                # fits two people, fits nobody
            self.d["searches"][0]["person"] = person
            self.assertEqual(self.go()[0].returncode, 2, person)
        self.d["searches"] = []
        del self.d["people"][1]["name"], self.d["people"][2]["name"]
        self.assertEqual(self.go()[0].returncode, 2)

    def test_search_without_places_or_years_is_refused(self):
        for bad in ({"where": []}, {"where": ["C1"], "to": None}, {"where": "C1"}, {"to": "2018-01-01"}, {"where": ["C1 (C2 not searched)"]}):
            self.d["searches"] = [{"person": "sister", "for": "will", "where": ["C1"], "from": "2019-01-01", "to": "2033-05-04", **bad}]
            self.assertEqual(self.go()[0].returncode, 2, bad)

    def test_a_search_that_left_something_out_is_not_enough_to_ask(self):
        self.d["chats"] = [{"id": "C1"}, {"id": "C2"}]
        self.sister["needed"].append("birth certificate")
        page = self.page()
        self.assertIn("NOT LOOKED FOR yet", page)
        self.assertNotIn("missing", page.lower())
        self.assertIn("- Nothing to ask for.", page)       # look first, then ask
        full = whole("sister", "birth certificate", "C1", "C2", "family mail", to="2033-04-20")
        self.d["searches"] = [full]
        self.assertIn("not found in C1, C2, family mail, 2019-01-01 to 2033-04-20", self.page())
        self.assertIn("**Hilde Quill**: the birth certificate", self.page())
        for change, says in (({"for": "certificate"}, "NOT LOOKED FOR yet"), ({"where": ["C1"]}, "C2 not searched"),
                             ({"to": "2033-04-19"}, "it stops on 2033-04-19"), ({"for": "application for birth certificate"}, "NOT LOOKED FOR yet"),
                             ({"everywhere": False}, "nobody has said that no other chat, mailbox or folder is left"), ({"from_first_message": False}, "not at the first message")):
            self.d["searches"] = [{**full, **change}]
            page = self.page()
            self.assertNotIn("| not found in", page)
            self.assertIn(says, page)
            self.assertIn("- Nothing to ask for.", page, change)

    def test_a_paper_nobody_opened_gives_no_dates_and_no_ask(self):
        self.passport.update(valid_to="2033-01-01", still_to_come="the photo page")
        for change in ({"opened_on": None}, {"opened_on": "2033-05-01", "doc": "D099"}):
            self.passport.update(change)
            page = self.page()
            self.assertNotIn("ended on", page)
            self.assertIn("- Nothing to ask for.", page)

    def test_a_date_after_today_counts_for_nothing(self):
        self.passport.update(opened_on="2099-01-01", valid_to="2033-01-01")
        self.sister["papers"].append({"kind": "deed", "promised_on": "2098-01-01"})
        page = self.page()
        for says in ("listed as D007, NOT opened", "opened on 2099-01-01, which is after today", "promised on 2098-01-01, which is after today", "- Nothing to ask for."):
            self.assertIn(says, page)

    def test_a_write_protected_record_is_refused_and_leaves_nothing_behind(self):
        if os.name != "nt" and os.geteuid() == 0:
            self.skipTest("root may write everything")
        self.start(people=[{"role": "w"}])
        self.rec.chmod(0o444)
        self.assertIn("write-protected", self.do(["add-person", "--role", "x"], 3))
        self.rec.chmod(0o644)
        self.do(["add-person", "--role", "x"], 0)

    def test_two_changes_at_once_never_lose_one(self):
        self.start()
        run = [subprocess.Popen([sys.executable, "-B", str(MD / "people_papers.py"), str(self.docket), str(self.rec), "add-person", "--role", f"r{n}"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE) for n in range(8)]
        done = [p.communicate() and p.returncode for p in run]
        self.assertTrue(len(self.people()) == done.count(0) > 0, done)
        self.assertEqual(sorted(p.name for p in self.rec.parent.iterdir()), ["docket.json", "people.json"])

    def in_process(self, *args):
        with contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
            return people_papers.main([str(self.docket), str(self.rec), *map(str, args)]), err.getvalue()

    def test_what_somebody_writes_while_the_page_is_made_stays(self):
        self.page()
        build = people_papers.build
        for there in (True, False):
            with mock.patch.object(people_papers, "build", lambda *a: self.out.write_text("my own words", encoding="utf-8") and build(*a)):
                self.assertEqual(self.in_process("page", self.out)[0], 3)
            self.assertEqual(self.out.read_text(encoding="utf-8"), "my own words")
            self.out.unlink()
        self.assertFalse(Path(str(self.out.resolve()) + ".saving").exists())

    def test_a_write_that_breaks_off_puts_the_old_text_back(self):
        self.save(self.d)
        for rows, trouble in ({"people": GOOD["people"], "searches": []}, [None, OSError("disk full"), None]), ({"people": [{"role": "T\ud800"}], "searches": []}, None):
            self.rec.write_text(json.dumps(rows), encoding="utf-8")
            before = self.rec.read_bytes()
            with mock.patch("os.fsync", side_effect=trouble):
                self.assertEqual(self.in_process("add-person", "--role", "x")[0], 2)
            self.assertEqual(self.rec.read_bytes(), before)
        with mock.patch("os.fsync", side_effect=[OSError("disk full"), None]):
            self.assertEqual(self.in_process("page", self.out)[0], 2)
        self.save(self.d)
        seen, before = [], self.rec.read_bytes()
        with mock.patch("os.fsync", side_effect=lambda _: seen.append(Path(str(self.rec.resolve()) + ".saving").read_bytes())):
            self.assertEqual(self.in_process("add-person", "--role", "x")[0], 0)
        self.assertEqual(seen, [before, before])          # while the file is written, its old text is beside it
        self.assertEqual(sorted(p.name for p in self.rec.parent.iterdir()), ["docket.json", "people.json"])
        before = self.rec.read_bytes()
        with mock.patch("os.fsync", side_effect=[None, OSError("gone"), OSError("gone")]):
            self.assertEqual(self.in_process("add-person", "--role", "y")[0], 3)
        self.assertEqual(self.rec.with_name("people.json.before").read_bytes(), before)

    def test_the_rows_live_in_a_file_of_their_own(self):
        self.start()
        before = self.docket.read_bytes()
        self.do(["add-person", "--role", "sister", "--name", "Hilde Quill"])
        self.assertEqual(self.docket.read_bytes(), before)
        for name, body in (("docket.json", before), ("other.json", b'{"accounts": []}'), ("new.json", b"{}"), ("rows.txt", b"")):
            self.rec = self.docket.with_name(name)
            self.rec.write_bytes(body)
            self.do(["add-person", "--role", "x"], 3)
            self.assertEqual(self.rec.read_bytes(), body)

    @unittest.skipIf(os.name == "nt", "access rights of this kind exist on Linux and macOS")
    def test_access_rights_stay_as_they_are(self):
        self.start()
        self.do(["add-person", "--role", "w"])
        self.assertEqual(self.rec.stat().st_mode & 0o777, 0o600)      # a new file is for its owner
        same_file = self.rec.stat().st_ino                            # so owner, group and access lists stay too
        self.do(["add-person", "--role", "x"])
        self.assertEqual((self.rec.stat().st_ino, self.rec.stat().st_mode & 0o777), (same_file, 0o600))
        self.rec.chmod(0o640)
        self.do(["add-person", "--role", "y"])
        self.assertEqual(self.rec.stat().st_mode & 0o777, 0o640)
        self.page()
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)      # a new page is for its owner
        self.rec.with_name("link.md").symlink_to(self.out)
        self.do(["page", str(self.rec.with_name("link.md"))], 3)

    def test_the_page_never_overwrites_the_record_or_a_strange_file(self):
        self.assertEqual(self.page(), self.page())        # its own earlier page may be written again
        for other in ("", "# People and papers, as of our reunion\n\nmy notes\n", self.out.read_text(encoding="utf-8").replace("Hilde", "Hilda")):
            self.out.write_text(other, encoding="utf-8")
            self.assertEqual(self.go()[0].returncode, 3)
            self.assertEqual(self.out.read_text(encoding="utf-8"), other)
        self.out.unlink()
        before = self.rec.read_bytes()
        md = self.rec.with_name("notes.md")
        md.write_text("my notes", encoding="utf-8")
        for out in (self.rec, self.docket, md, self.rec.with_name("x.txt")):
            self.do(["page", str(out)], 3)
        self.assertIn("there is no folder", self.do(["page", str(self.rec.parent / "nowhere" / "x.md")], 2))
        self.assertEqual((self.rec.read_bytes(), md.read_bytes()), (before, b"my notes"))

    def test_rows_are_checked_before_they_are_saved(self):
        self.start(people=[{"role": "sister", "name": "Hilde Quill"}])
        before = self.rec.read_bytes()
        for bad in ("the back, no. 12345" + "-6789012-3", "the back, 2033-00-39"):
            self.assertIn("nothing saved", self.do(["add-paper", "--person", "sister", "--kind", "passport", "--doc", "D001", "--still-to-come", bad], 3))
        self.do(["add-paper", "--person", "cousin", "--kind", "passport"], 2)
        self.assertEqual(self.rec.read_bytes(), before)

    def test_a_paper_answers_its_promise_and_two_passports_on_one_scan_are_both_kept(self):
        self.start()
        self.add("add-person", "--role", "sister", "--name", "Hilde Quill", "--lives-in", "NO", "--needs", "passport")
        base = ["add-paper", "--person", "sister", "--kind", "passport"]
        self.assertEqual(self.add(*base, "--country", "Norland", "--promised-on", "2033-05-01").returncode, 0)
        for country, end in (("Norland", "2033-06-01"), ("Westria", "2041-01-01")):
            self.assertEqual(self.add(*base, "--country", country, "--doc", "D001", "--opened-on", "2033-05-03", "--valid-to", end).returncode, 0)
        self.assertEqual(self.add("add-person", "--role", "sister", "--name", "Hilde Quill", "--lives-in", "WE", "--needs", "birth certificate").returncode, 0)
        d = self.saved()
        self.assertEqual([(p["country"], p["valid_to"]) for p in d["people"][0]["papers"]], [("Norland", "2033-06-01"), ("Westria", "2041-01-01")])
        self.assertEqual((len(d["people"]), d["people"][0]["lives_in"], d["people"][0]["needed"]), (1, "WE", ["passport", "birth certificate"]))
        self.assertIn("- Nothing to ask for.", self.go(d)[1])

    def do(self, line, code=0):
        r = self.add(*line)
        self.assertEqual(r.returncode, code, (line, r.stdout, r.stderr))
        return r.stdout + r.stderr

    def start(self, **more):
        self.save({"documents": [{"id": "D001"}, {"id": "D002"}], **more})

    def saved(self):
        return {**json.loads(self.docket.read_text(encoding="utf-8")), **json.loads(self.rec.read_text(encoding="utf-8"))}

    def people(self):
        return self.saved()["people"]

    def now(self):
        return self.go(self.saved())[1]

    def test_a_row_given_again_is_changed_and_never_doubled(self):
        self.start()
        self.assertIn("New: sister", self.do(["add-person", "--role", "sister", "--needs", "passport"]))
        self.assertIn("Changed: Hilde Quill", self.do(["add-person", "--role", "sister", "--name", "Hilde Quill", "--was", "sister", "--must-sign"]))
        self.assertIn("Changed: Hilde Quill", self.do(["add-person", "--role", "sister", "--needs", "birth certificate"]))
        self.assertEqual([(p["name"], p["needed"]) for p in self.people()], [("Hilde Quill", ["passport", "birth certificate"])])
        self.do(["add-person", "--role", "sister", "--name", "Lena Quill"])
        self.assertIn("which with --name", self.do(["add-person", "--role", "sister", "--must-sign"], 2))
        paper = ["add-paper", "--person", "Hilde Quill", "--kind", "passport", "--doc", "D001"]
        self.assertIn("New", self.do([*paper, "--country", "Norland"]))
        self.assertIn("Changed", self.do([*paper, "--opened-on", "2033-05-01", "--valid-to", "2040-01-01"]))   # no country given
        self.assertEqual(len(self.people()[0]["papers"]), 1)
        self.assertEqual(self.people()[0]["papers"][0]["country"], "Norland")

    def test_a_field_can_be_emptied_and_a_row_taken_back(self):
        self.start()
        self.do(["add-person", "--role", "sister", "--must-sign", "--needs", "will"])
        self.do(["add-person", "--role", "brother"])
        card = ["add-paper", "--person", "sister", "--kind", "identity card", "--doc", "D001"]
        self.do([*card, "--opened-on", "2033-05-01", "--valid-to", "2040-01-01", "--still-to-come", "the back"])
        self.assertIn("the back of the identity card", self.now())
        self.do([*card, "--clear", "still-to-come"])
        self.assertIn("--clear takes", self.do([*card, "--clear", "the-back"], 2))
        self.do(["add-person", "--role", "sister", "--clear", "needs", "must-sign"])
        self.assertIn("- Nothing to ask for.", self.now())
        self.assertNotIn("needed", self.people()[0])
        self.do(["add-paper", "--person", "brother", "--kind", "identity card", "--doc", "D001"])       # the wrong person
        self.do(["remove-paper", "--person", "brother", "--kind", "identity card"], 2)                  # which one? it has a file
        self.do(["remove-paper", "--person", "brother", "--kind", "identity card", "--doc", "D001", "--country", "Westria"], 2)     # nobody said so
        self.do(["remove-paper", "--person", "brother", "--kind", "identity card", "--doc", "D001"])
        self.assertEqual(self.people()[1]["papers"], [])
        self.do(["remove-person", "--person", "brother"])
        self.do(["remove-person", "--person", "sister"])
        self.assertEqual(self.people(), [])
        self.assertIn("Nobody is in the people file.", self.now())

    def test_a_change_without_the_file_number_finds_the_one_row_and_clear_never_makes_one(self):
        self.start()
        self.do(["add-person", "--role", "sister"])
        card = ["add-paper", "--person", "sister", "--kind", "identity card"]
        self.do([*card, "--clear", "still-to-come"], 2)
        self.do(["add-person", "--role", "aunt", "--clear", "needs"], 2)
        self.do([*card, "--doc", "D001", "--opened-on", "2033-05-01", "--still-to-come", "the back"])
        self.assertIn("Changed", self.do([*card, "--clear", "still-to-come"]))
        self.assertIn("New", self.do([*card, "--promised-on", "2033-05-02"]))                 # a newer card is promised
        self.do([*card, "--doc", "D002", "--opened-on", "2033-05-03"])                        # and comes
        self.assertEqual([p["doc"] for p in self.people()[0]["papers"]], ["D001", "D002"])
        self.assertIn("2 rows fit", self.do([*card, "--held-by", "sister"], 2))
        self.assertIn("not given in the same command", self.do([*card, "--doc", "D002", "--clear", "doc"], 2))
        row = ["add-paper", "--person", "sister", "--kind", "passport"]
        self.do([*row, "--country", "Westria", "--promised-on", "2033-05-02"])
        self.assertIn("say --country Westria if this is it", self.do([*row, "--doc", "D001"], 2))
        self.do([*row, "--country", "Westria", "--doc", "D001", "--opened-on", "2033-05-03", "--valid-to", "2033-05-03"])
        self.do([*row, "--country", "Westria", "--doc", "D001", "--no-end-date"])
        self.assertNotIn("valid_to", self.people()[0]["papers"][-1])

    def test_the_holder_of_the_original_is_asked(self):
        self.sister["papers"].append({"kind": "birth certificate", "held_by": "Sara Vale"})
        self.assertIn("| birth certificate | NOT LOOKED FOR yet | - | Sara Vale |", self.page())
        self.d["searches"] = [whole("sister", "birth certificate", "mail")]
        page = self.page()                                                        # nobody knows her: is she alive?
        self.assertIn("Sara Vale, who should have the birth certificate, fits no one person here", page)
        self.assertIn("- Nothing to ask for.", page)
        self.d["people"].append({"role": "cousin", "name": "Sara Vale"})
        page = self.page()
        self.assertIn("**Sara Vale**: the birth certificate of Hilde Quill.", page)
        self.assertNotIn("**Hilde Quill**", page)
        self.sister["died"] = True                                                # the holder can still be asked
        self.assertIn("**Sara Vale**: the birth certificate of Hilde Quill.", self.page())

    def test_only_somebody_in_the_table_can_hold_a_paper(self):
        self.start(people=[{"role": "sister"}, {"role": "late father", "name": "Omar Vale", "died": True}, {"role": "uncle", "name": "Ali Vale"}])
        deed = ["add-paper", "--person", "sister", "--kind", "deed", "--promised-on", "2026-01-01", "--held-by"]
        for who in ("father", "Dad", "herself", "uncle Tom", "Vale", "ali"):             # a part of a name is nobody
            self.assertIn("add-person first", self.do([*deed, who], 2))
        self.do([*deed, "uncle"])
        self.assertEqual(self.people()[0]["papers"][0]["held_by"], "Ali Vale")
        self.do(["add-person", "--role", "uncle", "--name", "Ali Khan Vale", "--was", "Ali Vale"])
        self.assertIn("**Ali Khan Vale**: the deed (promised on 2026-01-01) of sister.", self.now())
        self.do([*deed, "late father"])
        page = self.now()
        self.assertIn("Omar Vale had it and has died", page)
        self.assertIn("- Nothing to ask for.", page)

    def test_a_father_and_a_son_with_one_name_stay_two(self):
        self.start()
        self.do(["add-person", "--role", "brother", "--name", "Omar Vale", "--must-sign"])
        self.assertIn("--was", self.do(["add-person", "--role", "late father", "--name", "Omar Vale", "--died"], 2))
        self.do(["add-person", "--role", "late father", "--name", "Omar Vale the elder", "--died"])
        self.do(["add-person", "--role", "elder brother", "--name", "Omar Vale", "--was", "Omar Vale"])
        self.assertEqual([(p["role"], p.get("died")) for p in self.people()], [("elder brother", None), ("late father", True)])

    def test_a_namesake_is_not_asked_when_the_holder_is_taken_out(self):
        self.start(people=[{"role": "uncle", "name": "Karl Quill"}, {"role": "cousin", "name": "Karl Quill Junior"}, {"role": "sister"}])
        self.do(["add-paper", "--person", "sister", "--kind", "deed", "--promised-on", "2033-01-01", "--held-by", "uncle"])
        self.assertIn("deed of sister", self.do(["remove-person", "--person", "uncle"], 2))
        self.do(["add-paper", "--person", "sister", "--kind", "deed", "--clear", "held-by"])
        self.do(["remove-person", "--person", "uncle"])
        self.assertIn("- **sister**: the deed (promised", self.now())

    def test_a_new_passport_that_is_here_in_any_state_is_not_asked_for(self):
        self.passport.update(valid_to="2033-01-01", country="Norland")
        self.assertIn("the new passport", self.page())
        for new in ({"doc": "D009"}, {"doc": "D009", "opened_on": "2033-05-01"}, {"promised_on": "2033-05-01"}, {"doc": "D009", "country": "Norland"}):
            self.sister["papers"][2:] = [{"kind": "passport", **new}]
            page = self.page()
            self.assertIn("Another one is here or promised", page)
            self.assertIn("- Nothing to ask for.", page, new)
        self.sister["papers"][2]["country"] = "Westria"
        self.assertIn("the new passport (Norland)", self.page())

    def test_a_second_passport_that_is_wanted_is_not_hidden_by_the_first(self):
        self.start(people=[{"role": "sister", "needed": ["passport"]}])
        paper = ["add-paper", "--person", "sister", "--kind", "passport", "--country"]
        self.do([*paper[:-1], "--doc", "D001", "--opened-on", "2033-05-01", "--valid-to", "2040-01-01"])
        self.assertIn("D001 has no country yet", self.do([*paper, "Westria"], 2))
        self.do([*paper, "Norland", "--doc", "D001"])
        self.do([*paper, "Westria"])
        self.assertIn("| passport (Westria) | NOT LOOKED FOR yet", self.now())

    def test_a_second_brother_never_takes_the_first_ones_papers(self):
        self.start()
        self.do(["add-person", "--role", "brother", "--needs", "passport"])
        self.do(["add-paper", "--person", "brother", "--kind", "passport", "--doc", "D001"])
        self.assertIn("--was", self.do(["add-person", "--role", "brother", "--name", "Karl"], 2))
        self.assertIn("Changed: Joss", self.do(["add-person", "--role", "brother", "--name", "Joss", "--was", "brother"]))
        self.assertIn("New: Karl", self.do(["add-person", "--role", "brother", "--name", "Karl"]))
        self.assertEqual([(p["name"], len(p["papers"])) for p in self.people()], [("Joss", 1), ("Karl", 0)])
        self.assertIn("Changed: Karl Quill", self.do(["add-person", "--role", "brother", "--name", "Karl Quill", "--was", "Karl"]))

    @unittest.skipUnless(os.name == "nt", "the Windows access list")
    def test_the_access_list_stays_on_windows(self):
        def rights(*change):
            r = subprocess.run(["icacls", str(self.rec), *change], capture_output=True, text=True, errors="replace").stdout
            return sorted(x.replace(str(self.rec), "").strip() for x in r.splitlines() if ":(" in x)
        self.start(people=[{"role": "w"}])
        rights("/inheritance:r", "/grant:r", subprocess.run(["whoami"], capture_output=True, text=True).stdout.strip() + ":F")
        before = rights()
        self.assertFalse([x for x in before if "(I)" in x], before)     # nothing comes from the folder any more
        self.do(["add-person", "--role", "x"])
        self.assertEqual(rights(), before)

    def test_a_search_follows_the_name_and_can_be_corrected(self):
        self.start(chats=[{"id": "C1"}])
        self.do(["add-person", "--role", "sister", "--needs", "will"])
        search = ["add-search", "--for", "will", "--where", "C1", "--from", "2019-01-01", "--to", "2033-05-01", "--person"]
        self.assertIn("New", self.do([*search, "sister", "--from-first-message", "--everywhere"]))
        self.do(["add-person", "--role", "sister", "--name", "Hilde Quill", "--was", "sister"])
        self.do(["add-person", "--role", "sister", "--name", "Lena Quill"])
        self.assertIn("Changed", self.do([*(x if x != "C1" else "mail" for x in search), "Hilde Quill"]))       # C1 was not searched after all
        self.assertEqual([(s["person"], s["from_first_message"], s["where"]) for s in self.saved()["searches"]], [("Hilde Quill", False, ["mail"])])
        for paper in ("passport (Westria)", "Westria passport"):                             # two ways to write one paper
            self.do(["add-search", "--for", paper, *search[3:], "Hilde Quill"])
        self.assertEqual(len(self.saved()["searches"]), 2)

    def test_nobody_asks_a_person_who_has_died(self):
        self.d["people"].append({"role": "late father", "name": "Omar Vale", "died": True, "needed": ["death certificate"],
                                 "papers": [{"kind": "passport", "doc": "D009", "opened_on": "2033-05-01", "valid_to": "2030-01-01", "address_is": "old"}]})
        self.d["searches"] = [whole("Omar Vale", "death certificate", "mail")]
        page = self.page()
        self.assertIn("## Omar Vale (died)", page)
        self.assertNotIn("**Omar Vale**", page)
        self.assertNotIn("new one", page)
        self.assertNotIn("where they live now", page)
        self.assertIn("Find out who can get: the death certificate.", page)

    def test_promised_and_still_to_come(self):
        self.sister["papers"] = [{"kind": "passport", "promised_on": "2033-05-02"}, {**self.card, "still_to_come": "the back"}]
        page = self.page()
        self.assertRegex(page, r"(?s)\| passport \| promised on 2033-05-02.*the back of the identity card")
        self.sister["papers"][1]["promised_on"] = "2033-05-02"
        self.assertNotIn("the back of the identity card", self.page())           # promised two days ago: not asked again yet
        self.assertNotIn("the passport (promised", page)                          # a week first
        self.sister["papers"][0]["promised_on"] = "2033-04-27"
        self.assertIn("the passport (promised on 2033-04-27)", self.page())

    def test_the_missing_side_is_asked_of_whoever_has_the_card(self):
        self.d["people"].append({"role": "aunt", "name": "Lena Vale", "papers": []})
        self.card["still_to_come"] = "the back"
        for held in ("aunt", "Lena Vale"):
            self.card["held_by"] = held
            self.assertIn("**Lena Vale**: the back of the identity card of Hilde Quill.", self.page())
        self.card["held_by"] = "Hilde Quill"
        self.assertIn("**Hilde Quill**: the back of the identity card.", self.page())
        self.card["held_by"] = "aunt"
        self.d["people"][1]["died"] = True
        page = self.page()
        self.assertIn("- Find out who can get: the back of the identity card of Hilde Quill. Lena Vale had it and has died.", page)
        self.assertIn("- Nothing to ask for.", page)

    def test_a_number_written_in_any_way_is_refused_and_not_repeated(self):
        for card in ("1234 " + "567", "1234    " + "5678", "12 --- 34 ... 5" + "67", "12 " + "75500", "12/34" + "-5678", "90210" + "-1234", "123-45" + "-6789",
                     "1234 5678" + " 90", "12345-6789012-3", "12345 6789012 3", "12345.6789012.3", "1234" + "567", "AB " + "1234" + "567", 1234567,
                     "1234_5678" + "_901", "12-34-2033" + "-9012", "2033-05-01 " + "4417" + "9012", "2019-2020" + "-1234", "2033-00" + "-39", "2033-02" + "-30",
                     "4455-06" + "-07", "39.19" + ".2033", "2033-05-01 to 2033-00" + "-39", "12  2033" + "-05-01", "2033-05-01   " + "77"):
            self.card["note"] = card
            r, _ = self.go()
            self.assertEqual(r.returncode, 3, card)
            self.assertIn("last four digits", r.stderr)
            self.assertNotIn(str(card), r.stderr)
            self.assertFalse(self.out.exists())
        for fine in ("ends 4417, read 2033-05-01", "tax return 2019-2020", "got it 03.05.2033", "pages 3-4 of 2019/2020", "read 2033-05-01 2033-05-02",
                     "call 2033-05-01 14:30", "2033-05-01 to 2033-06-02", "export 2033.05.01", "since 1899-12-31", "since 31/12/1999", "since 12/31/1999"):
            self.card["note"] = fine
            self.assertEqual(self.go()[0].returncode, 0, fine)
        for address in ("12 Lake Row, Norby", "Rose Cottage, Mill Lane", "Norby"):
            self.sister["lives_in"] = address
            self.assertEqual(self.go()[0].returncode, 3)

    def test_the_example_in_the_record_shape_runs(self):
        doc = (MD.parent / "references" / "record-shape.md").read_text(encoding="utf-8")
        d = json.loads(doc.split("```json")[1].split("```")[0])
        d["documents"] = [{"id": "D007"}]
        r, page = self.go(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(page, r"(?s)not found in C1, family mail.*passport \(Norland\) ends on 2033-09-03")

    def test_bad_shapes_exit_2(self):
        self.save(self.d)
        rows = (5, [3], [{}], [{"role": "x", "papers": [{}]}], [{"role": "x", "needed": [1]}], [{"role": "x", "papers": [{"kind": "p", "valid_to": "3 May"}]}])
        for body in ("[]", "7", "{}", "{", *(json.dumps({"people": p, "searches": []}) for p in rows)):
            self.rec.write_text(body, encoding="utf-8")
            r = self.add("page", str(self.out))
            self.assertTrue(r.returncode in (2, 3) and r.stderr.strip() and "Traceback" not in r.stderr, (body, r.stderr))


if __name__ == "__main__":
    unittest.main()
