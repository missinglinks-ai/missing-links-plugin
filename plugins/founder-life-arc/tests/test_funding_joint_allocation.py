"""The bank totals of all years are explained by ONE allocation of the untraced pass-through money;
totals subtract only what a loan absorbed; a trace nothing can absorb is refused."""
import json
import unittest
from decimal import Decimal

from test_domain_rules import Case, bal, fund
from test_funding_grant_dates import BASE, cash


class JointOverlap(Case):
    ROWS = BASE + [fund(2023, "founder", 200), fund(2024, "founder", 200), fund(2023, "grant", 150, via_founder=True)]

    def test_one_grant_cannot_explain_two_years_beyond_its_amount(self):
        # 2023 got 350, 2024 got 200: shortfalls 150 and 50 need 200 of overlap from a grant of 150
        self.assertEqual(self.build(self.ROWS + [cash(2023, 200), cash(2024, 150)])[0], 3)

    def test_the_same_grant_explaining_two_smaller_shortfalls_is_accepted(self):
        self.assertEqual(self.build(self.ROWS + [cash(2023, 250), cash(2024, 150)])[0], 0)

    def test_two_years_that_need_the_same_loan_room_are_refused(self):
        # loans 100 (2023) and 100 (2024) and a grant of 150: shortfalls 100 and 100 need 200 of room from 150
        rows = BASE + [fund(2023, "founder", 100), fund(2024, "founder", 100), fund(2023, "grant", 150, via_founder=True)]
        self.assertEqual(self.build(rows + [cash(2023, 150), cash(2024, 0)])[0], 3)
        self.assertEqual(self.build(rows + [cash(2023, 150), cash(2024, 50)])[0], 0)
        self.assertEqual(self.build(rows + [cash(2023, 150), cash(2024, 100)])[0], 0)

    def test_a_year_with_no_bank_total_is_left_open(self):
        self.assertEqual(self.build(self.ROWS + [cash(2023, 200)])[0], 0)


class TracedTotals(Case):
    def test_a_trace_against_a_loan_dated_before_the_grant_is_refused(self):
        rows = BASE + [fund(2023, "founder", 300), fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=100)]
        code, out, err = self.build(rows)
        self.assertNotEqual(code, 0)
        self.assertIn("booked before the grant", err + str(out))

    def test_receipts_equal_the_sum_of_the_annual_figures(self):
        rows = BASE + [fund(2023, "founder", 300), fund(2024, "grant", 200, via_founder=True), fund(2025, "founder", 80),
                       fund(2025, "grant", 120, via_founder=True, traced_into_founder_loans=80)]
        code, out, err = self.build(rows + [cash(2023, 300), cash(2024, 200), cash(2025, 120)])
        self.assertEqual(code, 0, err)
        self.assertEqual(Decimal(str(out["funding_distinct_receipts"])), Decimal(300 + 200 + 120))

    def test_total_equals_the_annual_sum_in_every_traced_fixture(self):
        fixtures = [
            BASE + [fund(2023, "founder", 300), fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=100),
                    fund(2025, "founder", 100)],
            BASE + [fund(2023, "founder", 100), fund(2024, "founder", 200), fund(2023, "grant", 150, via_founder=True)],
            BASE + [fund(2023, "founder", 100), fund(2023, "grant", 100, via_founder=True, traced_into_founder_loans=100)],
            BASE + [fund(2023, "founder", 100), fund(2024, "outside", 50)],
        ]
        for rows in fixtures:
            code, out, err = self.build(rows)
            self.assertEqual(code, 0, err)
            annual = {}
            for f in rows:
                if f["type"] == "funding":
                    annual[f["year"]] = annual.get(f["year"], 0) + f["amount"]
            traced = sum(f.get("traced_into_founder_loans", 0) for f in rows)
            self.assertEqual(Decimal(str(out["funding_distinct_receipts"])), Decimal(sum(annual.values()) - traced))
            self.assertEqual(sum(Decimal(str(v)) for v in out["funding_totals"].values()) - traced,
                             Decimal(str(out["funding_distinct_receipts"])))
            if "funding_distinct_receipts_low" in out:
                self.assertLessEqual(Decimal(str(out["funding_distinct_receipts_low"])), Decimal(str(out["funding_distinct_receipts"])))


if __name__ == "__main__":
    unittest.main()
