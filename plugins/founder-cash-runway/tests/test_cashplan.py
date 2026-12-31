"""Tests for the cashplan engine. Run: python -m unittest discover -s tests"""
import contextlib
import copy
import errno
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True  # keep the package free of __pycache__ (test_hygiene)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "cash-forecast" / "scripts"))
import cashplan  # noqa: E402

EXAMPLE = ROOT / "skills" / "cash-plan-setup" / "assets" / "plan.example.json"
TODAY = "2027-01-15"


def tiny_plan():
    """One pot, one account, one monthly bill. No uncertainty anywhere."""
    return {
        "schema": "cash-plan/1", "currency": "USD", "horizon_months": 12,
        "pots": [{"id": "home", "floor": "0"}],
        "classes": ["rent"],
        "accounts": [{"id": "current", "pot": "home", "kind": "cash", "tier": "day", "balance": "10000",
                      "as_of": TODAY, "grade": "confirmed", "source": "made-up export"}],
        "recurring": [{"id": "rent", "pot": "home", "class": "rent", "amount": "3000", "every": "month",
                       "day": 1, "grade": "confirmed", "source": "made-up lease"}],
        "scenarios": [{"id": "base", "changes": []}],
    }


def run(argv):
    """Run the CLI; return (exit code, parsed stdout or None)."""
    buf, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
        code = cashplan.main(argv)
    out = buf.getvalue()
    return code, (json.loads(out) if out.strip() else None)


class Files:
    def __init__(self):
        self.dir = tempfile.TemporaryDirectory()

    def write(self, name, content):
        p = Path(self.dir.name) / name
        p.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return str(p)


class KnownAnswers(unittest.TestCase):
    def setUp(self):
        self.f = Files()

    def tearDown(self):
        self.f.dir.cleanup()

    def test_exact_first_short_month(self):
        # By hand: 10,000 on 15 Jan. Rent 3,000 on the 1st of each month after the date of read.
        # 1 Feb 7,000; 1 Mar 4,000; 1 Apr 1,000; 1 May -2,000 -> first below the floor of 0 is 2027-05.
        plan = cashplan.Plan(tiny_plan(), cashplan.day(TODAY, "t"))
        res = cashplan.cmd_project(plan, "base")
        self.assertEqual(res["first_short_cash"]["home"], "2027-05")
        self.assertEqual(res["month_end_cash"]["2027-04"]["home"], "1000.00")
        sim = cashplan.simulate_one(plan, plan.scenarios[0], runs=50, seed=7)
        f = sim["pots"]["home"]["first_short_cash"]
        # No uncertainty: every run identical, so the early, even-odds and late dates agree.
        self.assertEqual((f["early_p10"], f["even_odds_p50"], f["late_p90"]), ("2027-05", "2027-05", "2027-05"))
        self.assertEqual(sim["pots"]["home"]["short_within_months"]["6"]["count"], 50)

    def test_own_account_transfer_does_not_change_total(self):
        # Two accounts read on the same day; a 2,000 move between them before that day.
        # Both balances already reflect it, so total cash stays 10,000 + 5,000 = 15,000.
        doc = tiny_plan()
        doc["accounts"].append({"id": "savings", "pot": "home", "kind": "cash", "tier": "week", "balance": "5000",
                                "as_of": TODAY, "grade": "confirmed", "source": "made-up statement"})
        doc["recent_transfers"] = [{"id": "t1", "date": "2027-01-10", "from": "current", "to": "savings",
                                    "amount": "2000"}]
        plan = cashplan.Plan(doc, cashplan.day(TODAY, "t"))
        pos = cashplan.cmd_position(plan, [])
        self.assertEqual(pos["cash_total"], "15000.00")
        self.assertEqual(pos["transfer_adjustments"], [])

    def test_transfer_read_on_both_sides_is_counted_once(self):
        # Sender read 9 Jan (before the move on 10 Jan), receiver read 15 Jan (after it):
        # the 2,000 sits in both rows, so 15,000 becomes 13,000.
        doc = tiny_plan()
        doc["accounts"][0]["as_of"] = "2027-01-09"
        doc["accounts"].append({"id": "savings", "pot": "home", "kind": "cash", "tier": "week", "balance": "5000",
                                "as_of": TODAY, "grade": "confirmed", "source": "made-up statement"})
        doc["recent_transfers"] = [{"id": "t1", "date": "2027-01-10", "from": "current", "to": "savings",
                                    "amount": "2000"}]
        plan = cashplan.Plan(doc, cashplan.day(TODAY, "t"))
        findings = []
        pos = cashplan.cmd_position(plan, findings)
        self.assertEqual(pos["cash_total"], "13000.00")
        self.assertIn("DOUBLE_COUNT", [f["code"] for f in findings])
        cash, _, _, _ = cashplan.opening(plan)
        self.assertEqual(cash["home"], Decimal("13000"))

    def test_a_pot_named_all_is_refused_by_every_answer(self):
        """The answers call every pot together "all". A pot of that name sent the engine round in circles."""
        plan = tiny_plan()
        plan["pots"][0]["id"] = plan["accounts"][0]["pot"] = plan["recurring"][0]["pot"] = "all"
        path = self.f.write("plan.json", plan)
        for command in ("check", "position", "project", "simulate", "wealth"):
            code, out = run([command, "--plan", path, "--today", TODAY])
            self.assertEqual(code, 3, command)
            self.assertIn("RESERVED_POT", [x["code"] for x in out["findings"]], command)

    def test_a_figure_with_thirty_noughts_is_refused_in_plain_words(self):
        plan = tiny_plan()
        plan["accounts"][0]["balance"] = "1" + "0" * 30
        path = self.f.write("plan.json", plan)
        for command in ("position", "project", "simulate"):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(cashplan.main([command, "--plan", path, "--today", TODAY]), 2, command)
            self.assertIn("looks like a slip of the keys", err.getvalue(), command)

    def test_where_a_figure_becomes_too_large(self):
        most, over = "9" * 15, "1" + "0" * 15  # not written out: a long run of digits looks like an account number
        for figure in (most, f"-{most}.99", f"{most}." + "9" * 40):
            self.assertEqual(str(cashplan.money(figure, "balance")), figure)
        for figure in (over, f"-{over}", "1e15", "1e1000000"):
            with self.assertRaisesRegex(cashplan.BadInput, "a thousand million million or more"):
                cashplan.money(figure, "balance")

    def test_move_between_own_pots_keeps_combined_cash(self):
        # A company pays 1,000 a month to the household: each pot moves, the combined total does not.
        doc = tiny_plan()
        doc["pots"].append({"id": "company", "floor": "0"})
        doc["recurring"] = [{"id": "pay", "pot": "company", "to_pot": "home", "amount": "1000", "every": "month",
                             "day": 1, "grade": "confirmed", "source": "made-up standing order"}]
        doc["accounts"].append({"id": "co", "pot": "company", "kind": "cash", "tier": "day", "balance": "5000",
                                "as_of": TODAY, "grade": "confirmed", "source": "made-up export"})
        plan = cashplan.Plan(doc, cashplan.day(TODAY, "t"))
        res = cashplan.cmd_project(plan, "base")
        for month, pots in res["month_end_cash"].items():
            self.assertEqual(Decimal(pots["home"]) + Decimal(pots["company"]), Decimal("15000"), month)
        self.assertEqual(res["first_short_cash"]["all"], "never")
        self.assertEqual(res["first_short_cash"]["company"], "2027-07")  # 5,000 less 1,000 a month from Feb: 0 on 1 Jun is not below 0
        self.assertEqual(cashplan.monthly_spend(plan), Decimal(0))  # a move is not spending

    def test_stale_balance_raises_finding(self):
        doc = tiny_plan()
        doc["accounts"][0]["as_of"] = "2026-12-15"  # 31 days before the date of read; limit is 7
        findings = cashplan.check(cashplan.Plan(doc, cashplan.day(TODAY, "t")))
        stale = [f for f in findings if f["code"] == "STALE_BALANCE"]
        self.assertEqual(len(stale), 1)
        self.assertFalse(stale[0]["refusal"])

    def test_variance_names_the_overspent_class(self):
        # Plan: rent 3,000 on 1 Feb. Actual: rent 3,600 on 1 Feb -> over by 600 (20%), off target, driver rent.
        doc = tiny_plan()
        p = self.f.write("plan.json", doc)
        b = self.f.write("base.json", "")
        code, _ = run(["baseline", "--plan", p, "--today", TODAY, "--out", b, "--runs", "20"])
        self.assertEqual(code, 0)
        csv_text = "date,amount,account,class\n2027-02-01,-3600,current,rent\n2027-02-03,-400,current,transfer\n"
        a = self.f.write("actuals.csv", csv_text)
        doc["accounts"][0].update({"balance": "6400", "as_of": "2027-02-05"})
        p2 = self.f.write("plan2.json", doc)
        code, out = run(["variance", "--plan", p2, "--today", "2027-02-05", "--baseline", b, "--actuals", a,
                         "--runs", "20"])
        self.assertEqual(code, 0)
        r = out["result"]
        self.assertEqual(r["status"], "OFF TARGET")
        self.assertEqual(r["drivers"][0]["class"], "rent")
        self.assertEqual(r["drivers"][0]["over_by"], "600.00")
        self.assertEqual(len(r["own_moves_excluded"]), 1)
        # Re-forecast: 6,400 then 3,000 on 1 Mar, Apr -> 400 on 1 Apr, short on 1 May: still 2027-05.
        self.assertEqual(r["reforecast"]["home"]["even_odds_p50"]["now"], "2027-05")

    def test_the_variance_table_says_under_for_an_underspend(self):
        """The table once read "over by -600.00" for a class that cost less than planned."""
        def table(over_by):
            return cashplan.table("variance", {"status": "OFF TARGET", "planned_spend": "3000.00", "actual_spend": "2400.00",
                                               "drivers": [{"pot": "home", "class": "rent", "over_by": over_by}]})
        self.assertIn("home/rent: under by 600.00", table("-600.00"))
        self.assertIn("home/rent: over by 600.00", table("600.00"))


