"""Rate-note letters and the bounds on day counts. Made-up figures only; nothing pays, signs in, cancels or sends."""
import sys
import unittest

sys.dont_write_bytecode = True  # keep the package free of __pycache__ (test_hygiene)
from test_cashplan import TODAY, tiny_plan  # noqa: E402
from test_learnings import Base, run  # noqa: E402

BOUND = 3650


class RateNoteLetters(Base):
    def findings(self, note):
        p = tiny_plan()
        p["accounts"].append({"id": "euro", "pot": "home", "kind": "cash", "tier": "day", "balance": "1000",
                              "as_of": TODAY, "grade": "confirmed", "source": "made-up export",
                              "currency": "EUR", "fx_to_plan": "1.1", "fx_as_of": note})
        _, doc = run(["check", "--plan", self.write("p.json", p), "--today", TODAY])
        return {f["code"] for f in doc["findings"]}

    def test_digits_alone_never_name_a_source(self):
        for note in ("2027-01-15 (source:00)", "2027-01-15 (00)", "2027-01-15 (source: 12)",
                     "2027-01-15 (n/a)", "2027-01-15 (-)"):
            self.assertIn("FX_RATE_UNDATED", self.findings(note), note)

    def test_letters_name_a_source(self):
        for note in ("2027-01-15 (ECB)", "2027-01-15 (bank table)", "2027-01-15 (ecb2)"):
            self.assertNotIn("FX_RATE_UNDATED", self.findings(note), note)


class DayBounds(Base):
    def plan(self, **lever):
        p = tiny_plan()
        p["accounts"][0]["balance"] = "9000"
        p["levers"] = [{"id": "lv", "pot": "home", **lever}]
        return p

    def go(self, p, cmd="simulate"):
        return run([cmd, "--plan", self.write("p.json", p), "--today", TODAY, "--runs", "20"])

    def test_huge_lead_on_a_cut_is_handled_bad_input(self):
        code, _ = self.go(self.plan(type="cut", target="rent", scale="0.5", lead_days=3000000))
        self.assertEqual(code, 2)

    def test_huge_lead_on_a_sale_and_an_inflow_is_handled_bad_input(self):
        for kind in ("sell", "inflow"):
            code, _ = self.go(self.plan(type=kind, amount="500", date="2027-03-01", signed=True,
                                        lead_days=3000000))
            self.assertEqual(code, 2, kind)

    def test_the_bound_itself_is_accepted_and_one_more_is_refused(self):
        ok, _ = self.go(self.plan(type="cut", target="rent", scale="0.5", lead_days=BOUND))
        self.assertEqual(ok, 0)
        over, _ = self.go(self.plan(type="cut", target="rent", scale="0.5", lead_days=BOUND + 1))
        self.assertEqual(over, 2)
        sale, _ = self.go(self.plan(type="sell", amount="500", date="2027-03-01", signed=True,
                                    lead_days=BOUND))
        self.assertEqual(sale, 0)

    def test_huge_notice_days_is_handled_bad_input(self):
        code, _ = self.go(self.plan(type="cut", target="rent", scale="0.5", notice_days=3000000))
        self.assertEqual(code, 2)

    def test_huge_shift_days_in_a_scenario_is_handled_bad_input(self):
        p = tiny_plan()
        p["inflows"] = [{"id": "gift", "pot": "home", "amount": "100", "window": ["2027-02-01", "2027-02-01"],
                       "grade": "inferred", "source": "made-up note"}]
        p["scenarios"].append({"id": "late", "changes": [{"target": "gift", "shift_days": 3000000}]})
        code, _ = self.go(p)
        self.assertEqual(code, 2)

    def test_huge_weeks_is_handled_bad_input(self):
        code, _ = run(["project", "--plan", self.write("p.json", tiny_plan()), "--today", TODAY,
                       "--weeks", "9000000"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
