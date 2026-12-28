"""Further checks on the shared page, the hearing log and the ledger. Every name, id and figure here is made up (fictional, 555 numbers)."""
import json
import os
import unittest

import test_page_hearing_ledger_rules as t


class ExtraPage(t.Page):
    def test_phone_number_in_owed_is_withheld_but_dates_and_short_numbers_stay(self):
        for phone in ("555 010 1234", "+1 (555) 010-1234", "555" + "0101234"):
            d = t.base()
            d["hearings"] = [self.hearing(owed="Example Party to call " + phone)]
            r, page = self.build(d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("0101234", page.replace(" ", "").replace("-", "").replace(")", ""), phone)
            self.assertIn("withheld", page, phone)
        d = t.base()
        d["hearings"] = [self.hearing(owed="Example Party files within 14 days, by 2033-04-20, 3 copies")]
        r, page = self.build(d)
        self.assertIn("files within 14 days, by 2033-04-20, 3 copies", page)


class ExtraLog(t.HearingLog):
    ORDER = ["add-evidence", "--kind", "document", "--title", "order", "--received-from", "post",
             "--basis", "record", "--record-kind", "order"]
    CONF = ["--basis", "record", "--grade", "confirmed"]

    def test_phone_number_in_owed_is_refused(self):
        r = self.run_(*self.HB, "--basis", "message", "--grade", "inferred", "--source", "D001",
                      "--owed", "Example Party on +1 555 010 1234")
        self.assertEqual(r.returncode, 3)
        r = self.run_(*self.HB, "--basis", "message", "--grade", "inferred", "--source", "D001",
                      "--owed", "reply by 2033-04-20 with 3 copies")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_note_takes_a_date_as_the_skill_writes_it(self):
        for day, code in (("2033-04-20", 0), ("20/04/2033", 0), ("20.04.2033", 3)):      # the last one reads as a phone number here
            r = self.run_(*self.HB, "--basis", "message", "--grade", "inferred", "--source", "D001", "--owed", "reply by " + day)
            self.assertEqual(r.returncode, code, day + r.stderr)

    def test_transcript_confirms_only_a_voice_note(self):
        d = self.data()
        d["documents"].append({"id": "D050", "transcript": "fictional spoken text", "basis": "record",
                               "record_kind": "order"})
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        r = self.run_(*self.HB, *self.CONF, "--source", "D050")
        self.assertEqual(r.returncode, 3, r.stdout)

    def test_unreadable_file_does_not_confirm(self):
        f = self.root / "locked.txt"
        f.write_text("fictional order", encoding="utf-8")
        self.assertEqual(self.run_(*self.ORDER, "--file", "locked.txt").returncode, 0)
        d = self.data()
        did = d["documents"][-1]["id"]
        os.chmod(f, 0)
        self.addCleanup(os.chmod, f, 0o644)
        try:
            open(f, "rb").read(1)
            self.skipTest("running with rights that read a mode-0 file")
        except OSError:
            pass
        r = self.run_(*self.HB, *self.CONF, "--source", did)
        self.assertEqual(r.returncode, 3, r.stdout)

    def test_absolute_evidence_path_is_refused(self):
        f = self.root / "abs.txt"
        f.write_text("fictional order", encoding="utf-8")
        r = self.run_(*self.ORDER, "--file", str(f))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertNotIn(str(f), json.dumps(self.data()))


class ExtraLedger(t.Ledger):
    def test_trailing_empty_field_is_refused(self):
        for tail in (",", ", ", ",,"):
            r = self.run_("2033-01-01,due,500,,D2" + tail + "\n")
            self.assertEqual(r.returncode, 3, (tail, r.stdout))

    def test_refusal_prints_no_cell_text(self):
        r = self.run_("2033-01-01,due,500,,D2,SECRETCELL\n")
        self.assertEqual(r.returncode, 3)
        self.assertNotIn("SECRETCELL", r.stdout + r.stderr)
        self.assertIn("line 2", r.stdout + r.stderr)


# the inherited classes ran in test_page_hearing_ledger_rules already; keep only the further tests here
for _c in (ExtraPage, ExtraLog, ExtraLedger):
    for _n in [n for n in dir(_c) if n.startswith("test_") and n not in _c.__dict__]:
        setattr(_c, _n, None)

if __name__ == "__main__":
    unittest.main()
