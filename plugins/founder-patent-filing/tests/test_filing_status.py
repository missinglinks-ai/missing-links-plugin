"""Regression: an empty register must not read high, and a filing is established only by that
office's own receipt. All content here is fictional (application numbers are labelled fictional)."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "skills" / "patent-filing" / "scripts" / "pack_confidence.py"
spec = importlib.util.spec_from_file_location("pack_confidence_status", PATH)
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)

AS_OF = "2027-01-10"


def run_register(items, claims=()):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d, "register.json")
        p.write_text(json.dumps({"items": items}), encoding="utf-8")
        argv = [str(p), "--as-of", AS_OF]
        for c in claims:
            argv += ["--claim", c]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = pc.main(argv)
        return code, json.loads(buf.getvalue())


def receipt(office, receipt_type="filing_receipt", issued_by=None, number="FICTIONAL-0001", date="2027-01-04"):
    return {"id": office + "-filing-receipt", "kind": "filing_receipt", "office": office,
            "issued_by": issued_by or office, "receipt_type": receipt_type,
            "application_number": number, "filing_date": date, "grade": "confirmed",
            "basis": "document", "source": "fictional receipt file", "checked": "2027-01-05", "impact": 3}


def status(out, office):
    return out["confidence"]["filing_status"][office]["status"]


class EmptyRegister(unittest.TestCase):
    def test_empty_is_low(self):
        code, out = run_register([])
        self.assertEqual(code, 0)
        self.assertEqual(out["confidence"]["level"], "low")
        self.assertIn("no dated paper", out["confidence"]["reason"])

    def test_only_stated_readings_is_low(self):
        items = [{"id": "S", "kind": "pack", "grade": "confirmed", "basis": "user-stated", "checked": "2027-01-05"}]
        self.assertEqual(run_register(items)[1]["confidence"]["level"], "low")


class FilingStatus(unittest.TestCase):
    def test_draft_only(self):
        _, out = run_register([receipt("uk", receipt_type="draft")], ["filed:uk"])
        self.assertEqual(status(out, "uk"), "not established")
        self.assertEqual(out["confidence"]["level"], "low")
        self.assertEqual(out["what_would_make_this_real"][0]["id"], "uk-filing-receipt")

    def test_other_offices_receipt(self):
        _, out = run_register([receipt("sg")], ["filed:uk"])
        self.assertEqual(status(out, "uk"), "not established")
        self.assertEqual(status(out, "sg"), "established")
        self.assertEqual(out["confidence"]["level"], "low")
        self.assertEqual(out["what_would_make_this_real"][0]["id"], "uk-filing-receipt")

    def test_sg_receipt_filed_under_uk_row_does_not_count(self):
        _, out = run_register([receipt("uk", issued_by="sg")], ["filed:uk"])
        self.assertEqual(status(out, "uk"), "not established")

    def test_payment_confirmation_alone(self):
        _, out = run_register([receipt("uk", receipt_type="payment_confirmation")], ["filed:uk"])
        self.assertEqual(status(out, "uk"), "not established")
        self.assertEqual(out["confidence"]["level"], "low")
        self.assertEqual(out["what_would_make_this_real"][0]["id"], "uk-filing-receipt")

    def test_receipt_without_number_or_date(self):
        _, out = run_register([receipt("uk", number="")], ["filed:uk"])
        self.assertEqual(status(out, "uk"), "not established")

    def test_receipt_that_names_no_issuer(self):
        r = receipt("uk")
        r.pop("issued_by")
        _, out = run_register([r], ["filed:uk"])
        self.assertEqual(status(out, "uk"), "not established")

    def test_blank_issuer_source_and_non_text_number(self):
        for field, value in (("issued_by", ""), ("source", "   "), ("application_number", True),
                             ("application_number", None), ("application_number", False)):
            r = receipt("uk")
            r[field] = value
            _, out = run_register([r], ["filed:uk"])
            self.assertEqual(status(out, "uk"), "not established", (field, value))

    def test_non_text_source_does_not_establish(self):
        for value in (True, False, 1):
            r = receipt("uk")
            r["source"] = value
            _, out = run_register([r], ["filed:uk"])
            self.assertEqual(status(out, "uk"), "not established", value)

    def test_receipt_without_date(self):
        _, out = run_register([receipt("uk", date="")], ["filed:uk"])
        self.assertEqual(status(out, "uk"), "not established")

    def test_blank_application_number(self):
        _, out = run_register([receipt("uk", number="   ")], ["filed:uk"])
        self.assertEqual(status(out, "uk"), "not established")

    def test_filing_date_after_the_receipt_was_read(self):
        _, out = run_register([receipt("uk", date="2027-01-06")], ["filed:uk"])
        self.assertEqual(status(out, "uk"), "not established")

    def test_right_offices_receipt(self):
        code, out = run_register([receipt("uk")], ["filed:uk"])
        self.assertEqual(code, 0)
        self.assertEqual(status(out, "uk"), "established")
        self.assertEqual(out["confidence"]["level"], "high")
        self.assertEqual(out["what_would_make_this_real"], [])

    def test_acknowledgement_counts(self):
        _, out = run_register([receipt("sg", receipt_type="acknowledgement")], ["filed:sg"])
        self.assertEqual(status(out, "sg"), "established")


def run_file(data):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d, "register.json")
        p.write_text(json.dumps(data), encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            pc.main([str(p), "--as-of", AS_OF])
        return json.loads(buf.getvalue())


class RoundFive(unittest.TestCase):
    def test_template_receipt_row_filled_as_shown_is_established(self):
        tmpl = json.loads((ROOT / "skills" / "patent-filing" / "assets" / "register.json").read_text(encoding="utf-8"))
        row = next(i for i in tmpl["items"] if i["id"] == "uk-filing-receipt")
        self.assertEqual(row["basis"], "document")
        self.assertIn("uk or sg", row["issued_by_allowed"])
        row.update({"issued_by": "uk", "receipt_type": "filing_receipt", "application_number": "FICTIONAL-0002",
                    "filing_date": "2027-01-04", "grade": "confirmed", "source": "fictional receipt file",
                    "checked": "2027-01-05"})
        out = run_file({"items": [row], "claims": ["filed:uk"]})
        self.assertEqual(status(out, "uk"), "established")

    def test_claims_list_without_claim_flag(self):
        out = run_file({"items": [receipt("uk", receipt_type="draft")], "claims": ["filed:uk"]})
        self.assertEqual(status(out, "uk"), "not established")
        self.assertEqual(out["confidence"]["level"], "low")
        out = run_file({"items": [receipt("uk")], "claims": ["filed:uk"]})
        self.assertEqual(status(out, "uk"), "established")

    def test_undated_confirmed_item_is_ranked(self):
        item = {"id": "U", "kind": "pack", "grade": "confirmed", "basis": "document", "source": "fictional paper"}
        _, out = run_register([item])
        self.assertEqual(out["confidence"]["level"], "low")
        self.assertEqual([r["id"] for r in out["what_would_make_this_real"]], ["U"])
        self.assertIn("checked date", out["what_would_make_this_real"][0]["why"])

    def test_office_fact_with_source_and_no_date_names_the_date(self):
        item = {"id": "O", "kind": "office_fact", "grade": "confirmed", "basis": "document", "source": "fictional page"}
        _, out = run_register([item])
        self.assertIn("needs a checked date", out["what_would_make_this_real"][0]["why"])


def state_item(kind, grade, dated, sourced, basis):
    it = {"id": "X", "kind": kind, "grade": grade, "impact": 2}
    if dated:
        it["checked"] = "2027-01-05"
    if sourced:
        it["source"] = "fictional paper"
    if basis:
        it["basis"] = basis
    return it


class EveryState(unittest.TestCase):
    """No register state may end low with an empty ranked list, and a lifted cap must be reachable."""

    def test_low_always_says_what_would_lift_it(self):
        import itertools
        for kind, grade, dated, sourced, basis in itertools.product(
                ("pack", "office_fact"), pc.GRADES, (True, False), (True, False), (None,) + pc.BASES):
            _, out = run_register([state_item(kind, grade, dated, sourced, basis)])
            state = (kind, grade, dated, sourced, basis)
            if out["confidence"]["level"] == "low":
                self.assertTrue(out["what_would_make_this_real"], state)
            for g in out["what_would_make_this_real"]:
                self.assertTrue(g["why"], state)

    def test_confirmed_dated_sourced_without_basis_is_ranked_with_the_reason(self):
        for kind in ("pack", "office_fact"):
            _, out = run_register([state_item(kind, "confirmed", True, True, None)])
            self.assertEqual(out["confidence"]["level"], "low")
            self.assertEqual([r["id"] for r in out["what_would_make_this_real"]], ["X"])
            self.assertIn("record the evidence basis", out["what_would_make_this_real"][0]["why"])

    def test_empty_register_names_a_first_step(self):
        _, out = run_register([])
        self.assertEqual(out["what_would_make_this_real"][0]["id"], "first-dated-evidence")


class FixNext229(unittest.TestCase):
    def test_signin_only_register_is_low_and_asks_for_evidence(self):
        item = {"id": "sign-in-ready", "kind": "user_step", "grade": "confirmed", "basis": "live",
                "source": "fictional check", "checked": "2027-01-05", "impact": 3}
        _, out = run_register([item])
        self.assertEqual(out["confidence"]["level"], "low")
        self.assertEqual(out["what_would_make_this_real"][0]["id"], "first-dated-evidence")
        self.assertNotIn("holds no items", out["what_would_make_this_real"][0]["why"])
        self.assertIn("no evidence items that count", out["what_would_make_this_real"][0]["why"])

    def test_signin_without_basis_does_not_promise_a_lift(self):
        item = {"id": "sign-in-ready", "kind": "user_step", "grade": "confirmed", "source": "fictional check",
                "checked": "2027-01-05", "impact": 3}
        _, out = run_register([item])
        # the first ask is the evidence item; the sign-in record follows it
        self.assertEqual(out["what_would_make_this_real"][0]["id"], "first-dated-evidence")
        why = out["what_would_make_this_real"][1]["why"]
        self.assertNotIn("to lift the cap", why)
        self.assertIn("will not lift the cap", why)

    def test_basisless_confirmed_ranks_after_open_gap_with_no_evidence(self):
        items = [
            {"id": "b-nobasis", "kind": "pack", "grade": "confirmed", "source": "fictional",
             "checked": "2027-01-05", "impact": 3},
            {"id": "c-open", "kind": "pack", "grade": "open", "impact": 2},
        ]
        _, out = run_register(items)
        self.assertEqual([r["id"] for r in out["what_would_make_this_real"]], ["c-open", "b-nobasis"])

    def test_basisless_confirmed_item_does_not_outrank_open_required_gap(self):
        items = [
            {"id": "a-doc", "kind": "pack", "grade": "confirmed", "basis": "document", "source": "fictional",
             "checked": "2027-01-05", "impact": 1},
            {"id": "b-nobasis", "kind": "pack", "grade": "confirmed", "source": "fictional",
             "checked": "2027-01-05", "impact": 3},
            {"id": "c-open", "kind": "pack", "grade": "open", "impact": 2},
        ]
        _, out = run_register(items)
        ranked = out["what_would_make_this_real"]
        self.assertEqual([r["id"] for r in ranked], ["c-open", "b-nobasis"])
        self.assertNotIn("lift the cap", ranked[1]["why"])
        self.assertIn("record the evidence basis", ranked[1]["why"])

    def test_unclaimed_office_receipt_is_not_requested(self):
        reg = json.loads((ROOT / "skills" / "patent-filing" / "assets" / "register.json").read_text(encoding="utf-8"))
        _, out = run_register(reg["items"])
        ids = [r["id"] for r in out["what_would_make_this_real"]]
        self.assertNotIn("sg-filing-receipt", ids)
        self.assertNotIn("uk-filing-receipt", ids)
        _, out = run_register(reg["items"], claims=["filed:sg"])
        self.assertEqual(out["what_would_make_this_real"][0]["id"], "sg-filing-receipt")


if __name__ == "__main__":
    unittest.main()
