"""Tests for `cashplan.py page`: the page says what the engine computed, loads nothing, and keeps the person's own colours."""
import ast
import contextlib
import copy
import io
import json
import re
import tempfile
import unittest
from html import unescape
from pathlib import Path
from unittest import mock

from test_cashplan import EXAMPLE, ROOT, TODAY, run, tiny_plan  # also puts the engine on the path

import cashplan
import runway_page


def sim_end(sim):
    """The last month the forecast looks at, from the engine's own checkpoints."""
    return max(max(v["cash_left_at"]) for case in sim["scenarios"] for v in case["pots"].values())


class RunwayPage(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name).resolve()  # on a Mac the way to a temporary folder leads through a link
        here = mock.patch.object(runway_page.look, "WINDOWS", False)  # draw on Windows too
        here.start()
        self.addCleanup(here.stop)

    def page(self, plan, *more, today=TODAY):
        """(exit code, what stopped it or None, the answer the page opens with, the page or ""). The page is read beside the plan."""
        src = self.d / "plan.json"
        src.write_text(json.dumps(plan), encoding="utf-8")
        before = len(list(self.d.glob("*.html")))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = cashplan.main(["page", "--plan", str(src), "--runs", "200", "--today", today, "--agreed", *more])
        html, stopped = (self.d / f"plan-{out.getvalue()[5:-1]}.html").read_text(encoding="utf-8") if out.getvalue() else "", err.getvalue()
        self.assertEqual((bool(html), bool(stopped)), (code == 0, code != 0))  # a page or what stopped it, never both and never mixed
        self.assertEqual(len(list(self.d.glob("*.html"))) - before, int(code == 0))  # what stops a page leaves none
        return code, json.loads(stopped) if stopped else None, self.words(re.search("<h1>(.*?)</h1>", html)[1]) if html else "", html

    def assertLoadsNothing(self, html):
        for bad in ("http:", "https:", "@import", "url(", "<script", "<link", "<img", 'src="'):
            self.assertNotIn(bad, html.lower())

    def words(self, html):
        return unescape(re.sub(r"<[^>]+>", "", html))

    def said(self, html, heading):
        """The lines of the list under a heading, as plain words."""
        found = re.search(rf"<h2>{heading}</h2><ul>(.*?)</ul>", html)
        return [unescape(x) for x in re.findall("<li>(.*?)</li>", found[1])] if found else []

    def test_the_page_gives_the_dates_simulate_gives(self):
        code, _, answer, html = self.page(json.loads(EXAMPLE.read_text(encoding="utf-8")))
        self.assertEqual(code, 0)
        self.assertLoadsNothing(html)
        sim = run(["simulate", "--plan", str(EXAMPLE), "--runs", "200", "--today", TODAY])[1]["result"]
        text = unescape(re.sub(r"<[^>]+>", " ", html))
        plan, drawn = json.loads(EXAMPLE.read_text(encoding="utf-8")), {}
        for pot, rows in re.findall(r'<h3>(.*?)</h3>(.*?)(?=<h3>|<div class="ends">)', html):
            drawn[unescape(pot)] = {unescape(case): says for case, says in re.findall("<p><b>(.*?)</b>(.*?)</p>", rows)}
            for says, bars in re.findall('</b>(.*?)</p><u aria-hidden="true">(.*?)</u>', rows):  # only a pot that lasts past the end fills its line
                self.assertEqual(sum(float(x) for x in re.findall(r"width:([0-9.]+)%", bars)) >= 100, "lasts past" in says, says)
        for pot in plan["pots"]:  # each date under its own pot and its own case
            name = pot.get("name", pot["id"])
            for case in sim["scenarios"]:
                v = case["pots"][pot["id"]]["first_short_cash"]
                if name not in drawn:  # it stands in the line about the pots that are fine
                    self.assertEqual(v["early_p10"], "never")
                    self.assertRegex(text, rf"\b{re.escape(name)}\b[^:.]*: in every case at least nine runs in ten are still fine")
                    continue
                says = drawn[name][case["name"]]
                early, even = (None if v[k] == "never" else runway_page.month(v[k]) for k in ("early_p10", "even_odds_p50"))
                self.assertEqual("act by " in says, bool(early), says)
                self.assertTrue(says.startswith(f"act by {early}, " if early else "lasts past "), says)
                self.assertEqual("short around " in says, bool(even), says)
                self.assertTrue(says.endswith(f"short around {even}" if even else "lasts past 15 " + runway_page.month(f"{sim_end(sim)}")), says)
        self.assertIn(sim["confidence"]["reason"], text)
        self.assertIn(sim["sharpen"][0]["name"] + ": inferred, give or take 8%", text)
        self.assertRegex(text, r"Figures from engine run cp-[0-9a-f]{12} \(seed \d+, 200 runs\)")  # the page can be traced to its run
        self.assertEqual(html.count("class=miss"), 1)  # one missing link: the input that settles most
        self.assertEqual(html.count('</figure><section class="run"><h2>How long it lasts</h2>'), 1)  # the drawing, right under the chain
        self.assertEqual(html.count(runway_page.CSS + "</style>"), 1)
        self.assertTrue(answer.endswith("."), answer)

    def test_a_bill_it_cannot_pay_soon_is_the_answer(self):
        plan = tiny_plan()  # rent is 3,000 on the first of each month
        plan["accounts"][0]["balance"] = "5000"
        plan["accounts"][0].update(grade="inferred")  # an uncertain input that would settle the date, were the bill not so near
        _, _, answer, html = self.page(plan)
        self.assertEqual(answer, "home cannot pay rent on 1 March 2027: USD 1,000 short.")
        self.assertEqual(re.findall("<li class=miss>(.*?)</li>", html), ["<span>rent, 1 March 2027</span><small>missing: USD 1,000</small>"])
        self.assertIn("USD 1,000 more before 1 March 2027 would cover that bill.", self.words(html))
        self.assertIn("in 1 account<", html)
        self.assertNotRegex(html, r"\b1 (accounts|days|lines|bills)\b")
        plan["pots"][0]["floor"], plan["accounts"][0]["balance"] = "4000", "6500"
        self.assertEqual(self.page(plan)[2], "home drops below the USD 4,000 it always keeps, on 1 February 2027, with rent.")

    def test_nothing_runs_short(self):
        plan = tiny_plan()
        plan["accounts"][0]["balance"] = "1000000"
        code, _, answer, html = self.page(plan)
        self.assertEqual((code, answer), (0, "home lasts past 15 January 2028 in at least nine runs out of ten."))
        self.assertIn("home: in every case at least nine runs in ten are still fine on 15 January 2028.", html)
        plan["pots"].append({"id": "shop", "floor": "0"})
        self.assertEqual(self.page(plan)[2], "Each pot lasts past 15 January 2028 in at least nine runs out of ten.")  # each: not all of them together

    def test_words_from_the_plan_stay_words(self):
        plan = tiny_plan()
        plan["recurring"][0]["name"] = 'Rent <script>alert(1)</script> & "more"'
        plan["pots"][0]["name"] = "Home <b>pot</b>"
        code, _, _, html = self.page(plan)
        self.assertEqual(code, 0)
        self.assertLoadsNothing(html)
        self.assertIn("Rent &lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;more&quot;", html)
        self.assertNotIn("<b>pot</b>", html)

    def test_their_colours_win_or_are_refused(self):
        css = self.d / "their.css"
        css.write_text(":root{--ink:#101010}", encoding="utf-8")
        code, _, _, html = self.page(tiny_plan(), "--tokens", str(css))
        self.assertEqual(code, 0)
        self.assertIn(":root{--ink:#101010;}", html)
        self.assertNotIn("<svg", html)  # their page carries no second brand
        for bad in (":root{--bg:url(//example.org/x.png)}", "@import 'x.css';", "</style><script>", ":root{--ink:#101010} .run{display:none}",
                    ":root{--ink:#fff;--bg:#fff}"):
            css.write_text(bad, encoding="utf-8")
            code, said, _, html = self.page(tiny_plan(), "--tokens", str(css))
            self.assertEqual((code, html), (2, ""))
            self.assertNotIn("in the plan", said["error"])
        self.assertEqual(self.page(tiny_plan(), "--tokens", str(self.d / "gone.css"))[1]["error"], "no page is drawn: the file with the colours cannot be read")

    def test_only_a_bar_has_a_colour_never_a_word_or_the_ground_under_it(self):
        """look.py checks their colours for words in ink on the page or a card, and for nothing else."""
        for at, body in re.findall(r"([^{}]+)\{([^{}]*)\}", runway_page.CSS):
            self.assertIn((re.findall(r"(?:^|;)color:([^;]+)", body) or ["var(--ink)"])[0], ("var(--ink)", "var(--ink2)"), at)
            if "background" in body:
                self.assertRegex(at.strip(), r"\bi(\.may)?$")

    def test_the_page_lies_beside_the_plan_and_only_its_number_is_said(self):
        plan = tiny_plan()
        plan["recurring"][0]["name"] = "Loyer Zo\u00eb \u2212 \u5bb6\u8cc3"
        before = copy.deepcopy(plan)
        _, _, _, html = self.page(plan)
        self.assertTrue(html.startswith("<!doctype html>") and html.isascii())  # so no program can spoil a name
        self.assertIn("Zo&#235; &#8722; &#23478;&#36035;", html)
        run = re.compile("cp-[0-9a-f]{12}")  # it is made with the second of the run, and these two can fall into different ones
        self.assertEqual(run.sub("", self.page(plan)[3]), run.sub("", html))  # a new file each time
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), ["plan-1.html", "plan-2.html", "plan.json"])
        self.assertEqual(json.loads((self.d / "plan.json").read_text(encoding="utf-8")), before)
        (self.d / "door.json").symlink_to(self.d / "plan.json")  # beside the link is not beside the plan
        for name, windows, agreed, why in (("door.json", False, ["--agreed"], "the way to that file leads through a link"),
                                           ("plan.json", False, [], "a page is a new file beside that one, and whoever can open the folder can open the page"),
                                           ("gone.json", True, ["--agreed"], "on Windows no page is made")):  # said before the plan is looked for
            with mock.patch.object(runway_page.look, "WINDOWS", windows), contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(cashplan.main(["page", "--plan", str(self.d / name), "--runs", "20", "--today", TODAY, *agreed]), 2)
            self.assertEqual(out.getvalue(), "")
            self.assertIn(f"no page is drawn: {why}", json.loads(err.getvalue())["error"])
        self.assertEqual(sorted(p.name for p in self.d.iterdir()), ["door.json", "plan-1.html", "plan-2.html", "plan.json"])

    def test_a_command_that_is_not_right_is_not_said_back(self):
        """Others may read along, and what was typed can name whose plan it is."""
        for wrong in (["--plan", "Rosa.json", "--save", "Rosa.html"], ["--plan", "Rosa.json", "--runs", "Rosa"], ["Rosa.json"], ["--plan", "Rosa.json", "--agree"]):
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as end:
                cashplan.main(["page", *wrong])
            self.assertEqual((end.exception.code, out.getvalue()), (2, ""))
            self.assertEqual(json.loads(err.getvalue()), {"engine": "cashplan", "error": "no page is drawn: that is not how `page` goes, and `page --help` shows it"})

    def test_a_plan_with_a_fault_gives_one_sentence_that_names_nobody(self):
        def twice(p): p["accounts"].append(dict(p["accounts"][0]))
        def no_day(p): p["accounts"][0]["as_of"] = "Rosa's birthday"
        def no_sum(p): p["recurring"][0]["amount"] = "what Rosa pays"
        def odd_answer(p): p["accounts"][0]["consent"] = "Rosa said no"
        def other_file(p): p["schema"] = "letter to Rosa"
        def odd_move(p): p["levers"] = [{"id": "rosa", "type": "cut", "target": "rent", "scale": "what Rosa pays"}]  # only `simulate` reads it
        for fault in (twice, no_day, no_sum, odd_answer, other_file, odd_move):
            with self.subTest(fault.__name__):
                plan = tiny_plan()
                plan["accounts"][0].update(id="rosa-savings", name="Rosa's savings")
                if fault is not odd_move:  # an account that waits for a yes and another fault, both at once
                    plan["accounts"].append(dict(plan["accounts"][0], id="rosa-pension", consent="pending"))
                fault(plan)
                self.assertEqual(self.page(plan), (2, {"engine": "cashplan", "error": "no page is drawn: something in the plan does not fit. "
                                                       "`check` names it, and `simulate` does when `check` finds nothing"}, "", ""))
        plan = tiny_plan()
        for odd in ("USD, all Rosa's", "usd", ""):  # the currency stands beside every sum
            plan["currency"] = odd
            self.assertEqual(self.page(plan)[1]["error"], "no page is drawn: the plan has to give its currency as a code of three capital letters, such as USD")

    def test_an_id_stays_off_the_page_where_a_line_has_a_name(self):
        plan = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        plan["accounts"][0]["stops_on"] = "2027-02-01"
        plan["recurring"][0].update(paid_from=plan["accounts"][0]["id"], basis_months=1)
        plan["recurring"][1]["paid_from"] = "PRIVATE card of Mia"
        plan["accounts"][1].update(currency="EUR", fx_to_plan="1.1")
        plan["levers"].append({"id": "sale", "name": "Sell the oven", "type": "sell", "pot": "bakery", "amount": "5000", "date": "2027-03-01",
                               "signed": True, "stops": ["PRIVATE income of Mia", "card-sales"]})
        text = json.dumps(plan)
        for i in {r["id"] for rows in plan.values() if isinstance(rows, list) for r in rows if isinstance(r, dict) and "id" in r}:
            text = text.replace(json.dumps(i), json.dumps(f"PRIVATE {i}"))
        code, _, _, html = self.page(json.loads(text))
        self.assertEqual(code, 0)
        self.assertNotIn("PRIVATE", html)
        self.assertIn("ends a line that is not in the plan; ends Card and counter sales", html)
        said = " ".join(self.said(html, "Also noticed"))
        for words in ("which stops on 1 February 2027", "an account that is not counted here", "at a rate with no day", "; read a fresh one", "under three months"):
            self.assertIn(words, said)

    def test_every_remark_of_the_check_has_words_on_the_page(self):
        """One in neither list would leave a founder without a page."""
        calls = [c for c in ast.walk(ast.parse(Path(cashplan.__file__).read_text(encoding="utf-8"))) if getattr(getattr(c, "func", None), "id", "") == "finding"]
        remarks = {getattr(c.args[0], "value", None) for c in calls if getattr(c.args[3], "value", None) is False}
        self.assertEqual(remarks - {None, "NEEDS_CONSENT"} | {"DOUBLE_COUNT", "IN_TRANSIT"}, runway_page.SHOWN | set(runway_page.NOTICED))

    def test_what_the_check_noticed_is_on_the_page(self):
        plan = tiny_plan()
        card = dict(plan["accounts"][0], id="card", name="Old card", balance="500", stops_on="2027-03-31")
        plan["accounts"] += [card, dict(card, id="abroad", name="Account abroad", currency="EUR", fx_to_plan="1.1")]
        plan["recurring"][0].update(name="Rent", paid_from="card", basis_months=2)
        plan["obligations"] = [{"id": "van", "name": "Van", "pot": "home", "class": "rent", "amount": "10", "date": "2027-02-01",
                                "grade": "confirmed", "source": "made-up bill", "paid_from": "nowhere"}]
        plan["recent_transfers"] = [{"id": "t1", "from": "current", "to": "card", "amount": "300", "date": "2027-01-10"}]
        plan["accounts"][0]["as_of"] = "2027-01-09"
        _, _, answer, html = self.page(plan)
        self.assertEqual(self.said(html, "Also noticed"), [
            "current: USD 300 taken off. It went to another account of yours after this balance was read, and would count twice.",
            "Account abroad: changed into the plan's currency at a rate with no day or no source.",
            "Rent: read from under three months of records, so a one-off may be in it.",
            "Rent: paid from Old card, which stops on 31 March 2027, before a charge; move it to a live card or account by then.",
            "current: holds more than a month of spending and earns nothing."])
        self.assertIn("<b>USD 10,750</b><small>in 3 accounts</small>", html)  # without the 300 counted twice
        plan["accounts"][0]["as_of"], card["as_of"] = TODAY, "2027-01-09"
        self.assertIn("Old card: USD 300 added. It went in from another account of yours after this balance was read.",
                      self.said(self.page(plan)[3], "Also noticed"))
        self.assertEqual(self.said(self.page(tiny_plan())[3], "Also noticed"), ["current: holds more than a month of spending and earns nothing."])

    def test_no_page_while_somebody_has_not_agreed_to_be_in_it(self):
        plan = tiny_plan()
        hers = dict(plan["accounts"][0], id="rosa-savings", name="Rosa's savings", balance="90000", consent="pending", source="Rosa's bank app")
        for held, who in ((1, "the owner's yes is missing for 1 account in the plan"), (2, "the owner's yes is missing for 2 accounts in the plan")):
            plan["accounts"].append(dict(hers, id=f"rosa-{held}"))
            code, stopped, _, html = self.page(plan)
            self.assertEqual((code, html), (2, ""))
            self.assertIn(who, stopped["error"])
            self.assertNotIn("rosa", json.dumps(stopped).lower())  # others may read the chat: how many, and not who
        self.assertEqual(run(["simulate", "--plan", str(self.d / "plan.json"), "--runs", "200", "--today", TODAY])[0], 0)  # the answer in words is there
        for account in plan["accounts"][1:]:
            account["consent"] = "given"
        self.assertIn("in 3 accounts", self.page(plan)[3])

    def test_free_words_from_the_plan_stay_off_the_page(self):
        plan = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        for section in ("accounts", "recurring", "obligations", "inflows", "levers", "scenarios", "pots"):
            for row in plan[section]:
                row.update({k: "PRIVATE, ask Mia on 555 0100, scans/mia/deed.pdf" for k in ("settled_by", "words", "note", "notes", "comment", "why")})
                row["source"] = f"PRIVATE {row.get('source')}"
                if "grade" in row:
                    row["grade"] = "inferred"  # so that the page says what would settle it
        plan["name"] = "PRIVATE, for Mia"  # the title of a plan can name a client
        for n, case in enumerate(plan["scenarios"][:2]):  # the page takes its bills from the first
            case.setdefault("changes", []).append({"add": {
                "section": "obligations", "id": f"extra-{n}", "name": f"Extra {n}", "pot": plan["pots"][0]["id"], "class": "rent", "amount": "90000",
                "date": "2027-01-20", "settled_by": "PRIVATE", "words": "PRIVATE"}})
        code, _, _, html = self.page(plan)
        self.assertEqual(code, 0)
        self.assertNotIn("PRIVATE", html)
        self.assertNotIn("Mia", html)
        self.assertIn('<p class="lede">The plan, read on 15 January 2027.', html)
        self.assertIn("Extra 0, 90,000", html)
        self.assertEqual(html.count("Settled by "), 5)  # in the engine's own words

    def test_a_pot_below_what_it_keeps_says_so_and_never_blames_money_that_comes_in(self):
        plan = tiny_plan()  # rent is 3,000 on the first of each month
        plan["pots"][0]["floor"], plan["accounts"][0]["balance"] = "9000", "8000"
        plan["recurring"].append(dict(plan["recurring"][0], id="pay", name="Pay", direction="in", amount="500", day=20))
        _, _, answer, html = self.page(plan)
        self.assertEqual(answer, "home holds less than the USD 9,000 it always keeps: USD 1,000 short today.")
        self.assertIn("<span>What home always keeps, 15 January 2027</span><small>missing: USD 1,000</small>", html)
        plan["recurring"][0]["start"] = "2027-06-01"  # a bill months away is not what is wrong today
        self.assertEqual(self.page(plan)[2], answer)
        plan["recurring"][0].update(start="2027-01-01", amount="9000")  # a bill it cannot pay soon is worse news
        self.assertEqual(self.page(plan)[2], "home cannot pay rent on 1 February 2027: USD 500 short.")
        plan["recurring"][0]["amount"], plan["accounts"][0]["balance"] = "3000", "9500"
        plan["obligations"] = [{"id": "roof", "pot": "home", "class": "rent", "amount": "8000", "date": "2027-02-15", "grade": "confirmed", "source": "made-up bill"}]
        _, _, answer, html = self.page(plan)  # the rent of 1 February only takes it below what it keeps, the roof it cannot pay
        self.assertEqual(answer, "home cannot pay roof on 15 February 2027: USD 1,000 short.")
        self.assertIn("<span>roof, 15 February 2027</span><small>missing: USD 1,000</small>", html)

    def test_the_first_pot_to_act_for_is_named_beside_the_first_to_run_short(self):
        plan = tiny_plan()  # home runs short in May, in every run
        plan["pots"].append({"id": "shop", "floor": "0"})
        plan["accounts"].append(dict(plan["accounts"][0], id="till", pot="shop", balance="2500"))
        plan["recurring"].append(dict(plan["recurring"][0], id="stall", pot="shop", amount="1000", day=3))
        plan["inflows"] = [{"id": "order", "name": "Order", "pot": "shop", "amount": "90000", "window": ["2027-02-01", "2027-02-02"], "signed": True,
                            "likelihood": "0.8", "grade": "inferred", "source": "made-up order"}]
        self.assertEqual(self.page(plan)[2], "home runs short around May 2027. Act by April 2027: at least one run in ten has shop short by then.")

    def test_what_a_move_does_for_a_pot_is_no_cost(self):
        plan = tiny_plan()

        def table(name, **more):
            plan["levers"] = [dict({"id": "x", "name": name, "type": "cut", "target": "rent", "scale": "0.5", "from": "2027-02-01"}, **more)]
            return self.words(re.search("<h2>What buys time</h2>.*?</table>", self.page(plan)[3])[0])
        self.assertRegex(table("Smaller flat"), r"Smaller flat92 days; home then lasts to August 2027.*nothing in another pot")
        self.assertRegex(table("Smaller flat", pot="home"), r"Smaller flat92 days1 February 2027nothing in another pot")
        plan["pots"].append({"id": "shop", "floor": "0"})
        plan["accounts"].append(dict(plan["accounts"][0], id="till", pot="shop", balance="1000000"))  # everything together never runs short now
        self.assertRegex(table("Smaller flat"), r"Smaller flathome then lasts to August 2027.*nothing in another pot")
        plan["recurring"] += [dict(plan["recurring"][0], id="help", name="Help for the shop", amount="200", day=2, to_pot="shop"),
                              dict(plan["recurring"][0], id="stall", pot="shop", amount="200", day=3)]
        self.assertIn("Smaller stallnothing: shop does not run short", table("Smaller stall", target="stall", pot="shop"))
        self.assertRegex(table("Less help", target="help", pot="home"), r"Less help.*shop gets 50% less from Help for the shop")  # also when shop never runs short
        self.assertRegex(table("No more help", target="help", scale="0", pot="home"), r"No more help.*shop gets nothing more from Help for the shop")
        self.assertNotIn("gets", table("More help", target="help", scale="1.5", pot="home"))
        self.assertIn("shop gets less than 1% less from Help", table("A shade less", target="help", scale="0.996", pot="home"))  # never "0% less"
        self.assertIn("shop gets more than 99% less from Help", table("Almost none", target="help", scale="0.004", pot="home"))  # never "100% less"
        kept = json.dumps(plan)
        plan["accounts"][1]["balance"] = "14000"
        plan["recurring"][-1].update(id="share", name="Share for home", amount="1000", to_pot="home")
        self.assertRegex(table("Bigger share", target="share", scale="2.5", pot="shop"), r"nothing: shop runs short in \w+ 2027 because of it; home then lasts to")  # what it does for home does not hide it
        plan = json.loads(kept)
        plan["recurring"] = [dict(r, id="fees", name="Fees", direction="in") if r["id"] == "help" else r for r in plan["recurring"]]
        plan["recurring"][-2].update(pot="shop"), plan["recurring"][-2].pop("to_pot"), plan["accounts"][1].update(balance="1000")
        sale = table("Sell the van", type="sell", pot="shop", amount="10", signed=True, date="2027-02-01", stops=["fees"])
        self.assertRegex(sale, r"Sell the vannothing: shop runs short in \w+ 2027 because of it.*ends Fees")  # the sale ends the income that paid the stall
        sale = table("Sell the van", type="sell", pot="shop", amount="10", signed=False, date="2027-02-01", stops=["fees"])
        self.assertRegex(sale, r"Sell the van0 days until signed; once signed, shop runs short in \w+ 2027 because of it")
        plan["accounts"][1]["balance"], plan["recurring"][-1]["amount"] = "1000", "400"  # short in time anyway, and sooner once the fees end
        sale = table("Sell the van", type="sell", pot="shop", amount="10", signed=False, date="2027-02-01", stops=["fees"])
        self.assertRegex(sale, r"Sell the van0 days until signed; once signed, shop runs short sooner, in \w+ 2027")
        plan = json.loads(kept)  # an unsigned sale in one pot that would end the income of another is not "nothing in another pot"
        plan["recurring"] = [r for r in plan["recurring"] if r["id"] == "rent"]
        plan["recurring"].append(dict(plan["recurring"][0], id="fees", name="Fees", direction="in"))
        sale = table("Sell the van", type="sell", pot="shop", amount="10", signed=False, date="2027-02-01", stops=["fees"])
        self.assertRegex(sale, r"Sell the van0 days until signed.*once signed, home then runs short in \w+ 2027")
        self.assertNotIn("nothing in another pot", sale)
        plan = json.loads(kept)
        plan["accounts"][1]["balance"] = "100"
        self.assertIn("shop then runs short in February 2027", table("No more help", target="help", scale="0", pot="home"))

    def test_money_not_signed_an_earlier_day_in_the_same_month_is_told(self):
        plan = tiny_plan()
        plan["pots"].append({"id": "shop", "floor": "0"})
        plan["accounts"].append(dict(plan["accounts"][0], id="till", pot="shop", balance="500"))
        plan["recurring"] += [dict(plan["recurring"][0], id="stall", pot="shop", amount="200", day=20),
                              dict(plan["recurring"][0], id="fees", name="Fees", direction="in", pot="shop", amount="150", day=5)]
        plan["levers"] = [{"id": "x", "name": "Sell the van", "type": "sell", "pot": "home", "amount": "10", "date": "2027-02-01",
                           "signed": False, "stops": ["fees"]}]
        lever = lambda: run(["simulate", "--plan", str(self.d / "plan.json"), "--runs", "20", "--today", TODAY])[1]["result"]["levers_ranked"][0]
        table = lambda: self.words(re.search("<h2>What buys time</h2>.*?</table>", self.page(plan)[3])[0])
        said = table()
        v = lever()
        before, after = v["other_pots_moved_if_signed"]["shop"]
        self.assertNotEqual(before, after)  # a month earlier: the month is named
        self.assertIn(f"once signed, shop then runs short in {runway_page.month(after)}; once signed, ends Fees", said)
        plan["accounts"][1]["balance"], plan["recurring"][-1]["amount"] = "100", "100"
        plan["recurring"][-2].update(amount="300", day=25, start="2027-02-01")
        plan["obligations"] = [{"id": "tax", "pot": "shop", "class": "rent", "amount": "150", "date": "2027-02-10", "grade": "confirmed", "source": "made-up bill"}]
        said = table()
        v = lever()
        self.assertEqual(v["other_pots_moved_if_signed"]["shop"], ["2027-02", "2027-02"])  # the same month, days earlier
        self.assertEqual(v["other_pots_sooner_if_signed"], {"shop": "2027-02-10"})
        self.assertIn("once signed, shop then runs short sooner, on 10 February 2027; once signed, ends Fees", said)
        self.assertNotIn("nothing in another pot", said)

    def test_money_not_signed_the_income_it_would_end_is_named_when_nothing_runs_short(self):
        plan = tiny_plan()
        plan["accounts"][0]["balance"] = "1000000"
        plan["recurring"].append(dict(plan["recurring"][0], id="fees", name="Fees", direction="in", amount="10"))
        plan["levers"] = [{"id": "x", "name": "Sell the van", "type": "sell", "pot": "home", "amount": "10", "date": "2027-02-01",
                           "signed": False, "stops": ["fees"]}]
        said = self.words(re.search("<h2>What buys time</h2>.*?</table>", self.page(plan)[3])[0])
        self.assertIn("once signed, ends Fees", said)
        self.assertNotIn("nothing in another pot", said)

    def test_money_not_signed_that_comes_after_the_day_cash_runs_short_is_said_to_be_late(self):
        plan = tiny_plan()  # its rent cannot be paid on 1 May 2027
        sale = {"id": "van", "name": "Sell the van", "type": "sell", "pot": "home", "amount": "30000", "signed": False}  # enough for every later month
        for lands, late in (("2027-06-15", "15 June 2027"), ("2027-05-01", "1 May 2027"), ("2027-04-01", None)):
            plan["levers"] = [dict(sale, date=lands)]
            said = self.words(re.search("<h2>What buys time</h2>.*?</table>", self.page(plan)[3])[0])
            self.assertIn("0 days until signed", said)
            if late:
                self.assertIn(f"too late for the first short day: home runs short on 1 May 2027, and this money comes in on {late}", said)
            else:
                self.assertNotIn("too late for the first short day", said)
            self.assertNotIn("does not help", said)

    def test_a_signed_move_an_earlier_day_in_another_pot_is_told_in_the_same_month(self):
        plan = tiny_plan()
        plan["pots"].append({"id": "shop", "floor": "0"})
        plan["accounts"].append(dict(plan["accounts"][0], id="till", pot="shop", balance="100"))
        plan["recurring"] += [dict(plan["recurring"][0], id="stall", pot="shop", amount="300", day=25, start="2027-02-01"),
                              dict(plan["recurring"][0], id="fees", name="Fees", direction="in", pot="shop", amount="100", day=5)]
        plan["obligations"] = [{"id": "tax", "pot": "shop", "class": "rent", "amount": "150", "date": "2027-02-10", "grade": "confirmed", "source": "made-up bill"}]
        move = {"id": "x", "name": "Sell the van", "pot": "home", "amount": "10", "date": "2027-02-01", "signed": True, "stops": ["fees"]}

        def told(lever, costs):
            plan["levers"] = [lever]
            said = self.words(re.search("<h2>What buys time</h2>.*?</table>", self.page(plan)[3])[0])
            v = run(["simulate", "--plan", str(self.d / "plan.json"), "--runs", "20", "--today", TODAY])[1]["result"]["levers_ranked"][0]
            self.assertEqual(v["other_pots_moved"]["shop"], ["2027-02", "2027-02"])  # the same month, days earlier
            self.assertIn(costs, said)
            self.assertEqual(v["other_pots_sooner"], {"shop": "2027-02-10"})
            self.assertNotIn("once signed", said)
            self.assertNotIn("nothing in another pot", said)

        for kind in ("sell", "inflow"):
            told(dict(move, type=kind), "shop then runs short sooner, on 10 February 2027; ends Fees")
        # a cut of what one pot sends to the other
        plan["recurring"][-1] = dict(plan["recurring"][0], id="send", name="Send", amount="100", day=5, to_pot="shop")
        told({"id": "x", "name": "Send nothing", "type": "cut", "target": "send", "scale": "0", "pot": "home"},
             "shop gets nothing more from Send; shop then runs short sooner, on 10 February 2027")

    def test_a_signed_move_that_makes_its_own_pot_short_sooner_is_said_in_words(self):
        plan = tiny_plan()
        plan["recurring"].append(dict(plan["recurring"][0], id="fees", name="Fees", direction="in", amount="2000", day=5))
        sale = {"id": "x", "name": "Sell the van", "type": "sell", "pot": "home", "amount": "10", "date": "2027-02-01", "signed": True, "stops": ["fees"]}

        def told(lever, says):
            plan["levers"] = [lever]
            said = self.words(re.search("<h2>What buys time</h2>.*?</table>", self.page(plan)[3])[0])
            self.assertIn(says, said)
            self.assertNotRegex(said, r"-\d+ days")

        told(sale, "home runs short sooner, in May 2027")
        plan["accounts"][0]["balance"] = "100"
        plan["recurring"][0].update(amount="300", day=25, start="2027-02-01")
        plan["recurring"][-1]["amount"] = "100"
        plan["obligations"] = [{"id": "tax", "pot": "home", "class": "rent", "amount": "150", "date": "2027-02-10", "grade": "confirmed", "source": "made-up bill"}]
        told(sale, "home runs short sooner, on 10 February 2027")  # the same month: the day is told
        told({"id": "x", "name": "Stop the fees", "type": "cut", "target": "fees", "scale": "0", "pot": "home"},
             "home runs short sooner, on 10 February 2027")

    def test_a_slow_move_shows_the_earlier_of_its_two_days(self):
        plan = tiny_plan()  # its rent cannot be paid from 1 May 2027 on
        sale = {"id": "van", "name": "Sell the van", "type": "sell", "pot": "home", "amount": "3000", "signed": True, "lead_days": 60}
        for lands, by in (("2027-06-15", "1 March 2027"),  # planned too late: the last day that still helps comes before the planned one, 16 April
                          ("2027-04-01", "31 January 2027"),  # planned in good time: the day it was planned for
                          ("2027-01-20", "15 January 2027")):  # nothing lands before its sixty days are over, so it starts today
            plan["levers"] = [dict(sale, date=lands)]
            self.assertIn(by, self.words(re.search("<h2>What buys time</h2>.*?</table>", self.page(plan)[3])[0]), lands)

    def test_a_number_that_only_looks_like_a_date_stays_as_it_was_said(self):
        plan = tiny_plan()
        plan["accounts"][0].update(grade="inferred", name="Deposit 2027-13-45", as_of="2027-01-14")
        code, _, _, html = self.page(plan)
        self.assertEqual(code, 0)
        self.assertIn("Settled by a statement or export for Deposit 2027-13-45 covering 14 January 2027 to today,", unescape(html))

    def test_every_pot_that_is_short_soon_is_named(self):
        plan = tiny_plan()
        plan["pots"].append({"id": "shop", "floor": "0"})
        plan["accounts"] += [dict(plan["accounts"][0], id="till", pot="shop", balance="100")]
        plan["accounts"][0]["balance"] = "2000"
        plan["recurring"] += [dict(plan["recurring"][0], id="stall", pot="shop", amount="180", day=3)]
        _, _, answer, html = self.page(plan)
        self.assertEqual(answer, "home cannot pay rent on 1 February 2027: USD 1,000 short.")
        self.assertIn("shop cannot pay stall on 3 February 2027: USD 80 short.", self.said(html, "Also noticed"))

    def test_more_than_five_uncertain_figures_are_counted_and_stale_ones_named(self):
        plan = tiny_plan()
        plan["accounts"][0].update(id="z", name="Old book", as_of="2026-11-01", balance="1")
        plan["accounts"].append(dict(plan["accounts"][0], id="current", name="Current", as_of=TODAY, balance="9999"))
        plan["recurring"] += [dict(plan["recurring"][0], id=f"r{n}", name=f"Bill {n}", amount="400", grade="inferred") for n in range(5)]
        _, _, answer, html = self.page(plan)
        self.assertEqual(len(run(["simulate", "--plan", str(self.d / "plan.json"), "--runs", "200", "--today", TODAY])[1]["result"]["sharpen"]), 6)
        self.assertEqual(len(re.findall("<li><b>Bill", html)), 5)
        self.assertIn("6 points are not firm yet; the five that matter most are below.", html)
        self.assertIn("Old book: its balance is of 1 November 2026; read a fresh one.", self.said(html, "Also noticed"))

    def test_a_gap_is_never_rounded_away(self):
        plan = tiny_plan()  # rent is 3,000 on the first of each month
        plan["accounts"][0]["balance"] = "5999.60"
        _, _, answer, html = self.page(plan)
        self.assertEqual(answer, "home cannot pay rent on 1 March 2027: USD 1 short.")
        self.assertIn("USD 1 more before 1 March 2027 would cover that bill.", self.words(html))
        self.assertEqual(re.findall("<td[^>]*>(-?[0-9,]+)</td></tr>", html)[:3], ["2,999", "-1", "-3,001"])  # the lowest of each week

    def test_interest_counts_as_it_does_in_the_engine(self):
        """Without it the page named the rent of February, which the interest of January just covers."""
        plan = tiny_plan()  # rent is 3,000 on the first of each month
        plan["accounts"][0].update(balance="2990", yield_annual="0.06")
        _, _, answer, html = self.page(plan)
        said = run(["simulate", "--plan", str(self.d / "plan.json"), "--runs", "200", "--today", TODAY])[1]["findings"]
        self.assertIn("cannot pay a bill on 2027-03-01", [f["fix"] for f in said if (f["code"], f["id"]) == ("SHORT_SOON", "home")][0])
        self.assertEqual(answer, "home cannot pay rent on 1 March 2027: USD 2,996 short.")
        self.assertEqual(re.findall("<td[^>]*>(-?[0-9,]+)</td></tr>", html)[:2], ["4", "-2,996"])  # the lowest of each week
        says = "Lowest is the least it holds right before or after one of them. A week in which nothing is paid or comes in is left out."
        self.assertIn(f"{says} Interest is added at the end of each month: it is in the lowest, not under In.</p>", html)
        self.assertIn(f"{says}</p>", self.page(tiny_plan())[3])

    def test_the_lowest_counts_the_moment_before_money_comes_in(self):
        plan = tiny_plan()
        plan["accounts"][0]["balance"] = "100"
        plan["recurring"][0].update(id="pay", direction="in", amount="2000", day=20)
        plan["pots"].append({"id": "idle", "floor": "0"})  # it pays nothing, so it is no pot to watch
        self.assertNotIn("Lowest pot", self.page(plan)[3])
        plan["obligations"] = [{"id": "van", "pot": "home", "class": "rent", "amount": "10", "date": "2027-06-01", "grade": "confirmed", "source": "made-up"}]
        self.assertNotIn("Lowest pot", self.page(plan)[3])  # a bill after the 13 weeks
        plan["obligations"][0]["date"] = "2027-04-14"
        html = self.page(plan)[3]
        self.assertIn("Lowest pot that pays bills, 13 weeks", html)
        self.assertIn("<b>USD 100</b><small>home, 20 January 2027, before pay</small>", html)
        self.assertEqual(re.findall("<td[^>]*>(-?[0-9,]+)</td></tr>", html)[:3], ["100", "2,100", "4,100"])

    def test_a_line_without_a_name_goes_by_its_id(self):
        plan = tiny_plan()
        plan["accounts"][0].update(name=None, grade="inferred")
        plan["pots"][0]["name"], plan["recurring"][0]["name"] = "\u200b \u2060", {"note": "PRIVATE"}  # one shows nothing, one is no text
        _, _, answer, html = self.page(plan)
        self.assertEqual(answer, "home runs short around May 2027. Act before then.")
        self.assertNotRegex(html, "None|PRIVATE")
        self.assertIn("rent, 3,000", html)
        self.assertIn("a statement or export for current covering", html)  # the engine's own sentences too

    def test_a_plan_with_nothing_in_it_yet(self):
        plan = tiny_plan()
        plan["accounts"], plan["recurring"] = [], []
        code, _, _, html = self.page(plan)
        self.assertEqual(code, 0)
        for says in ("no balance in the plan", "no bill in the plan", "No balance is in the plan yet."):
            self.assertIn(says, html)
        plan["horizon_months"] = 0  # no months ahead: nothing to draw
        self.assertEqual((self.page(plan)[0], self.page(plan)[3]), (2, ""))

    def test_a_target_nobody_set_is_not_called_yours(self):
        plan = tiny_plan()
        self.assertIn("the usual target is 6", self.page(plan)[3])
        plan["buffer_months"] = 4
        self.assertIn("your target is 4", self.page(plan)[3])

    def test_the_page_speaks_to_the_person(self):
        plan = tiny_plan()
        plan["accounts"][0].update(grade="inferred", basis="user-stated", words="about 10k")
        text = unescape(self.page(plan)[3])
        self.assertNotIn("about 10k", text)  # what the person said is not quoted
        self.assertIn("nothing sure in the plan", text)  # no money comes in
        self.assertNotIn("the user", text)
        plan["accounts"][0].update(grade="confirmed", basis="statement", as_of="2027-01-04", words=None)
        text = unescape(self.page(plan)[3])
        self.assertIn("current: confirmed, read 11 days ago (the limit is 7)", text)
        self.assertIn("covering 4 January 2027 to today", text)


