#!/usr/bin/env python3
"""Keep the working folder's files: the meta, the readings register and the year-end rates.

Lets Claude write the person's data with plain command-line arguments (no hand-written JSON), so it works where the
only tool allowed is running Python.

  init   --folder F --kind person|company --currency GBP --as-of YYYY-MM [--birth YYYY-MM] [--title T]
         --lines "cash:Cash:liquid,home:Home:illiquid,mortgage:Mortgage,funds:Funds"
  add    --folder F --reading "YEAR|LINE|LOW|MID|HIGH|GRADE|BASIS|SOURCE[|AS_OF][|CURRENCY][|doc=PATH][|val=KIND]"  (repeat --reading)
         [--document PATH]   the paper ONE reading was taken from: its file name and sha256 are stored, nothing is
         copied. With several readings in one call, name the paper on its own reading (doc=PATH); --document is then
         refused, so a paper is never stamped on figures that did not come from it.
  net    --folder F --year YEAR --amount N --grade G --basis B --source S [--document PATH]
  line   --folder F --key home [--label Home] [--liquid yes|no] [--opened 2019] [--closed 2023] [--stale-days 90]
         set or change a line: whether it is cash or sold within days, and the year it was opened or closed
  void   --folder F --row N --reason "wrong year"    take row N out of every build (the register stays append-only)
  rate   --folder F --currency EUR --year 2012 --rate 1.30
  event  --folder F --year 2016 --label "bought a flat"
  place  --folder F --from 2012 --to 2016 --label "City A"
  row    --folder F --type funding --set year=2022 --set when=2022-01 --set "what=Seed note" --set source_kind=outside
         --set amount=500000 --set grade=confirmed --set basis=record --set "source=bank statement" [--document PATH]
         (any row type: funding, cash_in, month, spend, memo; numbers are stored as numbers)
  show   --folder F      the meta, the rates and every row with its number

Grades and bases. confirmed needs basis live (a connected account), record (a dated statement, export or screenshot)
or ledger (the accounting ledger as of its last reconciliation). A remembered figure is basis user-stated ("memory" is
accepted and stored as user-stated) and is inferred; estimate and interpolated are inferred too.
Dates are checked before anything is written: no year after as_of or after today, no impossible date, no reading
dated in the future or before its own year. --today YYYY-MM-DD fixes "today" (tests); the default is the computer's date.

The register (rows.jsonl) is only ever appended to. series_build.py picks one reading per year and line by the sources
rule and shows any disagreement. Exit 0 ok, 2 bad input (nothing written).
"""
import argparse
import hashlib
import json
import sys
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

GRADES = ("confirmed", "inferred", "open")
BASES = ("live", "record", "ledger", "user-stated", "estimate", "interpolated")
ALIASES = {"memory": "user-stated"}
CONFIRMING = ("live", "record", "ledger")
VALUATIONS = ("market", "appraisal", "offer", "book", "cost", "statement")
VERSION = "0.1.11"


class BadInput(Exception):
    pass


