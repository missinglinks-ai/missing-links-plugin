"""Known-answer tests for series_build.py. Every expected number is worked by hand in the comment beside it."""
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from _util import CA, LA, run, write_json, write_jsonl  # noqa: F401

import series_build as sb

META = {"kind": "person", "title": "Test", "currency": "USD", "as_of": "2025-11", "scale": 1, "unit": "USD",
        "birth": {"year": 1990, "month": 6},
        "lines": [{"key": "a", "label": "Alpha"}, {"key": "b", "label": "Beta"}, {"key": "c", "label": "Gamma"}]}


def bal(year, line, low, mid, high, grade="confirmed", basis="record", **kw):
    return dict({"type": "balance", "year": year, "line": line, "low": low, "mid": mid, "high": high,
                 "grade": grade, "basis": basis, "source": "test"}, **kw)


ROWS = [
    bal(2023, "a", 50, 50, 50), bal(2023, "b", 10, 20, 30, "inferred", "memory"), bal(2023, "c", 10, 10, 10),
    bal(2025, "a", 60, 60, 60, as_of="2025-11-20"), bal(2025, "b", 20, 30, 40, "inferred", "memory"),
    bal(2025, "c", 10, 10, 10, as_of="2025-01-01"),
]


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, rows=ROWS, meta=META, fx=None, *extra):
        write_jsonl(self.d / "rows.jsonl", rows)
        write_json(self.d / "meta.json", meta)
        args = ["--rows", self.d / "rows.jsonl", "--meta", self.d / "meta.json", "--generated-at", "2026-01-01T00:00:00Z", *extra]
        if fx:
            write_json(self.d / "fx.json", fx)
            args += ["--fx", self.d / "fx.json"]
        code, out, err = run("series_build.py", *args)
        return code, (json.loads(out) if out.strip().startswith("{") else out), err


class Rules(unittest.TestCase):
    def test_age_from_birth_month(self):
        # born June 1990: end of March 2025 -> 34 (birthday not reached); June and December 2025 -> 35
        self.assertEqual(sb.age_at(1990, 6, 2025, 3), 34)
        self.assertEqual(sb.age_at(1990, 6, 2025, 6), 35)
        self.assertEqual(sb.age_at(1990, 6, 2025, 12), 35)

    def test_confidence_rule_thresholds(self):
        # the stated rule: open -> low; confirmed-and-fresh share >= 0.8 high, >= 0.5 medium, else low
        lv = lambda share, open_=0: sb.confidence_level({"confirmed": Decimal(share)}, open_)  # noqa: E731
        self.assertEqual(lv("0.8"), "high")
        self.assertEqual(lv("0.79"), "medium")
        self.assertEqual(lv("0.5"), "medium")
        self.assertEqual(lv("0.49"), "low")
        self.assertEqual(lv("1", 1), "low")

    def test_shares_count_stale_as_inferred(self):
        # 60 confirmed, 30 inferred, 10 confirmed but stale: confirmed-fresh 60/100, inferred 40/100
        cells = [("a", {"grade": "confirmed", "mid": Decimal(60)}), ("b", {"grade": "inferred", "mid": Decimal(30)}),
                 ("c", {"grade": "confirmed", "mid": Decimal(10)})]
        s = sb.shares_of(cells, stale_keys={"c"})
        self.assertEqual((s["confirmed"], s["inferred"], s["open"]), (Decimal("0.6"), Decimal("0.4"), Decimal(0)))
        self.assertEqual(sb.confidence_level(s, 0), "medium")


