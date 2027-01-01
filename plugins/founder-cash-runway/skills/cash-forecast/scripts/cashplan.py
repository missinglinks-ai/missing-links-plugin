#!/usr/bin/env python3
"""cashplan: one small engine for cash position, forecast, runway and burn against plan.

Subcommands: check, position, project, simulate, page, wealth, sharpen, status, record,
baseline, actuals, variance (the last three in burn.py; the page in runway_page.py; confidence
and the register in confidence.py).
Standard library only. Money is Decimal. Dates are ISO. Output is JSON on stdout; add
--table for a readable table on stderr. Exit codes: 0 ok, 2 bad input, 3 refused by a check.
`page --agreed` puts an HTML page beside the plan, as a new file, and prints its number, or 2 and one sentence on stderr (always on Windows).
No network, no credentials; the only other files written are those named by --out and --register.
`intake` also files the document it is given, and writes the reading into the plan.
The plan file format is documented in skills/cash-plan-setup/references/plan-schema.md.
"""
from __future__ import annotations

import argparse, copy, errno, hashlib, json, os, random, re, sys  # noqa: E401
import datetime as dt
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

# burn.py and confidence.py import "cashplan"; make that the module already running, so they
# share one BadInput class and bad input exits 2, never with a traceback.
sys.modules.setdefault("cashplan", sys.modules[__name__])
# python -I (isolated mode) leaves the script's own folder off the path; the engine finds it itself.
_HERE = str(Path(__file__).resolve().parent)
sys.dont_write_bytecode = True  # never leave compiled files in the plugin folder, even under python -I
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

SCHEMA = "cash-plan/1"
VERSION = "0.1.16"
CENT = Decimal("0.01")
ZERO = Decimal(0)
SEED = 20270101
RUNS = 2000
GRADES = ("confirmed", "inferred", "open")
# Sources, in order of trust: live reading, statement or screenshot, accounting ledger (as of its
# last reconciliation), a figure the user states from memory, the engine's own estimate.
BASES = ("live", "statement", "ledger", "user-stated", "estimate")
TIERS = ("day", "week", "longer")
EVERY_MONTHS = {"month": 1, "quarter": 3, "year": 12}
WITHIN = (6, 12, 24, 36)
SHORT_SOON_DAYS = 45  # a pot short within this many days is a survival matter: it leads the answer
ACCOUNT_REFUSALS = {"DUPLICATE_ID", "UNKNOWN_POT", "RESERVED_POT", "FUTURE_AS_OF", "MISSING_SOURCE",
                    "BAD_GRADE", "FX_RATE_MISSING", "SIGN_CONVENTION", "BAD_BASIS", "BAD_CONSENT"}
# A rate note counts only as a real day plus a source: "2027-01-15 (name of the rate table)".
RATE_DAY_LEN = 10
MAX_DAYS = 3650  # the most days any lead, notice or shift may be (ten years)
MIN_SOURCE_CHARS = 2  # a rate source is a name (ECB, a bank, a site), not a placeholder
NO_SOURCE_WORDS = {"source", "unknown", "none", "na", "tbd", "n", "a", "unsure", "unspecified", "not", "given",
                   "no", "x", "xx", "xxx", "todo", "the", "rate", "from", "of", "some", "somewhere"}


def day_count(raw, where: str, negative_ok: bool = False) -> int:
    """A user-supplied count of days as a whole number, checked on the raw value: a fraction, junk, a negative
    (unless allowed) or anything beyond MAX_DAYS (3650, ten years) is refused as bad input."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise BadInput(f"{where}: must be a whole number of days")
    try:
        num = Decimal(str(raw).strip())
    except InvalidOperation:
        raise BadInput(f"{where}: must be a whole number of days") from None
    if not num.is_finite() or num != num.to_integral_value():
        raise BadInput(f"{where}: must be a whole number of days")
    if num < 0 and not negative_ok:
        raise BadInput(f"{where}: must not be negative")
    if not -MAX_DAYS <= num <= MAX_DAYS:  # compared, not abs(): Decimal arithmetic overflows on "1e1000000"
        raise BadInput(f"{where}: must be at most {MAX_DAYS} days (ten years)")
    return int(num)


def lead_days_of(lv) -> int:
    """lead_days as a whole number of days (0 to MAX_DAYS)."""
    return day_count(lv["lead_days"], f"lever {lv['id']}.lead_days")


def add_days(d, n, where: str):
    """d plus n days; a date past the calendar is bad input, never an OverflowError."""
    try:
        return d + dt.timedelta(days=n)
    except (OverflowError, ValueError):
        raise BadInput(f"{where}: the date falls outside the calendar") from None


class BadInput(Exception):
    """Exit 2: the input cannot be read."""


class Refused(Exception):
    """Exit 3: a check refused the input."""

    def __init__(self, findings):
        super().__init__("refused")
        self.findings = findings


# ---------------------------------------------------------------- small helpers
def norm_name(value) -> str:
    """Compare names without caring about case, spacing or punctuation. No fuzzy matching, no suffix rules.
    Punctuation is deleted, never turned into a space, so "A.B.C." and "ABC" are the same name."""
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return " ".join("".join(c for c in text if c.isalnum() or c.isspace()).split())


def money(value, where: str) -> Decimal:
    try:
        out = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise BadInput(f"{where}: not a number: {value!r}") from None
    if not out.is_finite():
        raise BadInput(f"{where}: not a finite number")
    if out.copy_abs() >= 10 ** 15:  # copy_abs, because abs() rounds, and stumbles over 1e1000000
        raise BadInput(f"{where}: a thousand million million or more, which looks like a slip of the keys: {value!r}")
    return out


def day(value, where: str) -> dt.date:
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        raise BadInput(f"{where}: not an ISO date: {value!r}") from None


def iso(raw):
    """A date in any spelling day() reads (20270615, 2027-W24-2) as 2027-06-15. What it cannot read stays as written,
    and is refused by name where it is used."""
    try:
        return day(raw, "date").isoformat()
    except BadInput:
        return raw


def iso_dates(doc) -> None:
    """Every date of a plan as YYYY-MM-DD, in place, so that no later step, the page among them, meets another spelling.
    Named place by place: "from" in a lever or a scenario change is a day, in a transfer it is an account."""
    rows = lambda key: [r for r in doc.get(key, []) if isinstance(r, dict)]  # noqa: E731
    changes = [c for s in rows("scenarios") for c in s.get("changes", []) if isinstance(c, dict)]
    lines = [r for key in ("obligations", "recurring", "inflows") for r in rows(key)]
    lines += [c["add"] for c in changes if isinstance(c.get("add"), dict)]
    for found, keys in ((rows("accounts"), ("as_of", "reconciled_on", "stops_on")), (lines, ("date", "start", "end", "paid_through")),
                        (rows("levers"), ("date", "from")), (changes, ("from",)), (rows("recent_transfers"), ("date",))):
        for row in found:
            row.update({k: iso(row[k]) for k in keys if row.get(k) is not None})
    for row in lines:
        if isinstance(row.get("window"), list):
            row["window"] = [iso(x) for x in row["window"]]


def rate_note_ok(note, as_of) -> bool:
    """True only when a text fx_as_of starts with a real ISO day equal to the balance's as-of day and carries a
    source after it. "unknown", junk, a different day or a bare date is not enough."""
    if not isinstance(note, str) or not isinstance(as_of, str):
        return False
    try:
        same_day = dt.date.fromisoformat(note[:RATE_DAY_LEN]) == dt.date.fromisoformat(as_of)
    except ValueError:
        return False
    rest = note[RATE_DAY_LEN:]
    if not same_day or (rest and rest[0].isdigit()):
        return False
    # words are runs of letters or digits; punctuation only ever separates them, never joins them
    words = re.findall(r"[^\W_]+", rest.lower())
    # digits never name a source and never disguise a placeholder ("source00"): only a word's letters are judged
    letters = ["".join(c for c in w if c.isalpha()) for w in words]
    return sum(len(w) for w in letters if w not in NO_SOURCE_WORDS) >= MIN_SOURCE_CHARS


def add_months(d: dt.date, n: int) -> dt.date:
    try:
        return _add_months(d, n)
    except (OverflowError, ValueError):
        raise BadInput("the date falls outside the calendar") from None


def _add_months(d: dt.date, n: int) -> dt.date:
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    last = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m, min(d.day, last))


def month_end(d: dt.date) -> dt.date:
    return add_months(d.replace(day=1), 1) - dt.timedelta(days=1)


def ym(d) -> str:
    return d.strftime("%Y-%m") if d else "never"


def months_apart(a: str, b: str):
    """Whole months from a to b (YYYY-MM); None when either is 'never'."""
    if "never" in (a, b):
        return None
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def cents(x: Decimal) -> str:
    return str(x.quantize(CENT))


def finding(code, ident, fix, refusal):
    return {"code": code, "id": ident, "fix": fix, "refusal": refusal}


def sha256_files(paths) -> str:
    h = hashlib.sha256()
    for p in sorted(str(x) for x in paths if x):
        h.update(Path(p).name.encode() + b"\0" + Path(p).read_bytes() + b"\0")
    return h.hexdigest()


def read_json(path, held=None) -> dict:
    """`held` takes a second handle on the file. Until that is closed, no other file can get this one's number on the disk."""
    try:
        with Path(path).open("rb") as fh:
            if held is not None:
                held.append(os.dup(fh.fileno()))
            doc = json.loads(fh.read(), parse_float=Decimal)
    except (OSError, ValueError) as exc:
        raise BadInput(f"{path}: cannot read JSON: {exc}") from None
    if not isinstance(doc, dict):
        raise BadInput(f"{path}: top level must be an object")
    return doc


