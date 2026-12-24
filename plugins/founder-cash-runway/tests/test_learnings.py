"""Tests for rules learned from corrections on real runs. Made-up figures only."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True  # keep the package free of __pycache__ (test_hygiene)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "cash-forecast" / "scripts"))
import cashplan  # noqa: E402
from test_cashplan import EXAMPLE, TODAY, tiny_plan  # noqa: E402


def run(argv):
    buf, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
        code = cashplan.main(argv)
    out = buf.getvalue()
    return code, (json.loads(out) if out.strip() else None)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, content):
        p = self.dir / name
        p.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return str(p)

    def codes(self, plan):
        code, doc = run(["check", "--plan", self.write("p.json", plan), "--today", TODAY])
        return code, {f["code"] for f in doc["findings"]}


class Rollforward(Base):
    HEAD = "date,ref,amount,direction\n"

    def go(self, rows, extra=()):
        csvp = self.write("n.csv", self.HEAD + rows)
        return run(["rollforward", "--csv", csvp, "--opening", "10000", "--opening-as-of", "2027-01-01",
                    "--today", "2027-01-11", *extra])

    def test_reused_reference_on_different_days_is_kept(self):
        # a shop reuses one reference: three payments, three days. A reference-only dedupe keeps one.
        code, doc = self.go("2027-01-03,REF001,100,out\n2027-01-05,REF001,100,out\n2027-01-07,REF001,100,out\n")
        self.assertEqual(code, 0)
        self.assertEqual(doc["result"]["notices_kept"], 3)
        self.assertEqual(doc["result"]["balance_without_card_spending"], "9700.00")

    def test_true_duplicate_is_dropped(self):
        code, doc = self.go("2027-01-03,REF9,250,out\n2027-01-03,REF9,250,out\n")
        self.assertEqual(doc["result"]["notices_kept"], 1)
        self.assertEqual(doc["result"]["notices_dropped"], 1)
        self.assertEqual(doc["result"]["balance_without_card_spending"], "9750.00")

    def test_card_term_shown_both_ways_and_graded_inferred(self):
        code, doc = self.go("2027-01-03,A,500,out\n2027-01-04,B,200,in\n", ["--card-per-day", "20"])
        r = doc["result"]
        self.assertEqual(r["grade"], "inferred")
        self.assertEqual(r["balance_without_card_spending"], "9700.00")
        self.assertEqual(r["balance_with_card_spending"], "9500.00")  # 10 days at 20
        self.assertEqual(r["plan_against"], "balance_with_card_spending")
        self.assertIn("ROLLFORWARD_INFERRED", {f["code"] for f in doc["findings"]})

    def test_no_card_term_is_flagged_as_an_estimate_not_a_bound(self):
        code, doc = self.go("2027-01-03,A,500,out\n")
        hit = [f for f in doc["findings"] if f["code"] == "NO_CARD_TERM"]
        self.assertEqual(len(hit), 1)
        self.assertNotIn("upper bound", hit[0]["fix"])
        self.assertIn("either way", hit[0]["fix"])

    def test_two_blank_reference_look_alikes_are_both_kept_and_listed(self):
        code, doc = self.go("2027-01-03,,250,out\n2027-01-03,,250,out\n")
        self.assertEqual(doc["result"]["notices_kept"], 2)
        self.assertEqual(doc["result"]["balance_without_card_spending"], "9500.00")
        self.assertEqual(len(doc["result"]["possible_duplicates"]), 1)
        self.assertIn("POSSIBLE_DUPLICATE", {f["code"] for f in doc["findings"]})

    def test_negative_card_spending_is_refused_naming_the_field(self):
        csvp = self.write("n.csv", self.HEAD + "2027-01-03,A,5,out\n")
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            code = cashplan.main(["rollforward", "--csv", csvp, "--opening", "100", "--opening-as-of", "2027-01-01",
                                  "--today", "2027-01-11", "--card-per-day", "-20"])
        self.assertEqual(code, 2)
        self.assertIn("--card-per-day", err.getvalue())

    def test_notice_before_the_opening_day_is_not_counted(self):
        code, doc = self.go("2026-12-30,OLD,900,out\n2027-01-03,A,100,out\n")
        self.assertEqual(doc["result"]["balance_without_card_spending"], "9900.00")

    def test_missing_column_exits_2(self):
        csvp = self.write("bad.csv", "date,amount\n2027-01-03,5\n")
        code, _ = run(["rollforward", "--csv", csvp, "--opening", "1", "--opening-as-of", "2027-01-01",
                       "--today", "2027-01-11"])
        self.assertEqual(code, 2)


class Levers(Base):
    def plan(self, lead):
        p = tiny_plan()
        p["accounts"][0]["balance"] = "9000"      # short in month 4 on a 3,000 rent
        p["levers"] = [{"id": "cut-rent", "name": "Halve rent", "pot": "home", "type": "cut",
                        "target": "rent", "scale": "0.5", "lead_days": lead}]
        return p

    def lever(self, lead):
        code, doc = run(["simulate", "--plan", self.write("p.json", self.plan(lead)), "--today", TODAY, "--runs", "50"])
        self.assertEqual(code, 0)
        return doc["result"]["levers_ranked"][0]

    def test_decide_by_is_the_first_short_date_less_the_lead(self):
        lv = self.lever(30)
        self.assertEqual(lv["lead_days"], 30)
        self.assertIsNotNone(lv["decide_by"])
        self.assertFalse(lv["too_late"])

    def test_a_lead_longer_than_the_time_left_is_too_late(self):
        lv = self.lever(400)
        self.assertTrue(lv["too_late"])

    def test_no_lead_means_no_date(self):
        p = self.plan(None)
        del p["levers"][0]["lead_days"]
        code, doc = run(["simulate", "--plan", self.write("p.json", p), "--today", TODAY, "--runs", "50"])
        lv = doc["result"]["levers_ranked"][0]
        self.assertIsNone(lv["decide_by"])
        self.assertFalse(lv["too_late"])


class Inflows(Base):
    def plan(self, likelihood, signed=None):
        p = tiny_plan()
        row = {"id": "grant", "pot": "home", "amount": "5000", "window": ["2027-06-01", "2027-06-30"],
               "likelihood": likelihood, "grade": "inferred", "source": "made-up email"}
        if signed is not None:
            row["signed"] = signed
        p["inflows"] = [row]
        return p

    def test_unsigned_inflow_above_even_odds_warns(self):
        code, codes = self.codes(self.plan("0.8"))
        self.assertEqual(code, 0)
        self.assertIn("INFLOW_NOT_SIGNED", codes)

    def test_signed_inflow_does_not_warn(self):
        self.assertNotIn("INFLOW_NOT_SIGNED", self.codes(self.plan("0.8", True))[1])

    def test_unsigned_inflow_at_even_odds_also_warns(self):
        self.assertIn("INFLOW_NOT_SIGNED", self.codes(self.plan("0.5"))[1])

    def project(self, plan):
        code, doc = run(["project", "--plan", self.write("p.json", plan), "--today", TODAY])
        self.assertEqual(code, 0)
        return doc["result"]

    def test_unsigned_inflow_has_weight_zero_and_is_listed_as_upside(self):
        r = self.project(self.plan("0.9"))
        self.assertEqual([x for x in r["ledger_13_weeks"] if x["line"] == "grant"], [])
        self.assertEqual(sum(1 for m in r["monthly_totals"].values() for p in m.values() if "inflow" in p), 0)
        self.assertEqual([u["line"] for u in r["upside_if_signed"]], ["grant"])
        self.assertEqual(r["upside_if_signed"][0]["likelihood_given"], "0.9")

    def test_signed_inflow_counts_and_is_not_upside(self):
        r = self.project(self.plan("0.9", True))
        self.assertEqual(r["upside_if_signed"], [])
        self.assertTrue(any("inflow" in p for m in r["monthly_totals"].values() for p in m.values()))


class StrictTypes(Base):
    def test_only_the_boolean_true_counts_as_signed(self):
        for bad in ("false", "true", 1, "yes"):
            plan = Inflows.plan(self, "0.9", bad)
            code, codes = self.codes(plan)
            self.assertEqual(code, 3, bad)
            self.assertIn("BAD_SIGNED", codes)
            # forecasting itself also gives the inflow weight 0 (the check is bypassed here on purpose)
            compiled = cashplan.compile_scenario(cashplan.Plan(plan, cashplan.day(TODAY, "t")), {"id": "x"})
            self.assertEqual([i[3] for i in compiled["ins"]], [cashplan.ZERO], bad)
            self.assertEqual(len(compiled["upside_if_signed"]), 1, bad)
        self.assertEqual(self.codes(Inflows.plan(self, "0.9", True))[0], 0)

    def test_paid_must_be_a_boolean(self):
        p = tiny_plan()
        p["obligations"] = [{"id": "fee", "pot": "home", "class": "rent", "amount": "10", "date": "2027-02-20",
                             "paid": "false", "grade": "confirmed", "source": "made-up bill"}]
        code, codes = self.codes(p)
        self.assertEqual(code, 3)
        self.assertIn("BAD_PAID", codes)
        plan = cashplan.Plan(p, cashplan.day(TODAY, "t"))
        self.assertEqual(len(cashplan.occurrences(p["obligations"][0], plan)), 1)  # "false" is not paid

    def test_lever_signed_must_be_a_boolean(self):
        p = tiny_plan()
        p["levers"] = [{"id": "s", "pot": "home", "type": "sell", "amount": "9", "date": "2027-02-01",
                        "signed": "true"}]
        code, codes = self.codes(p)
        self.assertEqual(code, 3)
        self.assertIn("BAD_SIGNED", codes)


class InflowLevers(Base):
    def lever(self, **extra):
        p = tiny_plan()
        p["accounts"][0]["balance"] = "9000"
        p["classes"].append("income")
        p["recurring"].append({"id": "lease-in", "pot": "home", "class": "income", "direction": "in",
                               "amount": "100", "every": "month", "day": 5, "grade": "confirmed",
                               "source": "made-up lease"})
        p["levers"] = [{"id": "sell", "pot": "home", "type": "sell", "amount": "20000", "date": "2027-02-01",
                        "stops": ["lease-in"], **extra}]
        code, doc = run(["simulate", "--plan", self.write("p.json", p), "--today", TODAY, "--runs", "5"])
        self.assertEqual(code, 0)
        return doc["result"]["levers_ranked"][0]

    def test_an_unsigned_sale_buys_nothing_and_shows_its_effect_if_signed(self):
        lv = self.lever()
        self.assertIs(lv["signed"], False)
        self.assertEqual(lv["days_bought"], 0)
        self.assertGreater(lv["days_bought_if_signed"], 0)

    def test_text_signed_is_not_signed_in_the_ranking(self):
        # the check refuses it; the ranking, if reached, must not count it either
        p = tiny_plan()
        plan = cashplan.Plan(dict(p, levers=[{"id": "s", "pot": "home", "type": "sell", "amount": "20000",
                                              "date": "2027-02-01", "signed": "true"}]), cashplan.day(TODAY, "t"))
        self.assertIs(cashplan.rank_levers(plan)[0]["signed"], False)

    def test_a_signed_sale_counts(self):
        lv = self.lever(signed=True)
        self.assertIs(lv["signed"], True)
        self.assertGreater(lv["days_bought"], 0)
        self.assertIsNone(lv["days_bought_if_signed"])

    def test_lead_days_stays_the_parsed_integer(self):
        self.assertEqual(self.lever(lead_days="120")["lead_days"], 120)
        self.assertIsInstance(self.lever(lead_days="120")["lead_days"], int)


class Currency(Base):
    def plan(self, dated):
        p = tiny_plan()
        p["accounts"].append({"id": "euro", "pot": "home", "kind": "cash", "tier": "day", "balance": "1000",
                              "as_of": TODAY, "grade": "confirmed", "source": "made-up export",
                              "currency": "EUR", "fx_to_plan": "1.1"})
        if dated:
            p["accounts"][1]["fx_as_of"] = "2027-01-15 (made-up rate table)"
        return p

    def test_a_rate_note_must_be_a_real_same_day_date_with_a_source(self):
        for note in ("unknown", "2027-01-14 (made-up rate table)", "2027-01-15", "n/a 2027-01-15", 20270115, True,
                     "2027-13-15 (made-up rate table)"):
            p = self.plan(False)
            p["accounts"][1]["fx_as_of"] = note
            self.assertIn("FX_RATE_UNDATED", self.codes(p)[1], note)

    def test_undated_rate_warns_dated_rate_does_not(self):
        self.assertIn("FX_RATE_UNDATED", self.codes(self.plan(False))[1])
        self.assertNotIn("FX_RATE_UNDATED", self.codes(self.plan(True))[1])


class Calibration(Base):
    def test_simulate_says_the_odds_are_not_backtested(self):
        code, doc = run(["simulate", "--plan", self.write("p.json", tiny_plan()), "--today", TODAY, "--runs", "20"])
        self.assertTrue(doc["result"]["calibration"].startswith("NOT_BACKTESTED"))


class SameLuck(Base):
    """What-if cases are read side by side, so each must meet the same luck as the plan. When every case drew its
    own, refusing a grant nobody had counted pushed the example's run-out date later."""

    def cases(self, inflows=(), scenarios=()):
        p = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        p["inflows"] += list(inflows)
        p["scenarios"] += list(scenarios)
        code, doc = run(["simulate", "--plan", self.write("p.json", p), "--today", "2027-01-04", "--runs", "150"])
        self.assertEqual(code, 0)
        return {s["scenario"]: s["pots"] for s in doc["result"]["scenarios"]}

    def test_refusing_a_grant_that_was_never_counted_changes_nothing(self):
        c = self.cases()
        self.assertEqual(c["no-grant"], c["base"])

    def test_dearer_rent_leaves_no_month_better_off(self):
        c = self.cases()
        self.assertNotEqual(c["rent-up"]["bakery"], c["base"]["bakery"])
        for month, cash in c["base"]["bakery"]["cash_left_at"].items():
            for odds, amount in cash.items():
                self.assertLessEqual(float(c["rent-up"]["bakery"]["cash_left_at"][month][odds]), float(amount))

    def test_a_refused_client_or_a_new_bill_leaves_the_other_pot_alone(self):
        client = {"id": "client", "pot": "bakery", "amount": "6000", "window": ["2027-02-01", "2027-04-30"],
                  "likelihood": "0.9", "signed": True, "grade": "inferred", "source": "made-up contract"}
        bill = {"section": "recurring", "id": "ads", "pot": "bakery", "class": "software", "amount": "10",
                "every": "month", "day": 3, "spread": "0.2", "grade": "inferred", "source": "made-up quote"}
        c = self.cases([client], [{"id": "refused", "changes": [{"target": "client", "likelihood": "0"}]},
                                  {"id": "new-bill", "changes": [{"add": bill}]}])
        for case in ("refused", "new-bill"):
            self.assertNotEqual(c[case]["bakery"], c["base"]["bakery"], case)
            self.assertEqual(c[case]["household"], c["base"]["household"], case)


if __name__ == "__main__":
    unittest.main()