class Series(Case):
    def test_interpolation_and_grades(self):
        code, out, _ = self.build()
        self.assertEqual(code, 0)
        y = {s["year"]: s for s in out["series"]}
        # 2024 sits halfway: a (50+60)/2 = 55, b (20+30)/2 = 25 with band (10+20)/2 to (30+40)/2 = 15 to 35, c 10
        self.assertEqual(y[2024]["net"], 90.0)
        self.assertEqual((y[2024]["lines"]["b"]["low"], y[2024]["lines"]["b"]["high"]), (15.0, 35.0))
        self.assertEqual(y[2024]["lines"]["a"]["basis"], "interpolated")
        self.assertEqual(y[2024]["lines"]["a"]["grade"], "inferred")
        self.assertEqual(y[2025]["age"], 35)  # end of November 2025, born June 1990

    def test_today_confidence_and_stale(self):
        code, out, _ = self.build()
        t = out["confidence"]["today"]
        # today = 30 Nov 2025; Gamma read 1 Jan 2025 = 333 days > 45 -> stale, counts as inferred.
        # confirmed-fresh: Alpha 60 of 100 -> 60% -> medium
        self.assertEqual(t["level"], "medium")
        self.assertEqual(out["series"][-1]["lines"]["c"]["stale"], True)
        self.assertEqual(out["series"][-1]["lines"]["a"]["stale"], False)
        self.assertIn("60%", t["reason"])

    def test_history_confidence(self):
        code, out, _ = self.build()
        # totals: 2023 80, 2024 90, 2025 100 = 270; confirmed-fresh: 2023 a+c = 60, 2024 none (interpolated), 2025 a = 60
        # 120 / 270 = 44% -> low
        self.assertEqual(out["confidence"]["history"]["level"], "low")
        # 2023 on its own: 60 of 80 = 75% -> medium
        by = out["confidence"]["by_year"]
        self.assertEqual(by.get("2023", by.get(2023)), "medium")

    def test_ranking_order(self):
        code, out, _ = self.build()
        g = out["gaps"]
        # 1. today's stale reading (Gamma) comes before any history row.
        # 2. Beta: pinning 2025 (or 2023) removes 20 there and 10 from 2024 = 30; pinning 2024 removes 20.
        #    Tie between 2023 and 2025 goes to the later year. Alpha and Gamma have no band to narrow.
        self.assertEqual([(x["line"], x["year"]) for x in g], [("c", 2025), ("b", 2025)])
        self.assertEqual(g[0]["effect"], "Today:")
        self.assertEqual(g[1]["moves"], 30.0)
        self.assertEqual(g[1]["also"], 2)
        self.assertIn("a dated balance for Beta", g[1]["document"])  # current year: a dated balance, not a year-end statement
        self.assertEqual([x["rank"] for x in g], [1, 2])

    def test_of_two_old_readings_the_one_that_moves_today_most_comes_first(self):
        """They stood in the order of the lines, so the list could open with another line than the one named as moving today's figure most."""
        rows = ROWS[:3] + [bal(2025, "a", 57, 60, 63, as_of="2025-01-05"), bal(2025, "b", 30, 30, 30, as_of="2025-11-20"), bal(2025, "c", 2, 10, 18, as_of="2025-01-05")]
        code, out, err = self.build(rows)
        self.assertEqual(code, 0, err)
        # Alpha is 6 wide, Gamma 16: a new reading of Gamma settles more
        self.assertEqual([x["line"] for x in out["gaps"] if x["effect"] == "Today:"], ["c", "a"])
        self.assertEqual(out["confidence"]["today"]["moves_most"]["line"], "c")

    def test_open_line_comes_first_and_makes_it_low(self):
        meta = dict(META, lines=META["lines"] + [{"key": "d", "label": "Delta"}])
        code, out, _ = self.build(ROWS, meta)
        self.assertEqual(code, 0)
        self.assertEqual(out["gaps"][0]["line"], "d")
        self.assertEqual(out["gaps"][0]["effect"], "Not known:")
        self.assertEqual(out["confidence"]["today"]["level"], "low")
        self.assertIn("not counting d", sb.headline(out))  # an open line is never silently counted as zero

    def test_new_reading_supersedes_and_raises_confidence(self):
        code, before, _ = self.build()
        (self.d / "before.json").write_text(json.dumps(before), encoding="utf-8")
        rows = ROWS + [bal(2025, "c", 10, 10, 10, as_of="2025-11-25"), bal(2025, "b", 30, 30, 30, as_of="2025-11-25")]
        code, after, _ = self.build(rows, META, None, "--before", self.d / "before.json")
        self.assertEqual(code, 0)
        self.assertEqual(len(after["superseded"]), 2)
        # all of today's 100 now confirmed and fresh -> high
        self.assertEqual(after["confidence"]["today"]["level"], "high")
        self.assertEqual(after["change"]["confidence"], ["medium", "high"])

    def test_fx_conversion_and_missing_rate(self):
        rows = [bal(2023, "a", 100, 100, 100, currency="EUR"), bal(2025, "a", 100, 100, 100, as_of="2025-11-20")]
        meta = dict(META, lines=[{"key": "a", "label": "Alpha"}])
        # 100 EUR at 1.30 USD per EUR = 130 USD
        code, out, _ = self.build(rows, meta, {"base": "USD", "rates": {"EUR": {"2023": 1.30}}})
        self.assertEqual(code, 0)
        self.assertEqual(out["series"][0]["net"], 130.0)
        code, _, err = self.build(rows, meta, {"base": "USD", "rates": {"EUR": {"2022": 1.30}}})
        self.assertEqual(code, 2)

    def test_memory_cannot_be_confirmed(self):
        code, _, _ = self.build([bal(2025, "a", 1, 1, 1, "confirmed", "memory")], dict(META, lines=[{"key": "a", "label": "A"}]))
        self.assertEqual(code, 2)


