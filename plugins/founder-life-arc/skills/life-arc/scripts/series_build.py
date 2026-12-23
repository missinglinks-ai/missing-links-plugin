#!/usr/bin/env python3
"""series_build.py - turn graded rows into the year-by-year series the arc page reads.

Input
  --rows   JSONL, one object per line. "type" says what the row is (default "balance"):
             balance  {"year", "line", "low", "mid", "high", "grade", "basis", "source", "currency"?, "as_of"?,
                       "document"? {"name", "sha256"}}
                      one year-end balance of one asset or liability line (liabilities are negative)
             void     {"row": N, "reason"}             row N of this file is left out of every build (a correction)
             net      {"year", "amount", "source"}        a stated total from a record, checked against the lines
             memo     {"year", "amount", "source"}        an optional dashed line, e.g. own money put into a business at cost
             funding  {"year", "when", "what", "source_kind", "amount", "source", "traced_into_founder_loans"?}   company money in, by source:
                      source_kind is grant | outside | founder | revenue
             cash_in  {"year", "amount", "source"}        total money received that year, from the bank
             month    {"month": "YYYY-MM", "burn", "revenue"}   company, one row per month
             spend    {"month", "amount", "category", "account", "to_account"?, "own_transfer"?,
                       "company_payment"?, "one_off"?, "refundable"?}    household spending
  --meta   JSON: kind (person | company), title, as_of (YYYY-MM), currency, scale, unit, lines [{key, label, colour,
           opened?, closed?, liquid?, company?}], birth {year, month} for a person, own_accounts [...], tolerance, and the page's
           narrative fields (phases, events, eras, lanes, dots, ahead, next_ten, sources, gaps), passed through.
  --fx     JSON: {"base": "USD", "rates": {"EUR": {"2014": "1.21"}}} - year-end units of base per one unit. Supplied by
           the user or the assistant; this script never fetches anything.

Rules it applies
  grade  confirmed (read from a document or a live reading) | inferred (derived; basis says how) | open (not known)
  basis  sources in order of trust: live (a connected account) | record (a dated statement, export or screenshot) |
         ledger (the accounting ledger, as of its last reconciliation) | user-stated (remembered; "memory" is read as
         this) | estimate or interpolated (worked out here). Only live, record and ledger may be confirmed.
  Several readings of one year and line: the confirmed one beats any inferred one; among the same grade the later
  dated reading wins, and on the same date the more trusted source. A newer reading from a lower source never
  replaces a confirmed one: it is kept aside in "conflicts" with the difference, and the page shows both.
  A reading may name the document it was read from (file name and sha256); the gaps list never asks for a paper
  that is already in hand for that year and line, it asks for the figure to be read from it instead.
  Dates: a reading for a year after as_of, an impossible date, a reading dated in the future or before its own year
  is left out and listed in "skipped_rows" (it never stops the build; register.py refuses such rows up front).
  A missing year between two anchors of a line is interpolated (grade inferred, basis interpolated).
  A year before a line's first anchor or after its last is open, unless the meta says when the line was opened or closed.
  Net = sum of line mids; the band = sum of lows and sum of highs; a year's grade is its weakest line. A year with
  an open line has no total ("net" is null, "partial" holds the sum of the lines that are known), so it never
  counts as a low or a peak.
  Each line is liquid (cash, or sold within days) or not (a home, a stake, a pension); meta may say so, otherwise
  it is guessed from the name and marked as guessed. Each year carries the liquid and illiquid parts.
  Age comes from the birth month: age at 31 Dec for a past year, age at the as_of month for the last year.

Checks (any failure exits 3 with named findings and writes nothing)
  LINES_DO_NOT_SUM_TO_NET      a stated net differs from the sum of the lines by more than the tolerance
  FUNDING_NOT_EQUAL_CASH_IN    funding by source does not add up to the money received that year
  OWN_TRANSFER_IN_SPENDING     a move between the person's own accounts is counted as spending
  COMPANY_PAYMENT_IN_SPENDING  a payment for the company is counted as household spending
  MONEY_IN_AS_SPENDING         a spending row with a negative amount (money received) is counted as spending

Exit codes: 0 ok, 2 bad input, 3 refused by a check. Standard library only; money is Decimal.
"""
import argparse
import hashlib
import json
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

GRADES = ("confirmed", "inferred", "open")
BASES = ("live", "record", "ledger", "user-stated", "estimate", "interpolated")
ALIASES = {"memory": "user-stated"}
CONFIRMING = ("live", "record", "ledger")
VALUATIONS = ("market", "appraisal", "offer", "book", "cost", "statement")
NOT_MARKET = ("book", "cost", "offer")
TRUST = {"live": 1, "record": 2, "ledger": 3, "user-stated": 4, "estimate": 5, "interpolated": 5}
BASIS_WORDS = {"user-stated": "a remembered figure", "interpolated": "a line drawn between two known years",
               "estimate": "an estimate", "ledger": "the ledger", "record": "a statement", "live": "a live reading"}
ILLIQUID_WORDS = ("home", "flat", "house", "property", "apartment", "land", "mortgage", "car", "pension", "stake", "company",
                  "business", "private", "art", "equity in")
LIQUID_WORDS = ("cash", "bank", "current", "saving", "deposit", "broker", "fund", "isa", "stock", "share", "card", "credit", "wallet")
SOURCE_KINDS = ("grant", "outside", "founder", "revenue")
Q = Decimal("0.0001")
VERSION = "0.1.7"


class BadInput(Exception):
    pass


def traced_by_year(funding):
    """Take each pass-through row's traced money off the founder loans. A grant can only sit inside loans booked in its
    own year or later (a loan booked before the grant cannot hold its money); oldest eligible loan first.
    Returns (amount taken per year, what is left of each loan row as [year, amount])."""
    spare = [[f["year"], f["amount"]] for f in funding if f["kind"] == "founder"]
    taken = {}
    for g in sorted((f for f in funding if f["via_founder"]), key=lambda f: f["year"]):
        left = g["traced"]
        for c in sorted((c for c in spare if c[0] >= g["year"]), key=lambda c: c[0]):
            take = min(left, c[1])
            c[1] -= take
            left -= take
            taken[c[0]] = taken.get(c[0], Decimal(0)) + take
        if left > 0:
            raise BadInput(f"a funding row dated {g['when']} traces {g['traced']} into founder loans, but only {g['traced'] - left} "
                           f"sits in loans booked in {g['year']} or later; a loan booked before the grant cannot hold its money "
                           f"(trace less, or record the loan row that took it)")
    return taken, spare


