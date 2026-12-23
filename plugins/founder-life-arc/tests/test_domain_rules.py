"""Rules added in 0.1.2 from rebuilding a real net-worth arc: valuation labels, refundable deposits, pass-through funding."""
import json
import tempfile
import unittest
from pathlib import Path

from _util import PKG, run, write_json, write_jsonl

META = {"kind": "company", "title": "Example Co", "currency": "USD", "as_of": "2025-11", "scale": 1, "unit": "USD",
        "lines": [{"key": "cash", "label": "Cash", "liquid": True}, {"key": "home", "label": "Home", "liquid": False}]}


def bal(year, line, mid, grade="confirmed", basis="record", **kw):
    return dict({"type": "balance", "year": year, "line": line, "low": mid, "mid": mid, "high": mid, "grade": grade,
                 "basis": basis, "source": "made-up test figure"}, **kw)


def fund(year, kind, amount, **kw):
    return dict({"type": "funding", "year": year, "when": f"{year}-03", "what": "test", "source_kind": kind, "amount": amount,
                 "grade": "confirmed", "basis": "record", "source": "made-up test figure"}, **kw)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, rows, meta=META):
        write_jsonl(self.d / "rows.jsonl", rows)
        write_json(self.d / "meta.json", meta)
        code, out, err = run("series_build.py", "--rows", self.d / "rows.jsonl", "--meta", self.d / "meta.json",
                             "--generated-at", "2026-01-01T00:00:00Z")
        return code, (json.loads(out) if out.strip().startswith("{") else out), err


class Valuation(Case):
    BASE = [bal(2024, "cash", 100), bal(2024, "home", 300), bal(2025, "cash", 100, as_of="2025-11-20"), ]

    def test_home_at_cost_is_named_and_a_market_valuation_is_not(self):
        code, out, err = self.build(self.BASE + [bal(2025, "home", 300, valuation="cost", as_of="2025-11-20")])
        self.assertEqual(code, 0, err)
        self.assertEqual([n["line"] for n in out["valuation_notes"]], ["home"])
        self.assertIn("not a market value", out["valuation_notes"][0]["note"])
        code, out, err = self.build(self.BASE + [bal(2025, "home", 410, valuation="appraisal", as_of="2025-11-20")])
        self.assertEqual(code, 0, err)
        self.assertEqual(out["valuation_notes"], [])

    def test_an_interpolated_year_never_inherits_the_label(self):
        rows = [bal(2020, "cash", 10), bal(2020, "home", 100, valuation="cost"), bal(2025, "cash", 10, as_of="2025-11-20"),
                bal(2025, "home", 100, valuation="cost", as_of="2025-11-20")]
        code, out, err = self.build(rows)
        self.assertEqual(code, 0, err)
        mid = next(s for s in out["series"] if s["year"] == 2022)
        self.assertIsNone(mid["lines"]["home"]["valuation"])

    def test_register_accepts_val_and_refuses_an_unknown_kind(self):
        f = self.d / "me"
        run("register.py", "init", "--folder", f, "--currency", "GBP", "--as-of", "2026-11", "--lines", "home:Home:illiquid", "--today", "2026-12-20")
        code, _, err = run("register.py", "add", "--folder", f, "--today", "2026-12-20",
                           "--reading", "2024|home|300000|300000|300000|inferred|user-stated|made-up|val=cost")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads((f / "rows.jsonl").read_text(encoding="utf-8").splitlines()[0])["valuation"], "cost")
        code, _, err = run("register.py", "add", "--folder", f, "--today", "2026-12-20",
                           "--reading", "2024|home|300000|300000|300000|inferred|user-stated|made-up|val=hunch")
        self.assertEqual(code, 2)
        self.assertIn("val=", err)