class Refusals(Case):
    def test_lines_must_sum_to_stated_net(self):
        rows = ROWS + [{"type": "net", "year": 2025, "amount": 150, "grade": "confirmed", "basis": "record", "source": "t"}]
        code, out, err = self.build(rows)
        self.assertEqual(code, 3)
        self.assertIn("LINES_DO_NOT_SUM_TO_NET", err)

    def test_own_transfer_and_company_payment_kept_out_of_spending(self):
        meta = dict(META, own_accounts=["Everyday", "Savings"])
        base = {"type": "spend", "month": "2025-10", "amount": 500, "category": "x", "account": "Everyday",
                "grade": "confirmed", "basis": "record", "source": "t"}
        code, _, err = self.build(ROWS + [dict(base, to_account="Savings")], meta)
        self.assertEqual(code, 3)
        self.assertIn("OWN_TRANSFER_IN_SPENDING", err)
        code, _, err = self.build(ROWS + [dict(base, company_payment=True)], meta)
        self.assertEqual(code, 3)
        self.assertIn("COMPANY_PAYMENT_IN_SPENDING", err)

    def test_money_in_is_not_spending(self):
        # a negative spending amount is money received (a transfer in), never household spending
        row = {"type": "spend", "month": "2025-10", "amount": -3000, "category": "x", "account": "Everyday",
               "grade": "confirmed", "basis": "record", "source": "t"}
        code, _, err = self.build(ROWS + [row])
        self.assertEqual(code, 3)
        self.assertIn("MONEY_IN_AS_SPENDING", err)

    def test_spending_by_category_with_refundable_and_one_off_kept_out(self):
        # by hand: months 2025-09 = 1000, 2025-10 = 1000 + 600 = 1600; run-rate (1000 + 1600) / 2 = 1300
        # rent 2000 / 2 = 1000 a month, school 600 / 2 = 300 a month; deposit 3000 refundable; car 5000 one-off
        def sp(month, amount, category, **kw):
            return dict({"type": "spend", "month": month, "amount": amount, "category": category, "account": "Everyday",
                         "grade": "confirmed", "basis": "record", "source": "t"}, **kw)
        rows = ROWS + [sp("2025-09", 1000, "rent"), sp("2025-10", 1000, "rent"), sp("2025-10", 600, "school"),
                       sp("2025-10", 3000, "deposit", refundable=True), sp("2025-09", 5000, "car", one_off=True)]
        code, out, err = self.build(rows)
        self.assertEqual(code, 0, err)
        s = out["spending"]
        self.assertEqual(s["run_rate_a_month"], 1300.0)
        self.assertEqual(s["by_category"], [{"category": "rent", "a_month": 1000.0}, {"category": "school", "a_month": 300.0}])
        self.assertEqual(s["refundable_total"], 3000.0)
        self.assertEqual(s["one_off_total"], 5000.0)

    def test_spending_by_year_and_category_shows_a_rising_cost(self):
        # by hand: rent 2024 = 900 + 900 = 1800, rent 2025 = 1000 + 1100 = 2100; school 2025 = 600; the one-off is kept out
        def sp(month, amount, category, **kw):
            return dict({"type": "spend", "month": month, "amount": amount, "category": category, "account": "Everyday",
                         "grade": "confirmed", "basis": "record", "source": "t"}, **kw)
        rows = ROWS + [sp("2024-11", 900, "rent"), sp("2024-12", 900, "rent"), sp("2025-09", 1000, "rent"),
                       sp("2025-10", 1100, "rent"), sp("2025-10", 600, "school"), sp("2025-10", 5000, "car", one_off=True)]
        code, out, err = self.build(rows)
        self.assertEqual(code, 0, err)
        self.assertEqual(out["spending"]["by_year_category"], [
            {"year": "2024", "category": "rent", "total": 1800.0},
            {"year": "2025", "category": "rent", "total": 2100.0},
            {"year": "2025", "category": "school", "total": 600.0}])

    def test_funding_must_equal_cash_in(self):
        rows = ROWS + [{"type": "funding", "year": 2025, "when": "2025-03", "what": "grant", "source_kind": "grant", "amount": 100,
                        "grade": "confirmed", "basis": "record", "source": "t"},
                       {"type": "cash_in", "year": 2025, "amount": 90, "grade": "confirmed", "basis": "record", "source": "t"}]
        code, _, err = self.build(rows, dict(META, kind="company"))
        self.assertEqual(code, 3)
        self.assertIn("FUNDING_NOT_EQUAL_CASH_IN", err)


