import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import DU, FIX

SCRIPT = str(DU / "hearing_log.py")
sys.path.insert(0, str(DU))
import hearing_log  # noqa: E402


class Period(unittest.TestCase):
    def test_known_answers(self):
        # Worked by hand: April has 30 days, so 1 April + 30 days = 1 May; 14 April + 21 days = 5 May;
        # 31 Jan + 1 month clamps to 28 Feb (2033 is not a leap year); 29 Feb 2028 + 1 year = 28 Feb 2029.
        d = hearing_log.dt.date
        self.assertEqual(hearing_log.add_period(d(2033, 4, 1), "30 days"), d(2033, 5, 1))
        self.assertEqual(hearing_log.add_period(d(2033, 4, 14), "21 days"), d(2033, 5, 5))
        self.assertEqual(hearing_log.add_period(d(2033, 1, 31), "1 month"), d(2033, 2, 28))
        self.assertEqual(hearing_log.add_period(d(2028, 2, 29), "1 year"), d(2029, 2, 28))
        self.assertEqual(hearing_log.add_period(d(2033, 11, 30), "3 months"), d(2034, 2, 28))


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.rec = self.tmp / "docket.json"
        shutil.copy(FIX / "update" / "docket.json", self.rec)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_(self, *args):
        return subprocess.run([sys.executable, SCRIPT, str(self.rec), *args], capture_output=True, text=True)

    def test_date_without_lawyer_period_is_refused(self):
        r = self.run_("add-date", "--what", "appeal", "--event", "order", "--event-date", "2033-04-14")
        self.assertEqual(r.returncode, 3)
        r = self.run_("add-date", "--what", "appeal", "--event", "order", "--event-date", "2033-04-14",
                      "--period", "21 days")
        self.assertEqual(r.returncode, 3)
        self.assertEqual(json.loads(self.rec.read_text(encoding="utf-8"))["counsel_dates"], [])

    def test_period_needs_the_lawyers_or_courts_written_word(self):
        base = ["add-date", "--what", "appeal", "--event", "order", "--event-date", "2033-04-14", "--period", "21 days"]
        self.assertEqual(self.run_(*base, "--given-by", "lawyer",
                                   "--period-source", "my own knowledge of Calloway law").returncode, 3)
        self.assertEqual(self.run_(*base, "--given-by", "me", "--period-source", "D001").returncode, 3)
        self.assertEqual(self.run_(*base, "--given-by", "lawyer", "--period-source", "voice note V001").returncode, 3)
        self.assertEqual(self.run_(*base, "--given-by", "lawyer", "--period-source", "message C9").returncode, 3)
        self.assertEqual(self.run_(*base, "--given-by", "lawyer", "--period-source", "D001 and C9").returncode, 3)
        self.assertEqual(json.loads(self.rec.read_text(encoding="utf-8"))["counsel_dates"], [])

    def test_a_folder_that_climbs_out_is_refused_by_every_command(self):
        d = json.loads(self.rec.read_text(encoding="utf-8"))
        d.setdefault("meta", {})["evidence_dir"] = ".."
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        before = self.rec.read_bytes()
        for cmd in (["add-evidence", "--kind", "chat", "--title", "t", "--received-from", "r"],
                    ["add-ask", "--ask", "q", "--to", "w", "--channel", "c", "--sent-on", "2033-04-01",
                     "--follow-up-by", "2033-04-05"],
                    ["answer-ask", "--row", "1", "--answered-on", "2033-04-02", "--answer", "a"],
                    ["add-date", "--what", "w", "--event", "e", "--event-date", "2033-04-01"],
                    ["confirm-date", "--row", "1", "--confirmed-by", "D001"],
                    ["mark-swept", "--swept", "2033-04-01", "--next-check-by", "2033-04-05"]):
            r = self.run_(*cmd)
            self.assertEqual(r.returncode, 3, cmd[0])
            self.assertIn("meta.evidence_dir", r.stderr)
        self.assertEqual(self.rec.read_bytes(), before)

    def test_a_number_or_address_as_the_channel_of_an_ask_is_refused(self):
        before = self.rec.read_bytes()
        for channel in ("555 010 " + "9876", "keeper" + "@example.com"):
            r = self.run_("add-ask", "--ask", "q", "--to", "w", "--channel", channel, "--sent-on", "2033-04-01",
                          "--follow-up-by", "2033-04-05")
            self.assertEqual(r.returncode, 3, channel)
        self.assertEqual(self.rec.read_bytes(), before)

    def test_add_evidence_continues_the_numbers(self):
        r = self.run_("add-evidence", "--kind", "chat", "--title", "lawyer's mobile chat",
                      "--received-from", "lawyer, WhatsApp mobile", "--number-last4", "5126", "--read-on", "2033-04-20")
        self.assertEqual((r.returncode, json.loads(r.stdout)["id"]), (0, "C1"), r.stderr)
        r = self.run_("add-evidence", "--kind", "document", "--title", "photo", "--received-from", "lawyer")
        self.assertEqual(json.loads(r.stdout)["id"], "D004")   # fixture holds D001-D003
        self.assertEqual(self.run_("add-evidence", "--kind", "chat", "--title", "x", "--received-from", "y",
                                   "--number-last4", "51266").returncode, 2)

    def test_date_with_period_is_open_until_confirmed(self):
        self.run_("add-evidence", "--kind", "chat", "--title", "lawyer's mobile chat", "--received-from", "lawyer")
        r = self.run_("add-date", "--what", "appeal the dismissal", "--event", "order in CS-2033-044",
                      "--event-date", "2033-04-14", "--period", "21 days", "--given-by", "lawyer",
                      "--period-source", "lawyer's written message C1, mobile ending 5126, 2033-04-14")
        self.assertEqual(r.returncode, 0, r.stderr)
        row = json.loads(self.rec.read_text(encoding="utf-8"))["counsel_dates"][0]
        self.assertEqual((row["computed"], row["grade"]), ("2033-05-05", "open"))
        self.assertEqual(self.run_("confirm-date", "--row", "1", "--confirmed-by", " ").returncode, 3)
        # an id the record does not hold (D009) cannot confirm a date; a registered one (D001) can
        self.assertEqual(self.run_("confirm-date", "--row", "1", "--confirmed-by", "letter D009").returncode, 3)
        self.assertEqual(self.run_("confirm-date", "--row", "1", "--confirmed-by", "letter with no id").returncode, 3)
        self.assertEqual(self.run_("confirm-date", "--row", "1", "--confirmed-by", "voice note V1").returncode, 3)
        # one registered id does not carry an unregistered one along with it
        self.assertEqual(self.run_("confirm-date", "--row", "1", "--confirmed-by", "letter D001 and D009").returncode, 3)
        self.assertEqual(self.run_("confirm-date", "--row", "1", "--confirmed-by", "letter D001").returncode, 0)
        row = json.loads(self.rec.read_text(encoding="utf-8"))["counsel_dates"][0]
        self.assertEqual((row["grade"], row["confirmed_by"]), ("confirmed", "letter D001"))

    def test_hearing_rows_append_and_need_a_source(self):
        base = ["add-hearing", "--case", "CS-2033-044", "--court", "District court", "--event-date", "2033-04-14",
                "--event", "stay application dismissed", "--grade", "inferred"]
        self.assertEqual(self.run_(*base, "--basis", "message", "--source", "  ").returncode, 3)
        self.assertEqual(self.run_(*base, "--basis", "message", "--source", "D002", "--next-date", "2033-05-12",
                                   "--entered-on", "2033-04-20").returncode, 0)
        # confirmed only from the order copy or cause list itself
        self.assertEqual(self.run_(*base, "--basis", "message", "--source", "C1", "--grade", "confirmed").returncode, 3)
        self.assertEqual(self.run_(*base, "--basis", "record", "--source", "D009", "--grade", "confirmed").returncode, 3)
        self.assertEqual(self.run_(*base, "--basis", "record", "--source", "V003", "--grade", "confirmed").returncode, 3)
        conf = [*base[:-1], "confirmed", "--basis", "record"]
        (self.tmp / "order.txt").write_text("fictional order copy", encoding="utf-8")
        self.run_("add-evidence", "--kind", "document", "--title", "order copy", "--received-from", "post",
                  "--basis", "record", "--record-kind", "order", "--file", "order.txt")
        for src, rc in (("D001", 3), ("D004 and D009", 3), ("D004", 0)):    # D001 is no order; D009 is unregistered
            self.assertEqual(self.run_(*conf, "--source", src).returncode, rc, src)
        h = json.loads(self.rec.read_text(encoding="utf-8"))["hearings"]
        self.assertEqual([x["source"] for x in h], ["D002", "D004"])
        self.assertEqual(h[0]["next_date"], "2033-05-12")

    def test_ask_log_appends_answers_and_checks_dates(self):
        a = ["add-ask", "--ask", "which papers do you need", "--to", "the lawyer", "--channel", "message",
             "--sent-on", "2033-04-01", "--follow-up-by", "2033-04-08"]
        r = self.run_(*a)
        self.assertEqual((r.returncode, json.loads(r.stdout)["row"]), (0, 1), r.stderr)
        self.assertNotRegex(r.stdout, "which papers|lawyer|message")            # nothing private is echoed
        self.assertEqual(self.run_(*a[:-1], "2033-03-30").returncode, 2)       # follow-up before it was sent
        r = self.run_("answer-ask", "--row", "1", "--answered-on", "2033-04-05", "--answer", "send the lease")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("send the lease", r.stdout)                            # the answer stays in the record
        rows = json.loads(self.rec.read_text(encoding="utf-8"))["asks"]
        self.assertEqual((len(rows), rows[0]["answered_on"]), (1, "2033-04-05"))
        self.assertEqual(self.run_("answer-ask", "--row", "5", "--answered-on", "2033-04-05").returncode, 2)
        for more in ([], ["--answer", "other text"]):                           # a saved answer is never erased
            self.assertEqual(self.run_("answer-ask", "--row", "1", "--answered-on", "2033-04-06", *more).returncode, 3)
        self.assertEqual(json.loads(self.rec.read_text(encoding="utf-8"))["asks"][0]["answer"], "send the lease")

    def test_evidence_records_received_on(self):
        r = self.run_("add-evidence", "--kind", "document", "--title", "made-up notice", "--received-from", "post",
                      "--date", "2033-04-01", "--received-on", "2033-04-09")
        self.assertEqual(r.returncode, 0, r.stderr)
        docs = json.loads(self.rec.read_text(encoding="utf-8"))["documents"]
        self.assertEqual(docs[-1]["received_on"], "2033-04-09")

    def test_mark_swept_and_bad_input(self):
        self.assertEqual(self.run_("mark-swept", "--swept", "2033-04-20", "--next-check-by", "2033-05-04").returncode, 0)
        m = json.loads(self.rec.read_text(encoding="utf-8"))["meta"]
        self.assertEqual((m["last_swept"], m["next_check_by"]), ("2033-04-20", "2033-05-04"))
        self.assertEqual(self.run_("mark-swept", "--swept", "2033-04-20", "--next-check-by", "2033-04-01").returncode, 2)
        ok = ["--given-by", "lawyer", "--period-source", "letter D001"]
        self.assertEqual(self.run_("add-date", "--what", "x", "--event", "y", "--event-date", "14/04/2033",
                                   "--period", "21 days", *ok).returncode, 2)
        self.assertEqual(self.run_("add-date", "--what", "x", "--event", "y", "--event-date", "2033-04-14",
                                   "--period", "three weeks", *ok).returncode, 2)
        r = subprocess.run([sys.executable, SCRIPT, str(self.tmp / "absent.json"), "mark-swept", "--swept",
                            "2033-04-20", "--next-check-by", "2033-05-04"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