# The last day to start a slow move, and dates written in other spellings.
def one_bill():
    """1,000 in the pot and one bill of 3,000 on 1 May 2027: the first short day, whatever day the plan is read."""
    plan = tiny_plan()
    plan["accounts"][0]["balance"] = "1000"
    plan["recurring"] = []
    plan["obligations"] = [{"id": "bill", "name": "Rent", "pot": "home", "class": "rent", "amount": "3000",
                            "date": "2027-05-01", "grade": "confirmed", "source": "made-up bill"}]
    return plan


SALE = {"id": "van", "name": "Sell the van", "type": "sell", "pot": "home", "amount": "5000",
        "date": "2027-01-20", "signed": True, "lead_days": 60}
CUT = {"id": "skip", "name": "Cancel the order", "type": "cut", "pot": "home", "target": "bill", "scale": "0", "lead_days": 30}


class MovesBase(unittest.TestCase):
    setUp = RunwayPage.setUp
    page = RunwayPage.page
    words = RunwayPage.words

    def lever(self, move, today=TODAY, plan=None):
        plan = plan or one_bill()
        plan["levers"] = [move]
        src = self.d / "levers.json"
        src.write_text(json.dumps(plan), encoding="utf-8")
        code, doc = run(["simulate", "--plan", str(src), "--today", today, "--runs", "20"])
        self.assertEqual(code, 0)
        return doc["result"]["levers_ranked"][0]

    def moves(self, html):
        return self.words(re.search("<h2>What buys time</h2>.*?</table>", html)[0])