class SourcesRule(Case):
    """Spec 8a: a newer reading from a lower source never replaces a confirmed one; both are kept and shown."""
    M1 = dict(META, lines=[{"key": "k", "label": "Brokerage", "liquid": True}])

    def test_later_memory_does_not_replace_confirmed_statement(self):
        rows = [bal(2020, "k", 21000, 21000, 21000, document={"name": "broker-2020.pdf", "sha256": "0" * 64}),
                bal(2025, "k", 40000, 40000, 40000, as_of="2025-11-20"),
                bal(2020, "k", 27000, 30000, 33000, "inferred", "user-stated")]  # appended later, from memory
        code, out, err = self.build(rows, self.M1)
        self.assertEqual(code, 0, err)
        y2020 = next(s for s in out["series"] if s["year"] == 2020)
        # the confirmed statement stays: 21000, confirmed
        self.assertEqual((y2020["net"], y2020["lines"]["k"]["grade"]), (21000.0, "confirmed"))
        # both kept, the gap shown: 30000 - 21000 = +9000
        self.assertEqual(len(out["conflicts"]), 1)
        self.assertEqual(out["conflicts"][0]["difference"], 9000.0)
        self.assertEqual(out["conflicts"][0]["kept"]["document"], "broker-2020.pdf")
        # the gaps list never asks for the 2020 statement already in hand
        self.assertFalse([g for g in out["gaps"] if g.get("line") == "k" and g.get("year") == 2020])
        self.assertIn("disagree", sb.headline(out))

    def test_newer_confirmed_statement_does_replace_older_one(self):
        rows = [bal(2020, "k", 21000, 21000, 21000), bal(2025, "k", 40000, 40000, 40000, as_of="2025-11-20"),
                bal(2020, "k", 22000, 22000, 22000, as_of="2021-02-01")]  # a corrected statement, same trust, dated
        code, out, _ = self.build(rows, self.M1)
        self.assertEqual(out["series"][0]["net"], 22000.0)
        self.assertEqual(out["conflicts"], [])
        self.assertEqual(len(out["superseded"]), 1)

    def test_paper_in_hand_is_read_not_asked_for(self):
        # 2023 has only a remembered figure, but the statement is already on file: ask to read it, not to fetch it
        rows = [bal(2021, "k", 10, 10, 10), bal(2023, "k", 10, 20, 30, "inferred", "user-stated",
                                                 document={"name": "broker-2023.pdf", "sha256": "1" * 64}),
                bal(2025, "k", 40, 40, 40, as_of="2025-11-20")]
        code, out, _ = self.build(rows, self.M1)
        g = next(x for x in out["gaps"] if x["line"] == "k" and x["year"] == 2023)
        self.assertIn("already in hand: broker-2023.pdf", g["document"])
        self.assertIn("nothing new", g["handover"])

    def test_confirmed_needs_a_document_or_live_basis(self):
        for basis in ("estimate", "user-stated", "memory", "interpolated"):
            code, _, err = self.build([bal(2025, "k", 1, 1, 1, "confirmed", basis)], self.M1)
            self.assertEqual(code, 2, basis)
        code, _, _ = self.build([bal(2025, "k", 1, 1, 1, "confirmed", "live", as_of="2025-11-20")], self.M1)
        self.assertEqual(code, 0)