# ---------------------------------------------------------------- the plan
class Plan:
    """A validated view of a cash-plan/1 document."""

    def __init__(self, doc: dict, today: dt.date):
        if doc.get("schema") != SCHEMA:
            raise BadInput(f"plan schema must be {SCHEMA!r}")
        iso_dates(doc)
        self.doc = doc
        self.today = today
        self.currency = str(doc.get("currency", ""))
        self.horizon = int(doc.get("horizon_months", 36))
        self.end = add_months(today, self.horizon)
        self.stale_days = int(doc.get("stale_days", 7))
        self.buffer_target = money(doc.get("buffer_months", 6), "buffer_months")
        self.classes = set(doc.get("classes", []))
        self.pots = {str(p["id"]): p for p in doc.get("pots", [])}
        # own_entities: plain names, or {"name": ..., "aliases": [...]} to list known trading names.
        names = []
        for e in doc.get("own_entities", []):
            if isinstance(e, dict):
                names += [e.get("name"), *e.get("aliases", [])]
            else:
                names.append(e)
        self.own = {str(n) for n in names if n} | set(self.pots)
        accounts = list(doc.get("accounts", []))
        # Money that belongs to another person (a spouse, a parent) counts only once they say yes.
        self.held = [a for a in accounts if a.get("consent") == "pending"]
        self.accounts = [a for a in accounts if a.get("consent") != "pending"]
        self.own |= {str(a.get("id")) for a in accounts}
        self._own_norm = {norm_name(n) for n in self.own} - {""}
        self.obligations = list(doc.get("obligations", []))
        self.recurring = list(doc.get("recurring", []))
        self.inflows = list(doc.get("inflows", []))
        self.levers = list(doc.get("levers", []))
        self.scenarios = list(doc.get("scenarios", [])) or [{"id": "base", "name": "Base", "changes": []}]
        self.transfers = list(doc.get("recent_transfers", []))
        self.default_spread = money(doc.get("default_spread", 0), "default_spread")

    def is_own(self, name) -> bool:
        """True when a payer or counterparty is one of the user's own entities, accounts or pots (held for review,
        never rewritten or deleted)."""
        return norm_name(name) in self._own_norm

    def limit(self, acc) -> int:
        """Staleness limit in days: the account's own, else the plan's limit for its kind."""
        if acc.get("stale_days") is not None:
            return int(acc["stale_days"])
        return int(self.doc.get("stale_days_by_kind", {}).get(acc.get("kind", "cash"), self.stale_days))

    def floor(self, pot: str) -> Decimal:
        if pot == "all":
            return sum((self.floor(p) for p in self.pots), ZERO)
        return money(self.pots[pot].get("floor", 0), f"pots.{pot}.floor")

    def fx(self, acc) -> Decimal:
        if str(acc.get("currency", self.currency)) == self.currency:
            return Decimal(1)
        return money(acc["fx_to_plan"], f"accounts.{acc.get('id')}.fx_to_plan")

    def value(self, acc):
        if acc.get("balance") is None:
            return None
        return money(acc["balance"], f"accounts.{acc.get('id')}.balance") * self.fx(acc)