class OwnNameHeldForReview(unittest.TestCase):
    def test_name_match_stays_counted_and_is_held(self):
        f = Files()
        try:
            doc = tiny_plan()
            doc["own_entities"] = ["Amber Co"]
            csv_text = ("date,amount,account,class,counterparty\n"
                        "2027-01-20,-500,current,rent,Amber Co.\n"
                        "2027-01-21,-100,current,rent,Birch Supplies\n")
            code, out = run(["actuals", "--plan", f.write("p.json", doc), "--today", TODAY,
                             "--csv", f.write("a.csv", csv_text)])
            self.assertEqual(code, 0)
            r = out["result"]
            self.assertEqual(r["spend_by_month"]["2027-01"]["home"]["rent"], "600.00")
            self.assertEqual(len(r["held_for_review"]), 1)
            self.assertEqual(r["held_for_review"][0]["amount"], "-500.00")
            self.assertEqual(r["own_moves_excluded"], [])
            self.assertIn("POSSIBLE_OWN_TRANSFER", {x["code"] for x in out["findings"]})
        finally:
            f.dir.cleanup()


class Refusals(unittest.TestCase):
    def setUp(self):
        self.f = Files()

    def tearDown(self):
        self.f.dir.cleanup()

    def codes(self, doc, cmd="simulate"):
        code, out = run([cmd, "--plan", self.f.write("p.json", doc), "--today", TODAY, "--runs", "5"]
                        if cmd == "simulate" else [cmd, "--plan", self.f.write("p.json", doc), "--today", TODAY])
        return code, {f["code"] for f in (out or {}).get("findings", []) if f["refusal"]}

    def test_unmapped_line_refused(self):
        doc = tiny_plan()
        doc["recurring"][0]["class"] = "misc"
        self.assertEqual(self.codes(doc), (3, {"UNMAPPED_LINE"}))

    def test_past_due_dated_refused(self):
        doc = tiny_plan()
        doc["obligations"] = [{"id": "bill", "pot": "home", "class": "rent", "amount": "100", "date": "2027-01-01",
                               "grade": "confirmed", "source": "made-up bill"}]
        self.assertEqual(self.codes(doc), (3, {"PAST_DUE_DATED"}))

    def test_internal_inflow_refused(self):
        doc = tiny_plan()
        doc["own_entities"] = ["Made-up Holdings"]
        doc["inflows"] = [{"id": "div", "pot": "home", "amount": "500", "window": ["2027-02-01", "2027-02-28"],
                           "counterparty": "Made-up Holdings", "grade": "inferred", "source": "made-up note"}]
        self.assertEqual(self.codes(doc), (3, {"INTERNAL_AS_INFLOW"}))

    def test_unknown_balance_blocks_forecast_not_position(self):
        doc = tiny_plan()
        doc["accounts"].append({"id": "card", "pot": "home", "kind": "cash", "balance": None,
                                "grade": "open", "source": "not yet read"})
        self.assertEqual(self.codes(doc)[0], 3)
        code, _ = self.codes(doc, "position")
        self.assertEqual(code, 0)

    def test_bad_json_is_exit_2(self):
        p = self.f.write("p.json", "{not json")
        self.assertEqual(run(["check", "--plan", p])[0], 2)


