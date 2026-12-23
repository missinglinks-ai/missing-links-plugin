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
from collections import defaultdict
from pathlib import Path

ODI_FORM = re.compile(r"^(Minimi[sz]e|Increase|Maximi[sz]e|Reduce)\s+the\s+\w+", re.I)
CARD_FIELDS = ("plugin", "job", "situation", "outcomes", "hire", "exceptions", "measurement", "evaluator",
               "decision_rule")
MEASURES = ("hiring", "job", "outcome")

def check_card(card: dict, package: Path | None = None) -> list[tuple[str, str, str]]:
    out = []

    def add(name, ok, detail):
        out.append((name, "PASS" if ok else "FAIL", detail))
    missing = [f for f in CARD_FIELDS if not card.get(f)]
    add("card-fields", not missing, "all present" if not missing else "missing " + ", ".join(missing))
    outcomes = card.get("outcomes") or []
    bad = [o.get("id", "?") for o in outcomes if not ODI_FORM.match(o.get("statement", ""))]
    add("card-outcome-form", outcomes and not bad,
        f"{len(outcomes)} outcome(s) in ODI form" if not bad else "not 'Minimize the ...' form: " + ", ".join(bad))
    rated = [o.get("id", "?") for o in outcomes if o.get("rating") is not None
             and not (isinstance(o["rating"], dict) and o["rating"].get("source") == "customer")]
    add("card-ratings-are-customers", not rated,
        "no rating, or customer ratings only" if not rated else "inferred or unlabelled value stored as a rating: "
        + ", ".join(rated))
    hire = card.get("hire") or {}
    add("card-hire-and-skip", bool(hire.get("hire_when")) and bool(hire.get("skip_when")),
        "hire_when and skip_when both named" if hire.get("hire_when") and hire.get("skip_when")
        else "name both when to hire and when to stay out (near misses)")
    meas = card.get("measurement") or {}
    gaps = [m for m in MEASURES if not meas.get(m)]
    add("card-three-relationships", not gaps,
        "hiring, job and outcome each measured" if not gaps else "no measure for " + ", ".join(gaps))
    exc = card.get("exceptions") or []
    untied = [e.get("id", "?") for e in exc if not e.get("test") or not e.get("consequence")]
    add("card-exceptions-tied", exc and not untied,
        f"{len(exc)} exception(s), each with a consequence and a test" if exc and not untied
        else "each exception needs a consequence and a test: " + (", ".join(untied) or "none listed"))
    if package is not None and exc:
        root = package.resolve()

        def found(test):
            path, _, name = test.partition("::")
            f = (package / path).resolve()
            if root not in f.parents or not f.is_file():
                return False  # outside the package, or no such file
            try:
                tree = ast.parse(f.read_text(encoding="utf-8"), str(f))
            except (SyntaxError, ValueError):
                return False  # Python cannot compile it, so the test could never run
            fns = (ast.FunctionDef, ast.AsyncFunctionDef)

            mods, names, known = set(), set(), set()  # what the file binds, at module level and in order, to unittest and TestCase

            def is_case(b):  # unittest discover runs only classes deriving from TestCase; one base at a time
                if isinstance(b, ast.NamedExpr):  # (Alias := TestCase) is the value it carries
                    return is_case(b.value)
                return ((isinstance(b, ast.Name) and (b.id in names or b.id in known))
                        or (isinstance(b, ast.Attribute) and b.attr == "TestCase"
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
                            # its star binds only these; only TestCase already meaning TestCase stays (either branch keeps it)
                            yield from (u for u in unittest.__all__ if not (u == "TestCase" and u in names))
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
                        if n.module == "unittest" and n.level == 0 and a.name in ("TestCase", "*"):
                            unbind(*(unittest.__all__ if a.name == "*" else [bound]))  # its star binds only these
                            names.add("TestCase" if a.name == "*" else bound)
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
        lost = [e["test"] for e in exc if e.get("test") and not found(e["test"])]
        add("card-exception-tests-exist", not lost,
            "every exception test is a test inside the package" if not lost else "not found: " + ", ".join(lost))
    elif exc:
        out.append(("card-exception-tests-exist", "UNRUN", "no --package given; the tests were not looked for"))
    return out

def score(rows: list[dict], min_pairs: int = 2) -> list[dict]:
    seen, cells = set(), defaultdict(list)
    for i, r in enumerate(rows, 1):
        if "source" not in r:
            raise ValueError(f"row {i}: no source marker; mark each row \"source\": \"customer\" or leave it out of the score")
        if r["source"] != "customer":
            raise ValueError(f"row {i}: source {r.get('source')!r} is not a customer rating")
        key = (r["segment"], r["participant"], r["outcome"])
        if key in seen:
            raise ValueError(f"row {i}: duplicate answer for one participant and outcome")
        seen.add(key)
        imp, sat = int(r["importance"]), int(r["satisfaction"])
        if not (1 <= imp <= 5 and 1 <= sat <= 5):
            raise ValueError(f"row {i}: ratings run 1 to 5")
        cells[(r["outcome"], r["segment"])].append((imp, sat))
    out = []
    for (outcome, segment), pairs in sorted(cells.items()):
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
            results = check_card(json.loads(args.card.read_text(encoding="utf-8")), args.package)
            for name, state, detail in results:
                print(f"{state:5} {name}: {detail}")
            return 1 if any(st == "FAIL" for _, st, _ in results) else 0
        rows = [json.loads(line) for line in args.ratings.read_text(encoding="utf-8").splitlines() if line.strip()]
        table = score(rows, args.min_pairs)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"input: {exc}", file=sys.stderr)
        return 2
    for r in table:
        o = "-" if r["opportunity"] is None else r["opportunity"]
        print(f"{r['outcome']:8} {r['segment']:12} pairs {r['pairs']:3}  I {r['importance']}  S {r['satisfaction']}"
              f"  opportunity {o} {r['note']}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