class Spending(Case):
    def test_a_refundable_deposit_is_kept_out_of_the_run_rate(self):
        # two months of 1000 household spending; a 5000 deposit that comes back is not spending: run-rate stays 1000
        sp = lambda m, a, **kw: dict({"type": "spend", "month": m, "amount": a, "category": "x", "account": "Everyday",  # noqa: E731
                                      "grade": "confirmed", "basis": "record", "source": "made-up"}, **kw)
        rows = [bal(2025, "cash", 100, as_of="2025-11-20"), sp("2025-09", 1000), sp("2025-10", 1000), sp("2025-10", 5000, refundable=True, one_off=True)]
        code, out, err = self.build(rows, dict(META, kind="person", birth={"year": 1990, "month": 1}))
        self.assertEqual(code, 0, err)
        self.assertEqual(out["spending"]["run_rate_a_month"], 1000.0)
        self.assertEqual(out["spending"]["refundable_total"], 5000.0)


class PassThrough(Case):
    def test_founder_own_money_is_shown_beside_what_passed_through(self):
        # founder 100 of own money, a grant of 300 that passed through the founder's accounts, an outside note of 50 paid in directly
        rows = [bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "founder", 100), fund(2024, "grant", 300, via_founder=True),
                fund(2024, "outside", 50)]
        code, out, err = self.build(rows)
        self.assertEqual(code, 0, err)
        view = out["founder_money_view"]
        self.assertEqual((view["founder_money_in_books"], view["passed_through_founder"]), (100.0, 300.0))
        self.assertEqual(out["funding_totals"]["grant"], 300.0)

    def test_floor_and_ceiling_when_the_loans_may_hold_the_grant(self):
        # books show founder loans of 300; a grant of 200 passed through: own money is between 100 and 300
        rows = [bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "founder", 300), fund(2024, "grant", 200, via_founder=True)]
        code, out, err = self.build(rows)
        self.assertEqual(code, 0, err)
        view = out["founder_money_view"]
        self.assertEqual((view["founder_own_money_floor"], view["founder_own_money_ceiling"]), (100.0, 300.0))

    def test_traced_amount_lowers_the_ceiling(self):
        # loans 300, grant 200 passed through, 80 of it traced into the loans: ceiling 300 - 80 = 220, floor 100
        rows = [bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "founder", 300),
                fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=80)]
        code, out, err = self.build(rows)
        self.assertEqual(code, 0, err)
        view = out["founder_money_view"]
        self.assertEqual((view["founder_own_money_floor"], view["founder_own_money_ceiling"]), (100.0, 220.0))

    def test_traced_amount_is_reported_beside_the_range(self):
        rows = [bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "founder", 300),
                fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=80)]
        view = self.build(rows)[1]["founder_money_view"]
        self.assertEqual((view["traced_into_founder_loans"], view["founder_own_money_ceiling"]), (80.0, 220.0))

    def test_bad_traces_are_input_errors(self):
        loans = fund(2024, "founder", 300)
        cases = {  # message part -> rows
            "cannot be negative": [loans, fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=-5)],
            "larger than the row's own amount": [loans, fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=250)],
            "money cannot be traced": [fund(2024, "founder", 100), fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=80),
                                       fund(2024, "outside", 50, via_founder=True, traced_into_founder_loans=30)]}
        for why, rows in cases.items():
            code, _, err = self.build([bal(2025, "cash", 100, as_of="2025-11-20")] + rows)
            self.assertEqual(code, 2, why)
            self.assertIn(why, err)

    def test_traced_money_is_one_receipt_for_reconciliation(self):
        # grant 200 (80 of it lent on as part of the 300 founder loans): the bank got 300 + 120 = 420, not 500
        rows = [bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "founder", 300),
                fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=80),
                {"type": "cash_in", "year": 2024, "amount": 420, "grade": "confirmed", "basis": "record", "source": "t"}]
        code, out, err = self.build(rows)
        self.assertEqual(code, 0, err)
        self.assertEqual(out["funding_distinct_receipts"], 420.0)
        rows[-1]["amount"] = 500
        self.assertEqual(self.build(rows)[0], 3)

    def _cash(self, year, amount):
        return {"type": "cash_in", "year": year, "amount": amount, "grade": "confirmed", "basis": "record", "source": "t"}

    def test_traced_money_into_a_later_year_loan_reconciles_in_the_grant_year(self):
        # grant 200 in 2024, 80 of it lent on in a 300 loan booked in 2025: the bank shows 200 then 220
        base = [bal(2025, "cash", 100, as_of="2025-11-20"), fund(2025, "founder", 300),
                fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=80)]
        self.assertEqual(self.build(base + [self._cash(2024, 200), self._cash(2025, 220)])[0], 0)
        self.assertEqual(self.build(base + [self._cash(2024, 120), self._cash(2025, 300)])[0], 3)

    def test_partly_traced_grant_accepts_a_bank_total_inside_the_overlap_range(self):
        # loans 300 + grant 200 with 80 traced: 420 if no more overlap, 300 if all of it overlaps
        rows = [bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "founder", 300),
                fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=80)]
        code, out, err = self.build(rows + [self._cash(2024, 400)])
        self.assertEqual(code, 0, err)
        self.assertEqual((out["funding_distinct_receipts"], out["funding_distinct_receipts_low"]), (420.0, 300.0))
        self.assertEqual(self.build(rows + [self._cash(2024, 420)])[0], 0)
        self.assertEqual(self.build(rows + [self._cash(2024, 290)])[0], 3)
        self.assertEqual(self.build(rows + [self._cash(2024, 430)])[0], 3)

    def test_unexplained_opening_gap_does_not_halt_the_build(self):
        # the build has no windfall check: a balance that is not explained by one year's flows still builds
        rows = [bal(2023, "cash", 500), bal(2024, "cash", 100), bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "grant", 300)]
        self.assertEqual(self.build(rows)[0], 0)

    def test_misspelled_valuation_is_an_input_error(self):
        code, _, err = self.build([bal(2025, "home", 300, valuation="costt", as_of="2025-11-20")])
        self.assertNotEqual(code, 0)
        self.assertIn("valuation", err)

    def test_only_json_true_or_false_is_accepted(self):
        for bad in ("maybe", "yes", "no", "1", "0", "", 1, 0, None):
            rows = [bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "grant", 300, via_founder=bad)]
            code, _, err = self.build(rows)
            self.assertNotEqual(code, 0, repr(bad))
            self.assertIn("via_founder must be the JSON value true or false", err)

    def test_the_range_is_labelled_as_books_figure_not_own_money(self):
        rows = [bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "founder", 300), fund(2024, "grant", 200, via_founder=True)]
        view = self.build(rows)[1]["founder_money_view"]
        self.assertNotIn("founder_own_money", view)
        self.assertEqual((view["founder_money_in_books"], view["founder_own_money_floor"]), (300.0, 100.0))

    def test_view_is_kept_when_marked_amounts_total_zero(self):
        rows = [bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "founder", 100), fund(2024, "grant", 0, via_founder=True)]
        code, out, err = self.build(rows)
        self.assertEqual(code, 0, err)
        self.assertIn("founder_money_view", out)

    def test_no_view_when_nothing_passed_through(self):
        code, out, err = self.build([bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "founder", 100)])
        self.assertEqual(code, 0, err)
        self.assertNotIn("founder_money_view", out)

    def test_via_founder_is_refused_on_revenue(self):
        code, _, err = self.build([bal(2025, "cash", 100, as_of="2025-11-20"), fund(2024, "revenue", 10, via_founder=True)])
        self.assertEqual(code, 2)
        self.assertIn("via_founder", err)


class Docs(unittest.TestCase):
    def test_the_domain_rules_are_linked_and_complete(self):
        skill = (PKG / "skills" / "life-arc" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/domain-rules.md", skill)
        text = (PKG / "skills" / "life-arc" / "references" / "domain-rules.md").read_text(encoding="utf-8")
        heads = [ln for ln in text.splitlines() if ln.startswith("## ")]
        self.assertEqual(len(heads), 11)
        self.assertIn("fictional", text)

    def test_part_owner_claim_counts_the_loan_once_outside_the_percentage(self):
        text = (PKG / "skills" / "life-arc" / "references" / "domain-rules.md").read_text(encoding="utf-8")
        self.assertIn("net assets of 100 after a founder loan of 40", text)
        self.assertIn("40 + 50 = 90", text)
        self.assertNotIn("net assets + what you have lent", text)


if __name__ == "__main__":
    unittest.main()