def max_untraced_overlap(funding, spare, years=None, demand=None):
    """Max flow of untraced pass-through money into the loan rows left in `spare`; a grant's money goes only into loans of
    its own year or later, each grant gives at most its untraced amount, each loan row absorbs at most what is left of it.
    `years` limits the loans counted (None: all). With `demand` ({year: amount}) the sink takes at most that much from
    each year's loans together, so the flow equals sum(demand) exactly when ONE allocation explains every year at once;
    without it the flow is the most that can sit in the loans overall."""
    grants = [f["amount"] - f["traced"] for f in funding if f["via_founder"]]
    gyears = [f["year"] for f in funding if f["via_founder"]]
    loans = [c for c in spare if years is None or c[0] in years]
    n, m = len(grants), len(loans)
    cap = {}
    for i in range(n):
        cap[("s", i)] = grants[i]
        for j in range(m):
            if loans[j][0] >= gyears[i]:
                cap[(i, ("l", j))] = grants[i]
    if demand is None:
        for j in range(m):
            cap[(("l", j), "t")] = loans[j][1]
    else:
        for j in range(m):
            cap[(("l", j), ("y", loans[j][0]))] = loans[j][1]
        for y, d in demand.items():
            cap[(("y", y), "t")] = d
    adj = {}
    for (u, v) in list(cap):
        adj.setdefault(u, []).append(v)
        adj.setdefault(v, []).append(u)
        cap.setdefault((v, u), Decimal(0))
    flow = Decimal(0)
    while True:
        prev = {"s": None}
        queue = ["s"]
        for u in queue:
            for v in adj.get(u, []):
                if v not in prev and cap[(u, v)] > 0:
                    prev[v] = u
                    queue.append(v)
        if "t" not in prev:
            return flow
        path, v = [], "t"
        while prev[v] is not None:
            path.append((prev[v], v))
            v = prev[v]
        push = min(cap[e] for e in path)
        for (u, v) in path:
            cap[(u, v)] -= push
            cap[(v, u)] += push
        flow += push


def flag(r, key, n):
    """A yes/no field: JSON true or false, or absent. Anything else (strings, numbers, null) is refused,
    so the string "false" can never count as true."""
    if key not in r:
        return False
    v = r[key]
    if isinstance(v, bool):
        return v
    raise BadInput(f"rows line {n}: {key} must be the JSON value true or false, not {v!r}")


def dec(v, what):
    if isinstance(v, bool) or v is None:
        raise BadInput(f"{what}: not a number")
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        raise BadInput(f"{what}: not a number ({v!r})")
    if not d.is_finite():
        raise BadInput(f"{what}: not finite")
    return d


def age_at(birth_year, birth_month, year, month):
    """Whole years of age at the end of the given month (birthday counted once its month is reached)."""
    return year - birth_year - (1 if month < birth_month else 0)


def num(d, scale=Decimal(1)):
    return float((d / scale).quantize(Q))


def read_rows(path):
    rows = []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError as e:
            r = {"type": "_bad", "_why": f"not JSON ({e.msg})"}
        if not isinstance(r, dict):
            r = {"type": "_bad", "_why": "not an object"}
        r.setdefault("type", "balance")
        r["_n"] = i
        rows.append(r)
    return rows


def year_of(r):
    if "year" in r:
        try:
            return int(r["year"])
        except (TypeError, ValueError):
            raise BadInput(f"rows line {r['_n']}: year is not a whole number")
    m = str(r.get("month", ""))
    if len(m) == 7 and m[4] == "-" and m[:4].isdigit() and m[5:].isdigit():
        return int(m[:4])
    raise BadInput(f"rows line {r['_n']}: needs a year or a month YYYY-MM")


class FX:
    def __init__(self, base, table):
        self.base = base
        self.rates = (table or {}).get("rates", {}) if table else {}
        if table and table.get("base") and table["base"] != base:
            raise BadInput(f"fx base {table['base']} differs from the reporting currency {base}")

    def to_base(self, amount, cur, year, n):
        if not cur or cur == self.base:
            return amount
        rate = (self.rates.get(cur) or {}).get(str(year))
        if rate is None:
            raise BadInput(f"rows line {n}: no year-end rate for {cur} in {year}; add it to the fx file")
        return amount * dec(rate, f"fx {cur} {year}")


def grade_basis(r, default_grade=None):
    g = r.get("grade", default_grade)
    b = r.get("basis")
    b = ALIASES.get(b, b)
    if g not in GRADES:
        raise BadInput(f"rows line {r['_n']}: grade must be one of {', '.join(GRADES)} (got {g!r})")
    if b is not None and b not in BASES:
        raise BadInput(f"rows line {r['_n']}: basis must be one of {', '.join(BASES)} (got {b!r})")
    if g == "confirmed" and b is not None and b not in CONFIRMING:
        raise BadInput(f"rows line {r['_n']}: only a document or a live reading confirms a figure; "
                       f"basis {b} is inferred, not confirmed")
    return g, b


def liquid_of(ln):
    """(True | False, how we know): meta's own word first, else a guess from the line's name."""
    if isinstance(ln.get("liquid"), bool):
        return ln["liquid"], "stated"
    words = f"{ln.get('key', '')} {ln.get('label', '')}".lower()
    if any(w in words for w in ILLIQUID_WORDS):
        return False, "guessed from the name"
    if any(w in words for w in LIQUID_WORDS):
        return True, "guessed from the name"
    return False, "not stated; counted as not liquid until you say"


def date_problem(r, y, as_y, today):
    """Why a row's dates cannot be right, or None."""
    if y > as_y:
        return f"the year {y} is after as_of ({as_y})"
    if y < 1900:
        return f"the year {y} is not plausible"
    ao = r.get("as_of")
    if ao is None:
        return None
    try:
        d = date.fromisoformat(str(ao))
    except ValueError:
        return f"the reading date {ao!r} is not a real date (YYYY-MM-DD)"
    if d > today:
        return f"the reading date {d} is after today ({today})"
    if d < date(y, 1, 1):
        return f"the reading date {d} is before the year it reads ({y})"
    return None


def fill_line(ln, anchors_by_year, years):
    """One line's cells for every year: anchors as given, interpolation between anchors, open outside them."""
    anchors = sorted(anchors_by_year)
    col, opens = {}, []
    for y in years:
        if y in anchors_by_year:
            col[y] = anchors_by_year[y]
            continue
        before = [a for a in anchors if a < y]
        after = [a for a in anchors if a > y]
        if before and after:
            ya, yb = before[-1], after[0]
            A, B = anchors_by_year[ya], anchors_by_year[yb]
            f = Decimal(y - ya) / Decimal(yb - ya)
            col[y] = {h: A[h] + (B[h] - A[h]) * f for h in ("low", "mid", "high")}
            col[y].update(grade="inferred", basis="interpolated", source=f"between {ya} and {yb}")
        elif not before and ln.get("opened") is not None and y < int(ln["opened"]):
            col[y] = {"low": Decimal(0), "mid": Decimal(0), "high": Decimal(0), "grade": "inferred", "basis": "memory",
                      "source": f"not yet held (opened {ln['opened']})"}
        elif not after and ln.get("closed") is not None and y >= int(ln["closed"]):
            col[y] = {"low": Decimal(0), "mid": Decimal(0), "high": Decimal(0), "grade": "inferred", "basis": "memory",
                      "source": f"no longer held (closed {ln['closed']})"}
        else:
            edge = f"before {anchors[0]}" if anchors and not before else (f"after {anchors[-1]}" if anchors else "in any year")
            col[y] = {"low": Decimal(0), "mid": Decimal(0), "high": Decimal(0), "grade": "open", "basis": "estimate",
                      "source": f"no figure {edge}; counted as 0 only to draw the line, not as a value"}
            opens.append(y)
    return col, opens