def load(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def save(path, obj):
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def amount(text, what):
    try:
        d = Decimal(str(text).replace(",", "").replace("_", ""))
    except InvalidOperation:
        raise BadInput(f"{what}: {text!r} is not a number")
    if not d.is_finite():
        raise BadInput(f"{what}: {text!r} is not a number")
    return int(d) if d == d.to_integral_value() else float(d)


def ym(text, what):
    y, _, m = (text or "").partition("-")
    if not (y.isdigit() and len(y) == 4 and m.isdigit() and 1 <= int(m) <= 12):
        raise BadInput(f"{what} must be YYYY-MM")
    return int(y), int(m)


def grade_basis(grade, basis, what):
    basis = ALIASES.get(basis, basis)
    if grade not in GRADES:
        raise BadInput(f"{what}: grade must be one of {', '.join(GRADES)}")
    if basis not in BASES:
        raise BadInput(f"{what}: basis must be one of {', '.join(BASES)}")
    if grade == "confirmed" and basis not in CONFIRMING:
        raise BadInput(f"{what}: only a document or a live reading confirms a figure (basis live, record or ledger); "
                       f"a {basis} figure is inferred")
    return grade, basis


class Clock:
    """Today and the meta's as_of year, for the date checks."""

    def __init__(self, today, meta):
        self.today = today
        self.as_y = int(str(meta.get("as_of", "9999-12"))[:4]) if meta else 9999

    def year(self, y, what):
        if not isinstance(y, int):
            raise BadInput(f"{what}: the year must be a whole number")
        if y < 1900:
            raise BadInput(f"{what}: the year {y} is not plausible")
        if y > self.today.year:
            raise BadInput(f"{what}: the year {y} is after today ({self.today}); a year-end that has not happened cannot be read")
        if y > self.as_y:
            raise BadInput(f"{what}: the year {y} is after the arc's as_of ({self.as_y}); move as_of first (init --force)")

    def reading_date(self, text, y, what):
        try:
            d = date.fromisoformat(text)
        except ValueError:
            raise BadInput(f"{what}: {text!r} is not a real date (YYYY-MM-DD)")
        if d > self.today:
            raise BadInput(f"{what}: the reading date {d} is after today ({self.today})")
        if d < date(y, 1, 1):
            raise BadInput(f"{what}: the reading date {d} is before the year it reads ({y})")
        return d.isoformat()


def document_ref(path):
    if not path:
        return None
    p = Path(path)
    if not p.is_file():
        raise BadInput(f"--document {path}: no such file")
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return {"name": p.name, "sha256": h.hexdigest()}


def parse_reading(spec, clock):
    parts = [p.strip() for p in spec.split("|")]
    if len(parts) < 8:
        raise BadInput(f"reading {spec!r}: need YEAR|LINE|LOW|MID|HIGH|GRADE|BASIS|SOURCE")
    year, line, lo, mid, hi, grade, basis, source = parts[:8]
    if not year.isdigit():
        raise BadInput(f"reading {spec!r}: year must be a number")
    clock.year(int(year), f"reading {spec!r}")
    grade, basis = grade_basis(grade, basis, f"reading {spec!r}")
    row = {"type": "balance", "year": int(year), "line": line}
    if grade == "open":
        row.update({"low": 0, "mid": 0, "high": 0})
    else:
        row.update({"low": amount(lo or mid, "low"), "mid": amount(mid, "mid"), "high": amount(hi or mid, "high")})
        if not row["low"] <= row["mid"] <= row["high"]:
            raise BadInput(f"reading {spec!r}: need low <= mid <= high")
    row.update({"grade": grade, "basis": basis, "source": source or "not stated"})
    for extra in parts[8:]:
        if not extra:
            continue
        if extra.lower().startswith("doc="):
            row["document"] = document_ref(extra[4:].strip())
        elif extra.lower().startswith("val="):
            v = extra[4:].strip().lower()
            if v not in VALUATIONS:
                raise BadInput(f"reading {spec!r}: val= must be one of {', '.join(VALUATIONS)}")
            row["valuation"] = v
        elif extra[:4].isdigit() and "-" in extra:
            row["as_of"] = clock.reading_date(extra, int(year), f"reading {spec!r}")
        elif extra.isalpha() and len(extra) == 3:
            row["currency"] = extra.upper()
        else:
            raise BadInput(f"reading {spec!r}: extra field {extra!r} is neither an as-of date YYYY-MM-DD nor a currency code nor doc=PATH nor val=VALUATION")
    return row


def yes_no(text, what):
    v = (text or "").strip().lower()
    if v in ("yes", "y", "true", "liquid"):
        return True
    if v in ("no", "n", "false", "illiquid"):
        return False
    raise BadInput(f"{what} must be yes or no")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0] + " Exit 0 ok, 2 bad input.",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("command", choices=("init", "add", "net", "row", "line", "void", "rate", "event", "place", "show"))
    ap.add_argument("--folder", required=True, help="the person's working folder")
    ap.add_argument("--kind", default="person")
    ap.add_argument("--currency")
    ap.add_argument("--as-of")
    ap.add_argument("--birth")
    ap.add_argument("--title")
    ap.add_argument("--lines")
    ap.add_argument("--reading", action="append", default=[])
    ap.add_argument("--document", help="add, net, row: the file the figure was read from (name and sha256 stored)")
    ap.add_argument("--year", type=int)
    ap.add_argument("--amount")
    ap.add_argument("--grade")
    ap.add_argument("--basis")
    ap.add_argument("--source")
    ap.add_argument("--rate")
    ap.add_argument("--label")
    ap.add_argument("--key", help="line: the line's key")
    ap.add_argument("--liquid", help="line: yes (cash or sold within days) or no")
    ap.add_argument("--opened", type=int, help="line: the year the account or holding was opened or bought")
    ap.add_argument("--closed", type=int, help="line: the year it was closed or sold")
    ap.add_argument("--stale-days", type=int, help="line: how many days a current reading stays fresh")
    ap.add_argument("--row", type=int, help="void: the row number to take out (see show)")
    ap.add_argument("--reason", help="void: why")
    ap.add_argument("--from", dest="frm", type=int)
    ap.add_argument("--to", type=int)
    ap.add_argument("--type", help="row: the row type")
    ap.add_argument("--set", action="append", default=[], help="row: key=value (repeat)")
    ap.add_argument("--force", action="store_true", help="init: replace an existing meta.json")
    ap.add_argument("--today", help="the date to check against, YYYY-MM-DD (default: the computer's date)")
    ap.add_argument("--generated-at", help="fixed timestamp for repeatable output (tests)")
    a = ap.parse_args(argv)
    f = Path(a.folder)
    meta_p, rows_p, fx_p = f / "meta.json", f / "rows.jsonl", f / "fx.json"
    try:
        try:
            today = date.fromisoformat(a.today) if a.today else date.today()
        except ValueError:
            raise BadInput("--today must be YYYY-MM-DD")
        meta_now = load(meta_p, None)
        clock = Clock(today, meta_now)
        if a.command == "init":
            if meta_p.exists() and not a.force:
                raise BadInput(f"{meta_p} exists; pass --force to replace it (the register is kept either way)")
            if not (a.currency and a.as_of and a.lines):
                raise BadInput("init needs --currency, --as-of and --lines")
            ay, am = ym(a.as_of, "--as-of")
            if (ay, am) > (today.year, today.month):
                raise BadInput(f"--as-of {a.as_of} is after today ({today})")
            lines = []
            for item in a.lines.split(","):
                key, _, rest = item.partition(":")
                label, _, liq = rest.partition(":")
                if not key.strip():
                    raise BadInput("--lines looks like key:Label[:liquid|illiquid],key:Label")
                ln = {"key": key.strip(), "label": (label or key).strip(), "colour": len(lines) % 5 + 1}
                if liq.strip():
                    ln["liquid"] = yes_no(liq, f"--lines {key}")
                lines.append(ln)
            meta = {"kind": a.kind, "title": a.title or ("Your life arc" if a.kind == "person" else "The company arc"),
                    "subtitle": "Net worth at each year-end, every figure graded.", "as_of": a.as_of, "currency": a.currency.upper(),
                    "scale": 1000, "unit": f"{a.currency.upper()} k", "tolerance": 1, "stale_days": 45, "lines": lines,
                    "events": [], "phases": [], "lanes": [{"key": "place", "label": "Place", "bars": []},
                                                          {"key": "family", "label": "Family", "bars": []},
                                                          {"key": "work", "label": "Work", "bars": []}],
                    "own_accounts": [], "sources": ["confirmed = read from a document or a live account",
                                                    "inferred = remembered or worked out", "open = not known yet"]}
            if a.birth:
                by, bm = ym(a.birth, "--birth")
                if (by, bm) > (today.year, today.month):
                    raise BadInput(f"--birth {a.birth} is after today")
                meta["birth"] = {"year": by, "month": bm}
            f.mkdir(parents=True, exist_ok=True)
            save(meta_p, meta)
            rows_p.touch()
            if not fx_p.exists():
                save(fx_p, {"base": a.currency.upper(), "rates": {}})
            out = {"written": [str(meta_p), str(rows_p), str(fx_p)]}
        elif a.command in ("add", "net", "row", "void"):
            if not rows_p.exists():
                raise BadInput(f"{rows_p} does not exist; run init first")
            doc = document_ref(a.document)
            existing = [x for x in rows_p.read_text(encoding="utf-8").splitlines()]
            if a.command == "void":
                if a.row is None or not 0 < a.row <= len(existing) or not existing[a.row - 1].strip():
                    raise BadInput(f"void needs --row, a row number between 1 and {len(existing)} (see show)")
                new = [{"type": "void", "row": a.row, "reason": a.reason or "not stated"}]
            elif a.command == "row":
                if a.type not in ("funding", "cash_in", "month", "spend", "memo", "net", "balance"):
                    raise BadInput("row needs --type funding, cash_in, month, spend, memo, net or balance")
                r = {"type": a.type}
                for kv in a.set:
                    k, eq, v = kv.partition("=")
                    if not eq or not k.strip():
                        raise BadInput(f"--set {kv!r}: use key=value")
                    k, v = k.strip(), v.strip()
                    if v.lower() in ("true", "false"):
                        r[k] = v.lower() == "true"
                    elif k in ("year", "amount", "burn", "revenue", "low", "mid", "high"):
                        r[k] = amount(v, k)
                    else:
                        r[k] = v
                r["grade"], r["basis"] = grade_basis(r.get("grade"), r.get("basis"), "row")
                if "year" in r:
                    clock.year(r["year"], "row")
                if "month" in r:
                    my, mm = ym(str(r["month"]), "month")
                    clock.year(my, "row")
                    if (my, mm) > (today.year, today.month):
                        raise BadInput(f"row: the month {r['month']} is after today")
                if "as_of" in r:
                    r["as_of"] = clock.reading_date(str(r["as_of"]), int(r.get("year", today.year)), "row")
                if doc:
                    r["document"] = doc
                new = [r]
            elif a.command == "add":
                if not a.reading:
                    raise BadInput("add needs at least one --reading")
                if doc and len(a.reading) > 1:
                    raise BadInput("--document names the paper behind one reading, and this call has "
                                   f"{len(a.reading)}: put doc=PATH on the reading it supports, or use one add call per paper")
                new = [parse_reading(s, clock) for s in a.reading]
                if doc:
                    new[0]["document"] = doc
            else:
                if a.year is None or a.amount is None:
                    raise BadInput("net needs --year, --amount, --grade and --basis")
                clock.year(a.year, "net")
                g, b = grade_basis(a.grade, a.basis, "net")
                new = [{"type": "net", "year": a.year, "amount": amount(a.amount, "amount"), "grade": g,
                        "basis": b, "source": a.source or "not stated"}]
                if doc:
                    new[0]["document"] = doc
            with rows_p.open("a", encoding="utf-8", newline="\n") as h:
                for r in new:
                    h.write(json.dumps(r, ensure_ascii=False) + "\n")
            first = len(existing) + 1
            out = {"appended": len(new), "rows": list(range(first, first + len(new))), "register": str(rows_p)}
        elif a.command == "line":
            if meta_now is None:
                raise BadInput(f"{meta_p} does not exist; run init first")
            if not a.key:
                raise BadInput("line needs --key")
            ln = next((x for x in meta_now.setdefault("lines", []) if x.get("key") == a.key), None)
            if ln is None:
                ln = {"key": a.key, "label": a.label or a.key, "colour": len(meta_now["lines"]) % 5 + 1}
                meta_now["lines"].append(ln)
            if a.label:
                ln["label"] = a.label
            if a.liquid is not None:
                ln["liquid"] = yes_no(a.liquid, "--liquid")
            for k in ("opened", "closed"):
                v = getattr(a, k)
                if v is not None:
                    if not 1900 <= v <= today.year:
                        raise BadInput(f"--{k} {v}: must be a year from 1900 to {today.year}")
                    ln[k] = v
            if ln.get("opened") is not None and ln.get("closed") is not None and ln["closed"] < ln["opened"]:
                raise BadInput("--closed is before --opened")
            if a.stale_days is not None:
                if a.stale_days < 1:
                    raise BadInput("--stale-days must be at least 1")
                ln["stale_days"] = a.stale_days
            save(meta_p, meta_now)
            out = {"line": ln}
        elif a.command == "rate":
            if not (a.currency and a.year and a.rate):
                raise BadInput("rate needs --currency, --year and --rate")
            clock.year(a.year, "rate")
            fx = load(fx_p, None)
            if fx is None:
                raise BadInput(f"{fx_p} does not exist; run init first")
            fx.setdefault("rates", {}).setdefault(a.currency.upper(), {})[str(a.year)] = amount(a.rate, "rate")
            save(fx_p, fx)
            out = {"rate": {a.currency.upper(): {str(a.year): fx["rates"][a.currency.upper()][str(a.year)]}}}
        elif a.command in ("event", "place"):
            if meta_now is None:
                raise BadInput(f"{meta_p} does not exist; run init first")
            if not a.label:
                raise BadInput(f"{a.command} needs --label")
            if a.command == "event":
                if a.year is None:
                    raise BadInput("event needs --year")
                meta_now.setdefault("events", []).append({"t": a.year, "label": a.label})
            else:
                if a.frm is None or a.to is None:
                    raise BadInput("place needs --from and --to")
                lane = next((ln for ln in meta_now.setdefault("lanes", []) if ln.get("key") == "place"), None)
                if lane is None:
                    lane = {"key": "place", "label": "Place", "bars": []}
                    meta_now["lanes"].insert(0, lane)
                lane["bars"].append({"from": a.frm, "to": a.to, "label": a.label, "colour": len(lane["bars"]) % 5 + 1})
            save(meta_p, meta_now)
            out = {"updated": str(meta_p)}
        else:
            rows = []
            if rows_p.exists():
                for i, x in enumerate(rows_p.read_text(encoding="utf-8").splitlines(), 1):
                    if x.strip():
                        try:
                            rows.append(dict(json.loads(x), _row=i))
                        except json.JSONDecodeError:
                            rows.append({"_row": i, "error": "not JSON; void this row"})
            out = {"meta": meta_now, "rows": rows, "fx": load(fx_p, None)}
    except (BadInput, OSError, json.JSONDecodeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    blob = b"\x00".join(p.read_bytes() if p.exists() else b"" for p in (rows_p, meta_p, fx_p))
    sha = hashlib.sha256(blob).hexdigest()
    out.update({"run_id": "rg-" + sha[:12], "inputs_sha256": sha, "script": f"register {VERSION}",
                "generated_at": a.generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