class Dates(Case):
    def test_bad_dates_are_left_out_and_named_never_break_the_build(self):
        rows = ROWS + [bal(2031, "a", 1, 1, 1),                               # year after as_of 2025-11
                       bal(2024, "a", 1, 1, 1, as_of="2025-13-45"),            # impossible date
                       bal(2025, "a", 1, 1, 1, as_of="2026-03-01"),            # after today (30 Nov 2025)
                       bal(2024, "a", 1, 1, 1, as_of="2023-06-30")]            # before the year it reads
        write_jsonl(self.d / "rows.jsonl", rows)
        with (self.d / "rows.jsonl").open("a", encoding="utf-8") as h:
            h.write("{not json\n")                                           # an unreadable row
        write_json(self.d / "meta.json", META)
        code, out, err = run("series_build.py", "--rows", self.d / "rows.jsonl", "--meta", self.d / "meta.json")
        self.assertEqual(code, 0, err)
        d = json.loads(out)
        self.assertEqual([s["row"] for s in d["skipped_rows"]], [7, 8, 9, 10, 11])
        self.assertEqual(d["series"][-1]["year"], 2025)       # the 2031 row did not stretch the arc
        self.assertEqual(d["series"][-1]["net"], 100.0)       # and the bad rows changed nothing: 60 + 30 + 10

    def test_void_takes_a_row_out(self):
        rows = ROWS + [{"type": "void", "row": 4, "reason": "typed the wrong figure"}]
        code, out, _ = self.build(rows)
        # 2025 Alpha (row 4, 60) is voided: Alpha 2025 has no figure, so 2025 has no total
        self.assertIsNone(out["series"][-1]["net"])
        self.assertEqual(out["voided_rows"], [{"row": 4, "reason": "typed the wrong figure"}])


class OpenYearsAndLiquidity(Case):
    def test_open_year_has_no_total_and_is_not_the_low(self):
        rows = [bal(2023, "a", 5, 5, 5), bal(2024, "a", 50, 50, 50), bal(2024, "b", 10, 10, 10),
                bal(2025, "a", 60, 60, 60, as_of="2025-11-20"), bal(2025, "b", 20, 20, 20, as_of="2025-11-20")]
        meta = dict(META, lines=META["lines"][:2])
        code, out, _ = self.build(rows, meta)
        y = {s["year"]: s for s in out["series"]}
        # 2023: Beta has no figure before 2024 -> no total (not 5), partial 5 without b
        self.assertIsNone(y[2023]["net"])
        self.assertEqual(y[2023]["partial"], {"net": 5.0, "low": 5.0, "high": 5.0, "without": ["b"]})
        self.assertEqual(y[2024]["net"], 60.0)

    def test_today_mix_split_known_answer(self):
        meta = dict(META, lines=[{"key": "a", "label": "Cash", "liquid": True}, {"key": "b", "label": "Home"},
                                 {"key": "c", "label": "Mortgage"}])
        rows = [bal(2025, "a", 30, 30, 30, as_of="2025-11-20"), bal(2025, "b", 300, 300, 300, as_of="2025-11-20"),
                bal(2025, "c", -200, -200, -200, as_of="2025-11-20")]
        code, out, _ = self.build(rows, meta)
        m = out["today_mix"]
        # liquid: cash 30; illiquid: home 300 - mortgage 200 = 100; total 130 mixes both
        self.assertEqual((m["liquid"], m["illiquid"], m["mixed"]), (30.0, 100.0, True))
        self.assertEqual(m["guessed"], ["Home", "Mortgage"])
        self.assertIn("mixes cash with holdings that cannot be sold quickly", sb.headline(out))


