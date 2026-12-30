#!/usr/bin/env python3
"""Job cards and opportunity scores for a plugin, in Outcome-Driven Innovation (ODI) form.

    python odi_eval.py check-card <job.json> [--package <plugin dir>]
    python odi_eval.py score <ratings.jsonl> [--min-pairs 2]

`check-card` fails a card with a missing field, outcomes not in ODI form, an unlabelled or inferred rating, or an exception
test that is not a test in a Python file inside the package that compiles. `score`: per outcome and segment, I and S = 10 x share
rating 4 or 5, Opportunity = I + max(I - S, 0); it refuses a row not marked "source": "customer" and a duplicate answer, and
prints no score below --min-pairs. It ranks where to look; it is not a plugin performance. Exit: 0 clean, 1 failed, 2 bad input.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import unittest
import warnings
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ODI_FORM = re.compile(r"^(Minimi[sz]e|Increase|Maximi[sz]e|Reduce)\s+the\s+\w+", re.I)
CARD_FIELDS = ("plugin", "job", "situation", "outcomes", "hire", "exceptions", "measurement", "evaluator",
               "decision_rule")
MEASURES = ("hiring", "job", "outcome")
CASES = ("TestCase", "IsolatedAsyncioTestCase")  # the classes of unittest that a test class derives from

def check_card(card: dict, package: Path | None = None) -> list[tuple[str, str, str]]:
    out = []

    def add(name, ok, detail):
        out.append((name, "PASS" if ok else "FAIL", detail))
    card = filled("the card", card, dict)
    hire, meas = (filled(f"the field {f!r}", card.get(f), dict) for f in ("hire", "measurement"))
    outcomes, exc = ([(f"{one} {i}", filled(f"{one} {i}", x, dict)) for i, x in enumerate(filled(f"the field '{one}s'", card.get(one + "s"), list), 1)]
                     for one in ("outcome", "exception"))  # each with its place, which names it in a message: an id is the card's own word
    missing = [f for f in CARD_FIELDS if not card.get(f)]
    add("card-fields", not missing, "all present" if not missing else "missing " + ", ".join(missing))
    bad = [place for place, o in outcomes if not ODI_FORM.match(filled(f"the statement of {place}", o.get("statement"), str))]
    add("card-outcome-form", outcomes and not bad,
        f"{len(outcomes)} outcome(s) in ODI form" if not bad else "not 'Minimize the ...' form: " + ", ".join(bad))
    rated = [place for place, o in outcomes if o.get("rating") is not None
             and not (isinstance(o["rating"], dict) and o["rating"].get("source") == "customer")]
    add("card-ratings-are-customers", not rated,
        "no rating, or customer ratings only" if not rated else "inferred or unlabelled value stored as a rating: "
        + ", ".join(rated))
    add("card-hire-and-skip", bool(hire.get("hire_when")) and bool(hire.get("skip_when")),
        "hire_when and skip_when both named" if hire.get("hire_when") and hire.get("skip_when")
        else "name both when to hire and when to stay out (near misses)")
    gaps = [m for m in MEASURES if not meas.get(m)]
    add("card-three-relationships", not gaps,
        "hiring, job and outcome each measured" if not gaps else "no measure for " + ", ".join(gaps))
    tests = [(f"the test of {place}", filled(f"the test of {place}", e.get("test"), str)) for place, e in exc]
    untied = [place for (place, e), (_, test) in zip(exc, tests) if not test or not e.get("consequence")]
    add("card-exceptions-tied", exc and not untied,
        f"{len(exc)} exception(s), each with a consequence and a test" if exc and not untied
        else "each exception needs a consequence and a test: " + (", ".join(untied) or "none listed"))
    if package is not None and exc:
        def found(test):
            path, _, name = test.partition("::")
            try:
                root, f = package.resolve(), (package / path).resolve()
                if root not in f.parents or not f.is_file():
                    return False  # outside the package, or no such file
                with warnings.catch_warnings():  # one of Python's own, on an escape such as \d, shows the file's name and the line
                    warnings.simplefilter("ignore")
                    source = f.read_bytes()
                    compile(source, str(f), "exec", dont_inherit=True)  # stops also at what ast.parse lets pass, such as a return outside a function
                    tree = ast.parse(source, str(f))
            except (OSError, RuntimeError, SyntaxError, ValueError, MemoryError):
                # no file can have that name, or Python cannot read or compile it, so the test could never run. Links in a ring are a RuntimeError
                # up to Python 3.12; what is nested too deeply is one everywhere, or a MemoryError
                return False
            fns = (ast.FunctionDef, ast.AsyncFunctionDef)

            mods, names, known = set(), set(), set()  # what the file binds, at module level and in order, to unittest and its case classes

            def is_case(b):  # unittest discover runs only classes deriving from TestCase; one base at a time
                if isinstance(b, ast.NamedExpr):  # (Alias := TestCase) is the value it carries
                    return is_case(b.value)
                return ((isinstance(b, ast.Name) and (b.id in names or b.id in known))
                        or (isinstance(b, ast.Attribute) and b.attr in CASES
                            and isinstance(b.value, ast.Name) and b.value.id in mods))

            def unbind(*ids):  # a later top-level binding of a name ends what it meant before
                if "*" in ids:  # a star import from another module may replace any name
                    mods.clear(), names.clear(), known.clear(), cases.clear()
                for i in ids:
                    mods.discard(i)
                    names.discard(i)
                    known.discard(i)
                    cases[:] = [c for c in cases if c.name != i]  # a rebound class name is no longer that test class

            cases = []

            def rebinds(node):  # every name a compound statement may bind, delete or define; nested bodies are not entered
                if isinstance(node, (*fns, ast.ClassDef)):
                    yield node.name
                    if isinstance(node, ast.ClassDef):  # what runs at module scope: decorators, bases, keywords
                        outer = [*node.decorator_list, *node.bases, *(k.value for k in node.keywords)]
                    else:  # decorators, defaults and annotations; the body is not entered
                        a = node.args
                        every = [*a.posonlyargs, *a.args, *a.kwonlyargs, *filter(None, (a.vararg, a.kwarg))]
                        outer = [*node.decorator_list, *a.defaults, *filter(None, a.kw_defaults), node.returns,
                                 *(x.annotation for x in every)]
                    for e in filter(None, outer):
                        yield from rebinds(e)
                    return
                if isinstance(node, ast.Lambda):  # the body binds inside the lambda; defaults run here
                    for e in (*node.args.defaults, *filter(None, node.args.kw_defaults)):
                        yield from rebinds(e)
                    return
                if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):  # a generator may be consumed at once
                    for x in ast.iter_child_nodes(node):  # loop variables are local; only a walrus binds out here
                        for y in ([x] if not isinstance(x, ast.comprehension) else [x.iter, *x.ifs]):
                            yield from rebinds(y)
                    return
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    for a in node.names:
                        if a.name == "*" and node.module == "unittest" and node.level == 0:
                            # its star binds only these; a case class already meaning one stays (either branch keeps it)
                            yield from (u for u in unittest.__all__ if not (u in CASES and u in names))
                        else:
                            yield "*" if a.name == "*" else a.asname or a.name.split(".")[0]
                    return
                if isinstance(node, ast.AnnAssign) and node.value is None:  # a bare annotation binds nothing
                    yield from rebinds(node.annotation)
                    if not isinstance(node.target, ast.Name):  # but a subscript or attribute target is evaluated
                        yield from rebinds(node.target)
                    return
                if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
                    yield node.id
                for field in ("name", "rest"):  # except-as, match capture patterns
                    if isinstance(getattr(node, field, None), str):
                        yield getattr(node, field)
                for child in ast.iter_child_nodes(node):
                    yield from rebinds(child)

            def tests_in(c):  # and only methods whose names start with "test"
                return [n.name for n in c.body if isinstance(n, fns) and n.name.startswith("test")]
            for n in tree.body:  # in file order: a class counts by what its bases meant when it was defined
                if isinstance(n, ast.Import):
                    for a in n.names:
                        bound = a.asname or a.name.split(".")[0]
                        unbind(bound)
                        if a.name == "unittest" or (a.asname is None and a.name.startswith("unittest.")):
                            mods.add(bound)
                elif isinstance(n, ast.ImportFrom):
                    for a in n.names:
                        bound = a.asname or a.name
                        if n.module == "unittest" and n.level == 0 and a.name in (*CASES, "*"):
                            unbind(*(unittest.__all__ if a.name == "*" else [bound]))  # its star binds only these
                            names.update(CASES if a.name == "*" else [bound])
                        else:
                            unbind(bound)
                elif isinstance(n, ast.ClassDef):
                    for d in n.decorator_list:  # decorators run before the bases are read
                        unbind(*rebinds(d))
                    counts = False
                    aliases = set()  # walrus targets that mean TestCase once the bases are read
                    for b in n.bases:  # left to right: a walrus in one base rebinds names seen by the next
                        counts = counts or is_case(b)
                        chain, e = [], b  # (A := (B := TestCase)) binds both names to what the innermost value means
                        while isinstance(e, ast.NamedExpr):
                            chain.append(e.target.id)
                            e = e.value
                        chain = chain if is_case(e) else []
                        gone = set(rebinds(b))
                        unbind(*gone)
                        aliases = (aliases - gone) | set(chain)
                        names.update(chain)  # the next base sees them
                    unbind(*rebinds(n))
                    names.update(aliases - {n.name})
                    if counts:
                        cases.append(n)
                        known.add(n.name)
                else:  # defs, compound and simple statements share one scope walk
                    unbind(*rebinds(n))
            parts = name.split("::") if name else []
            if not parts:
                return any(tests_in(c) for c in cases)
            if len(parts) == 2:  # a top-level function is never run by unittest, so path::name alone is not found
                return any(c.name == parts[0] and parts[1] in tests_in(c) for c in cases)
            return False
        try:
            lost = [place for place, test in tests if test and not found(test)]
        except RecursionError:  # Python compiles it, and one line of it holds some thousand parts, each inside the next
            raise ValueError("a test file is nested too deeply to look through") from None
        add("card-exception-tests-exist", not lost,
            "every exception test is a test inside the package" if not lost else "not found: " + ", ".join(lost))
    elif exc:
        out.append(("card-exception-tests-exist", "UNRUN", "no --package given; the tests were not looked for"))
    return out

RATING_FIELDS = ("outcome", "segment", "participant", "importance", "satisfaction")
# the fields of a ratings file and of a job card
FIELDS = {*RATING_FIELDS, "source", *CARD_FIELDS, *MEASURES, "id", "statement", "rating", "hire_when", "skip_when", "consequence", "test"}

def called(name: str) -> str:
    """A field in a message: by its name where it is one of those. Any other name is the file's own and can hold a person's details, as every value can."""
    return f"the field {name!r}" if name in FIELDS else "a field"

def kind(value) -> str:
    """What stands in a field, for a message. The value itself is not shown."""
    return ("true or false" if isinstance(value, bool) else "a list" if isinstance(value, list) else "a map" if isinstance(value, dict)
            else "null" if value is None else "a number" if not isinstance(value, str) else "a text" if value.strip() else "a blank text")

def filled(where: str, value, needed: type):
    """A value that the check of a job card looks into. Null, 0, false and what is empty are nothing filled in; anything else of another kind is
    refused by its place."""
    if value and not isinstance(value, needed):
        raise ValueError(f"{where} is {kind(value)}; it must be {'a text' if needed is str else kind(needed())}")
    return value or needed()

class NoValue(str):
    """NaN, Infinity or -Infinity: Python alone reads them, and JSON does not have them."""

def read_json(text: str, **more):
    """JSON as it is meant: a word that it does not have is refused by the field it stands in, and so is a field that stands twice, of which
    Python alone keeps the last without a word."""
    def word_in(value):
        return value if isinstance(value, NoValue) else next(filter(None, map(word_in, value)), None) if isinstance(value, list) else None
    def fields(pairs):
        found = {}
        for name, value in pairs:
            if name in found:
                raise ValueError(f"{called(name)} stands twice")
            if word_in(value):
                raise ValueError(f"{called(name)} holds {word_in(value)}, which is no value in JSON")
            found[name] = value
        return found
    try:
        value = json.loads(text, parse_constant=NoValue, object_pairs_hook=fields, **more)
        if word_in(value):
            raise ValueError(f"{word_in(value)} is no value in JSON")
        return value
    except RecursionError:
        raise ValueError("its lists and maps are nested too deeply to read") from None

class Typed(Decimal):
    """A number of either file, exact and shown as it was typed: to Python alone 4.0000000000000001 is 4, and -0 and 1e-500 are 0."""
    def __new__(cls, typed: str):
        try:
            number, kept = super().__new__(cls, typed), True
        except ArithmeticError:  # an exponent of about 19 digits or more: infinite or 0, as JSON.parse has it
            number, kept = super().__new__(cls, float(typed)), False
        number.typed, number.kept = typed, kept
        return number

    def __bool__(self) -> bool:  # by its digits, so also where the exponent is too long
        return re.match("[^eE]*[1-9]", self.typed) is not None

    def __repr__(self) -> str:
        return self.typed
    __str__ = __repr__

WHOLE = re.compile(r"[^\S\x1c-\x1f]*[+-]?\d+(?:_\d+)*[^\S\x1c-\x1f]*")  # a text that int() takes; it stops at 4,300 digits, and Decimal does not

def rating(where: str, field: str, value) -> int:
    """A rating as a whole number from 1 to 5, also where it is typed as "05"; 4.5, true or "often" is refused by name,
    never cut or guessed."""
    number = value if not isinstance(value, str) else Decimal(value) if WHOLE.fullmatch(value) else None
    if isinstance(number, bool) or number not in (1, 2, 3, 4, 5):
        raise ValueError(f"{where}: {field} is not a whole number from 1 to 5 (it is {kind(value)})")
    return int(number)

def label(where: str, field: str, value):
    """The name of an outcome, a segment or a participant as it was typed: the number 7 and the text "7" are two names.
    Null, a blank text, a list, a map or true/false is refused by name, and so is a number that could not be told from another
    one, and half of a character (\\ud800), which cannot be printed."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)) or not str(value).strip():
        raise ValueError(f"{where}: {field} is {kind(value)}; it must be one name or number")
    if not getattr(value, "kept", True):
        raise ValueError(f"{where}: {field} is a number whose exponent is too long to tell it from another one; put it in quotes")
    if isinstance(value, str) and re.search("[\ud800-\udfff]", value):
        raise ValueError(f"{where}: {field} has half of a character in it")
    return value