class Stability(unittest.TestCase):
    def test_same_seed_same_answer(self):
        args = ["simulate", "--plan", str(EXAMPLE), "--today", "2027-01-04", "--runs", "200", "--seed", "11"]
        a, b = run(args)[1], run(args)[1]
        self.assertEqual(a["result"], b["result"])
        self.assertEqual(a["inputs_sha256"], b["inputs_sha256"])
        for key in ("run_id", "inputs_sha256", "generated_at"):
            self.assertIn(key, a)

    def test_example_plan_passes_check(self):
        code, out = run(["check", "--plan", str(EXAMPLE), "--today", "2027-01-04"])
        self.assertEqual(code, 0, out["findings"])

    def test_previous_run_reports_moved_dates(self):
        with tempfile.TemporaryDirectory() as d:
            doc = tiny_plan()
            p = Path(d) / "p.json"
            p.write_text(json.dumps(doc))
            first = run(["simulate", "--plan", str(p), "--today", TODAY, "--runs", "10"])[1]
            prev = Path(d) / "prev.json"
            prev.write_text(json.dumps(first))
            doc2 = copy.deepcopy(doc)
            doc2["recurring"][0]["amount"] = "2000"  # 10,000 lasts to 1 Jun: 8,6,4,2,0 then -2,000 on 1 Jul
            p.write_text(json.dumps(doc2))
            out = run(["simulate", "--plan", str(p), "--today", TODAY, "--runs", "10", "--previous", str(prev)])[1]
            moved = [m for m in out["result"]["moved_since_previous"] if m["pot"] == "home"]
            self.assertTrue(any(m["from"] == "2027-05" and m["to"] == "2027-07" for m in moved), moved)


import confidence  # noqa: E402


def graded_plan(values):
    """Accounts from (id, balance, grade); all read today, one pot, no lines."""
    doc = tiny_plan()
    doc["recurring"] = []
    doc["accounts"] = [{"id": i, "pot": "home", "kind": "cash", "tier": "day", "balance": b, "as_of": TODAY,
                        "grade": g, "source": "made-up"} for i, b, g in values]
    return cashplan.Plan(doc, cashplan.day(TODAY, "t"))


class ConfidenceRule(unittest.TestCase):
    # Rule: low if any account is open or the fresh confirmed share is under 0.60;
    # high at 0.90 or more; medium otherwise. Shares below are worked by hand.
    def test_levels(self):
        self.assertEqual(confidence.confidence(graded_plan([("a", "900", "confirmed"), ("b", "100", "inferred")]))["level"],
                         "high")    # 900 / 1000 = 0.90
        self.assertEqual(confidence.confidence(graded_plan([("a", "850", "confirmed"), ("b", "150", "inferred")]))["level"],
                         "medium")  # 0.85
        self.assertEqual(confidence.confidence(graded_plan([("a", "500", "confirmed"), ("b", "500", "inferred")]))["level"],
                         "low")     # 0.50
        self.assertEqual(confidence.confidence(graded_plan([("a", "1000", "confirmed"), ("b", None, "open")]))["level"],
                         "low")     # an open account

    def test_stale_confirmed_counts_as_weak(self):
        plan = graded_plan([("a", "800", "confirmed"), ("b", "200", "confirmed")])
        plan.accounts[1]["as_of"] = "2026-12-01"  # 45 days old, limit 7: 800 / 1000 = 0.80 -> medium
        c = confidence.confidence(plan)
        self.assertEqual((c["level"], c["oldest_reading_days"]), ("medium", 45))


class SharpenRanking(unittest.TestCase):
    def test_open_first_then_by_days_moved(self):
        # 10,000 cash on 15 Jan, rent 3,000 on the 1st. Inferred lines on top (+/-10% by default):
        # "zbig" 2,000 on the 2nd; "small" 10 on the 3rd. Named so id order would put zbig last.
        doc = tiny_plan()
        doc["classes"] = ["rent", "food", "misc"]
        doc["recurring"] += [
            {"id": "zbig", "pot": "home", "class": "food", "amount": "2000", "every": "month", "day": 2,
             "grade": "inferred", "source": "made-up"},
            {"id": "small", "pot": "home", "class": "misc", "amount": "10", "every": "month", "day": 3,
             "grade": "inferred", "source": "made-up"}]
        doc["accounts"].append({"id": "card", "pot": "home", "kind": "cash", "balance": None, "grade": "open",
                                "source": "not read"})
        items = confidence.sharpen(cashplan.Plan(doc, cashplan.day(TODAY, "t")))
        self.assertEqual([i["id"] for i in items], ["card", "zbig", "small"])
        # By hand, zbig at 1,800: 1 Feb 7,000; 2 Feb 5,200 (less 10); 1 Mar ~2,190; 2 Mar ~390; 1 Apr short.
        # zbig at 2,200: 1 Feb 7,000; 2 Feb 4,800; 1 Mar ~1,790; 2 Mar short. 1 Apr - 2 Mar = 30 days.
        self.assertEqual((items[1]["runs_out_at_low"], items[1]["runs_out_at_high"], items[1]["days_moved"]),
                         ("2027-04", "2027-03", 30))
        self.assertEqual(items[2]["days_moved"], 0)  # 9 or 11 a month: short on 2 Mar either way


class RecordReading(unittest.TestCase):
    def test_uploaded_statement_raises_confidence(self):
        # The example's inferred household deposit holds confidence at medium (89% fresh confirmed);
        # recording the made-up statement's closing balance as confirmed lifts it to high (100%).
        with tempfile.TemporaryDirectory() as d:
            out, reg = str(Path(d) / "plan.json"), str(Path(d) / "register.jsonl")
            code, res = run(["record", "--plan", str(EXAMPLE), "--today", "2027-01-04", "--account", "home-deposit",
                             "--balance", "20008", "--as-of", "2027-01-03", "--grade", "confirmed",
                             "--source", "fixed deposit statement dated 2027-01-03", "--out", out, "--register", reg])
            self.assertEqual(code, 0)
            r = res["result"]
            self.assertEqual((r["before"]["confidence"], r["after"]["confidence"]), ("medium", "high"))
            self.assertEqual(len(Path(reg).read_text().splitlines()), 1)
            code, st = run(["status", "--plan", out, "--today", "2027-01-04", "--register", reg])
            row = [x for x in st["result"]["readings"] if x["id"] == "home-deposit"][0]
            self.assertEqual((row["grade"], row["stale"], row["last_recorded"]), ("confirmed", False, "2027-01-04"))


class CappedCost(unittest.TestCase):
    def test_cap_stops_the_running_total(self):
        # 10,000 cash; a cost of 3,000 on the 1st, capped at 7,000 in total of which 1,000 is spent already.
        # Room 6,000: pays 3,000 on 1 Feb and 3,000 on 1 Mar, then zero. Cash ends at 4,000; never short.
        doc = tiny_plan()
        doc["recurring"][0].update({"cap": "7000", "spent_to_date": "1000"})
        plan = cashplan.Plan(doc, cashplan.day(TODAY, "t"))
        ev = cashplan.events_for(cashplan.compile_scenario(plan, plan.scenarios[0]), plan)
        self.assertEqual([(e[0].isoformat(), e[3]) for e in ev],
                         [("2027-02-01", Decimal("-3000")), ("2027-03-01", Decimal("-3000"))])
        self.assertIsNone(cashplan.walk(plan, ev)["first_cash"]["home"])

    def test_cap_cuts_the_last_payment(self):
        # Cap 7,000, nothing spent: 3,000 + 3,000 + 1,000, then zero.
        doc = tiny_plan()
        doc["recurring"][0]["cap"] = "7000"
        plan = cashplan.Plan(doc, cashplan.day(TODAY, "t"))
        ev = cashplan.events_for(cashplan.compile_scenario(plan, plan.scenarios[0]), plan)
        self.assertEqual([e[3] for e in ev], [Decimal("-3000"), Decimal("-3000"), Decimal("-1000")])