class WithoutOwnCompany(Case):
    """0.1.4: a person who owns a company sees today's figure with and without their stake in it."""

    LINES = [{"key": "cash", "label": "Cash"}, {"key": "home", "label": "Home"},
             {"key": "co", "label": "Own company", "company": True}]

    def meta(self):
        return dict(META, lines=self.LINES)

    def test_net_ex_company_drops_the_company_line_every_year(self):
        # cash 100 + home 300 + company 50 = 450; without the company: 400, in every year
        rows = [bal(y, k, v, v, v) for y in (2023, 2025) for k, v in (("cash", 100), ("home", 300), ("co", 50))]
        code, out, err = self.build(rows, self.meta())
        self.assertEqual(code, 0, err)
        for s in out["series"]:
            self.assertEqual(s["net_ex_company"], s["net"] - 50)
        self.assertEqual(out["today_mix"]["net_ex_company"], out["series"][-1]["net_ex_company"])

    def test_net_ex_company_is_defined_when_only_the_company_is_open(self):
        rows = [bal(2025, "cash", 100, 100, 100), bal(2025, "home", 300, 300, 300)]
        code, out, err = self.build(rows, self.meta())
        self.assertEqual(code, 0, err)
        today = out["series"][-1]
        self.assertIsNone(today["net"])
        self.assertEqual(today["net_ex_company"], 400)


class MiningLessons(unittest.TestCase):
    """0.1.4: lessons from mining earlier runs, in the skill and reference files."""

    PKG = Path(__file__).resolve().parents[1] / "skills"
    NEEDLES = {
        "arc-forward-plan/references/working-back.md": [
            "When the model stops early", "label those years `assumed`",
            "less tax that is only postponed", "return 50/330",
            "drawn dotted and left out of the total", "Never the headline value"],
        "arc-forward-plan/SKILL.md": [
            "name the ones that serve none", "required for today, give the difference",
            "where they disagree", "names a vehicle"],
        "life-arc/SKILL.md": [
            "before or after the tax and costs a sale would trigger", "with and without their stake",
            "latest built `series.json`", "source-of-wealth", "marked likely or a guess"],
        "life-arc/references/life-phases.md": [
            "Phases are patterns, not age brackets", "without needing to be central to their success"],
        "life-arc/references/schema.md": ["company (optional"],
    }

    def test_each_lesson_is_in_its_file(self):
        missing = []
        for rel, needles in self.NEEDLES.items():
            text = " ".join((self.PKG / rel).read_text(encoding="utf-8").split())
            missing += [f"{rel}: {n}" for n in needles if n not in text]
        self.assertEqual(missing, [])

class Examples(unittest.TestCase):
    def test_person_example_builds(self):
        code, out, err = run("series_build.py", "--rows", LA / "person.rows.example.jsonl", "--meta", LA / "person.meta.example.json",
                             "--fx", LA / "fx.example.json", "--now")
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("Now (2025-11): 4.10"))
        self.assertIn("Confidence: medium", out)

    def test_company_example_builds(self):
        code, out, err = run("series_build.py", "--rows", CA / "company.rows.example.jsonl", "--meta", CA / "company.meta.example.json")
        self.assertEqual(code, 0, err)
        d = json.loads(out)
        self.assertEqual(d["run_id"][:3], "sb-")
        self.assertEqual(len(d["inputs_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