def soft_width(col):
    """Total band width resting on inferred figures in one line (open cells have no band to narrow)."""
    return sum((c["high"] - c["low"] for c in col.values() if c["grade"] == "inferred"), Decimal(0))


def settle_gain(ln, anchors_by_year, years, year):
    """How much band width disappears from the line if the figure for `year` became a confirmed reading."""
    before, _ = fill_line(ln, anchors_by_year, years)
    c = before[year]
    trial = dict(anchors_by_year)
    trial[year] = {"low": c["mid"], "mid": c["mid"], "high": c["mid"], "grade": "confirmed", "basis": "record", "source": "trial"}
    after, _ = fill_line(ln, trial, years)
    return soft_width(before) - soft_width(after)


def default_document(key, label, current):
    """The paper that usually settles a line, by what kind of line it is."""
    words = f"{key} {label}".lower()
    if any(w in words for w in ("home", "flat", "house", "property", "apartment", "land")):
        return f"a valuation for {label} (an agent's estimate, a survey, or the price paid)"
    if any(w in words for w in ("mortgage", "loan", "debt", "credit")):
        return f"the lender's {'latest' if current else 'annual'} statement for {label}"
    if current:
        return f"a dated balance for {label} (a statement, or a screenshot of the balance screen)"
    return f"the year-end statement for {label}"


def confidence_level(shares, open_lines, stale_lines=0):
    """The stated rule. open line(s) -> low; else confirmed-and-fresh share >= 80% -> high; >= 50% -> medium; else low."""
    if open_lines:
        return "low"
    if shares["confirmed"] >= Decimal("0.8"):
        return "high"
    if shares["confirmed"] >= Decimal("0.5"):
        return "medium"
    return "low"


def shares_of(cells, stale_keys=()):
    """Share of the gross total (sum of absolute mids) resting on confirmed-and-fresh, inferred (incl. stale) and open figures."""
    w = {"confirmed": Decimal(0), "inferred": Decimal(0), "open": Decimal(0)}
    n = {"confirmed": 0, "inferred": 0, "open": 0}
    for k, c in cells:
        g = "inferred" if (c["grade"] == "confirmed" and k in stale_keys) else c["grade"]
        w[g] += abs(c["mid"])
        n[g] += 1
    tot = sum(w.values())
    if tot == 0:
        cnt = sum(n.values()) or 1
        return {g: Decimal(n[g]) / cnt for g in w}
    return {g: w[g] / tot for g in w}


