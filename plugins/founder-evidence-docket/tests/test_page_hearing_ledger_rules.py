"""Rules for the shared page, the hearing log and the payment ledger. Every name, id and figure here is made up (fictional)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import DU, EXAMPLE, FIX, MD

BUILD = str(MD / "build_docket.py")
HEARING = str(DU / "hearing_log.py")
LEDGER = str(DU / "payment_ledger.py")
TESTS = Path(__file__).resolve().parent


def base():
    return {"meta": {"last_swept": "2033-05-01", "title": "fictional"},
            "documents": [{"id": "D1", "file": "order.txt", "basis": "record", "record_kind": "order"},
                          {"id": "D2", "file": "act.txt", "basis": "record"}],
            "voice": [], "chronology": [], "decisions": [], "gaps": []}


class Tmp(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        (self.root / "case").mkdir()
        (self.root / "case" / "order.txt").write_text("fictional order", encoding="utf-8")
        (self.root / "case" / "act.txt").write_text("fictional statute text", encoding="utf-8")
        (self.root / "outside.txt").write_text("fictional paper outside the folder", encoding="utf-8")

    def build(self, d, *extra, docket_dir=None):
        dd = Path(docket_dir or self.root / "case")
        (dd / "docket.json").write_text(json.dumps(d), encoding="utf-8")
        r = subprocess.run([sys.executable, "-B", BUILD, str(dd / "docket.json"), str(self.root / "out.html"),
                            "--today", "2033-05-04", "--no-images", *extra], capture_output=True, text=True)
        out = self.root / "out.html"
        return r, out.read_text(encoding="utf-8") if out.exists() else ""


class Page(Tmp):
    def hearing(self, **kw):
        return dict({"case": "X", "court": "Y", "event_date": "2033-04-14", "event": "e", "source": "D1",
                     "basis": "record", "grade": "confirmed"}, **kw)

    def test_example_page_carries_no_phone_suffix(self):
        r, page = self.build(json.loads(EXAMPLE.read_text(encoding="utf-8")))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("6631", page.split("Court events")[1].split("Dates to check")[0])
        self.assertNotIn("6631", page.split("Court events")[1].split("Dates to check")[0] + EXAMPLE.read_text(
            encoding="utf-8").split('"hearings"')[1].split('"entered_on"')[0])

    def test_hearing_source_shows_ids_only_and_channel_text_is_withheld(self):
        d = base()
        d["hearings"] = [self.hearing(grade="inferred", basis="message",
                                      source="D1; WhatsApp chat with Party A on number ending 1234",
                                      owed="reply by email from Party B")]
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        for word in ("WhatsApp", "1234", "Party A", "Party B", "by email"):
            self.assertNotIn(word, page, word)
        self.assertIn("withheld", page)

    def test_record_evidence_dir_cannot_leave_the_docket_folder(self):
        d = base()
        d["hearings"] = [self.hearing()]
        for bad in (str(self.root), "..", "sub/../..", str(self.root / "case")):
            d["meta"]["evidence_dir"] = bad
            r, _ = self.build(d)
            self.assertEqual(r.returncode, 3, (bad, r.stderr))
        d["meta"]["evidence_dir"] = "."
        self.assertEqual(self.build(d)[0].returncode, 0)

    def test_flag_wins_over_the_record(self):
        d = base()
        d["hearings"] = [self.hearing()]
        d["meta"]["evidence_dir"] = "nowhere"
        r, page = self.build(d, "--evidence-dir", str(self.root / "case"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("downgraded", page)
        d["meta"]["_evidence_dir_from_flag"] = True          # a record cannot switch the flag on itself
        d["meta"]["evidence_dir"] = str(self.root)
        self.assertEqual(self.build(d)[0].returncode, 3)

    def test_a_statute_marked_record_does_not_confirm_a_hearing(self):
        d = base()
        d["hearings"] = [self.hearing(source="D2"), self.hearing(source="D1")]
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(page.count("downgraded"), 1)
        d["documents"][0].pop("record_kind")                  # an order not said to be one confirms nothing
        self.assertEqual(self.build(d)[1].count("downgraded"), 2)

    def test_blank_reviewer_names(self):
        d = base()
        d["documents"].append({"id": "D3", "translation_grade": "confirmed", "translation_checked_by": "   "})
        self.assertEqual(self.build(d)[0].returncode, 3)
        d = base()
        d["voice"] = [{"id": "V1", "transcript": "fictional", "grade": "confirmed", "checked_by": "  "}]
        self.assertEqual(self.build(d)[0].returncode, 3)
        for who in ("   ", ""):                                # not confirmed: no "checked by" with no name
            d = base()
            d["documents"].append({"id": "D3", "title": "t", "translation_grade": "inferred", "translation_checked_by": who})
            d["voice"] = [{"id": "V1", "transcript": "fictional", "grade": "inferred", "checked_by": who}]
            r, page = self.build(d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("checked by", page)

    def test_blank_period_and_confirmer_are_refused(self):
        d = base()
        d["documents"].append({"id": "D3", "file": "act.txt"})
        row = {"what": "w", "event": "e", "event_date": "2033-04-14", "period": "21 days",
               "period_given_by": "lawyer", "period_source": "lawyer's message D3", "computed": "2033-05-05",
               "grade": "open"}
        d["counsel_dates"] = [row]
        self.assertEqual(self.build(d)[0].returncode, 0)
        for k in ("period", "period_source"):
            d["counsel_dates"] = [dict(row, **{k: "   "})]
            self.assertEqual(self.build(d)[0].returncode, 3, k)
        d["counsel_dates"] = [dict(row, grade="confirmed", confirmed_by="  ")]
        self.assertEqual(self.build(d)[0].returncode, 3)

    def test_answer_date_without_text_is_not_called_an_answer(self):
        d = base()
        d["asks"] = [{"ask": "q", "to": "x", "channel": "c", "sent_on": "2033-04-01", "follow_up_by": "2033-04-02",
                      "answered_on": "2033-04-05", "answer": "  "}]
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("full text in the private docket", page)
        self.assertIn("no answer text is saved", page)


class HearingLog(Tmp):
    def setUp(self):
        super().setUp()
        self.rec = self.root / "docket.json"
        shutil.copy(FIX / "update" / "docket.json", self.rec)

    def run_(self, *args):
        return subprocess.run([sys.executable, "-B", HEARING, str(self.rec), *args], capture_output=True, text=True)

    def data(self):
        return json.loads(self.rec.read_text(encoding="utf-8"))

    HB = ["add-hearing", "--case", "C", "--court", "K", "--event-date", "2033-04-14", "--event", "e"]

    def test_unregistered_id_is_refused_on_every_grade(self):
        for grade in ("inferred", "open"):
            r = self.run_(*self.HB, "--basis", "message", "--grade", grade, "--source", "D099")
            self.assertEqual(r.returncode, 3, grade)
        self.assertEqual(self.data().get("hearings", []), [])

    def test_statute_marked_record_cannot_confirm_a_hearing(self):
        (self.root / "act.txt").write_text("fictional statute", encoding="utf-8")
        (self.root / "order.txt").write_text("fictional order", encoding="utf-8")
        ev = ["add-evidence", "--kind", "document", "--received-from", "post", "--basis", "record"]
        self.assertEqual(self.run_(*ev, "--title", "statute", "--file", "act.txt").returncode, 0)          # D004
        self.assertEqual(self.run_(*ev, "--title", "order", "--file", "order.txt", "--record-kind", "order").returncode, 0)  # D005
        conf = [*self.HB, "--basis", "record", "--grade", "confirmed"]
        self.assertEqual(self.run_(*conf, "--source", "D004").returncode, 3)
        self.assertEqual(self.run_(*conf, "--source", "D005").returncode, 0)
        r = self.run_("add-evidence", "--kind", "document", "--title", "t", "--received-from", "p", "--record-kind", "order")
        self.assertEqual(r.returncode, 3)                                                                    # kind needs basis record

    def test_confirmed_hearing_needs_a_readable_paper(self):
        r = self.run_("add-evidence", "--kind", "document", "--title", "order", "--received-from", "post",
                      "--basis", "record", "--record-kind", "cause-list", "--file", "missing.txt")
        self.assertEqual(r.returncode, 0, r.stderr)
        conf = [*self.HB, "--basis", "record", "--grade", "confirmed", "--source", "D004"]
        self.assertEqual(self.run_(*conf).returncode, 3)
        (self.root / "missing.txt").write_text("", encoding="utf-8")
        self.assertEqual(self.run_(*conf).returncode, 3)                                                     # empty file
        (self.root / "missing.txt").write_text("fictional cause list", encoding="utf-8")
        self.assertEqual(self.run_(*conf).returncode, 0)

    def test_source_and_owed_name_no_channel(self):
        for k, v in (("--source", "D001 WhatsApp chat with Party A on number ending 1234"), ("--owed", "reply by email from Party B")):
            args = [*self.HB, "--basis", "message", "--grade", "inferred", "--source", "D001"]
            args = args + [k, v] if k == "--owed" else [*self.HB, "--basis", "message", "--grade", "inferred", k, v]
            self.assertEqual(self.run_(*args).returncode, 3, k)
        self.assertEqual(self.data().get("hearings", []), [])

    def test_answer_ask_needs_its_text(self):
        self.run_("add-ask", "--ask", "q", "--to", "x", "--channel", "c", "--sent-on", "2033-04-01", "--follow-up-by", "2033-04-08")
        for more in ([], ["--answer", "   "]):
            self.assertEqual(self.run_("answer-ask", "--row", "1", "--answered-on", "2033-04-05", *more).returncode, 3)
        row = self.data()["asks"][0]
        self.assertEqual((row["answered_on"], row["answer"]), ("", ""))

    def test_confirm_date_never_overwrites_a_confirmation(self):
        self.run_("add-evidence", "--kind", "chat", "--title", "lawyer", "--received-from", "lawyer")
        self.run_("add-date", "--what", "w", "--event", "e", "--event-date", "2033-04-14", "--period", "21 days",
                  "--given-by", "lawyer", "--period-source", "message C1")
        self.assertEqual(self.run_("confirm-date", "--row", "1", "--confirmed-by", "letter D003").returncode, 0)
        self.assertEqual(self.run_("confirm-date", "--row", "1", "--confirmed-by", "letter D001").returncode, 3)
        self.assertEqual(self.data()["counsel_dates"][0]["confirmed_by"], "letter D003")


class Ledger(Tmp):
    def run_(self, text, *extra):
        p = self.root / "l.csv"
        p.write_text("date,kind,amount,banked_on,source\n" + text, encoding="utf-8")
        return subprocess.run([sys.executable, "-B", LEDGER, str(p), "--as-of", "2033-03-15", "--json", *extra],
                              capture_output=True, text=True)

    def test_extra_field_is_refused(self):
        self.assertEqual(self.run_("2033-01-01,due,500,,D2\n").returncode, 0)
        r = self.run_("2033-01-01,due,500,,D2,unverified\n")
        self.assertEqual(r.returncode, 3, r.stdout)

    def test_ids_are_checked_against_the_docket_when_given(self):
        rec = self.root / "docket.json"
        rec.write_text(json.dumps({"documents": [{"id": "D2"}], "chats": [{"id": "C4"}], "voice": []}), encoding="utf-8")
        self.assertEqual(self.run_("2033-01-01,due,500,,D2\n2033-02-01,due,5,,C4\n", "--docket", str(rec)).returncode, 0)
        self.assertEqual(self.run_("2033-01-01,due,500,,D99\n", "--docket", str(rec)).returncode, 3)
        r = self.run_("2033-01-01,due,500,,D99\n")
        self.assertEqual(r.returncode, 0)
        self.assertFalse(json.loads(r.stdout)["ids_checked_against_docket"])


class RunDirectly(unittest.TestCase):
    def test_running_the_file_directly_runs_every_class(self):
        def count(*args):
            r = subprocess.run([sys.executable, "-B", *args], capture_output=True, text=True, cwd=TESTS)
            return next(l.split()[1] for l in r.stderr.splitlines() if l.startswith("Ran "))
        self.assertEqual(count("test_build_docket.py"), count("-m", "unittest", "test_build_docket"))


if __name__ == "__main__":
    unittest.main()
