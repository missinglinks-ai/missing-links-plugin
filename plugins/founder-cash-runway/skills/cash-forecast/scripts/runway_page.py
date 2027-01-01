"""The runway page: one forecast on one page, for `cashplan.py page`. Used by cashplan.py; not run on its own.

It draws what the engine computed: the dates are those of `simulate`, and week by week it goes forward as cashplan.walk does.
The look (colours, chain, tables) is look.py's.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, Decimal

import cashplan as cp
import confidence
import look
from look import day

CSS = """
.run{margin:28px 0}.run h2{margin:0 0 6px}.run h3{margin:22px 0 4px;font:700 16px/1.3 var(--font-text)}
.run p{margin:0;font-size:15px;line-height:1.4;color:var(--ink2)}.run p b{display:block;color:var(--ink)}
.run .key{display:flex;flex-wrap:wrap;gap:4px 18px}.run .key i{display:inline-block;width:22px;height:12px;margin-right:7px;border-radius:0 4px 4px 0}
.run .one{--k:var(--c1);margin:12px 0}.run .two{--k:var(--c3)}
.run u{display:flex;gap:2px;height:14px;margin:6px 0 0;border-bottom:1px solid var(--rule);text-decoration:none}
.run i{background:var(--k);border-radius:0 4px 4px 0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.run i.may{background:color-mix(in srgb,var(--k) 38%,var(--bg))}
.run .ends{display:flex;justify-content:space-between;font-size:14px;color:var(--ink2)}
"""
# What the check noticed, in the page's own words: the engine's can hold the id of a line, and an id is free text. Every remark is in one list.
SHOWN = {"SHORT_SOON", "HIGH_SHORT_RISK", "BUFFER_BELOW_TARGET", "INFLOW_NOT_SIGNED", "DOUBLE_COUNT", "IN_TRANSIT"}  # told elsewhere on the page
NOTICED = {"UNKNOWN_ACCOUNT": "paid from an account that is not counted here",
           "THIN_BASIS": "read from under three months of records, so a one-off may be in it",
           "FX_RATE_UNDATED": "changed into the plan's currency at a rate with no day or no source",
           "IDLE_CASH": "holds more than a month of spending and earns nothing",
           "STALE_BALANCE": "its balance is of {read}; read a fresh one",
           "CARD_STOPS_BEFORE_CHARGE": "paid from {payer}, which stops on {stops}, before a charge; move it to a live card or account by then"}


class NoPage(Exception):
    """Why there is no page, in words that name nobody and quote nothing of the plan."""


def month(ym) -> str:
    return f"{dt.date.fromisoformat(ym + '-01'):%B %Y}"


def count(n, word) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def whole(x, how=ROUND_HALF_EVEN) -> str:
    """12345.6 as "12,346". A gap is rounded up and a low down, so neither ever reads better than it is."""
    return f"{Decimal(x).quantize(Decimal(1), how) + 0:,}"  # + 0: never "-0"


def ready(plan) -> None:
    """The plan as the page may show it, before anything is computed. While somebody whose account is in it has not agreed to that, no page
    is drawn. The plan's own title comes out, and so does what stands in a line in free words: what settles it is told in the engine's
    words, and nobody is quoted. What is left are the names of pots, lines, moves and cases, sums, days and the code of the currency. A
    name that shows nothing counts as none, so that the engine and the page both call that line by its id."""
    if plan.held:
        raise NoPage(f"the owner's yes is missing for {count(len(plan.held), 'account')} in the plan")
    if not re.fullmatch("[A-Z]{3}", plan.currency):
        raise NoPage("the plan has to give its currency as a code of three capital letters, such as USD")
    if plan.horizon < 1:
        raise NoPage("the plan looks no month ahead: horizon_months must be at least 1")
    plan.doc.pop("name", None)
    for r in [plan.doc, *(r for rows in plan.doc.values() if isinstance(rows, list) for r in rows if isinstance(r, dict)), *added(plan.scenarios)]:
        r.pop("settled_by", None)
        r.pop("words", None)
        if "name" in r and not (isinstance(r["name"], str) and any(c.isprintable() and c != " " for c in r["name"])):
            del r["name"]


def added(cases) -> list:
    """The lines that a case adds to the plan."""
    return [c["add"] for case in cases for c in case.get("changes", []) if isinstance(c.get("add"), dict)]


class Page:
    def __init__(self, plan, sim, findings):
        self.plan, self.sim, self.findings = plan, sim, findings
        self.end = day(plan.end)  # the day, not the month: a bill later that month is not in the count
        self.rows = {str(r["id"]): r for r in plan.accounts + plan.recurring + plan.obligations + plan.inflows + added(plan.scenarios[:1])}
        self.lines = {i: str(r.get("name", i)) for i, r in self.rows.items()}
        self.steps = list(self.walk())

    def pot(self, p) -> str:
        return str(self.plan.pots[p].get("name", p)) if p in self.plan.pots else "everything together"

    def cash(self, x, how=ROUND_HALF_EVEN) -> str:
        return f"{self.plan.currency} {whole(x, how)}".strip()

    def when(self, ym) -> str:
        return f"past {self.end}" if ym == "never" else month(ym)

    def walk(self):
        """Every dated move of the plan case: date, pot, amount, line, the pot's cash after it. Cash earns its interest at
        the end of each month, as in cashplan.walk, which finds the day a pot runs short."""
        plan, ends = self.plan, self.plan.today.replace(day=1)
        cash, _, earns, _ = cp.opening(plan)
        for d, _, pot, amt, lid, _, to in cp.events_for(cp.compile_scenario(plan, plan.scenarios[0]), plan):
            while cp.month_end(ends) < d:
                cash, ends = {p: c + c * earns[p] if c > 0 else c for p, c in cash.items()}, cp.add_months(ends, 1)
            for p, a in ((pot, amt), (to, -amt)) if to else ((pot, amt),):
                cash[p] += a
                yield d, p, a, self.lines[lid], cash[p]

    def soon(self) -> list:
        """For each pot that is short soon (SHORT_SOON): (the sentence, the bill, its day, the gap). First the bills that cannot be paid,
        then those that take a pot below what it always keeps, each from the earliest on, then each pot that holds less than that today."""
        bills, low, holds, today = [], [], cp.opening(self.plan)[0], self.plan.today
        for p in [f["id"] for f in self.findings if f["code"] == "SHORT_SOON" and f["id"] in self.plan.pots]:
            keeps = self.plan.floor(p)
            near = [(d, line, left) for d, q, a, line, left in self.steps  # a < 0: money that comes in is never the bill
                    if q == p and a < 0 and (d - today).days <= cp.SHORT_SOON_DAYS]
            least = [cp.ZERO] if holds[p] < keeps else [cp.ZERO, keeps]  # already below what it keeps: only a bill it cannot pay is worse news
            bill = next((b for x in least for b in near if b[2] < x), None)
            if bill:
                d, line, left = bill
                gap = self.cash(-left if left < 0 else keeps - left, ROUND_CEILING)
                bills.append(((left >= 0, d), (f"{self.pot(p)} cannot pay {line} on {day(d)}: {gap} short." if left < 0 else
                                  f"{self.pot(p)} drops below the {self.cash(keeps)} it always keeps, on {day(d)}, with {line}.", line, day(d), gap)))
            else:
                gap = self.cash(keeps - holds[p], ROUND_CEILING)
                low.append((f"{self.pot(p)} holds less than the {self.cash(keeps)} it always keeps: {gap} short today.",
                            f"What {self.pot(p)} always keeps", day(today), gap))
        return [says for _, says in sorted(bills, key=lambda b: b[0])] + low

    def answer(self) -> str:
        """The first bill a pot cannot pay when that is close; else the first pot to run short, with both dates."""
        for says, *_ in self.soon():
            return says
        dates = [(v["first_short_cash"]["even_odds_p50"], v["first_short_cash"]["early_p10"], p)
                 for p, v in self.sim["scenarios"][0]["pots"].items() if p != "all"]
        if not dates or not self.lines:
            return "Nothing in this plan counts yet."
        (even, early, p), (first, q) = min(dates), min((early, q) for _, early, q in dates)
        if first == "never":
            return f"{self.pot(p) if len(dates) == 1 else 'Each pot'} lasts past {self.end} in at least nine runs out of ten."
        if even == "never":
            return f"{self.pot(q)} probably lasts past {self.end}. Act by {month(first)} all the same: at least one run in ten is short by then."
        now = first <= f"{self.plan.today:%Y-%m}"
        if first < early:  # the pot that runs short first is not always the one to act for first
            return f"{self.pot(p)} runs short around {month(even)}. " + (
                f"Act now: at least one run in ten has {self.pot(q)} short this month." if now
                else f"Act by {month(first)}: at least one run in ten has {self.pot(q)} short by then.")
        return f"{self.pot(p)} runs short around {month(even)}. " + (
            "Act now." if now else "Act before then." if early == even else f"Act by {month(early)}.")

    def lede(self) -> str:
        """When the plan was read, and whether it is cash or everything that runs out (the engine's `wealth` answer)."""
        says = []
        for p, v in cp.cmd_wealth(self.plan)["by_pot_plan_case"].items():
            cash, wealth = v["cash_runs_out"], v["wealth_runs_out"]
            if p != "all" and cash != "never":
                says.append(f"{self.pot(p)}: cash runs short, " + (
                    "and selling what it owns does not carry it into another month." if wealth == cash
                    else f"but selling what it owns carries it past {self.end}." if wealth == "never"
                    else f"and with everything sold it lasts to {month(wealth)}."))
        return " ".join([f"The plan, read on {day(self.plan.today)}.", *says])

    def chain(self, conf, unsigned) -> dict:
        plan = self.plan
        total = sum(cp.opening(plan)[0].values(), Decimal(0))
        comes = [r for r in plan.recurring if r.get("direction") == "in"] + [r for r in plan.inflows if r.get("signed") is True]
        goes = [r for r in plan.recurring if r.get("direction") != "in" and not r.get("to_pot")] + plan.obligations
        links = [{"t": "Cash, as last read", "s": self.cash(total) if plan.accounts else "no balance in the plan"},
                 {"t": "Money coming in", "s": (count(len(comes), "line") if comes else "nothing sure in the plan") + (
                     f"; {self.cash(sum(Decimal(u['amount']) for u in unsigned))} not signed, so not counted" if unsigned else "")},
                 {"t": "Money going out", "s": count(len(goes), "bill") + f", {'on its' if len(goes) == 1 else 'each on its'} own date" if goes else "no bill in the plan"}]
        for _, bill, by, gap in self.soon():
            links.append({"t": f"{bill}, {by}", "s": f"missing: {gap}", "missing": True})
            # bills go first on a day: money is in time only before that day, and on the day itself nothing new is
            return {"links": links} | ({} if by == day(plan.today) else {"say": f"{gap} more before {by} would cover that bill."})
        top = conf["moves_answer_most"]
        if not top:
            return {"links": links}
        links.append({"t": top["name"], "s": "missing: a firm figure here settles the most", "missing": True})
        paper, _, why = plain(top["settles_it"]).partition(": ")
        return {"links": links, "say": f"{paper[:1].upper()}{paper[1:]} would settle it" + (f": {why}." if why else ".")}

    def lasts(self) -> str:
        """How long each pot lasts in every scenario: a solid bar to the early month, a pale one to the even-odds month. Only a pot that
        lasts past the end fills its line."""
        span, out = cp.months_apart(f"{self.plan.today:%Y-%m}", f"{self.plan.end:%Y-%m}"), ""
        far = lambda ym: 100 if ym == "never" else min(97, round(100 * cp.months_apart(f"{self.plan.today:%Y-%m}", ym) / span, 1))  # noqa: E731
        fine = []
        for n, p in enumerate(self.plan.pots):
            cases = [(s["name"], s["pots"][p]["first_short_cash"]) for s in self.sim["scenarios"]]
            if all(v["early_p10"] == "never" for _, v in cases):
                fine.append(self.pot(p))
                continue
            out += f"<h3>{look.esc(self.pot(p))}</h3>"
            for name, v in cases:
                early, even = v["early_p10"], v["even_odds_p50"]
                say = (f"lasts past {self.end}" if early == "never" else f"act by {month(early)}, " + (
                    f"probably lasts past {self.end}" if even == "never" else f"short around {month(even)}"))
                bars = f'<i style="width:{far(early)}%"></i>' + (
                    f'<i class="may" style="width:{round(far(even) - far(early), 1)}%"></i>' if far(even) > far(early) else "")
                out += (f'<div class="one{" two" if n % 2 else ""}"><p><b>{look.esc(name)}</b>{look.esc(say)}</p>'
                        f'<u aria-hidden="true">{bars}</u></div>')
        if out:
            out = ('<p class="key" style="--k:var(--ink2)"><span><i></i>nine runs in ten are still fine</span>'
                   '<span><i class="may"></i>up to even odds of being short</span></p>' + out
                   + f'<div class="ends"><span>{self.plan.today:%B %Y}</span><span>{self.plan.end:%B %Y}</span></div>')
        if fine:
            out += f"<p>{look.esc(' and '.join(fine))}: in every case at least nine runs in ten are still fine on {self.end}.</p>"
        return f'<section class="run"><h2>How long it lasts</h2>{out}</section>' if out else ""

    def levers(self) -> list:
        rows, plan = [], self.plan
        first = cp.walk(plan, cp.events_for(cp.compile_scenario(plan, plan.scenarios[0]), plan))["first_cash"]  # the day each pot is short
        for v in self.sim["levers_ranked"]:
            after = v["first_short_after"]  # a move can also be what makes a pot run short, such as a sale that ends an income
            buys = (f"nothing: {self.pot(v['pot'])} " + ("does not run short" if after == "never" else f"runs short in {month(after)} because of it")
                    if v["days_bought"] is None
                    else f"lasts past {self.end}" if v["beyond_horizon"] else f"{v['days_bought']} days")
            if v["first_short_sooner_on"]:  # never a number of days below zero; within one month, the day
                buys = f"{self.pot(v['pot'])} runs short sooner, " + (f"in {month(after)}" if after < v["first_short_before"] else f"on {day(v['first_short_sooner_on'])}")
            if v["signed"] is False:
                buys, hypo, signed_short = "0 days until signed", v["days_bought_if_signed"], v["first_short_if_signed"]
                if v["first_short_before"] == "never" and signed_short != "never":  # signing is what would make it run short
                    buys += f"; once signed, {self.pot(v['pot'])} runs short in {month(signed_short)} because of it"
                elif hypo:
                    buys += (f"; lasts past {self.end} once it is" if signed_short == "never" else f"; {hypo} days once it is") if hypo > 0 else f"; once signed, {self.pot(v['pot'])} runs short sooner, in {month(signed_short)}"
                elif v["lands_after_short_if_signed"]:
                    short, lands = v["lands_after_short_if_signed"]
                    buys += f"; {'as planned ' if v['plan_date_too_late'] else ''}too late for the first short day: {self.pot(v['pot'])} runs short on {day(short)}, and this money comes in on {day(lands)}"
            move = next((m for m in self.plan.levers if str(m.get("id")) == str(v["lever"])), {})
            line = self.rows.get(str(move.get("target")), {})
            bill_day = first.get(line.get("pot", v["pot"]))  # of the pot the cut's line is in: a cut need not name a pot
            days = [d for d in (v["act_by"], v["decide_by"]) if d]  # the day it was planned for, and the last one on which it still comes in time
            by = "too late: it needed deciding by " + day(v["decide_by"]) if v["too_late"] else day(min(days)) if days else ""
            if v["plan_date_too_late"]:  # the start day is no use on the plan's own date, so say what it is for
                short, planned = map(day, v["plan_date_too_late"])
                by += (f", to take effect by {short}; the plan has it from {planned}" if v["signed"] is None
                       else f", to be in before {short}; the plan has it on {planned}")
            elif v["signed"] is None and not v["too_late"] and bill_day and v["effective_from"] > bill_day.isoformat():
                by = "it would take effect after the first short day"  # its day would read as in time
            moved = v["other_pots_moved"].items()  # "never" sorts after every month
            more = [f"{self.pot(q)} then lasts {'past ' + self.end if b == 'never' else 'to ' + month(b)}" for q, (a, b) in moved if a < b]
            buys = "; ".join(more if more and v["days_bought"] is None and after == "never" else [buys, *more])
            sooner = v["other_pots_sooner"]  # by the day: two days in one month are one month
            costs = [f"{self.pot(q)} then runs short " + (f"in {month(b)}" if b < a else f"sooner, on {day(sooner[q])}") for q, (a, b) in moved if q in sooner]
            sooner = v["other_pots_sooner_if_signed"]
            costs += [f"once signed, {self.pot(q)} then runs short " + (f"in {month(b)}" if b < a else f"sooner, on {day(sooner[q])}")
                      for q, (a, b) in v["other_pots_moved_if_signed"].items() if q in sooner]
            left = Decimal(str(move.get("scale", 0)))
            if line.get("to_pot") is not None and left < 1:  # what one pot no longer sends, the other one no longer gets
                pct = round(100 * (1 - left))  # a rounded 0 or 100 would say nothing changes, or that nothing is left
                less = "nothing more" if not left else "less than 1% less" if pct == 0 else "more than 99% less" if pct == 100 else f"{pct}% less"
                costs.insert(0, f"{self.pot(line['to_pot'])} gets {less} from {self.lines[str(line['id'])]}")
            for key, says in (("income_lost_lines", "ends"), ("income_lost_lines_if_signed", "once signed, ends")):
                costs += [f"{says} {self.lines.get(str(x), 'a line that is not in the plan')}" for x in v[key]]
            rows.append([v["name"], buys, by, "; ".join(costs) or "nothing in another pot"])
        return rows

    def noticed(self, pos, more, listed) -> list:
        """One line for each thing the check noticed that no other part of the page tells. listed: what "What would make this real" has."""
        says = [bill for bill, *_ in self.soon()[1:]]
        for a in pos["transfer_adjustments"]:
            sent = Decimal(a["effect"]) < 0
            says.append(f"{self.lines[str(a['account'])]}: {self.cash(abs(Decimal(a['effect'])))} {'taken off' if sent else 'added'}. It went "
                        f"{'to' if sent else 'in from'} another account of yours after this balance was read{', and would count twice' if sent else ''}.")
        for f in self.findings + more:
            if f["code"] not in SHOWN and not (f["code"] == "STALE_BALANCE" and f["id"] in listed):
                row = self.rows[f["id"]]
                payer = str(row.get("paid_from"))
                read, stops = (day(cp.day(d, "day") if d else self.plan.today) for d in (row.get("as_of"), self.rows.get(payer, {}).get("stops_on")))
                says.append(f"{self.lines[f['id']]}: " + NOTICED[f["code"]].format(read=read, stops=stops, payer=self.lines.get(payer)) + ".")
        return says

    def weeks(self, p, n=13) -> list:
        """Week by week: the largest payment, all money out and in, and the lowest the pot gets, before a move or after it (bills first on the same day)."""
        start, by_week = self.plan.today, {}
        for d, pot, amt, line, left in self.steps:
            if pot == p and (d - start).days < 7 * n:
                by_week.setdefault((d - start).days // 7, []).append((amt, line, left))
        rows = []
        for w, moves in sorted(by_week.items()):
            most = min(moves, key=lambda m: m[0])
            out, come = -sum(a for a, _, _ in moves if a < 0), sum(a for a, _, _ in moves if a > 0)
            rows.append([day(start + dt.timedelta(days=7 * w)), f"{most[1]}, {whole(-most[0])}" if out else "none", whole(out), whole(come),
                         whole(min(left - max(a, Decimal(0)) for a, _, left in moves), ROUND_FLOOR)])
        return rows


def plain(says) -> str:
    """The engine's words as the person would say them: "+/-8%", "likelihood 0.5", "stale: 11 days old, limit 7", 2027-01-04."""
    says = re.sub(r"likelihood (\d(?:\.\d+)?)", lambda m: f"{round(100 * float(m[1]))}% likely as it stands", says)
    says = re.sub(r"stale: (\d+) days old, limit (\d+)", r"read \1 days ago (the limit is \2)", says)
    says = re.sub(r"\b\d{4}-\d\d-\d\d\b", as_said, says)
    return says.replace("+/-", "give or take ").replace("the user's own", "your own")


def as_said(found) -> str:
    """A date in the engine's words as people say it. A number that only looks like one, in somebody's own words, stays as it is."""
    try:
        return day(found[0])
    except ValueError:
        return found[0]


def moves(row, page) -> str:
    if row.get("effect") == "coverage" or row.get("days_moved") is None:
        return ""
    if not row["days_moved"]:
        return "It does not move the month a pot runs short."
    low, high = sorted((row["runs_out_at_low"], row["runs_out_at_high"]))
    return f"Until then the month could be anything from {page.when(low)} to {page.when(high)}."


def draw(plan, sim, findings, run_id, tokens=None) -> str:
    """The page. sim is a finished `simulate` result, confidence and sharpen list included; tokens names their colours file."""
    pg = Page(plan, sim, findings)
    unsigned = sim["scenarios"][0]["upside_if_signed"]
    near = [step for step in pg.steps if (step[0] - plan.today).days < 91]
    pays = {p for _, p, a, *_ in near if a < 0}
    spot = min(((x, d, f"{when} {line}", p) for d, p, a, line, left in near if p in pays
                for x, when in ((left, "after"), (left - a, "before"))), default=None)
    more, first = [], sim["sharpen"][:5]
    pos = cp.cmd_position(plan, more)
    tiles = [{"k": "Cash in the bank", "v": pg.cash(pos["cash_total"]), "d": "in " + count(sum(a["kind"] == "cash" for a in pos["accounts"]), "account")}]
    if pos["buffer_months_cumulative"]["longer"] is not None:
        tiles.append({"k": "Months of spending it covers", "v": pos["buffer_months_cumulative"]["longer"],
                      "d": f"{'your' if 'buffer_months' in plan.doc else 'the usual'} target is {pos['buffer_target_months']}"})
    if spot:
        tiles.append({"k": "Lowest pot that pays bills, 13 weeks", "v": pg.cash(spot[0], ROUND_FLOOR), "d": f"{pg.pot(spot[3])}, {day(spot[1])}, {spot[2]}"})
    sections = []
    if sim["levers_ranked"]:
        sections.append({"t": "What buys time", "p": "The largest first. You make the move; this page only prices it.",
                         "table": {"head": ["Move", "Buys", "Start by", "Costs"], "rows": pg.levers()}})
    if unsigned:
        sections.append({"t": "Not counted: nobody has signed", "list": [
            f"{pg.lines[u['line']]}: {pg.cash(u['amount'])} for {pg.pot(u['pot'])}, between {day(u['window'][0])} "
            f"and {day(u['window'][1])}, if it is signed." for u in unsigned]})
    for p, earns in cp.opening(plan)[2].items():
        rows = pg.weeks(p)
        if rows:
            sections.append({"t": f"Next 13 weeks: {pg.pot(p)}",
                             "p": f"In {plan.currency}, from the dated bills in the plan. Lowest is the least it holds right before or after one of them. A week in which "
                                  "nothing is paid or comes in is left out." + (
                                 " Interest is added at the end of each month: it is in the lowest, not under In." if earns else ""),
                             "table": {"head": ["Week from", "Largest payment", "Out", "In", "Lowest"], "rows": rows}})
    also = pg.noticed(pos, more, {r["id"] for r in first})
    if also:
        sections.append({"t": "Also noticed", "list": also})
    conf, rest = sim["confidence"], len(sim["sharpen"]) - len(first)
    oldest = conf["oldest_reading_days"]
    page = look.page({
        "tool": "Cash Runway", "meta": day(plan.today), "title": pg.answer(), "lede": pg.lede(),
        "chain": pg.chain(conf, unsigned), "tiles": tiles, "sections": sections,
        "sure": {"level": conf["level"], "why": f"{conf['reason']}. " + (f"The oldest balance is {count(oldest, 'day')} old." if oldest else
                 "Every balance was read that day." if plan.accounts else "No balance is in the plan yet.")
                 + (f" {rest + 5} points are not firm yet; the five that matter most are below." if rest else "")},
        "real": [{"what": f"{r['name']}: {plain(r['why'])}", "paper": f"Settled by {plain(r['settles_it'])}.",
                  "how": "" if n else f"To hand it over, {r['hand_over']}.", "moves": moves(r, pg)}
                 for n, r in enumerate(first)],
        "note": (f"Figures from engine run {run_id} (seed {sim['seed']}, {sim['runs']:,} runs), plan read {day(plan.today)}. The odds follow "
                 "from the ranges in the plan and have not been scored against a past forecast. This is a model of your own records, "
                 "not financial, investment or tax advice.")}, tokens)
    # look.py draws words and numbers. The one drawing of our own goes in right under the chain, its styles after look.py's.
    top, end, rest = page.partition("</figure>")
    return top.replace("</style>", CSS + "</style>") + end + pg.lasts() + rest


def run(args) -> int:
    """`cashplan.py page`: puts the page beside the plan and prints its number, or one sentence on the error line that says why there is none. Others may read along,
    so the sentence names no line and nobody: it counts those who have not agreed, and leaves it to `check` to name what is wrong in the plan."""
    why = "the plan cannot be opened"
    try:
        look.place(args.plan, args.agreed)  # first: where no page can be made, nobody has to mend a plan for one
        why = "the file with the colours cannot be read"
        look.tokens(args.tokens)  # what is wrong with their colours is no fault of the plan
        why = "something in the plan does not fit. `check` names it, and `simulate` does when `check` finds nothing"
        if args.runs < 1:
            raise NoPage("--runs must be at least 1")
        plan = cp.Plan(cp.read_json(args.plan), cp.day(args.today, "--today"))
        plan.path = args.plan
        findings = cp.check(plan)
        if cp.refusals(findings):
            raise ValueError
        ready(plan)
        sim = confidence.attach(plan, cp.cmd_simulate(plan, findings, args.runs, args.seed))
        why = "the forecast is there, but it could not be drawn: `simulate` gives it without a page"
        look.show(draw(plan, sim, findings, cp.new_run_id("page", cp.sha256_files([args.plan]), args)[0], args.tokens), args.plan, args.agreed)
        return 0
    except (NoPage, look.BadInput) as exc:
        why = str(exc)
    except Exception:  # whatever it was, its own words stay out: they can name a line, and whose it is
        pass
    print(json.dumps({"engine": "cashplan", "error": f"no page is drawn: {why}"}), file=sys.stderr)
    return 2