def check(plan: Plan) -> list:
    """All findings. Refusals block forecasts; warnings are reported and carried."""
    out, seen, today = [], set(), plan.today

    def ident(row, section):
        rid = str(row.get("id", ""))
        if not rid or rid in seen:
            out.append(finding("DUPLICATE_ID", f"{section}:{rid}", "give every row a unique id", True))
        seen.add(rid)
        return rid

    def provenance(row, rid):
        if not row.get("source"):
            out.append(finding("MISSING_SOURCE", rid, "name the record this figure was read from", True))
        if row.get("grade") not in GRADES:
            out.append(finding("BAD_GRADE", rid, "grade must be confirmed, inferred or open", True))

    def pot_known(pot, rid):
        if pot not in plan.pots:
            out.append(finding("UNKNOWN_POT", rid, f"pot {pot!r} is not in pots", True))

    if not plan.pots:
        out.append(finding("UNKNOWN_POT", "pots", "declare at least one pot", True))
    if "all" in plan.pots:
        out.append(finding("RESERVED_POT", "all", "the answers use the word all for every pot together: give this pot another id", True))
    for acc in plan.held:
        out.append(finding("NEEDS_CONSENT", str(acc.get("id")),
                           "this money belongs to another person: it is left out of every total and forecast "
                           "until they agree it can be used (then set consent to given)", False))
    for acc in plan.accounts:
        if acc.get("consent") not in (None, "given"):
            out.append(finding("BAD_CONSENT", str(acc.get("id")), "consent is pending or given", True))
    for acc in plan.accounts:
        rid = ident(acc, "accounts")
        provenance(acc, rid)
        pot_known(acc.get("pot"), rid)
        if acc.get("kind", "cash") not in ("cash", "wealth"):
            out.append(finding("BAD_KIND", rid, "kind must be cash or wealth", True))
        if acc.get("kind", "cash") == "cash" and acc.get("tier", "day") not in TIERS:
            out.append(finding("BAD_TIER", rid, "tier must be day, week or longer", True))
        if str(acc.get("currency", plan.currency)) != plan.currency and acc.get("fx_to_plan") is None:
            out.append(finding("FX_RATE_MISSING", rid, "add fx_to_plan with its date and source", True))
        elif str(acc.get("currency", plan.currency)) != plan.currency and not rate_note_ok(acc.get("fx_as_of"), acc.get("as_of")):
            out.append(finding("FX_RATE_UNDATED", rid,
                               "add fx_as_of: the day (the same day as the balance's as_of) and the source of the rate, "
                               "for example \"2027-01-15 (name of the rate table)\"", False))
        basis = acc.get("basis")
        if basis is not None and basis not in BASES:
            out.append(finding("BAD_BASIS", rid, "basis is live, statement, ledger, user-stated or estimate", True))
        elif basis in ("user-stated", "estimate") and acc.get("grade") == "confirmed":
            out.append(finding("BAD_BASIS", rid, "only a document or a live reading makes a balance confirmed", True))
        elif basis == "ledger" and (not acc.get("reconciled_on") or acc.get("as_of") != acc.get("reconciled_on")):
            out.append(finding("BAD_BASIS", rid, "a ledger balance is as of its last-reconciled date: "
                               "set reconciled_on and use it as as_of", True))
        if acc.get("balance") is None:
            out.append(finding("UNKNOWN_BALANCE", rid,
                               "get a dated balance for this account before forecasting", True))
            continue
        as_of = day(acc.get("as_of"), f"accounts.{rid}.as_of")
        if as_of > today:
            out.append(finding("FUTURE_AS_OF", rid, "an as-of date cannot be after the date of read", True))
        elif (today - as_of).days > plan.limit(acc):
            out.append(finding("STALE_BALANCE", rid,
                               f"balance is {(today - as_of).days} days old; read a fresh one", False))
    for row in plan.obligations + plan.recurring:
        rid = ident(row, "lines")
        provenance(row, rid)
        pot_known(row.get("pot"), rid)
        if row.get("to_pot") is not None:
            pot_known(row.get("to_pot"), rid)
        elif row.get("class") not in plan.classes:
            out.append(finding("UNMAPPED_LINE", rid, "give the line a class from the classes list", True))
        if money(row.get("amount"), f"{rid}.amount") < 0 or money(row.get("cap", 0), f"{rid}.cap") < 0:
            out.append(finding("SIGN_CONVENTION", rid, "amounts are positive; the section says the direction", True))
    for row in plan.obligations:
        rid = str(row.get("id"))
        if "paid" in row and not isinstance(row["paid"], bool):
            out.append(finding("BAD_PAID", rid, "paid is true or false (a JSON boolean), nothing else", True))
        if row.get("paid") is not True and day(row.get("date"), f"{rid}.date") < today:
            out.append(finding("PAST_DUE_DATED", rid,
                               "mark it paid, or move it to the date it will really be paid", True))
    for row in plan.recurring:
        rid = str(row.get("id"))
        if row.get("direction", "out") not in ("in", "out") or (row.get("direction") == "in" and row.get("to_pot")):
            out.append(finding("BAD_DIRECTION", rid, "direction is in or out; an own move has no direction", True))
        if row.get("every") not in (*EVERY_MONTHS, "week"):
            out.append(finding("BAD_EVERY", rid, "every must be week, month, quarter or year", True))
        if int(row.get("basis_months", 3)) < 3:
            out.append(finding("THIN_BASIS", rid,
                               "a recurring amount read from under three months may carry one-off items", False))
    payers = {str(a.get("id")): a for a in plan.accounts}
    for row in plan.recurring:
        rid, src = str(row.get("id")), row.get("paid_from")
        if src is None:
            continue
        acc = payers.get(str(src))
        if acc is None:
            out.append(finding("UNKNOWN_ACCOUNT", rid, f"paid_from {src!r} is not in accounts", False))
            continue
        if not acc.get("stops_on") or row.get("every") not in (*EVERY_MONTHS, "week"):
            continue
        stops = day(acc["stops_on"], f"accounts.{src}.stops_on")
        late = [d for d in occurrences(row, plan) if d > stops]
        if late:
            out.append(finding("CARD_STOPS_BEFORE_CHARGE", rid,
                               f"paid from {src}, which stops on {stops.isoformat()}; the charge on "
                               f"{late[0].isoformat()} would fail: move it to a live card or account before then",
                               False))
    for row in plan.inflows:
        rid = ident(row, "inflows")
        provenance(row, rid)
        pot_known(row.get("pot"), rid)
        if money(row.get("amount"), f"{rid}.amount") < 0:
            out.append(finding("SIGN_CONVENTION", rid, "amounts are positive", True))
        p = money(row.get("likelihood", 1), f"{rid}.likelihood")
        if not ZERO <= p <= 1:
            out.append(finding("BAD_LIKELIHOOD", rid, "likelihood is between 0 and 1", True))
        if "signed" in row and not isinstance(row["signed"], bool):
            out.append(finding("BAD_SIGNED", rid, "signed is true or false (a JSON boolean): only true counts", True))
        if p > ZERO and row.get("signed") is not True:
            out.append(finding("INFLOW_NOT_SIGNED", rid,
                               "an inflow counts in the forecast only from a signed, binding document: it carries "
                               "weight 0 now and is listed under upside_if_signed with the likelihood given; set "
                               "signed true with the document as source once it is signed", False))
        start, end = (day(x, f"{rid}.window") for x in row.get("window", [None, None]))
        if end < start:
            out.append(finding("BAD_WINDOW", rid, "window end is before its start", True))
        elif end < today:
            out.append(finding("PAST_DUE_INFLOW", rid,
                               "the window has passed: record it as received or move the window", True))
        if plan.is_own(row.get("counterparty")):
            out.append(finding("INTERNAL_AS_INFLOW", rid,
                               "a move between your own accounts or companies is not income; model it as to_pot", True))
    for lv in plan.levers:
        if "signed" in lv and not isinstance(lv["signed"], bool):
            out.append(finding("BAD_SIGNED", f"lever:{lv.get('id')}",
                               "signed is true or false (a JSON boolean): only true counts", True))
    ids = {str(r.get("id")) for r in plan.obligations + plan.recurring + plan.inflows}
    for sc in plan.scenarios:
        for ch in sc.get("changes", []):
            add = ch.get("add")
            if isinstance(add, dict) and "signed" in add and not isinstance(add["signed"], bool):
                out.append(finding("BAD_SIGNED", f"{sc.get('id')}:{add.get('id')}",
                                   "signed is true or false (a JSON boolean): only true counts", True))
            if "add" not in ch and str(ch.get("target")) not in ids:
                out.append(finding("UNKNOWN_TARGET", f"{sc.get('id')}:{ch.get('target')}",
                                   "a scenario change must name an existing line", True))
    return out


def refusals(findings, scope=None):
    return [f for f in findings if f["refusal"] and (scope is None or f["code"] in scope)]


# ---------------------------------------------------------------- scenario compile
def apply_scenario(plan: Plan, scenario: dict) -> dict:
    lines = {"obligations": copy.deepcopy(plan.obligations), "recurring": copy.deepcopy(plan.recurring),
             "inflows": copy.deepcopy(plan.inflows)}
    for ch in scenario.get("changes", []):
        if "add" in ch:
            add = dict(ch["add"])
            lines[add.pop("section")].append(add)
            continue
        for section in lines.values():
            for row in list(section):
                if str(row.get("id")) != str(ch.get("target")):
                    continue
                if ch.get("remove"):
                    section.remove(row)
                if "scale" in ch:
                    row["_scale"] = (money(ch["scale"], "scale"), day(ch.get("from", plan.today.isoformat()), "from"))
                if "likelihood" in ch:
                    row["likelihood"] = ch["likelihood"]
                if "shift_days" in ch:
                    k = day_count(ch["shift_days"], "shift_days", negative_ok=True)
                    if "window" in row:
                        row["window"] = [add_days(day(x, "window"), k, "shift_days").isoformat()
                                         for x in row["window"]]
                    if "date" in row:
                        row["date"] = add_days(day(row["date"], "date"), k, "shift_days").isoformat()
                    if "start" in row:
                        row["start"] = add_days(day(row["start"], "start"), k, "shift_days").isoformat()
    return lines