class StartBy(MovesBase):
    def test_a_60_day_sale_for_a_bill_on_1_may_starts_by_1_march(self):
        for signed in (True, False):
            plan = one_bill()
            plan["levers"] = [dict(SALE, signed=signed, date="2027-06-15")]
            said = self.moves(self.page(plan)[3])
            self.assertIn("1 March 2027", said, signed)
            self.assertNotIn("2 March 2027", said, signed)

    def test_money_started_on_decide_by_is_in_before_the_first_short_day(self):
        for kind in ("sell", "inflow"):
            move = dict(SALE, type=kind)
            self.assertEqual(self.lever(move)["decide_by"], "2027-03-01")
            lv = self.lever(move, today="2027-03-01")
            self.assertEqual((lv["too_late"], lv["effective_from"]), (False, "2027-04-30"))
            self.assertGreater(lv["days_bought"], 0)
            lv = self.lever(move, today="2027-03-02")  # one day later the money comes on the day of the bill
            self.assertEqual((lv["too_late"], lv["effective_from"], lv["days_bought"]), (True, "2027-05-01", 0))

    def test_money_with_no_lead_time_starts_the_day_before(self):
        move = dict(SALE, lead_days=0)
        self.assertEqual(self.lever(move)["decide_by"], "2027-04-30")
        self.assertFalse(self.lever(move, today="2027-04-30")["too_late"])
        self.assertTrue(self.lever(move, today="2027-05-01")["too_late"])

    def test_a_cut_covers_the_bill_of_the_day_it_bites(self):
        for lead, by, after in ((30, "2027-04-01", "2027-04-02"), (0, "2027-05-01", None)):
            move = dict(CUT, lead_days=lead)
            self.assertEqual(self.lever(move)["decide_by"], by)
            lv = self.lever(move, today=by)
            self.assertFalse(lv["too_late"])
            self.assertGreater(lv["days_bought"], 0)
            if after:
                lv = self.lever(move, today=after)
                self.assertEqual((lv["too_late"], lv["days_bought"]), (True, 0))

    def test_a_cut_waits_for_its_notice_too(self):
        move = dict(CUT, notice_days=60)  # longer than its thirty days of lead
        self.assertEqual(self.lever(move)["decide_by"], "2027-03-02")
        lv = self.lever(move, today="2027-03-02")
        self.assertFalse(lv["too_late"])
        self.assertGreater(lv["days_bought"], 0)
        lv = self.lever(move, today="2027-03-03")
        self.assertEqual((lv["too_late"], lv["days_bought"]), (True, 0))

    def test_a_plan_date_past_the_short_day_says_what_the_start_day_is_for(self):
        def said(move):
            plan = one_bill()
            plan["levers"] = [move]
            return self.moves(self.page(plan)[3])

        for signed in (True, False):
            for date, shown in (("2027-06-15", "15 June 2027"), ("2027-05-01", "1 May 2027")):
                text = said(dict(SALE, signed=signed, date=date))
                self.assertIn(f"1 March 2027, to be in before 1 May 2027; the plan has it on {shown}", text)
                self.assertEqual("as planned too late" in text, not signed)
            self.assertNotIn("the plan has it", said(dict(SALE, signed=signed, date="2027-04-30")))
        self.assertIn("1 April 2027, to take effect by 1 May 2027; the plan has it from 15 June 2027",
                      said(dict(CUT, **{"from": "2027-06-15"})))
        self.assertNotIn("the plan has it", said(dict(CUT, **{"from": "2027-05-01"})))