def score(rows: list[dict], min_pairs: int = 2, places: list[str] | None = None) -> list[dict]:
    """The score per outcome and segment. `places` says where each row stands (line 3), one for each, for the message about a bad one."""
    seen, cells = set(), defaultdict(list)
    for where, r in zip([f"row {i}" for i in range(1, len(rows) + 1)] if places is None else places, rows, strict=True):
        if not isinstance(r, dict):
            raise ValueError(f"{where}: not a JSON object (it is {kind(r)})")
        if "source" not in r:
            raise ValueError(f"{where}: no source marker; mark each row \"source\": \"customer\" or leave it out of the score")
        if r["source"] != "customer":
            raise ValueError(f"{where}: its source is not \"customer\" (it is {kind(r['source'])}), so it is not a customer rating")
        gone = [k for k in RATING_FIELDS if k not in r]
        if gone:
            raise ValueError(f"{where}: no {' and no '.join(gone)}; each row needs {', '.join(RATING_FIELDS)} and source")
        key = segment, _, outcome = tuple(label(where, k, r[k]) for k in ("segment", "participant", "outcome"))
        if key in seen:
            raise ValueError(f"{where}: duplicate answer for one participant and outcome")
        seen.add(key)
        imp, sat = rating(where, "importance", r["importance"]), rating(where, "satisfaction", r["satisfaction"])
        cells[(outcome, segment)].append((imp, sat))
    out = []
    for (outcome, segment), pairs in sorted(cells.items(), key=lambda c: [str(x) for x in c[0]]):
        n = len(pairs)
        row = {"outcome": outcome, "segment": segment, "pairs": n}
        if n < min_pairs:
            row.update(importance=None, satisfaction=None, opportunity=None, note=f"fewer than {min_pairs} pairs")
        else:
            i = round(10 * sum(1 for a, _ in pairs if a >= 4) / n, 1)
            s = round(10 * sum(1 for _, b in pairs if b >= 4) / n, 1)
            row.update(importance=i, satisfaction=s, opportunity=round(i + max(i - s, 0), 1), note="")
        out.append(row)
    return sorted(out, key=lambda r: -(r["opportunity"] or -1))

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check-card")
    c.add_argument("card", type=Path)
    c.add_argument("--package", type=Path)
    s = sub.add_parser("score")
    s.add_argument("ratings", type=Path)
    s.add_argument("--min-pairs", type=int, default=2)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "check-card":
            results = check_card(read_json(args.card.read_text(encoding="utf-8"), parse_float=Typed, parse_int=Typed), args.package)
            for name, state, detail in results:
                print(f"{state:5} {name}: {detail}")
            return 1 if any(st == "FAIL" for _, st, _ in results) else 0
        rows, places = [], []
        for i, line in enumerate(re.split(rb"\r\n?|\n", args.ratings.read_bytes()), 1):
            try:
                text = line.decode("utf-8")
                if text.strip(" \t"):  # any other line is read or named: JSON has no further kind of space inside a line
                    rows.append(read_json(text, parse_float=Typed, parse_int=Typed))
                    places.append(f"line {i}")
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {i} is not JSON ({exc})") from None
            except ValueError as exc:
                raise ValueError(f"line {i}: {exc}") from None
        table = score(rows, args.min_pairs, places)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"input: {exc}", file=sys.stderr)
        return 2
    for r in table:  # a name typed as text stands in quotes: 7 and '7' are two
        o = "-" if r["opportunity"] is None else r["opportunity"]
        print(f"{r['outcome']!r:8} {r['segment']!r:12} pairs {r['pairs']:3}  I {r['importance']}  S {r['satisfaction']}"
              f"  opportunity {o} {r['note']}")
    return 0

if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")  # a character that the screen cannot show is printed as its escape
    sys.exit(main())