def occurrences(row, plan: Plan):
    """Dates a line falls on between the date of read and the horizon end."""
    if "date" in row:
        d = day(row["date"], "date")
        return [d] if (row.get("paid") is not True and plan.today <= d <= plan.end) else []
    start = day(row.get("start", plan.today.isoformat()), "start")
    stop = min(day(row["end"], "end"), plan.end) if row.get("end") else plan.end
    paid = day(row["paid_through"], "paid_through") if row.get("paid_through") else None
    out, every = [], row.get("every")
    if every == "week":
        d = start
        while d <= stop:
            out.append(d)
            d = add_days(d, 7, "every week")
    else:
        anchor = start.replace(day=1)
        target = int(row.get("day", start.day))
        n = 0
        while True:
            m = add_months(anchor, n * EVERY_MONTHS[every])
            d = m.replace(day=min(target, month_end(m).day))
            if d > stop:
                break
            if d >= start:
                out.append(d)
            n += 1
    return [d for d in out if d >= plan.today and (paid is None or d > paid)]


def compile_scenario(plan: Plan, scenario: dict) -> dict:
    lines = apply_scenario(plan, scenario)
    outs = []  # (line_id, pot, to_pot, cls, spread, [(date, amount)], sign, room under a cap or None)
    for row in lines["obligations"] + lines["recurring"]:
        amt = money(row["amount"], f"{row['id']}.amount")
        scale, since = row.get("_scale", (Decimal(1), plan.today))
        dated = [(d, amt * (scale if d >= since else 1)) for d in occurrences(row, plan)]
        spread = money(row.get("spread", plan.default_spread), f"{row['id']}.spread")
        cls = "transfer" if row.get("to_pot") else row["class"]
        sign = 1 if row.get("direction") == "in" else -1
        room = None
        if row.get("cap") is not None:  # a capped cost: the running total stops at the cap, then zero
            room = money(row["cap"], f"{row['id']}.cap") - money(row.get("spent_to_date", 0), f"{row['id']}.spent_to_date")
        outs.append((str(row["id"]), row["pot"], row.get("to_pot"), cls, spread, dated, sign, room))
    ins, upside = [], []
    for row in lines["inflows"]:
        a, b = (day(x, "window") for x in row["window"])
        a = max(a, plan.today)
        if b < a:
            continue
        amt, p = money(row["amount"], "amount"), money(row.get("likelihood", 1), "likelihood")
        if row.get("signed") is True:  # only the JSON boolean true; "true", "false" and 1 never count
            ins.append((str(row["id"]), row["pot"], amt, p, a, b))
        else:  # an unsigned inflow carries weight 0 in every forecast; it is only listed
            ins.append((str(row["id"]), row["pot"], amt, ZERO, a, b))
            if p > 0:
                upside.append({"line": str(row["id"]), "pot": row["pot"], "amount": cents(amt),
                               "likelihood_given": str(p), "window": [a.isoformat(), b.isoformat()]})
    return {"id": str(scenario.get("id")), "name": scenario.get("name", scenario.get("id")),
            "outs": outs, "ins": ins, "upside_if_signed": upside}


def transfer_adjustments(plan: Plan):
    """A move between your own accounts adds no money. When the two balances were read on
    different sides of the move, it is counted twice (or not at all); correct the total."""
    by_id = {str(a["id"]): a for a in plan.accounts}
    out = []  # (transfer id, account to adjust, signed amount, code, why)
    for t in plan.transfers:
        src, dst = by_id.get(str(t.get("from"))), by_id.get(str(t.get("to")))
        if not src or not dst or src.get("as_of") is None or dst.get("as_of") is None:
            continue
        on, amt = day(t["date"], "transfer date"), money(t["amount"], "transfer amount")
        s_as, d_as = day(src["as_of"], "as_of"), day(dst["as_of"], "as_of")
        if s_as < on <= d_as:
            out.append((str(t.get("id")), src, -amt, "DOUBLE_COUNT",
                        "counted twice: the sender's balance predates the move, the receiver's includes it"))
        elif d_as < on <= s_as:
            out.append((str(t.get("id")), dst, amt, "IN_TRANSIT",
                        "in transit: left the sender after the receiver's balance was read"))
    return out


def opening(plan: Plan):
    cash = {p: ZERO for p in plan.pots}
    wealth = {p: ZERO for p in plan.pots}
    yld = {p: [ZERO, ZERO] for p in plan.pots}  # weighted yield numerator, base
    ret = {p: [ZERO, ZERO] for p in plan.pots}
    for acc in plan.accounts:
        v = plan.value(acc)
        if v is None:
            continue
        p = acc["pot"]
        if acc.get("kind", "cash") == "cash":
            cash[p] += v
            yld[p][0] += v * money(acc.get("yield_annual", 0), "yield_annual")
            yld[p][1] += v
        else:
            net = v * (1 - money(acc.get("haircut", 0), "haircut"))
            wealth[p] += net
            ret[p][0] += net * money(acc.get("return_annual", 0), "return_annual")
            ret[p][1] += net
    for _, acc, amt, _, _ in transfer_adjustments(plan):
        if acc.get("kind", "cash") == "cash":
            cash[acc["pot"]] += amt
    monthly = lambda pair: (pair[0] / pair[1] / 12) if pair[1] > 0 else ZERO  # noqa: E731
    return cash, wealth, {p: monthly(v) for p, v in yld.items()}, {p: monthly(v) for p, v in ret.items()}