class BadInputExits(unittest.TestCase):
    """Bad input exits 2 with a plain message on stderr, never a traceback."""

    def setUp(self):
        self.f = Files()
        self.p = self.f.write("p.json", tiny_plan())

    def tearDown(self):
        self.f.dir.cleanup()

    def cli(self, argv):
        import subprocess
        script = ROOT / "skills" / "cash-forecast" / "scripts" / "cashplan.py"
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([sys.executable, str(script)] + argv, capture_output=True, text=True, env=env)
        return r.returncode, r.stderr

    def test_bad_csv(self):
        a = self.f.write("a.csv", "date,amount,account,class\nnot-a-date,-5,current,rent\n")
        code, err = self.cli(["actuals", "--plan", self.p, "--today", TODAY, "--csv", a])
        self.assertEqual(code, 2, err)
        self.assertNotIn("Traceback", err)
        self.assertIn("bad input", err)

    def test_short_csv_row_and_odd_shapes_exit_2(self):
        a = self.f.write("a.csv", "date,amount,account,class\n2027-01-20,-5\n")
        code, err = self.cli(["actuals", "--plan", self.p, "--today", TODAY, "--csv", a])
        self.assertEqual(code, 2, err)
        self.assertNotIn("Traceback", err)
        bad = tiny_plan()
        bad["accounts"] = ["not an object"]
        code, err = self.cli(["position", "--plan", self.f.write("b.json", bad), "--today", TODAY])
        self.assertEqual(code, 2, err)
        self.assertNotIn("Traceback", err)

    def test_unknown_account(self):
        code, err = self.cli(["record", "--plan", self.p, "--today", TODAY, "--account", "nope", "--balance", "1",
                              "--as-of", TODAY, "--source", "x", "--out", self.p, "--register", self.p + ".reg"])
        self.assertEqual(code, 2, err)
        self.assertNotIn("Traceback", err)

    def test_future_as_of(self):
        code, err = self.cli(["record", "--plan", self.p, "--today", TODAY, "--account", "current", "--balance", "1",
                              "--as-of", "2030-01-01", "--source", "x", "--out", self.p, "--register", self.p + ".reg"])
        self.assertEqual(code, 2, err)
        self.assertNotIn("Traceback", err)

    def test_record_makes_its_folders(self):
        d = Path(self.f.dir.name) / "new" / "deeper"
        code, _ = run(["record", "--plan", self.p, "--today", TODAY, "--account", "current", "--balance", "9000",
                       "--as-of", TODAY, "--source", "made-up statement", "--out", str(d / "plan.json"),
                       "--register", str(d / "reg" / "register.jsonl")])
        self.assertEqual(code, 0)
        self.assertTrue((d / "plan.json").exists() and (d / "reg" / "register.jsonl").exists())

    def test_a_refusal_is_never_written_over_the_plan(self):
        """`record` is told to write the plan back to the same file; a refused one once put its report there instead.
        Every other file that `--out` names gets the report, one that already stands there included."""
        bad = tiny_plan()
        bad["accounts"].append(dict(bad["accounts"][0]))  # the same account twice
        p, older = self.f.write("twice.json", bad), self.f.write("older.json", {"report": "an older one, and longer" * 200})
        folder, plan, links, tried = Path(p).parent, Path(p).read_bytes(), [], []
        for make in (os.link, os.symlink):  # other names of the same file; left out where the disk or the system refuses to make one
            name = str(folder / (make.__name__ + ".json"))
            with contextlib.suppress(OSError):
                make(p, name)
                links.append(name)
        (folder / "later").mkdir()
        ahead, to = [], "later/report.json"
        with contextlib.suppress(OSError):
            for n in range(99):  # links to links to a report that is not there yet, as many as the system follows: 40 on Linux
                (folder / f"link-{n}.json").symlink_to(to)
                (folder / f"link-{n}.json").write_text("", encoding="utf-8")
                to = f"link-{n}.json"
                ahead = [str(folder / to)]
        for argv in (["record", "--account", "current", "--balance", "9000", "--as-of", TODAY, "--source", "made-up statement",
                      "--register", p + ".reg"], ["baseline"], ["simulate"]):
            (folder / "later" / "report.json").unlink(missing_ok=True)
            reports = [older, older + "/", *ahead, str(folder / argv[0] / "new" / "twice.json")]  # one that stands there, also with a slash behind it, and for each command a new one with the plan's name in a folder of its own
            detours = [str(folder / way / "twice.json") for way in (f"../{folder.name}", f"new-{argv[0]}/..", f"new-{argv[0]}/deeper/../..")]
            names = [p, p + "/", *links, *detours]  # the plan: itself, its other names, three detours, two through a folder that is not there

            def opened(name, mode="r", **more):
                if set(mode) & set("wax+") and os.fspath(name) in names:  # whatever could write
                    tried.append(name)
                    raise PermissionError(f"{name} may only be read")
                return open(name, mode, **more)
            for out in [*names, os.devnull, *reports]:  # and a device, which can't be emptied
                with self.subTest(argv[0], out=out), mock.patch.object(cashplan, "open", opened, create=True), \
                        mock.patch.object(cashplan, "new_run_id", wraps=cashplan.new_run_id) as numbered:
                    Path(p).write_bytes(plan)
                    code, said = run([argv[0], "--plan", p + "/" * (out in reports), "--today", TODAY, "--out", out, *argv[1:]])  # for the reports, the plan with a slash behind it
                    self.assertEqual((code, said["findings"][0]["code"], said["inputs_sha256"]), (3, "DUPLICATE_ID", cashplan.sha256_files([p])))
                    self.assertEqual(numbered.call_args.args[2].out, out)  # the run's number is made from what was asked
                    self.assertEqual((Path(p).read_bytes(), tried), (plan, []))  # and nothing tried to open it for writing
                    if out in reports:
                        self.assertEqual((json.loads(Path(out).read_text(encoding="utf-8")), os.stat(out.rstrip("/")).st_mode), (said, os.stat(older).st_mode))  # a new one may be read by whoever may read any new file

    def test_two_refusals_at_once_do_not_write_one_behind_the_other(self):
        """Both had emptied the file before either wrote, and the one report stood whole behind the other. Each writes from the top, as every report does."""
        p, report, emptied = self.f.write("plan.json", tiny_plan()), self.f.write("older.json", "an older report"), threading.Barrier(2, timeout=30)

        def opened(name, mode="r", **more):
            fh = open(name, mode, **more)
            if os.fspath(name) == report:
                fh.write = lambda text, write=fh.write: (emptied.wait(), write(text))
            return fh
        with mock.patch.object(cashplan, "open", opened, create=True), ThreadPoolExecutor(2) as both, open(p, "rb") as held:
            list(both.map(lambda text: cashplan.save_refusal(text, Path(report), held.fileno(), p), ("one", "three")))
        self.assertIn(Path(report).read_text(encoding="utf-8"), ("three", "oneee"))  # the later one on top; the end of a longer one stays, as with every report

    def test_a_link_that_turns_to_the_plan_meanwhile(self):
        """`--out` is a link to a report. It leads to the plan by the time that the report is written."""
        bad = tiny_plan()
        bad["accounts"].append(dict(bad["accounts"][0]))
        p, older = self.f.write("twice.json", bad), self.f.write("older.json", "an older report")
        plan, link = Path(p).read_bytes(), Path(p).with_name("link.json")

        def turned(name, mode="r", **more):  # after the look at `--out`, and before the file is opened
            if name == link and mode == "w":
                link.unlink()
                make(p, link)
                if emptied:
                    Path(p).write_bytes(b"")
                if read_only:
                    raise OSError(read_only, os.strerror(read_only))
            return open(name, mode, **more)
        for make, read_only, emptied in ((os.link, 0, False), (os.symlink, 0, False), *((make, why, False) for make in (os.link, os.symlink) for why in (errno.EACCES, errno.EPERM, errno.EROFS)),  # and to a plan that may only be read
                                         (os.link, 0, True), (os.symlink, 0, True)):  # and to one that somebody has just emptied, to write a newer one into it
            with self.subTest(make.__name__, read_only=read_only, emptied=emptied):
                Path(p).write_bytes(plan)
                try:
                    link.unlink(missing_ok=True)
                    make(older, link)
                except OSError as e:
                    self.skipTest(f"no such links here: {e}")
                with mock.patch.object(cashplan, "open", turned, create=True):
                    code, said = run(["baseline", "--plan", p, "--today", TODAY, "--out", str(link)])
                self.assertEqual((code, said["findings"][0]["code"]), (3, "DUPLICATE_ID"))
                self.assertTrue(link.samefile(p))
                self.assertEqual((Path(p).read_bytes(), Path(older).read_text(encoding="utf-8")), (b"" if emptied else plan, "an older report"))

    def test_a_plan_whose_place_another_file_takes_meanwhile(self):
        """When the report is written, another file stands at the plan's path, or none, and somebody has worked on the first plan, under its second name.
        `--out` is that name, the path, a link that leads there, a second name of the newer one, or the path in capitals on a disk that takes them for small letters.
        What it leads to by then counts, and not what it led to before: two links are turned meanwhile, one to the plan and one from the plan to an older report, and
        one way goes through a folder that is not there yet. Where no plan stands there any more, nothing is made at the plan's own path, and nothing is written there
        under any other name: the file that is made to see where such a name leads stays empty."""
        bad = tiny_plan()
        bad["accounts"].append(dict(bad["accounts"][0]))
        p = self.f.write("twice.json", bad)
        folder, plan, check = Path(p).parent, Path(p).read_bytes(), cashplan.check
        second, third, report, older, capitals, chain, turning, away = (folder / name for name in ("second.json", "third.json", "report.json", "older.json", "TWICE.json", "chain.json", "turning.json", "away.json"))
        detour = folder / "new" / ".." / "twice.json"
        try:
            (folder / "link.json").symlink_to("twice.json")
            chain.symlink_to("link.json")  # a link to a link to the plan
        except OSError as e:
            self.skipTest(f"no such links here: {e}")

        def read_only(name, mode="r", **more):
            if name == second and mode == "w":
                raise PermissionError(f"{name} may only be read")
            return open(name, mode, **more)

        def moved(name, mode="r", **more):  # the new report is moved into the plan's place, and somebody writes a newer plan into it
            fh = open(name, mode, **more)
            if name == report and mode == "w":
                report.replace(p)
                Path(p).write_bytes(b"a newer plan")
            return fh

        def alike(name, *how, stat=os.stat, **more):  # for the disk, TWICE.json is twice.json
            other = {p: capitals, str(capitals): p}.get(str(name))
            return stat(other if other and not os.path.lexists(name) and os.path.lexists(other) else name, *how, **more)
        for newer, slash in ((b"a newer plan", ""), (b"a newer plan", "/"), (b"", ""), (None, "")):  # the plan is named with a slash behind it too, and is empty where somebody is about to write it
            def replaced(read):  # after the plan is read, and before the report is written
                try:
                    Path(p).unlink()
                except OSError as e:
                    self.skipTest(f"an open file can't be taken away here: {e}")
                second.write_bytes(plan + b"\n")
                for link, target in ((turning, p if newer is None else second), (away, older)):
                    link.unlink()
                    link.symlink_to(target)
                if newer is not None:
                    Path(p).write_bytes(newer)
                    os.link(p, third)
                return check(read)
            for out, opened in ((second, open), (second, read_only), (p, open), (p + "/", open), (detour, open), (turning, open), (chain, open), (capitals, open), (away, open), (report, open), (report, moved),
                                *([] if newer is None else [(third, open)])):
                with self.subTest(newer=newer, slash=slash, out=out, opened=opened):
                    for f in (Path(p), second, third, report, turning, away, capitals):
                        f.unlink(missing_ok=True)
                    with contextlib.suppress(FileNotFoundError):
                        (folder / "new").rmdir()
                    Path(p).write_bytes(plan)
                    older.write_text("an older report", encoding="utf-8")
                    turning.symlink_to(older)
                    away.symlink_to(p)
                    try:
                        os.link(p, second)
                    except OSError as e:
                        self.skipTest(f"no such links here: {e}")
                    with mock.patch.object(cashplan, "check", replaced), mock.patch.object(cashplan, "open", opened, create=True), mock.patch.object(os, "stat", alike):
                        code, said = run(["baseline", "--plan", p + slash, "--today", TODAY, "--out", str(out)])
                    self.assertEqual((code, said["findings"][0]["code"], second.read_bytes()), (3, "DUPLICATE_ID", plan + b"\n"))
                    if out in (away, report) and opened == open:
                        self.assertEqual(json.loads(out.read_text(encoding="utf-8")), said)
                    else:
                        there = b"" if newer is None and out in (detour, turning, chain, capitals) else b"a newer plan" if opened == moved else newer
                        at = capitals if newer is None and out == capitals else Path(p)
                        self.assertEqual((older.read_text(encoding="utf-8"), at.read_bytes() if at.exists() else None, capitals.name in os.listdir(folder)), ("an older report", there, at == capitals))

    def test_a_report_with_the_name_of_the_plan_in_capitals(self):
        """For Windows two paths are one if only capitals and small letters differ. In some of its folders they are two files all the same."""
        bad = tiny_plan()
        bad["accounts"].append(dict(bad["accounts"][0]))
        p, report = self.f.write("twice.json", bad), self.f.write("TWICE.json", "an older report")
        if os.path.samefile(p, report):
            self.skipTest("one file on this disk")
        with mock.patch.object(type(Path(p)), "__eq__", lambda one, other: str(one).lower() == str(other).lower()):
            code, said = run(["baseline", "--plan", p, "--today", TODAY, "--out", report])
        self.assertEqual((code, json.loads(Path(report).read_text(encoding="utf-8")), Path(p).read_text(encoding="utf-8")), (3, said, json.dumps(bad)))

    def test_a_newer_plan_that_cannot_be_looked_at(self):
        """A newer plan stands at the path by the time that the report is written, and `--out` is a second name of it. Where its folder is closed by then,
        nobody can tell that it is the plan: nothing is written, and the error is told. Where the way to it is gone, it is a plan no more."""
        bad = tiny_plan()
        bad["accounts"].append(dict(bad["accounts"][0]))
        p, second, check = Path(self.f.dir.name) / "twice.json", Path(self.f.dir.name) / "second.json", cashplan.check

        def replaced(plan):
            try:
                os.replace(second, p)
                os.link(p, second)
            except OSError as e:
                self.skipTest(f"an open file can't be replaced here, or has one name only: {e}")
            return check(plan)
        for why, end in ((PermissionError(13, "Permission denied"), self.assertRaises(PermissionError)), (NotADirectoryError(20, "Not a directory"), contextlib.nullcontext())):
            closed = []

            def look(name, *how, stat=os.stat, **more):
                if closed and str(name) == str(p):
                    raise why
                return stat(name, *how, **more)

            def saved(*how, save=cashplan.save_refusal):
                closed.append(True)
                save(*how)
            with self.subTest(why=why):
                second.unlink(missing_ok=True)
                self.f.write(p.name, bad)
                self.f.write(second.name, "a newer plan")
                with mock.patch.object(cashplan, "check", replaced), mock.patch.object(cashplan, "save_refusal", saved), mock.patch.object(os, "stat", look), \
                        contextlib.redirect_stdout(io.StringIO()) as said, end:
                    self.assertEqual(cashplan.main(["baseline", "--plan", str(p), "--today", TODAY, "--out", str(second)]), 3)
                self.assertEqual((second.read_text(encoding="utf-8"), said.getvalue()), ("a newer plan", "") if isinstance(why, PermissionError) else (said.getvalue().rstrip("\n"), said.getvalue()))

    def test_a_report_with_the_number_of_a_plan_that_is_gone(self):
        """Many a disk gives the number of a deleted file to the next new one, but not while the file is open. The plan is taken away after it is read, and a
        report of the same size and time is made anew then: it is not the plan, and gets the list. The plan is held until that is written, and no longer. One
        that is taken is not held while the command runs."""
        bad = tiny_plan()
        bad["accounts"].append(dict(bad["accounts"][0]))
        p, check, held = Path(self.f.write("twice.json", bad)), cashplan.check, []
        report, read = p.with_name("report.json"), p.stat()

        def gone(plan):
            try:
                p.unlink()
            except OSError as e:
                self.skipTest(f"an open file can't be taken away here: {e}")
            report.write_bytes(b"r" * read.st_size)
            os.utime(report, ns=(read.st_atime_ns, read.st_mtime_ns))
            return check(plan)

        def saved(text, out, handle, plan, save=cashplan.save_refusal):
            held.append(handle)
            self.assertTrue(os.path.samestat(os.fstat(handle), read))
            save(text, out, handle, plan)
        with mock.patch.object(cashplan, "check", gone), mock.patch.object(cashplan, "save_refusal", saved):
            code, said = run(["baseline", "--plan", str(p), "--today", TODAY, "--out", str(report)])
        self.assertEqual((code, json.loads(report.read_text(encoding="utf-8")), len(held)), (3, said, 1))
        self.assertRaises(OSError, os.fstat, held[0])

        def taken(plan, *how):
            self.assertRaises(OSError, os.fstat, held[1])
            return {"taken": True}
        with mock.patch.object(os, "dup", lambda handle, dup=os.dup: held.append(dup(handle)) or held[-1]), mock.patch("burn.cmd_baseline", taken):
            code, said = run(["baseline", "--plan", self.f.write("plan.json", tiny_plan()), "--today", TODAY, "--out", str(report)])
        self.assertEqual((code, said["result"], len(held)), (0, {"taken": True}, 2))

    def test_a_refusal_that_cannot_be_saved_is_an_error(self):
        """As for every report: the error of the file is told and nothing is printed, also where `--out` leads to the plan by then."""
        bad = tiny_plan()
        bad["accounts"].append(dict(bad["accounts"][0]))
        p = self.f.write("twice.json", bad)
        plan, link, older = Path(p).read_bytes(), Path(p).with_name("link.json"), self.f.write("older.json", "an older report")
        through, missing = Path(older) / ".." / "twice.json", Path(older).with_name("missing") / ".." / "twice.json"  # a file is no folder; Windows reads both as the plan's own path

        def no_more_files(name, mode="r", **more):  # that is told, also where the link is turned to the plan right then
            if name == link and mode == "w":
                link.unlink()
                link.symlink_to(p)
                raise OSError(errno.EMFILE, "Too many open files")
            return open(name, mode, **more)

        def full(name, mode="r", **more):
            fh = open(name, mode, **more)
            if name == link and mode == "w":
                def write(text):
                    link.unlink()
                    link.symlink_to(p)
                    raise OSError(28, "No space left on device")
                fh.write = write
            return fh
        for out, target, opened in ((Path(p).parent, None, open), *([] if through.exists() else [(through, None, open), (link, through, open), (link, missing, open)]),
                                    (link, link, open), (link, older, no_more_files), (link, older, full)):  # a folder, a way through a file, links through that file and through a missing folder, a link in a ring, a file that can't be opened, a full disk
            with self.subTest(out=out, target=target), mock.patch.object(cashplan, "open", opened, create=True):
                if target:
                    try:
                        link.unlink(missing_ok=True)
                        link.symlink_to(target)
                    except OSError as e:
                        self.skipTest(f"no such links here: {e}")
                with contextlib.redirect_stdout(io.StringIO()) as said, self.assertRaises(OSError):
                    cashplan.main(["baseline", "--plan", p, "--today", TODAY, "--out", str(out)])
                self.assertEqual((said.getvalue(), Path(p).read_bytes()), ("", plan))
        self.assertTrue(link.samefile(p))


