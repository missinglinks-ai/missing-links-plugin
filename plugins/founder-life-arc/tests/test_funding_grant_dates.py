"""A grant only sits in loans of its own year or later; the bank total is accepted under any feasible overlap."""
from test_domain_rules import Case, bal, fund


def cash(year, amount):
    return {"type": "cash_in", "year": year, "amount": amount, "grade": "confirmed", "basis": "record", "source": "t"}


BASE = [bal(2025, "cash", 100, as_of="2025-11-20")]


class GrantDateRule(Case):
    def test_grant_is_not_taken_off_a_loan_booked_before_it(self):
        # loan 300 in 2023; grant 200 in 2024 with 100 traced: the 2023 loan cannot hold it. it is refused as bad input
        # (it was once let through and the full trace reported as absorbed)
        rows = BASE + [fund(2023, "founder", 300), fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=100)]
        self.assertNotEqual(self.build(rows + [cash(2023, 300), cash(2024, 200)])[0], 0)
        rows = rows + [fund(2025, "founder", 100)]  # a later loan can hold it
        self.assertEqual(self.build(rows + [cash(2023, 200), cash(2024, 200), cash(2025, 100)])[0], 3)
        self.assertEqual(self.build(rows + [cash(2023, 300), cash(2024, 200), cash(2025, 0)])[0], 0)

    def test_grant_is_taken_off_a_loan_of_its_own_or_a_later_year(self):
        rows = BASE + [fund(2023, "founder", 300), fund(2025, "founder", 100),
                       fund(2024, "grant", 200, via_founder=True, traced_into_founder_loans=100)]
        self.assertEqual(self.build(rows + [cash(2023, 300), cash(2024, 200), cash(2025, 50)])[0], 3)
        self.assertEqual(self.build(rows + [cash(2023, 200), cash(2024, 200), cash(2025, 100)])[0], 3)
        self.assertEqual(self.build(rows + [cash(2023, 300), cash(2024, 200), cash(2025, 0)])[0], 0)


class FeasibleOverlap(Case):
    ROWS = BASE + [fund(2023, "founder", 100), fund(2024, "founder", 200), fund(2023, "grant", 150, via_founder=True)]

    def test_overlap_in_a_later_loan_is_accepted(self):
        # all 150 of the grant sits in the 2024 loan: 2023 got 250, 2024 got 50
        self.assertEqual(self.build(self.ROWS + [cash(2023, 250), cash(2024, 50)])[0], 0)

    def test_overlap_in_the_first_loan_is_accepted(self):
        self.assertEqual(self.build(self.ROWS + [cash(2023, 150), cash(2024, 200)])[0], 0)

    def test_understated_totals_are_still_refused(self):
        self.assertEqual(self.build(self.ROWS + [cash(2023, 250), cash(2024, 40)])[0], 3)
        self.assertEqual(self.build(self.ROWS + [cash(2023, 140), cash(2024, 200)])[0], 3)
        self.assertEqual(self.build(self.ROWS + [cash(2023, 250), cash(2024, 210)])[0], 3)