class InTime(MovesBase):
    def test_no_money_of_the_day_itself_is_said_to_cover_it(self):
        _, _, answer, html = self.page(one_bill(), today="2027-05-01")
        self.assertEqual(answer, "home cannot pay Rent on 1 May 2027: USD 2,000 short.")
        self.assertNotIn("would cover that bill", html)
        plan = tiny_plan()  # rent is 3,000 on the first of each month
        plan["pots"][0]["floor"], plan["accounts"][0]["balance"] = "9000", "8000"  # short of what it keeps today
        _, _, _, html = self.page(plan)
        self.assertIn("What home always keeps, 15 January 2027", self.words(html))
        self.assertNotIn("would cover that bill", html)

    def test_a_cut_after_the_first_short_day_gets_no_start_day(self):
        def said(**more):
            plan = one_bill()
            plan["levers"] = [dict({k: v for k, v in CUT.items() if k != "lead_days"}, notice_days=30, **more)]
            return self.moves(self.page(plan)[3])

        for date in ("2027-06-15", "2027-05-02"):
            text = said(**{"from": date})
            self.assertIn("it would take effect after the first short day", text)
            self.assertNotIn("16 May 2027", text)
            self.assertNotIn("2 April 2027", text)
        text = said(**{"from": "2027-05-01"})  # a cut covers the bills of the day it takes effect
        self.assertIn("1 April 2027", text)
        self.assertNotIn("after the first short day", text)

    def test_a_cut_that_names_no_pot_is_judged_by_the_pot_of_its_line(self):
        plan = one_bill()
        plan["pots"].append(dict(plan["pots"][0], id="biz", name="Business"))
        plan["accounts"].append(dict(plan["accounts"][0], id="till", pot="biz", balance="100000"))
        cut = {k: v for k, v in CUT.items() if k not in ("pot", "lead_days")}
        for more in ({"notice_days": 30}, {"lead_days": 30}):
            plan["levers"] = [dict(cut, **more, **{"from": "2027-06-15"})]
            text = self.moves(self.page(plan)[3])
            self.assertIn("it would take effect after the first short day", text)
            self.assertNotIn("16 May 2027", text)

    def test_a_plain_cut_beside_another_late_move_still_draws_the_page(self):
        plain = {k: v for k, v in CUT.items() if k != "lead_days"}
        plain.update(id="late", name="Stop it later", **{"from": "2027-06-15"})
        for other in (dict({k: v for k, v in SALE.items() if k != "lead_days"}, date="2027-06-01"),  # lands too late
                      dict(CUT, **{"from": "2027-06-01"})):  # a lead time, and the plan's date is too late
            plan = one_bill()
            plan["levers"] = [other, plain]
            code, _, _, html = self.page(plan)
            self.assertEqual(code, 0)
            self.assertIn("it would take effect after the first short day", self.moves(html))