class SourcesInOrder(unittest.TestCase):
    def setUp(self):
        self.f = Files()

    def tearDown(self):
        self.f.dir.cleanup()

    def test_stated_figure_never_silently_replaces_a_confirmed_one(self):
        p = self.f.write("p.json", tiny_plan())
        reg = str(Path(self.f.dir.name) / "register.jsonl")
        args = ["record", "--plan", p, "--today", TODAY, "--account", "current", "--balance", "8000", "--as-of", TODAY,
                "--grade", "inferred", "--basis", "user-stated", "--words", "about 8k", "--source", "said in chat",
                "--out", p, "--register", reg]
        code, out = run(args)
        self.assertEqual(code, 3)
        r = out["result"]
        self.assertTrue(r["held"])
        self.assertEqual((r["kept"]["balance"], r["gap"]), ("10000", "-2000.00"))
        self.assertEqual(json.loads(Path(p).read_text())["accounts"][0]["balance"], "10000")  # plan unchanged
        self.assertEqual(len(Path(reg).read_text().splitlines()), 1)  # both kept: plan and register
        code, out = run(args + ["--replace"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(Path(p).read_text())["accounts"][0]["balance"], "8000")

    def test_statement_replaces_a_stated_figure_and_shows_the_gap(self):
        doc = tiny_plan()
        doc["accounts"][0].update({"balance": "60000", "grade": "inferred", "basis": "user-stated", "words": "about 60k"})
        p = self.f.write("p.json", doc)
        code, out = run(["record", "--plan", p, "--today", TODAY, "--account", "current", "--balance", "41250",
                         "--as-of", TODAY, "--grade", "confirmed", "--basis", "statement",
                         "--source", "made-up statement closing balance", "--out", p,
                         "--register", str(Path(self.f.dir.name) / "r.jsonl")])
        self.assertEqual(code, 0)
        self.assertEqual(out["result"]["gap"], "-18750.00")

    def test_basis_rules(self):
        doc = tiny_plan()
        doc["accounts"][0].update({"basis": "user-stated"})  # graded confirmed: refused
        self.assertIn("BAD_BASIS", {f["code"] for f in cashplan.check(cashplan.Plan(doc, cashplan.day(TODAY, "t")))})
        doc["accounts"][0].update({"basis": "ledger", "reconciled_on": "2027-01-10", "as_of": TODAY})
        self.assertIn("BAD_BASIS", {f["code"] for f in cashplan.check(cashplan.Plan(doc, cashplan.day(TODAY, "t")))})
        doc["accounts"][0]["as_of"] = "2027-01-10"
        self.assertNotIn("BAD_BASIS", {f["code"] for f in cashplan.check(cashplan.Plan(doc, cashplan.day(TODAY, "t")))})


class AnswersCarryConfidence(unittest.TestCase):
    def setUp(self):
        self.f = Files()

    def tearDown(self):
        self.f.dir.cleanup()

    def test_wealth_carries_confidence(self):
        out = run(["wealth", "--plan", str(EXAMPLE), "--today", "2027-01-04"])[1]
        self.assertIn("confidence", out["result"])

    def test_variance_withholds_on_old_balances_and_still_rates(self):
        doc = tiny_plan()
        p = self.f.write("plan.json", doc)
        b = self.f.write("base.json", "")
        run(["baseline", "--plan", p, "--today", TODAY, "--out", b, "--runs", "20"])
        a = self.f.write("a.csv", "date,amount,account,class\n2027-02-01,-3600,current,rent\n")
        # Balance still dated 15 Jan: before the window ends and 21 days old, limit 7.
        code, out = run(["variance", "--plan", p, "--today", "2027-02-05", "--baseline", b, "--actuals", a])
        r = out["result"]
        self.assertEqual(r["status"], "OFF TARGET")
        self.assertTrue(any(w.startswith("STALE_FOR_REFORECAST:current") for w in r["reforecast"]["withheld"]))
        self.assertIn("confidence", r)


if __name__ == "__main__":
    unittest.main()


class MinedRules(unittest.TestCase):
    """Rules learned from corrections in real cash sittings."""

    def setUp(self):
        self.f = Files()

    def tearDown(self):
        self.f.dir.cleanup()

    def sim(self, doc):
        return run(["simulate", "--plan", self.f.write("p.json", doc), "--today", TODAY, "--runs", "5"])

    def test_someone_elses_money_is_left_out_until_they_agree(self):
        doc = tiny_plan()
        doc["accounts"].append({"id": "partner", "pot": "home", "kind": "cash", "tier": "day", "balance": "50000",
                                "as_of": TODAY, "grade": "confirmed", "source": "made-up export", "consent": "pending"})
        code, out = run(["position", "--plan", self.f.write("p.json", doc), "--today", TODAY])
        self.assertEqual(code, 0)
        self.assertEqual(Decimal(out["result"]["cash_total"]), Decimal("10000"))
        self.assertEqual(out["result"]["held_out_pending_consent"], ["partner"])
        self.assertIn("NEEDS_CONSENT", {x["code"] for x in out["findings"]})
        doc["accounts"][1]["consent"] = "given"
        code, out = run(["position", "--plan", self.f.write("p.json", doc), "--today", TODAY])
        self.assertEqual(Decimal(out["result"]["cash_total"]), Decimal("60000"))

    def test_short_within_weeks_leads_as_survival(self):
        doc = tiny_plan()
        doc["accounts"][0]["balance"] = "2000"   # the 1 Feb rent of 3,000 cannot be paid
        code, out = self.sim(doc)
        self.assertIn(("SHORT_SOON", "home"), {(x["code"], x["id"]) for x in out["findings"]})
        doc["accounts"][0]["balance"] = "100000"
        code, out = self.sim(doc)
        self.assertNotIn("SHORT_SOON", {x["code"] for x in out["findings"]})

    def test_a_cut_bites_only_after_its_notice(self):
        doc = tiny_plan()
        doc["levers"] = [{"id": "stop-rent", "pot": "home", "type": "cut", "target": "rent", "scale": 0.5}]
        _, now = self.sim(doc)
        doc["recurring"][0]["notice_days"] = 60
        _, late = self.sim(doc)
        a, b = now["result"]["levers_ranked"][0], late["result"]["levers_ranked"][0]
        self.assertEqual(b["notice_days"], 60)
        self.assertEqual(b["act_by"], TODAY)
        self.assertEqual(b["effective_from"], "2027-03-16")
        self.assertLess(b["days_bought"] or 0, a["days_bought"] or 10 ** 6)

    def test_selling_an_income_asset_also_ends_its_income(self):
        doc = tiny_plan()
        doc["classes"].append("income")
        doc["recurring"].append({"id": "lease-in", "pot": "home", "class": "income", "direction": "in",
                                 "amount": "2500", "every": "month", "day": 5, "grade": "confirmed",
                                 "source": "made-up lease"})
        doc["levers"] = [{"id": "sell", "pot": "home", "type": "sell", "amount": "20000", "date": "2027-02-01",
                        "signed": True}]
        _, keep = self.sim(doc)
        doc["levers"][0]["stops"] = ["lease-in"]
        _, honest = self.sim(doc)
        self.assertEqual(honest["result"]["levers_ranked"][0]["income_lost_lines"], ["lease-in"])
        self.assertLess(honest["result"]["levers_ranked"][0]["days_bought"] or 0,
                        keep["result"]["levers_ranked"][0]["days_bought"] or 10 ** 6)

    def test_month_pace_projects_the_month_end_from_spend_and_bills_still_due(self):
        # Plan: rent 3,000 on 1 Feb and a 1,000 bill on 20 Feb. On 10 Feb, 3,600 is spent:
        # 3,600 + 1,000 still due = 4,600 against 4,000 planned -> over pace.
        doc = tiny_plan()
        doc["obligations"] = [{"id": "fee", "pot": "home", "class": "rent", "amount": "1000",
                               "date": "2027-02-20", "grade": "confirmed", "source": "made-up bill"}]
        b = self.f.write("base.json", "")
        run(["baseline", "--plan", self.f.write("p.json", doc), "--today", TODAY, "--out", b, "--runs", "20"])
        a = self.f.write("a.csv", "date,amount,account,class\n2027-02-01,-3600,current,rent\n")
        doc["accounts"][0].update({"balance": "6400", "as_of": "2027-02-10"})
        code, out = run(["variance", "--plan", self.f.write("p2.json", doc), "--today", "2027-02-10",
                         "--baseline", b, "--actuals", a, "--runs", "20"])
        pace = out["result"]["this_month"]["home"]
        self.assertEqual((pace["spent_to_date"], pace["still_due"], pace["projected_month_end"], pace["pace"]),
                         ("3600.00", "1000.00", "4600.00", "OVER PACE"))

    def test_a_slow_lever_lands_after_its_lead_time_and_reports_its_decision_date(self):
        doc = tiny_plan()
        doc["levers"] = [{"id": "sell", "pot": "home", "type": "sell", "amount": "20000", "date": "2027-02-01",
                        "signed": True}]
        _, fast = self.sim(doc)
        doc["levers"][0]["lead_days"] = 120
        _, slow = self.sim(doc)
        a, b = fast["result"]["levers_ranked"][0], slow["result"]["levers_ranked"][0]
        self.assertEqual(b["lead_days"], 120)
        self.assertEqual(b["effective_from"], "2027-05-15")
        self.assertEqual(b["act_by"], TODAY)
        self.assertLess(b["days_bought"] or 0, a["days_bought"] or 10 ** 6)

    def test_end_date_removes_the_bills_after_it(self):
        # A cancelled plan keeps its line with an end date; nothing bills after it.
        doc = tiny_plan()
        doc["accounts"][0]["balance"] = "2000"
        _, live = self.sim(doc)
        self.assertIn("SHORT_SOON", {x["code"] for x in live["findings"]})
        doc["recurring"][0]["end"] = "2027-01-31"
        _, ended = self.sim(doc)
        self.assertNotIn("SHORT_SOON", {x["code"] for x in ended["findings"]})

    def test_charge_on_a_card_that_stops_is_flagged(self):
        doc = tiny_plan()
        doc["accounts"].append({"id": "card", "pot": "home", "kind": "cash", "tier": "day", "balance": "0",
                                "as_of": TODAY, "grade": "confirmed", "source": "made-up card",
                                "stops_on": "2027-01-31"})
        doc["recurring"][0]["paid_from"] = "card"
        _, out = self.sim(doc)
        flagged = [x for x in out["findings"] if x["code"] == "CARD_STOPS_BEFORE_CHARGE"]
        self.assertEqual([x["id"] for x in flagged], ["rent"])
        self.assertIn("2027-02-01", flagged[0]["fix"])
        doc["accounts"][1]["stops_on"] = "2028-12-31"   # a card that outlives the horizon raises nothing
        _, out = self.sim(doc)
        self.assertNotIn("CARD_STOPS_BEFORE_CHARGE", {x["code"] for x in out["findings"]})


class LearnedRuleRows(unittest.TestCase):
    """The rules file carries each lesson learned in 0.1.2, in general words."""

    RULES = ROOT / "skills" / "cash-forecast" / "references" / "rules.md"
    NEEDLES = {
        "slowest lever": "buffer sized to the slowest lever",
        "refill rule in advance": "refill rule set in advance",
        "card-spending term": "transfer notices miss card spending",
        "late-payment terms": "late-payment terms on the bill's line",
        "days in transit": "moves cost fees, spread, tax and days",
        "inflow lands and it does not": "two cases, inflow lands or not",
        "vouchers are not cash": "credits and vouchers are not cash",
        "entity and account that pays it": "a bill belongs to the account that pays it",
        "flat percentage": "no flat-percentage family trims",
        "financing limits": "the user's financing limits",
        "before calling the history thin": "check the full history first",
        "runway target": "gap to the user's runway target",
        "contractual due date": "date a bill by its due date",
        "cash picture it rests on": "name the picture the plan rests on",
        # 0.1.3: lessons from mining real runs
        "names the card or account that pays it": "a charge names the card that pays it",
        "not a deleted line": "a cancelled plan keeps an end date",
        "never by vendor name": "split subscriptions by receipt, not vendor",
        "payables on the balance sheet": "measured costs plus payables",
        "latest statement of account": "supplier balance from the latest statement",
        "authorisation hold that is reversed": "statement intake hygiene",
        "unfunded commitment": "unfunded fund commitments are possible outflows",
        "not trading is not cost-free": "a non-trading company still has costs",
        "new standing rule": "a new standing rule is checked against open plans",
        "owes the others": "an owed-between ledger for a group",
        "not the contracts": "a shared budget lists lines, not contracts",
        "receipt-backed or mention-only": "a giving record is graded and matched",
        "jumps several-fold": "a several-fold jump is checked first",
        "expected sale price": "an asset being sold is marked at its expected price",
        "realised loss": "a large move is broken down",
        "threshold standard": "the yearly levy working",
        "reconciled through": "the reconciled-through date per account",
        "found in the filed return": "a refund rests on a found payment",
    }

    def test_every_learned_rule_is_in_the_rules_file(self):
        text = " ".join(self.RULES.read_text(encoding="utf-8").split())
        missing = [why for needle, why in self.NEEDLES.items() if needle not in text]
        self.assertEqual(missing, [])

    def test_rule_rows_are_numbered_without_gaps(self):
        nums = [int(n) for n in __import__("re").findall(r"(?m)^\| (\d+) \|", self.RULES.read_text(encoding="utf-8"))]
        self.assertEqual(nums, list(range(1, len(nums) + 1)))
        self.assertGreaterEqual(len(nums), 62)
