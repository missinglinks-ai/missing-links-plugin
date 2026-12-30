"""The bank totals of all years are explained by ONE allocation of the untraced pass-through money;
totals subtract only what a loan absorbed; a trace nothing can absorb is refused."""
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


class OnlyTheShortYearIsNamed(Case):
    def named(self, rows):
        code, out, err = self.build(rows)
        self.assertIn(code, (0, 3), err)
        return [f["year"] for f in out["findings"]] if code == 3 else []

    def test_a_year_the_grant_cannot_reach_does_not_condemn_a_later_year(self):
        # the 2024 grant cannot sit in the 2023 loan, so 2023 is short on its own; 50 of the grant explains 2024
        rows = BASE + [fund(2023, "founder", 100), fund(2024, "founder", 100), fund(2024, "grant", 100, via_founder=True)]
        self.assertEqual(self.named(rows + [cash(2023, 50), cash(2024, 150)]), [2023])

    def test_a_year_with_its_own_money_is_not_named_beside_two_that_compete(self):
        rows = BASE + [fund(2023, "founder", 100), fund(2024, "founder", 100), fund(2023, "grant", 150, via_founder=True),
                       fund(2025, "founder", 100), fund(2025, "grant", 100, via_founder=True)]
        self.assertEqual(self.named(rows + [cash(2023, 150), cash(2024, 0), cash(2025, 100)]), [2023, 2024])


class TraceSitsWhereTheBankTotalsSay(Case):
    ROWS = BASE + [fund(2023, "grant", 100, via_founder=True, traced_into_founder_loans=100), fund(2024, "founder", 100),
                   fund(2025, "founder", 100)]

    def code(self, *totals, rows=None):
        return self.build((rows or self.ROWS) + [cash(y, a) for y, a in zip((2023, 2024, 2025), totals)])[0]

    def test_the_later_loan_may_hold_the_trace(self):
        self.assertEqual(self.code(100, 100, 0), 0)

    def test_the_earlier_loan_may_hold_it_or_both_may_share_it(self):
        self.assertEqual(self.code(100, 0, 100), 0)
        self.assertEqual(self.code(100, 40, 60), 0)

    def test_totals_that_take_it_off_twice_or_not_at_all_are_refused(self):
        self.assertEqual(self.code(100, 0, 0), 3)
        self.assertEqual(self.code(100, 100, 100), 3)
        self.assertEqual(self.code(100, 60, 60), 3)
        self.assertEqual(self.code(0, 100, 100), 3)

    def test_a_traced_row_beside_an_untraced_one(self):
        rows = self.ROWS + [fund(2025, "grant", 50, via_founder=True)]
        self.assertEqual(self.code(100, 100, 50, rows=rows), 0)
        self.assertEqual(self.code(100, 0, 100, rows=rows), 0)
        code, out, err = self.build(rows)
        self.assertEqual(code, 0, err)
        self.assertEqual((out["funding_distinct_receipts"], out["funding_distinct_receipts_low"]), (250, 200))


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

    def test_each_year_takes_the_deduction_its_loan_holds(self):
        # (rows, bank totals that add to the receipts and pass, the same sum with the deduction in the wrong year)
        fixtures = [
            (BASE + [fund(2023, "founder", 300), fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=100),
                     fund(2025, "founder", 100)], (300, 200, 0), (200, 200, 100)),
            (BASE + [fund(2023, "founder", 100), fund(2023, "grant", 100, via_founder=True, traced_into_founder_loans=100),
                     fund(2024, "outside", 70)], (100, 70), (170, 0)),
            (BASE + [fund(2023, "grant", 100, via_founder=True), fund(2024, "founder", 100),
                     fund(2024, "outside", 50)], (100, 50), (0, 150)),
        ]
        for rows, right, wrong in fixtures:
            for totals, expected in ((right, 0), (wrong, 3)):
                code, out, err = self.build(rows + [cash(2023 + i, a) for i, a in enumerate(totals)])
                self.assertEqual(code, expected, (totals, err))
                if expected == 0:
                    low = out.get("funding_distinct_receipts_low", out["funding_distinct_receipts"])
                    self.assertTrue(low <= sum(totals) <= out["funding_distinct_receipts"], (totals, out))


if __name__ == "__main__":
    unittest.main()
