"""More checks on the shared page, the hearing log and the ledger. Every name, id and figure here is made up (fictional, example.com, 555 numbers)."""
import json
import subprocess
import sys
import unittest

import test_page_hearing_ledger_rules as t

PHONE = "555 010 " + "1234"
MAIL = "example.party" + "@example.com"


class MorePage(t.Page):
    def test_email_address_in_owed_is_withheld(self):
        d = t.base()
        d["hearings"] = [self.hearing(owed="Example Party writes to " + MAIL)]
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("example.com", page)
        self.assertIn("withheld", page)

    def test_case_court_event_with_contact_are_withheld(self):
        for k in ("case", "court", "event"):
            for bad in (MAIL,):
                d = t.base()
                d["hearings"] = [self.hearing(**{k: "Example " + bad})]
                r, page = self.build(d)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertNotIn("example.com", page, k)

    def test_apply_checks_ignores_flag_key_from_the_record(self):
        sys.path.insert(0, str(t.MD))
        import build_docket as b
        d = t.base()
        d["hearings"] = [self.hearing()]
        d["meta"]["evidence_dir"] = str(self.root)
        d["meta"]["_evidence_dir_from_flag"] = True
        with self.assertRaises(b.Refused):
            b.apply_checks(d, str(self.root / "case"))
        d["meta"]["evidence_dir"] = "."
        d["meta"]["_evidence_dir_from_flag"] = True
        out = b.apply_checks(d, str(self.root / "case"))
        self.assertNotIn("_evidence_dir_from_flag", out["meta"])
        # the argument still works
        d["meta"]["evidence_dir"] = "nowhere"
        out = b.apply_checks(d, str(self.root / "case"), str(self.root / "case"))
        self.assertEqual(out["hearings"][0]["grade"], "confirmed")


class MoreLog(t.HearingLog):
    ORDER = ["add-evidence", "--kind", "document", "--title", "order", "--received-from", "post",
             "--basis", "record", "--record-kind", "order"]

    def hb(self, **over):
        a = {"--basis": "message", "--grade": "inferred", "--source": "D001"}
        a.update(over)
        return [x for kv in a.items() for x in kv]

    def test_contact_in_any_saved_free_text_is_refused(self):
        for k in ("--source", "--owed", "--case", "--court", "--event"):
            for bad in ((PHONE, MAIL) if k in ("--source", "--owed") else (MAIL,)):
                base = [*self.HB]
                if k in base:
                    base[base.index(k) + 1] = "Example " + bad
                    r = self.run_(*base, *self.hb())
                else:
                    r = self.run_(*base, *self.hb(**{k: "D001 " + bad if k == "--source" else "Example " + bad}))
                self.assertEqual(r.returncode, 3, (k, bad, r.stderr))
        self.assertEqual(self.data().get("hearings", []), [])

    def test_contact_in_sibling_add_commands_is_refused(self):
        for bad in (PHONE, MAIL):
            self.assertEqual(self.run_("add-evidence", "--kind", "chat", "--title", "t " + bad,
                                       "--received-from", "Example Party").returncode, 3)
            self.assertEqual(self.run_("add-evidence", "--kind", "chat", "--title", "t",
                                       "--received-from", "Example " + bad).returncode, 3)
            self.assertEqual(self.run_("add-ask", "--ask", "call " + bad, "--to", "x", "--channel", "c",
                                       "--sent-on", "2033-04-01", "--follow-up-by", "2033-04-08").returncode, 3)
        self.assertEqual(self.data().get("asks", []), [])

    def test_logger_refuses_an_evidence_dir_the_builder_refuses(self):
        for bad in (str(self.root), str(self.root / "sub"), "..", "sub/../.."):
            d = self.data()
            d.setdefault("meta", {})["evidence_dir"] = bad
            self.rec.write_text(json.dumps(d), encoding="utf-8")
            r = self.run_(*self.HB, *self.hb())
            self.assertEqual(r.returncode, 3, (bad, r.stderr))
        self.assertEqual(self.data().get("hearings", []), [])
        d = self.data()
        d["meta"]["evidence_dir"] = "."
        self.rec.write_text(json.dumps(d), encoding="utf-8")
        self.assertEqual(self.run_(*self.HB, *self.hb()).returncode, 0)


class MoreLedger(t.Tmp):
    def run_(self, csv_text, *extra):
        p = self.root / "l.csv"
        p.write_text("date,kind,amount,banked_on,source\n" + csv_text, encoding="utf-8")
        return subprocess.run([sys.executable, "-B", t.LEDGER, str(p), "--as-of", "2033-03-15", *extra],
                              capture_output=True, text=True)

    def test_messages_print_no_cell_text(self):
        dk = self.root / "dk.json"
        dk.write_text(json.dumps({"documents": [{"id": "D1"}]}), encoding="utf-8")
        for row, extra, code in (("2033-01-01,due,100,,D99\n", ["--docket", str(dk)], 3),
                                 ("2033-01-01,due,SECRETAMOUNT,,D1\n", [], 2),
                                 ("2033-01-01,due,NaN,,D1\n", [], 2),
                                 ("SECRETDATE,due,100,,D1\n", [], 2),
                                 ("2033-01-01,due,100,SECRETBANK,D1\n2033-01-01,received,1,SECRETBANK,D1\n", [], 2)):
            r = self.run_(row, *extra)
            self.assertEqual(r.returncode, code, (row, r.stderr))
            self.assertNotIn("D99", r.stdout + r.stderr)
            for w in ("SECRET",):
                self.assertNotIn(w, r.stdout + r.stderr, row)
            self.assertRegex(r.stderr, r"line [23]")

    def test_docket_that_is_not_an_object_exits_2(self):
        for body in ("[]", "[1, 2]", '"x"', "7", '{"documents": 5}', '{"documents": [3]}', '{"chats": {"a": 1}}'):
            dk = self.root / "dk.json"
            dk.write_text(body, encoding="utf-8")
            r = self.run_("2033-01-01,due,100,,D1\n", "--docket", str(dk))
            self.assertEqual(r.returncode, 2, (body, r.stderr))
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