def pct(d):
    return int((d * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def build(meta, rows, fx_table, birth_override=None, generated_at=None, inputs_sha="", today_override=None):
    kind = meta.get("kind")
    if kind not in ("person", "company"):
        raise BadInput("meta.kind must be person or company")
    cur = meta.get("currency")
    if not cur:
        raise BadInput("meta.currency is required (the reporting currency)")
    as_of = str(meta.get("as_of", ""))
    if not (len(as_of) == 7 and as_of[4] == "-" and as_of[:4].isdigit() and as_of[5:].isdigit() and 1 <= int(as_of[5:]) <= 12):
        raise BadInput("meta.as_of must be YYYY-MM")
    as_y, as_m = int(as_of[:4]), int(as_of[5:])
    scale = dec(meta.get("scale", 1), "meta.scale")
    if scale <= 0:
        raise BadInput("meta.scale must be positive")
    mscale = dec(meta.get("monthly_scale", 1), "meta.monthly_scale")
    tol = dec(meta.get("tolerance", 1), "meta.tolerance")
    lines = meta.get("lines") or []
    if not lines or not all(isinstance(ln, dict) and ln.get("key") for ln in lines):
        raise BadInput("meta.lines must list at least one {key, label}")
    keys = [ln["key"] for ln in lines]
    birth = None
    if kind == "person":
        b = birth_override or meta.get("birth")
        if not b:
            raise BadInput("a person arc needs the birth year and month (meta.birth or --birth YYYY-MM)")
        try:
            birth = {"year": int(b["year"]), "month": int(b["month"])}
        except (KeyError, TypeError, ValueError):
            raise BadInput("birth must be {year, month}")
        if not 1 <= birth["month"] <= 12:
            raise BadInput("birth month must be 1 to 12")
    fx = FX(cur, fx_table)
    own_accounts = set(meta.get("own_accounts") or [])

    bal, memo, nets, funding, cash_in, months, spend, superseded = {}, {}, [], [], {}, [], [], []
    readings, docs, skipped, conflicts = {}, {}, [], []
    try:
        today = date.fromisoformat(str(today_override or meta.get("today") or "")) if (today_override or meta.get("today")) else \
            date(as_y + (as_m == 12), as_m % 12 + 1, 1) - timedelta(days=1)
    except ValueError:
        raise BadInput("today must be YYYY-MM-DD")
    voided = {}
    for r in rows:  # corrections first: a void row takes an earlier row out of every build
        if r["type"] == "void":
            try:
                target = int(r.get("row"))
            except (TypeError, ValueError):
                raise BadInput(f"rows line {r['_n']}: void needs the row number it takes out")
            if not 0 < target < r["_n"]:
                raise BadInput(f"rows line {r['_n']}: void can only take out an earlier row (got {target})")
            voided[target] = str(r.get("reason", ""))
    for r in rows:
        t = r["type"]
        n = r["_n"]
        if t == "void" or n in voided:
            continue
        try:
            y = None if t == "_bad" else year_of(r)
        except BadInput as e:
            t, r["_why"] = "_bad", str(e).split(": ", 1)[-1]
        if t == "_bad":  # a broken row is named and left out; it never stops the build
            skipped.append({"row": n, "type": "unreadable", "line": None, "year": None, "why": r["_why"]})
            continue
        why = date_problem(r, y, as_y, today) if t in ("balance", "net", "funding", "cash_in", "memo") else None
        if t in ("month", "spend") and str(r.get("month", "")) > as_of:
            why = f"the month {r.get('month')} is after as_of ({as_of})"
        if why:  # one bad row never stops the build; it is left out and named
            skipped.append({"row": n, "type": t, "line": r.get("line"), "year": y, "why": why})
            continue
        if t == "balance":
            if r.get("line") not in keys:
                raise BadInput(f"rows line {n}: line {r.get('line')!r} is not in meta.lines")
            g, b = grade_basis(r)
            doc = r.get("document") if isinstance(r.get("document"), dict) else None
            if doc and doc.get("name"):
                docs.setdefault((y, r["line"]), []).append(str(doc["name"]))
            if g == "open":  # "not known" is not a figure: it never anchors the line (the year is filled or left open)
                continue
            vals = {k: fx.to_base(dec(r.get(k, r.get("mid")), f"rows line {n} {k}"), r.get("currency"), y, n) for k in ("low", "mid", "high")}
            if not vals["low"] <= vals["mid"] <= vals["high"]:
                raise BadInput(f"rows line {n}: low <= mid <= high does not hold")
            read_on = date.fromisoformat(str(r["as_of"])) if r.get("as_of") is not None else None
            if "valuation" in r and r["valuation"] not in VALUATIONS:
                raise BadInput(f"rows line {n}: valuation {r['valuation']!r} is not one of {', '.join(VALUATIONS)}")
            readings.setdefault((y, r["line"]), []).append(
                dict(vals, grade=g, basis=b or "estimate", source=str(r.get("source", "")), read_on=read_on, row=n,
                     valuation=r.get("valuation"),
                     document=(doc or {}).get("name")))
        elif t == "memo":
            memo[y] = fx.to_base(dec(r.get("amount"), f"rows line {n} amount"), r.get("currency"), y, n)
        elif t == "net":
            nets.append((y, fx.to_base(dec(r.get("amount"), f"rows line {n} amount"), r.get("currency"), y, n), n))
        elif t == "funding":
            k = r.get("source_kind")
            if k not in SOURCE_KINDS:
                raise BadInput(f"rows line {n}: source_kind must be one of {', '.join(SOURCE_KINDS)}")
            g, b = grade_basis(r, "confirmed")
            via = flag(r, "via_founder", n)
            if via and k not in ("grant", "outside"):
                raise BadInput(f"rows line {n}: via_founder marks grant or outside money that passed through the founder's own accounts; "
                               f"a {k} row cannot carry it")
            traced = dec(r.get("traced_into_founder_loans", 0), f"rows line {n} traced_into_founder_loans")
            if traced < 0:
                raise BadInput(f"rows line {n}: traced_into_founder_loans cannot be negative (got {traced})")
            if traced and not via:
                raise BadInput(f"rows line {n}: traced_into_founder_loans needs via_founder true")
            if traced > dec(r.get("amount"), f"rows line {n} amount"):
                raise BadInput(f"rows line {n}: traced_into_founder_loans ({traced}) is larger than the row's own amount "
                               f"({r.get('amount')}); only part of that money can have reached the loans")
            funding.append({"year": y, "via_founder": via, "traced": fx.to_base(traced, r.get("currency"), y, n), "when": str(r.get("when", y)), "what": str(r.get("what", "")), "kind": k,
                            "amount": fx.to_base(dec(r.get("amount"), f"rows line {n} amount"), r.get("currency"), y, n),
                            "grade": g, "basis": b or "record", "source": str(r.get("source", ""))})
        elif t == "cash_in":
            if y in cash_in:
                raise BadInput(f"rows line {n}: a second cash_in total for {y}; void the wrong one first (register.py void --row N)")
            cash_in[y] = fx.to_base(dec(r.get("amount"), f"rows line {n} amount"), r.get("currency"), y, n)
        elif t == "month":
            months.append({"month": str(r["month"]), "burn": fx.to_base(dec(r.get("burn", 0), f"rows line {n} burn"), r.get("currency"), y, n),
                           "revenue": fx.to_base(dec(r.get("revenue", 0), f"rows line {n} revenue"), r.get("currency"), y, n)})
        elif t == "spend":
            spend.append(dict(r, refundable=flag(r, "refundable", n), one_off=flag(r, "one_off", n),
                              own_transfer=flag(r, "own_transfer", n), company_payment=flag(r, "company_payment", n),
                              _amount=fx.to_base(dec(r.get("amount"), f"rows line {n} amount"), r.get("currency"), y, n), _year=y))
        else:
            raise BadInput(f"rows line {n}: unknown type {t!r}")

    loans_in = sum((f["amount"] for f in funding if f["kind"] == "founder"), Decimal(0))
    traced_in = sum((f["traced"] for f in funding), Decimal(0))
    if traced_in > loans_in:
        raise BadInput(f"traced_into_founder_loans adds to {traced_in} across rows but the founder loans in the books are only "
                       f"{loans_in}; money cannot be traced into loans that are not there")

    # ---- choose one reading per year and line (sources rule): confirmed beats inferred; then the later reading date,
    #      then the more trusted source, then the later row. A newer row from a lower source never displaces the winner.
    rank_g = {"confirmed": 2, "inferred": 1}
    for (y, k), rs in readings.items():
        key = lambda c: (rank_g[c["grade"]], c["read_on"] or date.min, -TRUST.get(c["basis"], 5), c["row"])  # noqa: E731
        win = max(rs, key=key)
        bal[(y, k)] = win
        for c in rs:
            if c is win:
                continue
            lower = rank_g[c["grade"]] < rank_g[win["grade"]] or TRUST.get(c["basis"], 5) > TRUST.get(win["basis"], 5)
            if c["row"] > win["row"] and lower and c["mid"] != win["mid"]:
                conflicts.append({"year": y, "line": k,
                                  "kept": {"row": win["row"], "mid": win["mid"], "grade": win["grade"], "basis": win["basis"],
                                           "source": win["source"], "document": win["document"]},
                                  "other": {"row": c["row"], "mid": c["mid"], "grade": c["grade"], "basis": c["basis"],
                                            "source": c["source"], "document": c["document"]},
                                  "difference": c["mid"] - win["mid"]})
            else:
                superseded.append({"year": y, "line": k, "row": c["row"], "by_row": win["row"], "was": c["grade"],
                                   "mid": c["mid"], "basis": c["basis"]})
    if not bal:
        raise BadInput("no balance rows: at least one year-end figure is needed")

    first = min(y for y, _ in bal)
    last = max(max(y for y, _ in bal), as_y)
    years = list(range(first, last + 1))
    per_line = {}
    open_cells = []
    for ln in lines:
        col, opens = fill_line(ln, {y: c for (y, kk), c in bal.items() if kk == ln["key"]}, years)
        per_line[ln["key"]] = col
        open_cells += [(ln["key"], y) for y in opens]

    # ---- checks
    findings = []
    for y, stated, n in nets:
        if y not in years:
            findings.append({"check": "LINES_DO_NOT_SUM_TO_NET", "year": y, "detail": f"a stated net for {y} but no lines that year (rows line {n})"})
            continue
        s = sum(per_line[k][y]["mid"] for k in keys)
        if abs(s - stated) > tol:
            findings.append({"check": "LINES_DO_NOT_SUM_TO_NET", "year": y,
                             "detail": f"lines add to {s.quantize(Decimal('0.01'))} but the record states {stated.quantize(Decimal('0.01'))} "
                                       f"(difference {(s - stated).quantize(Decimal('0.01'))} {cur}); a line is missing or counted twice"})
    fund_years = sorted({f["year"] for f in funding} | set(cash_in))
    funding_check = []
    # money traced into founder loans is in two rows (the grant or outside row and the loan row) but arrived once: it is
    # counted in the grant row's year, so it comes off the founder loans of that year or later. Untraced pass-through money
    # may also sit inside the loans: the bank total is accepted if ANY allocation of it (to loans of the grant's year or
    # later) explains it, so the lowest total a year can show is its funding less the most that can sit in that year's loans.
    traced_off, spare = traced_by_year(funding)
    traced_abs = sum(traced_off.values(), Decimal(0))  # what eligible loans actually absorbed (equals traced_in: an unabsorbable trace is refused)
    untraced_max = {y: max_untraced_overlap(funding, spare, {y}) for y in fund_years}
    untraced_all = max_untraced_overlap(funding, spare)
    got_y = {y: sum((f["amount"] for f in funding if f["year"] == y), Decimal(0)) - traced_off.get(y, Decimal(0)) for y in fund_years}
    # the bank total of every checked year must be explained AT THE SAME TIME by one allocation of the untraced money:
    # year y needs got - cash (less the tolerance) of it inside that year's loans; one flow over all years decides.
    need = {y: max(got_y[y] - cash_in[y] - tol, Decimal(0)) for y in fund_years if y in cash_in}
    need = {y: d for y, d in need.items() if d > 0}
    alone = {y: max_untraced_overlap(funding, spare, demand={y: d}) >= d for y, d in need.items()}
    joint_ok = max_untraced_overlap(funding, spare, demand=need) >= sum(need.values(), Decimal(0)) if need else True
    for y in fund_years:
        got = got_y[y]
        low = got - untraced_max[y]
        if y not in cash_in:
            funding_check.append({"year": y, "result": "open", "detail": "no bank total for this year; funding is unchecked"})
            continue
        shared = y in need and alone[y] and not joint_ok
        if cash_in[y] > got + tol or cash_in[y] < low - tol or shared:
            rng = "" if low == got else f" (at most that, and at least {low.quantize(Decimal('0.01'))} if the untraced pass-through money is also inside the loans)"
            if shared:
                rng += "; the untraced pass-through money cannot explain every year's shortfall at once, one amount cannot sit in two years' loans"
            findings.append({"check": "FUNDING_NOT_EQUAL_CASH_IN", "year": y,
                             "detail": f"funding by source adds to {got.quantize(Decimal('0.01'))}{rng} but the bank received "
                                       f"{cash_in[y].quantize(Decimal('0.01'))} {cur}; a source is missing, counted twice, or put in the wrong year"})
        else:
            funding_check.append({"year": y, "result": "pass"})
    for r in spend:
        to = r.get("to_account")
        if r.get("own_transfer") or (to and to in own_accounts):
            findings.append({"check": "OWN_TRANSFER_IN_SPENDING", "month": r.get("month"),
                             "detail": f"rows line {r['_n']}: a move to {to or 'another own account'} is counted as spending; remove it"})
        if r.get("company_payment"):
            findings.append({"check": "COMPANY_PAYMENT_IN_SPENDING", "month": r.get("month"),
                             "detail": f"rows line {r['_n']}: a payment for the company is counted as household spending; move it to the company side"})
        if r["_amount"] < 0:
            findings.append({"check": "MONEY_IN_AS_SPENDING", "month": r.get("month"),
                             "detail": f"rows line {r['_n']}: a negative amount is money received, not spending; read the statement's direction and remove the row"})

    stamp = {"run_id": "sb-" + inputs_sha[:12], "inputs_sha256": inputs_sha,
             "generated_at": generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "script": f"series_build {VERSION}"}
    if findings:
        return None, dict(stamp, refused=True, findings=findings)

    # ---- freshness of today's readings (the mirror rule)
    label = {ln["key"]: ln.get("label", ln["key"]) for ln in lines}
    lmeta = {ln["key"]: ln for ln in lines}
    stale_default = int(meta.get("stale_days", 45))
    stale, ages = [], []
    for k in keys:
        c = per_line[k][as_y]
        if c["grade"] != "confirmed":
            continue
        limit = int(lmeta[k].get("stale_days", stale_default))
        if c.get("read_on") is None:
            stale.append({"line": k, "age_days": None, "limit_days": limit, "why": "the reading has no date"})
            continue
        age = (today - c["read_on"]).days
        ages.append(age)
        if age > limit:
            stale.append({"line": k, "age_days": age, "limit_days": limit, "why": f"read {age} days ago; the limit is {limit}"})
    stale_keys = {s["line"] for s in stale}

    # ---- the series, with a confidence level per year
    rank = {g: i for i, g in enumerate(GRADES)}
    liq = {ln["key"]: liquid_of(ln) for ln in lines}
    own_co = {ln["key"] for ln in lines if ln.get("company") is True}   # the person's stake in their own company
    series = []
    for y in years:
        cells = {k: per_line[k][y] for k in keys}
        known = [k for k in keys if cells[k]["grade"] != "open"]
        missing = [k for k in keys if cells[k]["grade"] == "open"]
        part = {h: num(sum((cells[k][h] for k in known), Decimal(0)), scale) for h in ("mid", "low", "high")}
        month = as_m if y == as_y else 12
        sk = stale_keys if y == as_y else ()
        sh = shares_of(cells.items(), sk)
        opn = sum(1 for c in cells.values() if c["grade"] == "open")
        row = {"year": y, "age": age_at(birth["year"], birth["month"], y, month) if birth else None,
               "lines": {k: {"low": num(c["low"], scale), "mid": num(c["mid"], scale), "high": num(c["high"], scale),
                             "grade": c["grade"], "basis": c["basis"], "source": c["source"],
                             "read_on": c["read_on"].isoformat() if c.get("read_on") else None,
                             "valuation": c.get("valuation"),
                             "stale": k in sk} for k, c in cells.items()},
               "net": None if missing else part["mid"],
               "low": None if missing else part["low"],
               "high": None if missing else part["high"],
               "partial": {"net": part["mid"], "low": part["low"], "high": part["high"], "without": missing} if missing else None,
               "liquid": num(sum((cells[k]["mid"] for k in known if liq[k][0]), Decimal(0)), scale),
               "illiquid": num(sum((cells[k]["mid"] for k in known if not liq[k][0]), Decimal(0)), scale),
               "grade": GRADES[max(rank[c["grade"]] for c in cells.values())],
               "confidence": confidence_level(sh, opn),
               "memo": num(memo[y], scale) if y in memo else None}
        if own_co:
            # The figure without their own company: defined even when only the company line is open.
            row["net_ex_company"] = None if any(k not in own_co for k in missing) else \
                num(sum((cells[k]["mid"] for k in known if k not in own_co), Decimal(0)), scale)
        series.append(row)

    # ---- confidence: today (the mirror) and the whole history
    def reason(sh, opn, st):
        r = f"{pct(sh['confirmed'])}% of the total rests on confirmed, current readings, {pct(sh['inferred'])}% on inferred ones"
        r += f", {opn} line(s) open" if opn else ", none open"
        if st:
            r += f"; {len(st)} of today's readings stale or undated"
        return r

    t_cells = [(k, per_line[k][as_y]) for k in keys]
    t_sh = shares_of(t_cells, stale_keys)
    t_open = sum(1 for _, c in t_cells if c["grade"] == "open")
    all_cells = [(k, per_line[k][y]) for y in years for k in keys]
    h_sh = shares_of(all_cells)
    h_open = len(open_cells)
    moves = None
    cand = [(k, c) for k, c in t_cells if c["grade"] != "confirmed" or k in stale_keys]
    if cand:
        k, c = max(cand, key=lambda kc: (kc[1]["grade"] == "open", kc[1]["high"] - kc[1]["low"], abs(kc[1]["mid"]), kc[0]))
        moves = {"line": k, "label": label[k], "band": num(c["high"] - c["low"], scale),
                 "why": "open" if c["grade"] == "open" else ("stale or undated" if k in stale_keys else f"{c['basis']}")}
    confidence = {
        "rule": "open line(s) -> low; otherwise the share of the gross total (sum of absolute figures) resting on confirmed "
                "readings that are not stale: 80% or more -> high, 50% or more -> medium, below -> low. Stale or undated "
                "current-year readings count as inferred.",
        "level": confidence_level(t_sh, t_open),
        "today": {"year": as_y, "level": confidence_level(t_sh, t_open), "reason": reason(t_sh, t_open, stale),
                  "share": {g: pct(v) for g, v in t_sh.items()},
                  "newest_confirmed_age_days": min(ages) if ages else None, "oldest_confirmed_age_days": max(ages) if ages else None,
                  "stale": stale, "moves_most": moves, "as_of_date": today.isoformat()},
        "history": {"level": confidence_level(h_sh, h_open), "reason": reason(h_sh, h_open, []),
                    "share": {g: pct(v) for g, v in h_sh.items()}},
        "by_year": {str(r["year"]): r["confidence"] for r in series},
    }

    # ---- what would make this real: the ranked sharpen list
    how = meta.get("handover", "upload the PDF or a photo, paste the figure, or connect the account if a connector exists")
    unit = meta.get("unit", cur)
    sharpen = []

    def in_hand(k, y):
        names = docs.get((y, k))
        if not names:
            return None
        return (f"already in hand: {', '.join(sorted(set(names)))}; read the {label[k]} figure for {y} from it and record it "
                f"as confirmed with --document", "nothing new to hand over: the paper is already here")

    for k in keys:  # tier 0: open figures; nothing is known, so they come first
        ys = [y for kk, y in open_cells if kk == k]
        if ys:
            doc = lmeta[k].get("document") or default_document(k, label[k], ys[0] == as_y)
            hand = in_hand(k, ys[0])
            sharpen.append({"tier": 0, "line": k, "year": ys[0], "moves": None,
                            "what": f"{label[k]}: no figure for {ys[0]}" + (f" to {ys[-1]}" if len(ys) > 1 else ""),
                            "document": hand[0] if hand else f"{doc}, {ys[0]}; or the year it was opened or closed "
                                                             f"(register.py line --key {k} --opened YEAR)",
                            "handover": hand[1] if hand else how,
                            "changes": "unknown size: an open figure could be anything"})
    for s_ in stale:  # tier 1: today's figure rests on an old or undated reading
        k = s_["line"]
        c = per_line[k][as_y]
        sharpen.append({"tier": 1, "line": k, "year": as_y, "moves": num(c["high"] - c["low"], scale),
                        "what": f"{label[k]}: today's reading is stale ({s_['why']})",
                        "document": f"a dated balance for {label[k]} from the last {s_['limit_days']} days "
                                    f"(statement, a screenshot of the balance screen, or the connected account)",
                        "handover": how, "changes": f"today's figure and its confidence"})
    gains = []
    for ln in lines:  # tier 2: the inferred year whose record removes the most band width from the curve
        k = ln["key"]
        anchors = {y: c for (y, kk), c in bal.items() if kk == k}
        best, soft = None, 0
        for y in years:
            if per_line[k][y]["grade"] != "inferred" or per_line[k][y]["high"] <= per_line[k][y]["low"]:
                continue
            soft += 1
            g = settle_gain(ln, anchors, years, y)
            if g > 0 and (best is None or g > best[0] or (g == best[0] and y > best[1])):
                best = (g, y)
        if best:
            gains.append((best[0], k, best[1], soft - 1))
    gains.sort(key=lambda g: (-g[0], g[1]))
    for g, k, y, more in gains:
        doc = lmeta[k].get("document") or default_document(k, label[k], y == as_y)
        hand = in_hand(k, y)
        sharpen.append({"tier": 2, "line": k, "year": y, "moves": num(g, scale),
                        "what": f"{label[k]} in {y} rests on {BASIS_WORDS.get(per_line[k][y]['basis'], per_line[k][y]['basis'])}",
                        "document": hand[0] if hand else f"{doc}, {y}", "handover": hand[1] if hand else how,
                        "also": more,
                        "changes": f"removes about {num(g, scale):g} {unit} of band width from the curve"
                                   + (f"; {more} other year{'s' if more != 1 else ''} of {label[k]} are estimates too, "
                                      f"and the same kind of statement settles each" if more else "")})
    gaps = []
    top = next((x["moves"] for x in sharpen if x["tier"] == 2), None)
    for i, s_ in enumerate(sharpen, 1):
        if s_["tier"] == 0:
            eff = "Not known:"
        elif s_["tier"] == 1:
            eff = "Today:"
        elif s_["moves"] == top:
            eff = "Largest:"
        else:
            eff = "Medium:" if s_["moves"] * 3 >= top else "Small:"
        gaps.append(dict(s_, rank=i, effect=eff,
                         question=f"{s_['what']}. Settled by: {s_['document']}. Hand it over: {s_['handover']}. Effect: {s_['changes']}."))
    gaps += [dict(g, rank=len(gaps) + i + 1, moves=None) for i, g in enumerate(meta.get("gaps") or [])]

    out = {k: v for k, v in meta.items() if k not in ("lines", "gaps", "own_accounts", "tolerance", "scale", "monthly_scale", "stale_days", "handover", "today")}
    out_lines = [dict(ln, liquid=liq[ln["key"]][0], liquid_basis=liq[ln["key"]][1]) for ln in lines]
    t_row = series[-1]
    mix = {"liquid": t_row["liquid"], "illiquid": t_row["illiquid"],
           "liquid_lines": [label[k] for k in keys if liq[k][0] and per_line[k][as_y]["grade"] != "open"],
           "illiquid_lines": [label[k] for k in keys if not liq[k][0] and per_line[k][as_y]["grade"] != "open"],
           "guessed": [label[k] for k in keys if liq[k][1] != "stated"]}
    mix["mixed"] = bool(mix["liquid_lines"] and mix["illiquid_lines"])
    if own_co:
        mix["net_ex_company"] = t_row["net_ex_company"]
        mix["company_lines"] = [label[k] for k in keys if k in own_co]
    side = lambda c: dict(c, mid=num(c["mid"], scale))  # noqa: E731
    out.update({"kind": kind, "as_of": as_of, "currency": cur, "unit": meta.get("unit", cur), "birth": birth,
                "lines": out_lines, "series": series, "gaps": gaps, "confidence": confidence, "today_mix": mix,
                "valuation_notes": [{"line": k, "valuation": per_line[k][as_y].get("valuation"),
                                     "note": f"{label[k]} is carried at {per_line[k][as_y].get('valuation')}, which is not a market value; "
                                             f"a dated appraisal or a firm offer would replace it"}
                                    for k in keys if per_line[k][as_y].get("valuation") in NOT_MARKET],
                "superseded": [dict(s, mid=num(s["mid"], scale)) for s in superseded],
                "conflicts": [dict(c, kept=side(c["kept"]), other=side(c["other"]), difference=num(c["difference"], scale),
                                   note="a later figure from a less trusted source; the confirmed or better-sourced reading is kept "
                                        "until a document says otherwise") for c in conflicts],
                "skipped_rows": skipped, "voided_rows": [{"row": k, "reason": v} for k, v in sorted(voided.items())]})
    if funding:
        out["funding"] = [{"when": f["when"], "what": f["what"], "kind": f["kind"], "m": num(f["amount"], scale),
                           "grade": f["grade"], "basis": f["basis"], "source": f["source"]} for f in funding]
        tot = {}
        for f in funding:
            tot[f["kind"]] = tot.get(f["kind"], Decimal(0)) + f["amount"]
        out["funding_totals"] = {k: num(v, scale) for k, v in sorted(tot.items(), key=lambda kv: SOURCE_KINDS.index(kv[0]))}
        out["funding_distinct_receipts"] = num(sum(tot.values(), Decimal(0)) - traced_abs, scale)  # money traced into the loans is counted once
        low_total = sum(tot.values(), Decimal(0)) - traced_abs - untraced_all
        if low_total != sum(tot.values(), Decimal(0)) - traced_abs:
            out["funding_distinct_receipts_low"] = num(low_total, scale)  # if the untraced pass-through money is inside the loans too
        thru = sum((f["amount"] for f in funding if f["via_founder"]), Decimal(0))
        traced = sum((f["traced"] for f in funding if f["via_founder"]), Decimal(0))
        if any(f["via_founder"] for f in funding):
            own = tot.get("founder", Decimal(0))
            out["founder_money_view"] = {
                "founder_money_in_books": num(own, scale),
                "founder_own_money_floor": num(max(own - thru, Decimal(0)), scale),
                "founder_own_money_ceiling": num(max(own - traced, Decimal(0)), scale),
                "passed_through_founder": num(thru, scale),
                "traced_into_founder_loans": num(traced, scale),
                "note": "grant or outside money that moved through the founder's own accounts before reaching the company. "
                        "The founder's own money lies between the floor (every amount that passed through is inside the "
                        "founder's money in the books) and the ceiling (only the amounts traced into the loans are); a loan schedule traced line by line "
                        "narrows the range. The books are left as they are and this view sits beside them."}
    if months:
        ms = sorted(months, key=lambda m: m["month"])
        out["monthly"] = [{"month": m["month"], "burn": num(m["burn"], mscale), "revenue": num(m["revenue"], mscale)} for m in ms]
        last3 = ms[-3:]
        avg = sum((m["burn"] for m in last3), Decimal(0)) / len(last3)
        cash_now = sum((per_line[k][as_y]["mid"] for k in keys if liq[k][0] and per_line[k][as_y]["grade"] != "open"), Decimal(0))
        out["burn_summary"] = {"three_month_average": num(avg, mscale), "months": [m["month"] for m in last3],
                               "liquid_today": num(cash_now, scale),
                               "months_cash_lasts": float((cash_now / avg).quantize(Decimal("0.1"))) if avg > 0 else None,
                               "note": "liquid lines today divided by the average burn of the last three months"}
    if spend:
        by_month, by_cat, by_year_cat, one_off, refundable = {}, {}, {}, Decimal(0), Decimal(0)
        for r in spend:
            if r.get("refundable"):
                refundable += r["_amount"]
            elif r.get("one_off"):
                one_off += r["_amount"]
            else:
                by_month[r.get("month")] = by_month.get(r.get("month"), Decimal(0)) + r["_amount"]
                c = str(r.get("category") or "other")
                by_cat[c] = by_cat.get(c, Decimal(0)) + r["_amount"]
                y = str(r.get("month") or "")[:4]
                by_year_cat[(y, c)] = by_year_cat.get((y, c), Decimal(0)) + r["_amount"]
        rr = (sum(by_month.values(), Decimal(0)) / len(by_month)) if by_month else Decimal(0)
        cats = sorted(((c, v / len(by_month)) for c, v in by_cat.items()), key=lambda cv: (-cv[1], cv[0])) if by_month else []
        out["spending"] = {"months": len(by_month), "run_rate_a_month": float(rr.quantize(Decimal("0.01"))),
                           "by_category": [{"category": c, "a_month": float(v.quantize(Decimal("0.01")))} for c, v in cats],
                           "by_year_category": [{"year": y, "category": c, "total": float(v.quantize(Decimal("0.01")))}
                                                for (y, c), v in sorted(by_year_cat.items())],
                           "one_off_total": float(one_off.quantize(Decimal("0.01"))),
                           "refundable_total": float(refundable.quantize(Decimal("0.01"))), "currency": cur,
                           "note": "one-off asset purchases and refundable deposits are kept out of the run-rate"}
    out["checks"] = [{"check": "LINES_DO_NOT_SUM_TO_NET", "result": "pass" if nets else "open",
                      "detail": f"{len(nets)} stated net(s) matched" if nets else "no stated net to compare; add one from a record"}]
    if fund_years:
        out["checks"].append({"check": "FUNDING_NOT_EQUAL_CASH_IN", "result": "open" if any(c["result"] == "open" for c in funding_check) else "pass",
                              "detail": funding_check})
    if spend:
        out["checks"].append({"check": "OWN_TRANSFER_IN_SPENDING", "result": "pass", "detail": f"{len(spend)} spending rows checked"})
    out.update(stamp)
    return out, None


def headline(out):
    t, c = out["series"][-1], out["confidence"]["today"]
    opens = [k for k, v in t["lines"].items() if v["grade"] == "open"]
    if opens and len(opens) == len(t["lines"]):
        return (f"Now ({out['as_of']}): not known; no line has a figure for {t['year']}. Confidence: low. "
                f"First get a current balance for each line.")
    if opens:
        p = t["partial"]
        line = (f"Now ({out['as_of']}): not known as a total. The lines with a figure add to {p['net']:.2f} {out['unit']} "
                f"(range {p['low']:.2f} to {p['high']:.2f}), not counting {', '.join(opens)}, which have no figure. ")
    else:
        line = f"Now ({out['as_of']}): {t['net']:.2f} {out['unit']} (range {t['low']:.2f} to {t['high']:.2f}). "
    mx = out.get("today_mix") or {}
    if mx.get("mixed"):
        line += (f"This total mixes cash with holdings that cannot be sold quickly: {mx['liquid']:.2f} is cash or can be sold "
                 f"within days ({', '.join(mx['liquid_lines'])}), {mx['illiquid']:.2f} is in holdings and debts that cannot "
                 f"({', '.join(mx['illiquid_lines'])}). ")
    if mx.get("company_lines") and mx.get("net_ex_company") is not None:
        line += (f"Without their own company ({', '.join(mx['company_lines'])}): {mx['net_ex_company']:.2f} {out['unit']}. ")
    line += f"Confidence: {c['level']}, because {c['reason']}."
    if out.get("conflicts"):
        line += f" {len(out['conflicts'])} reading(s) disagree with a better-sourced one; both are shown."
    if out.get("skipped_rows"):
        line += f" {len(out['skipped_rows'])} row(s) left out: impossible dates or unreadable (see skipped_rows)."
    if c.get("moves_most"):
        m = c["moves_most"]
        line += f" Moves today's figure most: {m['label']} ({m['why']}, band {m['band']:g})."
    return line


def compare(before, out):
    """Before and after for today's figure and its confidence, when a new reading has been recorded."""
    b, a = before["series"][-1], out["series"][-1]
    return {"today_net": [b.get("net"), a.get("net")], "today_range": [[b["low"], b["high"]], [a["low"], a["high"]]],
            "confidence": [(before.get("confidence") or {}).get("level"), out["confidence"]["level"]],
            "history_confidence": [((before.get("confidence") or {}).get("history") or {}).get("level"), out["confidence"]["history"]["level"]],
            "gaps": [len(before.get("gaps") or []), len(out["gaps"])]}


def table(out):
    rows = [headline(out), "",
            "| Year | " + ("Age | " if out.get("birth") else "") + f"Net ({out['unit']}) | Low to high | Grade | Confidence |",
            "|---|" + ("---|" if out.get("birth") else "") + "---|---|---|---|"]
    for s in out["series"]:
        rows.append(f"| {s['year']} | " + (f"{s['age']} | " if out.get("birth") else "")
                    + (f"{s['net']:.2f} | {s['low']:.2f} to {s['high']:.2f}" if s["net"] is not None else
                       f"not known | {s['partial']['net']:.2f} without {', '.join(s['partial']['without'])}")
                    + f" | {s['grade']} | {s['confidence']} |")
    rows.append("")
    rows.append(f"History confidence: {out['confidence']['history']['level']} ({out['confidence']['history']['reason']}).")
    rows.append("")
    for cf in out.get("conflicts") or []:
        rows.append(f"Disagree, {cf['year']} {cf['line']}: kept {cf['kept']['mid']:.2f} ({cf['kept']['grade']}, {cf['kept']['basis']}, "
                    f"{cf['kept']['source']}); also on file {cf['other']['mid']:.2f} ({cf['other']['grade']}, {cf['other']['basis']}, "
                    f"{cf['other']['source']}); gap {cf['difference']:+.2f}.")
    for sk in out.get("skipped_rows") or []:
        rows.append(f"Left out: rows line {sk['row']} ({sk['type']} {sk.get('line') or ''} {sk['year'] or ''}): {sk['why']}. "
                    f"Void it and add it again with the right date.")
    rows.append("")
    rows.append("What would make this real, biggest effect first:")
    for g in out["gaps"]:
        rows.append(f"{g['rank']}. {g['effect']} {g['question']}")
    if out.get("change"):
        ch = out["change"]
        f2 = lambda v: "not known" if v is None else f"{v:.2f}"  # noqa: E731
        rows += ["", f"Before and after: today {f2(ch['today_net'][0])} -> {f2(ch['today_net'][1])}; "
                     f"confidence {ch['confidence'][0]} -> {ch['confidence'][1]}; gaps {ch['gaps'][0]} -> {ch['gaps'][1]}."]
    return "\n".join(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the graded year-by-year arc series from rows, meta and a year-end FX table. "
                                             "Exit 0 ok, 2 bad input, 3 refused by a reconciliation check.")
    ap.add_argument("--rows", required=True, help="rows JSONL (balance, net, memo, funding, cash_in, month, spend)")
    ap.add_argument("--meta", required=True, help="meta JSON (kind, currency, as_of, lines, birth, narrative fields)")
    ap.add_argument("--fx", help="year-end FX JSON {base, rates: {CUR: {YEAR: rate}}}")
    ap.add_argument("--birth", help="birth year and month, YYYY-MM (overrides meta.birth)")
    ap.add_argument("--out", help="write the series JSON here (otherwise to stdout)")
    ap.add_argument("--table", action="store_true", help="also print a year table and the gaps list")
    ap.add_argument("--generated-at", help="fixed timestamp for repeatable output (tests)")
    ap.add_argument("--today", help="the date to judge staleness against, YYYY-MM-DD or 'now' (default: meta.today, else the last day of as_of)")
    ap.add_argument("--now", action="store_true", help="print only today's figure, how sure it is and the top three items that would make it real")
    ap.add_argument("--before", help="an earlier series JSON: adds a before-and-after block for today's figure and confidence")
    a = ap.parse_args(argv)
    try:
        blobs = []
        for p in (a.rows, a.meta, a.fx):
            blobs.append(Path(p).read_bytes() if p else b"")
        sha = hashlib.sha256(b"\x00".join(blobs)).hexdigest()
        meta = json.loads(blobs[1].decode("utf-8"))
        fx = json.loads(blobs[2].decode("utf-8")) if a.fx else None
        rows = read_rows(a.rows)
        birth = None
        if a.birth:
            y, _, m = a.birth.partition("-")
            birth = {"year": y, "month": m}
        today = date.today().isoformat() if a.today == "now" else a.today
        out, refused = build(meta, rows, fx, birth, a.generated_at, sha, today)
        if out and a.before:
            out["change"] = compare(json.loads(Path(a.before).read_text(encoding="utf-8")), out)
    except (BadInput, OSError, json.JSONDecodeError, UnicodeDecodeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    if refused:
        print(json.dumps(refused, indent=1))
        for f in refused["findings"]:
            print(f"REFUSED {f['check']}: {f['detail']}", file=sys.stderr)
        return 3
    if a.now:
        print(headline(out))
        for g in out["gaps"][:3]:
            print(f"{g['rank']}. {g['effect']} {g['question']}")
        if a.out:
            Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        return 0
    text = json.dumps(out, indent=1, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8", newline="\n")
        print(table(out) if a.table else json.dumps({"written": a.out, "years": len(out["series"]), "run_id": out["run_id"]}))
    else:
        print(text)
        if a.table:
            print(table(out), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