def spelled(plan, how):
    """The plan with every date in it written another way."""
    if isinstance(plan, dict):
        return {k: spelled(v, how) for k, v in plan.items()}
    if isinstance(plan, list):
        return [spelled(v, how) for v in plan]
    found = isinstance(plan, str) and re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", plan)
    return how(*found.groups()) if found else plan


def every_date():
    """A plan with a date in every place that takes one."""
    plan = tiny_plan()
    first = plan["accounts"][0]
    first.update(grade="inferred", as_of="2027-01-14")
    plan["accounts"].append(dict(first, id="card", balance="500", stops_on="2027-02-15", basis="ledger", reconciled_on="2027-01-14"))
    plan["recurring"][0].update(start="2027-01-01", end="2027-12-31", paid_through="2027-01-01")
    plan["recurring"].append(dict(plan["recurring"][0], id="app", name="App", amount="5", paid_from="card"))
    plan["obligations"] = [{"id": "tax", "pot": "home", "class": "rent", "amount": "100", "date": "2027-03-10",
                            "grade": "confirmed", "source": "made-up bill"}]
    plan["inflows"] = [{"id": "fee", "name": "Fee", "pot": "home", "amount": "200", "likelihood": "0.5",
                        "window": ["2027-02-01", "2027-03-01"], "grade": "inferred", "source": "made-up talk"}]
    plan["recent_transfers"] = [{"id": "move", "from": "current", "to": "card", "date": "2027-01-14", "amount": "1"}]
    plan["scenarios"].append({"id": "late", "name": "Late", "changes": [
        {"target": "rent", "scale": "1.1", "from": "2027-04-01"},
        {"add": {"section": "obligations", "id": "extra", "pot": "home", "class": "rent", "amount": "1", "date": "2027-05-05",
                 "grade": "confirmed", "source": "made-up bill"}}]})
    plan["levers"] = [dict(SALE, date="2027-06-15", signed=False, lead_days=None),
                      {"id": "less", "name": "Less rent", "type": "cut", "pot": "home", "target": "rent", "scale": "0.5", "from": "2027-03-01"}]
    del plan["levers"][0]["lead_days"]
    return plan


