"""Tests for scenario edge cases: cuts, signed flags, sales, rate notes, short rows and measured zero. Made-up figures only; nothing pays, signs in, cancels or sends."""
import sys
import unittest

sys.dont_write_bytecode = True  # keep the package free of __pycache__ (test_hygiene)
from test_cashplan import TODAY, tiny_plan  # noqa: E402
from test_learnings import Base, run  # noqa: E402


class SlowCut(Base):
    def lever(self, lead):
        p = tiny_plan()
        p["accounts"][0]["balance"] = "9000"
        p["levers"] = [{"id": "cut-rent", "pot": "home", "type": "cut", "target": "rent", "scale": "0.5",
                        "lead_days": lead}]
        code, doc = run(["simulate", "--plan", self.write("p.json", p), "--today", TODAY, "--runs", "20"])
        return code, doc

    def test_a_cut_too_late_does_not_buy_days_before_its_lead_has_run(self):
        code, doc = self.lever(600)
        self.assertEqual(code, 0)
        lv = doc["result"]["levers_ranked"][0]
        self.assertTrue(lv["too_late"])
        self.assertEqual(lv["effective_from"], "2028-09-06")
        self.assertFalse(lv["days_bought"])

    def test_a_negative_lead_on_a_cut_is_refused(self):
        code, _ = self.lever(-30)
        self.assertEqual(code, 2)


class ScenarioSigned(Base):
    def test_a_scenario_inflow_with_text_signed_is_flagged(self):
        p = tiny_plan()
        p["scenarios"].append({"id": "extra", "changes": [{"add": {
            "section": "inflows", "id": "gift", "pot": "home", "amount": "5000", "signed": "false",
            "window": ["2027-02-01", "2027-02-01"]}}]})
        code, doc = run(["check", "--plan", self.write("p.json", p), "--today", TODAY])
        self.assertIn("BAD_SIGNED", {f["code"] for f in doc["findings"]})
        self.assertNotEqual(code, 0)


class UnsignedSale(Base):
    def test_an_unsigned_sale_loses_no_income(self):
        p = tiny_plan()
        p["classes"].append("income")
        p["recurring"].append({"id": "lease-in", "pot": "home", "class": "income", "direction": "in",
                               "amount": "2500", "every": "month", "day": 5, "grade": "confirmed",
                               "source": "made-up lease"})
        p["levers"] = [{"id": "sell", "pot": "home", "type": "sell", "amount": "20000", "date": "2027-02-01",
                        "signed": False, "stops": ["lease-in"]}]
        _, doc = run(["simulate", "--plan", self.write("p.json", p), "--today", TODAY, "--runs", "20"])
        self.assertEqual(doc["result"]["levers_ranked"][0]["income_lost_lines"], [])
        p["levers"][0]["signed"] = True
        _, doc = run(["simulate", "--plan", self.write("p.json", p), "--today", TODAY, "--runs", "20"])
        self.assertEqual(doc["result"]["levers_ranked"][0]["income_lost_lines"], ["lease-in"])


class RateNote(Base):
    def test_a_placeholder_source_does_not_clear_the_note(self):
        for note in ("2027-01-15 (source unknown)", "2027-01-15 (x)", "2027-01-15 (n/a)", "2027-01-15 (none)"):
            p = tiny_plan()
            p["accounts"].append({"id": "euro", "pot": "home", "kind": "cash", "tier": "day", "balance": "1000",
                                  "as_of": TODAY, "grade": "confirmed", "source": "made-up export",
                                  "currency": "EUR", "fx_to_plan": "1.1", "fx_as_of": note})
            _, doc = run(["check", "--plan", self.write("p.json", p), "--today", TODAY])
            self.assertIn("FX_RATE_UNDATED", {f["code"] for f in doc["findings"]}, note)


class ShortRow(Base):
    def test_a_cut_off_row_is_refused_when_the_header_declares_the_column(self):
        csvp = self.write("a.csv", "date,amount,account,class,counterparty\n2027-01-03,-50,current,rent\n")
        code, _ = run(["actuals", "--plan", self.write("p.json", tiny_plan()), "--today", TODAY, "--csv", csvp])
        self.assertEqual(code, 2)


class MeasuredZeroCard(Base):
    def go(self, extra):
        csvp = self.write("n.csv", "date,ref,amount,direction\n2027-01-03,R1,100,out\n")
        return run(["rollforward", "--csv", csvp, "--opening", "10000", "--opening-as-of", "2027-01-01",
                    "--today", "2027-01-11", *extra])

    def test_an_explicit_zero_is_a_measurement(self):
        _, doc = self.go(["--card-per-day", "0"])
        self.assertNotIn("NO_CARD_TERM", {f["code"] for f in doc["findings"]})
        self.assertEqual(doc["result"]["plan_against"], "balance_with_card_spending")

    def test_a_missing_flag_still_warns(self):
        _, doc = self.go([])
        self.assertIn("NO_CARD_TERM", {f["code"] for f in doc["findings"]})
        self.assertTrue(doc["result"]["plan_against"].startswith("none"))


if __name__ == "__main__":
    unittest.main()