def events_for(compiled, plan: Plan, luck=None, inflows="expected"):
    """Signed dated events. luck=None gives the deterministic plan case; otherwise luck(line id) is that line's
    own stream of random draws."""
    ev = []
    for lid, pot, to_pot, cls, spread, dated, sign, room in compiled["outs"]:
        f = Decimal(1)
        if luck is not None and spread > 0:
            f = 1 + spread * Decimal(str(round(luck(lid).uniform(-1, 1), 6)))
        for d, amt in dated:
            amt = amt * f
            if room is not None:
                amt = max(min(amt, room), ZERO)
                room -= amt
                if amt == 0:
                    break
            ev.append((d, 0 if sign < 0 else 1, pot, sign * amt, lid, cls, to_pot))
    for lid, pot, amt, p, a, b in compiled["ins"]:
        span = (b - a).days
        if luck is not None:
            # both draws every run, paid or not: a refused payment must not shift this line's next run
            paid, when = luck(lid).random(), luck(lid).random()
            if paid >= float(p):
                continue
            ev.append((a + dt.timedelta(days=int(when * (span + 1))), 1, pot, amt, lid, "inflow", None))
        elif inflows == "expected" and p > 0:
            ev.append((a + dt.timedelta(days=span // 2), 1, pot, amt * p, lid, "inflow", None))
        elif inflows == "committed" and p == 1:
            ev.append((a + dt.timedelta(days=span // 2), 1, pot, amt, lid, "inflow", None))
    ev.sort(key=lambda e: (e[0], e[1], e[4]))
    return ev


def walk(plan: Plan, events):
    """Run the balances forward. Same-day outflows go before inflows (the cautious order)."""
    cash, wealth, yld, ret = opening(plan)
    pots = list(plan.pots) + ["all"]
    floors = {p: plan.floor(p) for p in pots}
    first_cash = {p: None for p in pots}
    first_wealth = {p: None for p in pots}
    ends, i = [], 0
    m = plan.today.replace(day=1)

    def note(p, d):
        c = sum(cash.values()) if p == "all" else cash[p]
        w = sum(wealth.values()) if p == "all" else wealth[p]
        if first_cash[p] is None and c < floors[p]:
            first_cash[p] = d
        if first_wealth[p] is None and c + w < floors[p]:
            first_wealth[p] = d

    while m <= plan.end:
        me = month_end(m)
        while i < len(events) and events[i][0] <= me:
            d, _, pot, amt, _, _, to_pot = events[i]
            cash[pot] += amt
            note(pot, d)
            if to_pot:  # a move between your own pots: one event, total unchanged
                cash[to_pot] -= amt
                note(to_pot, d)
            note("all", d)
            i += 1
        for p in plan.pots:
            if cash[p] > 0:
                cash[p] += cash[p] * yld[p]
            wealth[p] += wealth[p] * ret[p]
        ends.append((ym(m), dict(cash), dict(wealth)))
        m = add_months(m, 1)
    return {"first_cash": first_cash, "first_wealth": first_wealth, "month_ends": ends}


# ---------------------------------------------------------------- commands
def monthly_spend(plan: Plan) -> Decimal:
    """All spending over the next 12 months, divided by 12; own moves excluded."""
    compiled = compile_scenario(plan, plan.scenarios[0])
    stop = add_months(plan.today, 12)
    total = sum((-e[3] for e in events_for(compiled, plan, inflows="none")
                 if e[3] < 0 and e[5] != "transfer" and e[0] < stop), ZERO)
    return total / 12


def cmd_position(plan: Plan, findings):
    rows, cash, wealth, tiers = [], {p: ZERO for p in plan.pots}, {p: ZERO for p in plan.pots}, {t: ZERO for t in TIERS}
    for acc in plan.accounts:
        v = plan.value(acc)
        as_of = acc.get("as_of")
        age = (plan.today - day(as_of, "as_of")).days if as_of else None
        stale = age is not None and age > plan.limit(acc)
        rows.append({"id": acc["id"], "name": acc.get("name", acc["id"]), "pot": acc["pot"],
                     "kind": acc.get("kind", "cash"), "tier": acc.get("tier", "day"),
                     "balance": None if v is None else cents(v), "as_of": as_of, "age_days": age,
                     "grade": acc.get("grade"), "source": acc.get("source"), "stale": stale})
        if v is None:
            continue
        if acc.get("kind", "cash") == "cash":
            cash[acc["pot"]] += v
            tiers[acc.get("tier", "day")] += v
        else:
            wealth[acc["pot"]] += v
    adjustments = []
    for tid, acc, amt, code, why in transfer_adjustments(plan):
        if acc.get("kind", "cash") == "cash":
            cash[acc["pot"]] += amt
            tiers[acc.get("tier", "day")] += amt
        adjustments.append({"transfer": tid, "account": acc["id"], "effect": cents(amt), "why": why})
        findings.append(finding(code, tid, f"read a fresh balance for {acc['id']}", False))
    spend = monthly_spend(plan)
    buffer = {}
    run = ZERO
    for t in TIERS:
        run += tiers[t]
        buffer[t] = None if spend == 0 else str((run / spend).quantize(Decimal("0.1")))
    total_cash = sum(cash.values(), ZERO)
    if spend > 0 and total_cash / spend < plan.buffer_target:
        findings.append(finding("BUFFER_BELOW_TARGET", "all",
                                f"cash covers {buffer['longer']} months of all spending; the target is "
                                f"{plan.buffer_target}", False))
    for acc in plan.accounts:
        v = plan.value(acc)
        if (v is not None and acc.get("kind", "cash") == "cash" and spend > 0 and v > spend
                and money(acc.get("yield_annual", 0), "yield") == 0):
            findings.append(finding("IDLE_CASH", str(acc["id"]),
                                    "holds more than a month of spending and earns nothing; price the return", False))
    return {"accounts": rows, "transfer_adjustments": adjustments,
            "cash_by_pot": {p: cents(v) for p, v in cash.items()}, "cash_total": cents(total_cash),
            "wealth_by_pot": {p: cents(v) for p, v in wealth.items()},
            "wealth_total": cents(sum(wealth.values(), ZERO)),
            "monthly_spend_all": cents(spend), "buffer_months_cumulative": buffer,
            "buffer_target_months": str(plan.buffer_target),
            "incomplete": [r["id"] for r in rows if r["balance"] is None],
            "held_out_pending_consent": [str(a.get("id")) for a in plan.held]}


def cmd_project(plan: Plan, scenario_id="base", weeks=13, inflows="expected"):
    sc = next((s for s in plan.scenarios if str(s.get("id")) == scenario_id), None)
    if sc is None:
        raise BadInput(f"no scenario {scenario_id!r}")
    compiled = compile_scenario(plan, sc)
    ev = events_for(compiled, plan, inflows=inflows)
    res = walk(plan, ev)
    stop = add_days(plan.today, weeks * 7, "--weeks")
    cash, _, _, _ = opening(plan)
    ledger = []
    for d, _, pot, amt, lid, cls, to_pot in ev:
        cash[pot] += amt
        if to_pot:
            cash[to_pot] -= amt
        if d <= stop:
            ledger.append({"date": d.isoformat(), "pot": pot, "line": lid, "class": cls, "to_pot": to_pot,
                           "amount": cents(amt), "pot_cash_after": cents(cash[pot])})
    months = {}
    for d, _, pot, amt, lid, cls, to_pot in ev:
        key = months.setdefault(ym(d), {}).setdefault(pot, {})
        key[cls] = key.get(cls, ZERO) + amt
        if to_pot:
            other = months[ym(d)].setdefault(to_pot, {})
            other[cls] = other.get(cls, ZERO) - amt
    return {"scenario": compiled["id"], "inflows_mode": inflows, "weeks": weeks,
            "upside_if_signed": compiled["upside_if_signed"],
            "ledger_13_weeks": ledger,
            "monthly_totals": {m: {p: {k: cents(v) for k, v in sorted(c.items())} for p, c in pots.items()}
                               for m, pots in sorted(months.items())},
            "month_end_cash": {m: {p: cents(v) for p, v in c.items()} for m, c, _ in res["month_ends"]},
            "first_short_cash": {p: ym(d) for p, d in res["first_cash"].items()},
            "first_short_wealth": {p: ym(d) for p, d in res["first_wealth"].items()}}


def wilson(count: int, n: int):
    z = Decimal("1.959963984540054")
    p = Decimal(count) / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * (p * (1 - p) / n + z * z / (4 * n * n)).sqrt() / den
    q = Decimal("0.0001")
    return {"p": str(p.quantize(q)), "lo95": str(max(ZERO, centre - half).quantize(q)),
            "hi95": str(min(Decimal(1), centre + half).quantize(q)), "count": count, "runs": n}


def rank(ordered, tenth):
    return ordered[min(tenth * len(ordered) // 10, len(ordered) - 1)]


def simulate_one(plan: Plan, scenario: dict, runs: int, seed: int):
    compiled = compile_scenario(plan, scenario)
    streams = {}

    def luck(line):
        """One stream per line, the same in every scenario: a scenario then differs from the plan only by what it
        changes, so its dates can be read side by side with the plan's."""
        if line not in streams:
            streams[line] = random.Random(f"{seed}:{line}")
        return streams[line]

    pots = list(plan.pots) + ["all"]
    firsts = {p: [] for p in pots}
    wfirsts = {p: [] for p in pots}
    checkpoints = None
    left = {}
    for _ in range(runs):
        res = walk(plan, events_for(compiled, plan, luck=luck))
        for p in pots:
            firsts[p].append(res["first_cash"][p])
            wfirsts[p].append(res["first_wealth"][p])
        ends = res["month_ends"]
        if checkpoints is None:
            checkpoints = [i for i, e in enumerate(ends) if e[0].endswith("-12") or i == len(ends) - 1]
        for i in checkpoints:
            for p in pots:
                c = sum(ends[i][1].values(), ZERO) if p == "all" else ends[i][1][p]
                left.setdefault(ends[i][0], {}).setdefault(p, []).append(c)
    never = dt.date.max
    out = {}
    for p in pots:
        dates = sorted(d or never for d in firsts[p])
        wdates = sorted(d or never for d in wfirsts[p])
        out[p] = {
            "short_within_months": {str(k): wilson(sum(d < add_months(plan.today, k) for d in dates), runs)
                                    for k in WITHIN},
            "first_short_cash": {"early_p10": ym(None if rank(dates, 1) == never else rank(dates, 1)),
                                 "even_odds_p50": ym(None if rank(dates, 5) == never else rank(dates, 5)),
                                 "late_p90": ym(None if rank(dates, 9) == never else rank(dates, 9))},
            "first_short_wealth_even_odds": ym(None if rank(wdates, 5) == never else rank(wdates, 5)),
            "cash_left_at": {m: {f"p{q}0": cents(rank(sorted(v[p]), q)) for q in (1, 5, 9)}
                             for m, v in left.items()},
        }
    return {"scenario": compiled["id"], "name": compiled["name"], "pots": out,
            "upside_if_signed": compiled["upside_if_signed"]}


def cmd_simulate(plan: Plan, findings, runs, seed, only=None, previous=None):
    results = [simulate_one(plan, s, runs, seed) for s in plan.scenarios
               if only in (None, str(s.get("id")))]
    for r in results:
        for p, v in r["pots"].items():
            if Decimal(v["short_within_months"]["12"]["p"]) > Decimal("0.2"):
                findings.append(finding("HIGH_SHORT_RISK", f"{r['scenario']}:{p}",
                                        "over one chance in five of going short within 12 months", False))
    moved = []
    if previous:
        old = {r["scenario"]: r for r in previous.get("result", {}).get("scenarios", [])}
        for r in results:
            for p, v in r["pots"].items():
                before = old.get(r["scenario"], {}).get("pots", {}).get(p, {}).get("first_short_cash", {})
                for k in ("early_p10", "even_odds_p50"):
                    if before.get(k) and before[k] != v["first_short_cash"][k]:
                        moved.append({"scenario": r["scenario"], "pot": p, "date": k, "from": before[k],
                                      "to": v["first_short_cash"][k],
                                      "months": months_apart(before[k], v["first_short_cash"][k])})
    base = walk(plan, events_for(compile_scenario(plan, plan.scenarios[0]), plan))
    for p, d in base["first_cash"].items():
        if d is not None and (d - plan.today).days <= SHORT_SOON_DAYS:
            findings.append(finding("SHORT_SOON", p,
                                    f"on the plan case this pot cannot pay a bill on {d.isoformat()}: lead the "
                                    "answer with that bill, its amount and the gap, before any other figure", False))
    levers = rank_levers(plan)
    return {"runs": runs, "seed": seed,
            "calibration": "NOT_BACKTESTED: odds are conditional on the ranges and likelihoods declared in the plan; "
                           "present them as scenario dates, never as measured probabilities, until a past forecast "
                           "has been scored against what happened",
            "scenarios": results, "levers_ranked": levers,
            "moved_since_previous": moved if previous else None}


def rank_levers(plan: Plan):
    """What each lever buys, on the deterministic base case (graded inferred). A lever that brings money in counts
    only when it carries the JSON boolean signed true (a signed, binding document); otherwise it buys 0 days and its
    effect if signed is shown apart as days_bought_if_signed."""
    base_sc = plan.scenarios[0]
    base = walk(plan, events_for(compile_scenario(plan, base_sc), plan))
    out = []
    for lv in plan.levers:
        sc = {"id": f"lever:{lv['id']}", "changes": []}
        notice, act_by, eff = 0, None, None
        signed, if_signed_changes = lv.get("signed") is True, None
        if lv.get("type") == "cut":
            line = next((r for r in plan.recurring + plan.obligations if str(r.get("id")) == str(lv["target"])), {})
            notice = day_count(lv.get("notice_days", line.get("notice_days", 0)), f"lever {lv['id']}.notice_days")
            if lv.get("lead_days") is not None:  # a slow cut: nothing is saved before its lead time has run
                notice = max(notice, lead_days_of(lv))
            asked = day(lv.get("from", plan.today.isoformat()), f"lever {lv['id']}.from")
            eff = max(asked, add_days(plan.today, notice, f"lever {lv['id']}.notice_days"))  # a cut cannot bite before its notice runs out
            act_by = add_days(eff, -notice, f"lever {lv['id']}.notice_days")
            sc["changes"] = list(base_sc.get("changes", [])) + [
                {"target": lv["target"], "scale": lv.get("scale", 0), "from": eff.isoformat()}]
        elif lv.get("type") in ("inflow", "sell"):
            amt = money(lv["amount"], f"lever {lv['id']}.amount")
            planned = day(lv["date"], f"lever {lv['id']}.date")
            lands = planned.isoformat()
            if lv.get("lead_days") is not None:  # a slow lever: the money lands no earlier than its lead time
                lead = lead_days_of(lv)
                eff = max(planned, add_days(plan.today, lead, f"lever {lv['id']}.lead_days"))
                act_by = add_days(eff, -lead, f"lever {lv['id']}.lead_days")  # the decision date: lead time counted back
                lands = eff.isoformat()
            add = {"section": "inflows", "id": f"lever-{lv['id']}", "pot": lv["pot"], "amount": amt,
                   # only a lever marked signed (true) counts; an unsigned one carries weight 0
                   "signed": signed, "likelihood": lv.get("likelihood", 1), "window": [lands, lands]}
            # selling an asset also ends the income it paid: name those lines in `stops`
            stops = [{"target": t, "scale": 0, "from": lands} for t in lv.get("stops", [])]
            # an unsigned sale does not happen on paper, so the income it paid does not end either
            sc["changes"] = list(base_sc.get("changes", [])) + [{"add": add}] + (stops if signed else [])
            if not signed:  # the same lever as if signed: shown apart, never ranked as signed
                if_signed_changes = list(base_sc.get("changes", [])) + [{"add": {**add, "signed": True}}] + stops
        else:
            continue
        res = walk(plan, events_for(compile_scenario(plan, sc), plan))
        pot = lv.get("pot", "all")
        b, a = base["first_cash"][pot], res["first_cash"][pot]
        bought = None if b is None else ((a - b).days if a else (plan.end - b).days)
        sooner = {q: res["first_cash"][q].isoformat() for q in plan.pots
                  if q != pot and res["first_cash"][q] and (base["first_cash"][q] is None or res["first_cash"][q] < base["first_cash"][q])}
        hypo = if_signed = late = None
        others_if_signed, sooner_if_signed = {}, {}
        if if_signed_changes is not None:
            then = walk(plan, events_for(compile_scenario(plan, {"id": sc["id"], "changes": if_signed_changes}), plan))["first_cash"]
            ha = then[pot]
            others_if_signed = {q: [ym(base["first_cash"][q]), ym(then[q])] for q in plan.pots if q != pot and base["first_cash"][q] != then[q]}
            sooner_if_signed = {q: then[q].isoformat() for q in plan.pots
                                if q != pot and then[q] and (base["first_cash"][q] is None or then[q] < base["first_cash"][q])}
            hypo = None if b is None else ((ha - b).days if ha else (plan.end - b).days)
            if_signed = ym(ha)
            if b is not None and day(lands, f"lever {lv['id']}.date") >= b:  # bills go first on a day, so that day is too late as well
                late = [b.isoformat(), lands]
        lead = lead_days_of(lv) if lv.get("lead_days") is not None else None
        # The last day to start. A cut covers the bills of the day it bites, and waits for its notice as well as its
        # lead (`notice` is the longer of the two). Bills go first on a day, so money has to be in the day before.
        cut = lv.get("type") == "cut"
        decide_by = planned_late = None
        if lead is not None and b is not None:
            decide_by = add_days(b, -(notice if cut else lead + 1), f"lever {lv['id']}.lead_days")
            if decide_by >= plan.today and (eff > b if cut else eff >= b):  # there is time, but not on the plan's date
                planned_late = [b.isoformat(), eff.isoformat()]
        out.append({"lever": lv["id"], "name": lv.get("name", lv["id"]), "pot": pot,
                    "first_short_before": ym(b), "first_short_after": ym(a),
                    "lead_days": lead,
                    "decide_by": decide_by.isoformat() if decide_by else None,
                    "too_late": bool(decide_by and decide_by < plan.today), "plan_date_too_late": planned_late,
                    "first_short_sooner_on": a.isoformat() if a and b and a < b else None, "other_pots_sooner": sooner,
                    "days_bought": bought, "signed": None if lv.get("type") == "cut" else signed,
                    "days_bought_if_signed": hypo, "first_short_if_signed": if_signed, "other_pots_moved_if_signed": others_if_signed,
                    "other_pots_sooner_if_signed": sooner_if_signed, "lands_after_short_if_signed": late,
                    "income_lost_lines_if_signed": [] if if_signed_changes is None else list(lv.get("stops", [])), "beyond_horizon": a is None and b is not None, "grade": "inferred",
                    "notice_days": notice, "effective_from": eff and eff.isoformat(),
                    "act_by": act_by and act_by.isoformat(), "income_lost_lines": list(lv.get("stops", [])) if signed else [],
                    "other_pots_moved": {q: [ym(base["first_cash"][q]), ym(res["first_cash"][q])] for q in plan.pots
                                         if q != pot and base["first_cash"][q] != res["first_cash"][q]}})
    return sorted(out, key=lambda x: (-(x["days_bought"] or 0), -(x["days_bought_if_signed"] or 0)))


def cmd_wealth(plan: Plan):
    rows = []
    for acc in plan.accounts:
        if acc.get("kind", "cash") != "wealth" or plan.value(acc) is None:
            continue
        v, h = plan.value(acc), money(acc.get("haircut", 0), "haircut")
        rows.append({"id": acc["id"], "name": acc.get("name"), "pot": acc["pot"], "value": cents(v),
                     "haircut": str(h), "net_if_sold": cents(v * (1 - h)), "days_to_cash": acc.get("days_to_cash"),
                     "as_of": acc.get("as_of"), "grade": acc.get("grade"), "source": acc.get("source")})
    res = walk(plan, events_for(compile_scenario(plan, plan.scenarios[0]), plan))
    verdict = {}
    for p in res["first_cash"]:
        c, w = res["first_cash"][p], res["first_wealth"][p]
        if c is None:
            say = "neither runs out within the horizon"
        elif w == c:
            say = "CASH runs out; this pot holds no wealth to sell"
        elif w is None:
            say = "CASH runs out; wealth, if sold, carries past the horizon"
        else:
            say = f"CASH runs out first; WEALTH too, in {ym(w)}"
        verdict[p] = {"cash_runs_out": ym(c), "wealth_runs_out": ym(w), "verdict": say}
    return {"wealth_accounts": rows, "by_pot_plan_case": verdict}


# ---------------------------------------------------------------- output
def table(command, result) -> str:
    out = []
    if command == "position":
        out.append(f"{'account':24} {'pot':10} {'kind':6} {'balance':>14} {'as of':10} {'grade':9} stale")
        for r in result["accounts"]:
            out.append(f"{str(r['name'])[:24]:24} {r['pot']:10} {r['kind']:6} {str(r['balance']):>14} "
                       f"{str(r['as_of']):10} {str(r['grade']):9} {'STALE' if r['stale'] else ''}")
        out.append(f"cash {result['cash_total']}  wealth {result['wealth_total']}  buffer months "
                   f"{result['buffer_months_cumulative']} (target {result['buffer_target_months']})")
    elif command == "simulate":
        for s in result["scenarios"]:
            for p, v in s["pots"].items():
                f = v["first_short_cash"]
                out.append(f"{s['scenario']:14} {p:10} even-odds {f['even_odds_p50']:8} early {f['early_p10']:8} "
                           f"P(short 12m) {v['short_within_months']['12']['p']}")
    elif command == "project":
        for r in result["ledger_13_weeks"]:
            out.append(f"{r['date']} {r['pot']:10} {r['line']:22} {r['amount']:>12} {r['pot_cash_after']:>14}")
    elif command == "variance":
        out.append(f"{result['status']}: planned {result['planned_spend']} actual {result['actual_spend']}")
        for d in result["drivers"]:
            over = Decimal(d["over_by"])
            out.append(f"  {d['pot']}/{d['class']}: {'under' if over < 0 else 'over'} by {cents(abs(over))}")
    else:
        out.append(json.dumps(result, indent=1)[:4000])
    return "\n".join(out)


def new_run_id(command, sha, args):
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    fields = {k: v for k, v in vars(args).items() if not k.startswith("_")}
    return "cp-" + hashlib.sha256(f"{command}|{sha}|{now}|{fields}".encode()).hexdigest()[:12], now


def is_plan(here, held, plan):
    """The file that was read, whatever has become of it since, or the one at the plan's path by now."""
    if os.path.samestat(here, os.fstat(held)):
        return True
    try:
        return os.path.samestat(here, os.stat(plan))
    except (FileNotFoundError, NotADirectoryError):
        return False  # no plan stands there any more; one that can't be looked at may be this file, and nothing is written then


def leads_to(out, held, plan):
    """Is --out the plan? The plan's own path is, whatever stands there by now. Any other path or link is, if the file that it leads to is."""
    if str(out) == str(plan):  # letter by letter: Windows takes PLAN.json and plan.json for one path, also in a folder where they are two files
        return True
    try:
        here = os.stat(out)
    except OSError:  # nothing is there yet, or can be seen: whatever is wrong shows when it is written
        return False
    return is_plan(here, held, plan)


def save_refusal(text, out, held, plan):
    """The report on a refused plan goes where --out says, but never over that plan. Where --out leads is asked now and not before: a link may have been turned."""
    out.parent.mkdir(parents=True, exist_ok=True)  # first, as for every report: new/../plan.json is the plan once new/ is there
    if leads_to(out, held, plan):
        return
    try:  # as for every report, but for what empties the file on the way
        fh = open(out, "w", encoding="utf-8", opener=lambda name, how: os.open(name, how & ~os.O_TRUNC, 0o666))
    except OSError as e:  # a link may lead to the plan only since that look, and the plan be one that can only be read; no other error is looked at again
        if e.errno in (errno.EACCES, errno.EPERM, errno.EROFS) and leads_to(out, held, plan):
            return
        raise
    with fh:
        here = os.fstat(fh.fileno())
        if not is_plan(here, held, plan):  # a file that was made just now in the place of a plan that is gone stays empty: a newer plan may be on its way into it
            if here.st_size:  # a device can't be emptied, and need not be
                fh.truncate(0)
            fh.write(text)


def emit(command, args, inputs, findings, result, code=0):
    sha = sha256_files(inputs)
    run_id, now = getattr(args, "_run_id", None) or new_run_id(command, sha, args)
    doc = {"engine": "cashplan", "version": VERSION, "command": command, "run_id": run_id,
           "inputs_sha256": sha, "generated_at": now, "today": args.today,
           "findings": findings, "result": result}
    text = json.dumps(doc, indent=1, default=str)
    if getattr(args, "out", None) and result is None:
        save_refusal(text, Path(args.out), args._held[0], Path(args.plan))  # both as read_json takes a path: a slash at the end is dropped
    elif getattr(args, "out", None):
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    if getattr(args, "table", False) and result is not None:
        print(table(command, result), file=sys.stderr)
    return code


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="cashplan", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)

    def common(name, help_text, table=True):
        p = sub.add_parser(name, help=help_text, description=help_text, allow_abbrev=name != "page")  # the yes before a page is typed whole
        p.add_argument("--plan", required=True, help="the plan file (cash-plan/1 JSON)")
        p.add_argument("--today", default=dt.date.today().isoformat(), help="date of read, ISO (default: today)")
        if table:
            p.add_argument("--table", action="store_true", help="also print a readable table on stderr")
        return p

    common("check", "Validate the plan: refusals (exit 3) and warnings")
    common("position", "Cash position now: accounts, as-of, grades, transfers removed, buffer tiers")
    p = common("project", "Dated ledger for the next weeks and monthly totals, plan case")
    p.add_argument("--scenario", default=None)
    p.add_argument("--weeks", type=int, default=13)
    p.add_argument("--inflows", choices=("expected", "committed", "none"), default="expected")
    p = common("simulate", "Monte Carlo over every scenario; runs-out dates with odds")
    p.add_argument("--runs", type=int, default=RUNS)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--scenario", default=None)
    p.add_argument("--previous", help="an earlier simulate output, to report which dates moved")
    p.add_argument("--out", help="also write the JSON here")
    p = common("page", "The forecast as one page (HTML): how long each pot lasts, what buys time, the next 13 weeks", table=False)
    p.add_argument("--runs", type=int, default=RUNS)
    p.add_argument("--seed", type=int, default=SEED)
    p.add_argument("--tokens", help="the person's own colours: a CSS file that sets colours, nothing else")
    p.add_argument("--agreed", action="store_true", help="the person was told who can open the plan's folder, and so the page, or that it cannot be told, and said yes to this page")
    if (sys.argv[1:] if argv is None else argv)[:1] == ["page"]:  # others may read along, and argparse would say back what was typed
        p.error = ap.error = lambda _: ap.exit(2, json.dumps({"engine": "cashplan", "error": "no page is drawn: that is not how `page` goes, and `page --help` shows it"}) + "\n")
    common("wealth", "Wealth apart from cash, and whether cash or wealth runs out")
    p = common("baseline", "Freeze the plan case on the day the plan starts")
    p.add_argument("--out", required=True, help="where to write the baseline JSON")
    p.add_argument("--runs", type=int, default=1000)
    p.add_argument("--seed", type=int, default=SEED)
    common("sharpen", "Rank every inferred, open or stale input by how far it moves a runs-out date")
    p = common("status", "The mirror: each reading, its age against its limit, and the confidence")
    p.add_argument("--register", help="the reading register (JSON lines) in your working folder")
    p = common("record", "Record one new reading for an account; write the updated plan and append the register")
    p.add_argument("--account", required=True)
    p.add_argument("--balance", required=True)
    p.add_argument("--as-of", required=True)
    p.add_argument("--grade", default="confirmed")
    p.add_argument("--basis", choices=BASES, default=None,
                   help="where it came from: live, statement, ledger, user-stated or estimate")
    p.add_argument("--words", default=None, help="the user's own words for a stated figure, e.g. 'about 40k'")
    p.add_argument("--reconciled-on", default=None, help="for a ledger reading: its last-reconciled date")
    p.add_argument("--replace", action="store_true",
                   help="let this reading replace a confirmed one from a better source (shown, never silent)")
    p.add_argument("--source", required=True, help="the document the reading was taken from")
    p.add_argument("--out", required=True, help="where to write the updated plan (may be the same file)")
    p.add_argument("--register", required=True)
    p = common("actuals", "Read a spending export CSV (date, amount, account, class)")
    p.add_argument("--csv", required=True)
    p = common("variance", "Baseline against actual spending, then the re-forecast")
    p.add_argument("--baseline", required=True)
    p.add_argument("--actuals", required=True, help="CSV export: date, amount, account, class")
    p.add_argument("--tolerance", default="0.05", help="share of planned spend counted as on target")
    p.add_argument("--runs", type=int, default=None)
    p.add_argument("--seed", type=int, default=None)
    import intake
    import rollforward
    intake.add_parser(sub)
    rollforward.add_parser(sub)
    args = ap.parse_args(argv)
    if args.command == "intake":
        try:
            result, findings, code, used = intake.run(args)
            args.out = None  # the plan and register were written by record; the run output goes to stdout
            return emit("intake", args, used, findings, result, code)
        except Refused as r:
            args.out = None
            return emit("intake", args, [], r.findings, None, 3)
        except (BadInput, KeyError, ValueError, TypeError, AttributeError, OSError, OverflowError) as exc:
            print(json.dumps({"engine": "cashplan", "error": f"bad input: {exc}"}), file=sys.stderr)
            return 2
    if args.command == "page":
        import runway_page
        return runway_page.run(args)
    if args.command == "rollforward":
        try:
            result, findings, code, used = rollforward.run(args)
            return emit("rollforward", args, used, findings, result, code)
        except (BadInput, KeyError, ValueError, TypeError, AttributeError, OSError, ArithmeticError) as exc:
            print(json.dumps({"engine": "cashplan", "error": f"bad input: {exc}"}), file=sys.stderr)
            return 2
    inputs = [args.plan] + [getattr(args, k) for k in ("previous", "baseline", "csv", "actuals", "register")
                            if getattr(args, k, None) and Path(getattr(args, k)).exists()]
    findings, args._held = [], []
    try:
        today = day(args.today, "--today")
        plan = Plan(read_json(args.plan, args._held), today)
        plan.path = args.plan
        findings = check(plan)
        cmd = args.command
        if cmd == "check":
            return emit(cmd, args, inputs, findings, {"ok": not refusals(findings)}, 3 if refusals(findings) else 0)
        import burn
        import confidence as conf
        scope = ACCOUNT_REFUSALS if cmd in ("position", "actuals", "variance", "status", "record") else None
        if refusals(findings, scope):
            raise Refused(findings)
        os.close(args._held.pop())  # only a refused plan is held until the report on it is written
        if cmd == "position":
            result = conf.attach(plan, cmd_position(plan, findings))
        elif cmd == "sharpen":
            result = conf.attach(plan, {})
        elif cmd == "status":
            result = conf.status(plan, args.register)
        elif cmd == "record":
            result = conf.record(plan, args, findings)
            args.out = None  # the plan was written by record; the run output goes to stdout only
            if result.get("held"):
                return emit(cmd, args, inputs, findings, result, 3)
        elif cmd == "project":
            result = conf.attach(plan, cmd_project(plan, args.scenario or str(plan.scenarios[0].get("id")),
                                                   args.weeks, args.inflows))
        elif cmd == "simulate":
            if args.runs < 1:
                raise BadInput("--runs must be at least 1")
            prev = read_json(args.previous) if args.previous else None
            result = conf.attach(plan, cmd_simulate(plan, findings, args.runs, args.seed, args.scenario, prev))
        elif cmd == "wealth":
            result = conf.attach(plan, cmd_wealth(plan))
        elif cmd == "baseline":
            result = burn.cmd_baseline(plan, args.runs, args.seed)
        elif cmd == "actuals":
            result = burn.cmd_actuals(plan, args.csv, findings)
        else:
            tolerance = money(args.tolerance, "--tolerance")
            if tolerance < 0:
                raise BadInput("--tolerance must not be negative")
            result = burn.cmd_variance(plan, read_json(args.baseline)["result"], args.actuals, findings,
                                       tolerance, args.runs, args.seed)
            result = conf.attach(plan, result)
        return emit(cmd, args, inputs, findings, result)
    except Refused as r:
        return emit(args.command, args, [x for x in inputs if Path(x).exists()], r.findings, None, 3)
    except (BadInput, KeyError, ValueError, TypeError, AttributeError, OSError, OverflowError) as exc:
        print(json.dumps({"engine": "cashplan", "error": f"bad input: {exc}"}), file=sys.stderr)
        return 2
    finally:
        for held in args._held:
            os.close(held)


if __name__ == "__main__":
    sys.exit(main())
