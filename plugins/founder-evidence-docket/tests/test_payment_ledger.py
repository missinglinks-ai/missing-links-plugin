import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import DU

SCRIPT = str(DU / "payment_ledger.py")
HEAD = "date,kind,amount,banked_on,source\n"


class Ledger(unittest.TestCase):
    def run_(self, text, asof="2033-03-15"):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "l.csv"
            p.write_text(HEAD + text, encoding="utf-8")
            return subprocess.run([sys.executable, SCRIPT, str(p), "--as-of", asof, "--json"], capture_output=True, text=True)

    def test_bad_header_with_no_rows_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "l.csv"
            p.write_text("date,amount\n", encoding="utf-8")
            r = subprocess.run([sys.executable, SCRIPT, str(p), "--as-of", "2033-03-15"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2, r.stdout)

    def test_known_answer_and_uncashed_item_is_not_paid(self):
        # Worked by hand (made-up figures): due 500+500 = 1000; 500 banked; one 500 item not cashed -> outstanding 500.
        r = self.run_("2033-01-01,due,500,,D2\n2033-02-01,due,500,,D2\n2033-01-04,received,500,2033-01-09,D5\n"
                      "2033-02-03,received,500,,D6\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        s = json.loads(r.stdout)
        self.assertEqual((s["total_due"], s["total_banked"], s["outstanding"], s["uncashed_total"]),
                         ("1000", "500", "500", "500"))
        self.assertEqual(s["uncashed"][0]["source"], "D6")

    def test_rows_after_as_of_are_ignored_and_banked_later_is_unpaid(self):
        r = self.run_("2033-01-01,due,100,,D2\n2033-05-01,due,100,,D2\n2033-01-02,received,100,2033-04-01,D3\n")
        s = json.loads(r.stdout)
        self.assertEqual((s["total_due"], s["total_banked"], len(s["uncashed"])), ("100", "0", 1))

    def test_row_without_source_is_refused_and_bad_input_exits_2(self):
        for src in ("", "my notes", "lawyer's letter D2", "D2 and more", "E2"):    # only D, C or V ids count
            self.assertEqual(self.run_(f"2033-01-01,due,100,,{src}\n").returncode, 3, src)
        self.assertEqual(self.run_("2033-01-01,due,100,,D2\n2033-01-02,due,1,,C4; V3\n").returncode, 0)
        self.assertEqual(self.run_("2033-01-01,due,abc,,D2\n").returncode, 2)
        self.assertEqual(self.run_("2033-01-01,owed,1,,D2\n").returncode, 2)
        self.assertEqual(self.run_("2033-01-01,due,1,,D2\n", asof="soon").returncode, 2)

    def test_without_a_docket_the_user_is_told_to_check_the_ids(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "l.csv"
            p.write_text(HEAD + "2033-01-01,due,1,,D2\n", encoding="utf-8")
            r = subprocess.run([sys.executable, SCRIPT, str(p), "--as-of", "2033-03-15"], capture_output=True, text=True)
        self.assertIn("check each one exists in the docket yourself", r.stdout)

    def test_row_with_entries_but_no_date_is_refused_by_line(self):
        r = self.run_("2033-01-01,due,100,,D2\n,due,50,,D2\n")
        self.assertEqual(r.returncode, 3)
        self.assertIn("line 3", r.stderr)
        self.assertEqual(self.run_("2033-01-01,due,100,,D2\n,,,,\n\n").returncode, 0)   # a fully blank row is fine

    def test_non_finite_amounts_are_refused(self):
        for bad in ("NaN", "nan", "Infinity", "-inf", "sNaN"):
            r = self.run_(f"2033-01-01,due,{bad},,D2\n")
            self.assertEqual(r.returncode, 2, bad)
            self.assertIn("line 2", r.stderr)


if __name__ == "__main__":
    unittest.main()