class Spellings(MovesBase):
    def test_a_lever_date_without_dashes_still_gives_a_page(self):
        for date in ("20270615", "2027-W24-2", 20270615):
            plan = one_bill()
            plan["levers"] = [{"id": "van", "name": "Sell the van", "type": "sell", "pot": "home", "amount": "5000",
                               "date": date, "signed": False}]
            code, stopped, _, html = self.page(plan)
            self.assertEqual((code, stopped), (0, None), date)
            self.assertIn("this money comes in on 15 June 2027", self.moves(html), date)
            self.assertEqual(self.lever(plan["levers"][0])["lands_after_short_if_signed"], ["2027-05-01", "2027-06-15"])

    def test_every_date_in_the_plan_reaches_the_page_as_the_same_day(self):
        def seen(plan):
            code, stopped, _, html = self.page(plan)
            self.assertEqual((code, stopped), (0, None))
            return unescape(re.sub(r"cp-[0-9a-f]{12}", "", html))

        plain = seen(every_date())
        for how in (lambda y, m, d: y + m + d,):
            other = spelled(every_date(), how)
            self.assertEqual(seen(other), plain)
            src = self.d / "other.json"
            src.write_text(json.dumps(other), encoding="utf-8")
            code, doc = run(["position", "--plan", str(src), "--today", TODAY])
            self.assertEqual(code, 0)
            self.assertEqual({a["as_of"] for a in doc["result"]["accounts"]}, {"2027-01-14"})

    def test_a_spelling_that_is_not_a_date_is_refused_by_name(self):
        plan = one_bill()
        plan["levers"] = [dict(SALE, date="15/06/2027")]
        del plan["levers"][0]["lead_days"]
        src = self.d / "bad.json"
        src.write_text(json.dumps(plan), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            code = cashplan.main(["simulate", "--plan", str(src), "--today", TODAY, "--runs", "20"])
        self.assertEqual(code, 2)
        self.assertIn("lever van.date", err.getvalue())
        code, stopped, _, _ = self.page(plan)
        self.assertEqual(code, 2)
        self.assertIn("something in the plan does not fit", stopped["error"])


if __name__ == "__main__":
    unittest.main()
