#!/usr/bin/env python3
"""arc_render.py - render a person arc or a company arc as one self-contained, light-and-dark HTML page.

    python arc_render.py series.json page.html [--tokens their.css] [--forward forward.json]

The input is the series JSON written by series_build.py (see the examples in ../assets). "kind" switches the sections:
  person   life on one line (places, family, work), the arc with ages from the birth month, eras, what it was made of,
           household spending, next ten years, the year table with grades, the gaps
  company  the arc of net assets with pivots as phases, eras, what it was made of, funding by source (a management view;
           the books are never changed), monthly burn with a 3-month average and revenue, the year table, the gaps
  --forward (or a "forward" key in the input) adds "The way forward": the history to today, then the paths to the goal,
           all starting at today's point, the plan worked back from the goal, and the company's chart when given.

The page carries its CSS and JS inline, uses no web font, no external file and makes no network request.
It wears the shared Missing Links look (look.py); with --tokens the user's own colours win, and the mark stays off.
Exit codes: 0 ok, 2 bad input, 3 refused (a forward path does not start at today's point). Standard library only.
"""
import argparse
import html
import json
import bisect, math, re
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
if __name__ == "__main__":
    sys.dont_write_bytecode = True  # nothing is written beside the scripts. Whoever loads this one keeps their own way
import arc_forward  # noqa: E402
import look  # noqa: E402
from arc_forward import across, apart, ends, moment, shorten, width  # noqa: E402

ASSETS = HERE.parent / "assets"
GRADES = ("confirmed", "inferred", "open")
esc = lambda s: html.escape(str(s), quote=True)  # noqa: E731
styled = lambda x, names: next((n for n in names if str(x).split()[:1] == [n]), 0)  # noqa: E731 for a class: only what arc.css has a look for, so no word of a file makes one of its own, such as "narrow"


class BadInput(ValueError):
    pass


def age_at(by, bm, year, month):
    return year - by - (1 if month < bm else 0)


def lacking(row):  # what "partial" gives of a year that is not known, with the lines that its sum is without: those it names, or else the open ones. None for a year that is known, whose "partial" is not read. Not known is one whose "net" is null, as series_build.py writes it, and one that leaves "net" out where no line has a figure, or where "partial" gives a sum of some lines only, or one that is no number, at which the page stops
    ls, part = row.get("lines") or {}, some if isinstance(some := row.get("net") is None and row.get("partial"), dict) and (some.get("net") is not None or arc_forward.says(some.get("without"))) else {}
    shut = [k for k, v in ls.items() if v.get("grade") == "open"]; lacks = [n for n in part["without"] if arc_forward.says(n)] if arc_forward.says(part.get("without")) else shut
    return {**part, "without": lacks or ["any line"] * (not ls and not part.get("net"))} if row.get("net") is None and ("net" in row or len(shut) == len(ls) or part and (lacks or not arc_forward._num(part.get("net", 0)))) else None


def year_series(d):
    """Rows for drawing. Uses net/low/high from series_build when present; otherwise sums the lines."""
    out = []
    birth = d.get("birth")
    as_of = str(d.get("as_of", ""))
    if not re.fullmatch("(?!0000)[0-9]{4}-(0[1-9]|1[0-2])", as_of):  # both as series_build.py asks, and no year 0
        raise BadInput("as_of must be YYYY-MM")
    if birth not in (None, "", {}) and (not isinstance(birth, dict) or birth.get("year") is None or isinstance(m := birth.get("month"), bool) or m not in range(1, 13) or arc_forward.exact(m) % 1):  # true is no 1, and 12.0000000000000001 no 12. One with nothing in it, {}, is none, but false, 0 and [] are no birth
        raise BadInput('"birth" must have its year, and its month from 1 to 12, or be left out')
    as_y, as_m = int(as_of[:4]), int(as_of[5:])
    add = lambda cells, key="mid": sum((Fraction(arc_forward.exact(v.get(key, v["mid"]))) for v in cells), Fraction(0))  # noqa: E731  to the last digit: what a computer adds one by one can end beside the sum
    named = lambda k, names: any(n in [*names] for n in (k, *(ln.get("label") for ln in d.get("lines") or [] if ln.get("key") == k)))  # noqa: E731  whether a line is among these names, by its key or its label
    for row in d.get("series") or []:
        ls = row.get("lines") or {}
        for k, v in ls.items():
            if v.get("grade") not in GRADES:
                raise BadInput(f"{row.get('year')} {k}: grade must be one of {', '.join(GRADES)}")
        part = lacking(row); given = {"low": 0, "high": 0, **part} if part else row  # a year that is not known needs no range
        if part and "net" not in part:  # a sum that the page adds up is without the open lines too, and names each line once
            by_line = {next((ln.get("key") for ln in d.get("lines") or [] if n in (ln.get("key"), ln.get("label"))), n): n for n in part["without"][::-1]}; part["without"] = [*by_line.values()][::-1] + [k for k, v in ls.items() if v["grade"] == "open" and not named(k, part["without"])]
        sums = {end: add([v for k, v in ls.items() if not part or not named(k, part["without"])], key) for key, end in (("mid", "net"), ("low", "low"), ("high", "high")) if end not in given}  # what the file gives is taken as it stands
        read = {end: arc_forward.Typed(arc_forward.digits(x)) for end, x in sums.items()}; net, low, high = (None if part else read.get(end, row.get(end)) for end in ("net", "low", "high"))
        if not part and "net" in row and (full := [sums[end] if end in sums else Fraction(arc_forward.exact(row[end])) for end in ("low", "net", "high")]) != sorted(full):  # a total that the file gives is its own range, where the file gives none and it lies beside what the lines add to: no page shows what that is
            low, high, sums = *(net if end in sums else own for end, own in (("low", low), ("high", high))), {}
        if wrong := [x for x in sums.values() if abs(x) > arc_forward.MOST or x and not float(x)]:  # a sum has the limits of a line
            raise BadInput(f"what the lines of {row['year']} add up to is {'larger than any sum of money' if abs(wrong[0]) > 1 else 'so small that a computer makes 0 of it'}, so no chart can show it; correct them first")
        grade = row.get("grade") or GRADES[max(GRADES.index(v["grade"]) for v in ls.values())]
        age = row.get("age")
        if age is None and birth:
            age = age_at(birth["year"], birth["month"], row["year"], as_m if row["year"] == as_y else 12)
        bases = {}
        for v in ls.values():
            b = v.get("basis", "estimate")
            bases[b] = bases.get(b, 0) + 1
        out.append(dict(year=row["year"], age=age, net=net, low=low, high=high, grade=grade, memo=None if net is None else row.get("memo"), without=[k for k, v in ls.items() if (named(k, part["without"]) if part else "net" in sums and not v["mid"])],  # the memo of a year without a total has no place on the chart. And its figure is known to be without these lines: with a total of its own, the file does not say
                        lines={k: v["mid"] for k, v in ls.items()}, cells=ls, bases=bases,
                        confidence=row.get("confidence"), stale=[k for k, v in ls.items() if v.get("stale")],
                        known=net is not None, partial={**part, **read} if part else row.get("partial")))
    if len(out) < 2:
        raise BadInput("the series needs at least two years")
    if out[-1]["year"] != as_y:  # the page shows the last row as now, and a plan starts at it
        raise BadInput(f"the history ends in {out[-1]['year']}, but as_of is {as_of}; its last row stands for today, so it has to be the year {as_y}: build it again with series_build.py")
    return out


def runs(S):
    """Consecutive years that have a total; a year with an open line breaks the curve instead of reading as zero."""
    out, cur = [], []
    for o in S:
        if o["known"]:
            cur.append(o)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def nice(lo, hi, steps=8):
    span = hi - lo if hi - lo > 4e-6 else 1  # the numbers of a scale have six digits after the point: what is less than they tell apart lies on its 0
    raw = span / steps
    mag = 10 ** len(str(int(raw))) / 10 if raw >= 1 else 1
    while raw < mag / 10:
        mag /= 10
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


def fmtv(v):
    return f"{v:g}" if abs(v) >= 1e-9 else "0"


# ---------------- one drawing for a wide screen, one for a phone ----------------
PHONE = {"W": (PHONE_W := 352), "H": 340, "fs": {"ax": 12, "cap": 12, "lab": 12}}  # a phone's own drawing: one unit is about one pixel on a phone, so its letters stay readable. The rest is for the plan's two charts


def screens(draw):
    """Both drawings of one chart. The page shows the one that suits the screen (arc.css)."""
    return f'<div class="wide">{draw(False)}</div><div class="narrow">{draw(True)}</div>'


def left_room(lo, hi, st, size, word):
    """The room a chart keeps at its left edge: for the longest number of its scale, and half of a label under it."""
    return math.ceil(max([word / 2] + [8 + width(fmtv(round(lo + i * st, 6)), size) for i in range(int(round((hi - lo) / st)) + 1)]))


def year_step(n, room, word):
    """Every how many years a year label fits: n years over room units, each label word units wide."""
    return next((k for k in (1, 2, 5, 10, 20, 50) if room / max(n - 1, 1) * k >= word), 100)


def labelled(xs, every, word):
    """Which years carry their label, given where each stands, for rows may skip years: the last, the first, then every so many, and none that touches another."""
    return apart([(n := len(xs)) - 1, 0, *range(every, n - every, every)], word - 0.01, lambda i: xs[i])


def name_spots(marks, left, W, ceiling, floor):
    """Where the names of the events stand over the curve, given as (x, top of the curve, words): (centre, foot, width) of each. A name is as near to its event as it can be without running into the scale or off the chart, and takes the second of two heights when the one before it is close."""
    out, last, level = [], -1e9, 0
    for x, top, words in marks:
        x = min(max(x, left + (w := width(words, 10.5) + 2) / 2), W - w / 2); level, last = (level + 1) % 2 if x - last < w * 1.25 else 0, x; out.append((x, max(min(top - 24 - level * 16, floor), ceiling), w))
    return out


def crowded(names, left, W):
    """Whether two of these names touch, or one is wider than the chart is beside its scale."""
    return any(x - w / 2 < left - 0.01 or x + w / 2 > W for x, _, w in names) or any(abs(x - u) < (w + z) / 2 + 4 and abs(y - v) < 13 for i, (x, y, w) in enumerate(names) for u, v, z in names[:i])


def spread(xs, first, last, step):
    """The places xs, moved so far that each stands step or more from the one before it, between first and last. Too many for that share the room evenly."""
    step, out = min(step, (last - first) / max(len(xs) - 1, 1)), []
    for x in xs:
        out.append(max(x, out[-1] + step if out else first))
    return [min(x, last - step * (len(xs) - 1 - i)) for i, x in enumerate(out)]


def number_spots(xs, first, W, r):
    """Where the numbers of the events stand over the curve, each in a ring of radius r, whole and apart: (x, row) of each, and how many rows it takes."""
    first, step, end, out = max(first, r + 0.5), 2 * r + 2, W - r - 0.5, [(0.0, 0)] * len(xs); rows = -(-len(xs) // (int((end - first) // step) + 1)) or 1
    for row in range(rows):
        for i, x in zip(range(row, len(xs), rows), spread(xs[row::rows], first, end, step)):
            out[i] = (x, row)
    return out, rows


def letters(i):
    """The letters of phase i on a phone: A to Z, then AA, AB and on, so no two phases share one."""
    out = ""
    while i >= 0:
        out, i = chr(65 + i % 26) + out, i // 26 - 1
    return out


def foot_spots(marks, taken, edge, size):
    """The letters at the foot of a chart, given as (centre, letters): each comes back as (centre, row, letters), none left of the edge, though its outline reaches 1.5 further, and in the lowest row where it touches no other, nor what is taken in the first row, given as (left, right): a name, or the ? of a blank year."""
    rows, out = [list(taken)], []
    for x, m in sorted(marks):
        a, b = (x := max(x, edge + (half := width(m, size) / 2))) - half, x + half; r = next((k for k, taken in enumerate(rows) if all(b + 2 <= left or right + 2 <= a for left, right in taken)), len(rows))
        rows += [[]] * (r == len(rows)); rows[r].append((a, b)); out.append((x, r, m))
    return out


def keys(rows):
    """The words a chart has no room for, under it: (mark, words)."""
    return '<ul class="keys">' + "".join(f"<li><b>{esc(m)}</b> {esc(t)}</li>" for m, t in rows) + "</ul>" if rows else ""


# ---------------- chart 1: the arc ----------------
def chart_arc(d, S, phone=False):
    W, H, L0, R0, T0, B0, size = (PHONE_W, 340, 34, 22, 34, 50, 12) if phone else (960, 400, 60, 20, 40, 56, 11)
    x0, x1 = S[0]["year"], S[-1]["year"]
    K = [o for o in S if o["known"]] or [dict(S[-1], net=0, low=0, high=0)]
    vals = [o["low"] for o in K] + [o["high"] for o in K] + [o["net"] + (o["memo"] or 0) for o in K]
    st = nice(min(vals + [0]), max(vals + [0]))
    lo, hi = min(0, (min(vals) // st) * st), (max(vals) // st + 1) * st
    S = [dict(o, age=o["age"] if o["age"] is None else shorten(o["age"], W / 4, size)) for o in S]  # a number, but a file may hold words there
    word = max(width(w, size) for o in S for w in (o["year"], "" if o["age"] is None else f'age {o["age"]}')) + 6  # a label
    L0, R0 = max(0 if phone else L0, left_room(lo, hi, st, size, word)), max(R0, math.ceil(word / 2))
    X = lambda y: L0 + (y - x0) / max(x1 - x0, 1) * (W - L0 - R0)  # noqa: E731
    events = sorted(d.get("events", []), key=lambda e: arc_forward.exact(arc_forward.own(e["t"])))
    places, said = [min(max(X(e["t"]), L0 - 4), W - 1) for e in events], [str(e["label"]) + (f" (before {x0})" if e["t"] < x0 else f" (after {x1})" if e["t"] >= x1 + 1 else "") for e in events]  # one before the first year stands just beside it, clear of the scale, and one from after the last year's point where the scale puts it, at most at the edge. One from outside the chart's years says so by the first or the last of them: when it was is not told, as of no other event but by its place
    Y = lambda v: T0 + (hi - v) / (hi - lo) * (H - T0 - B0)  # noqa: E731
    near, top = [min(K, key=lambda o: abs(o["year"] - arc_forward.own(e["t"]))) for e in events], lambda o: min(Y(o["net"]), Y(o["high"])); blanks = apart((unknown := [X(o["year"]) for o in S if not o["known"]])[-1:] + unknown, 10)  # a ? where a year has no total, and where several stand close, as many as have room, the last and the first before the others: the note over the charts has them all
    caps, drawn = 22 if blanks and not phone else 8, [(i, p if arc_forward.had_room(p, x0, x1, x1, 60, 940) / 6.2 >= min(len(str(p["label"])), 5) else {**p, "label": ""}, a, b) for i, p in enumerate(d.get("phases", [])) for a, b in [(max(p["from"], x0), min(p["to"], x1))] if b > a]  # the captions of the phases stand over the ? marks, and the names of the events keep clear of both. A phase has a name only where the wide drawing always had the room for five letters of it, or for all of a shorter one (see had_room)
    marks = {letters(n) for n in range(len(drawn))} | {str(n + 1) for n in range(len(events))}  # a name that is one of these, a single sign or none of letters and figures, alone or before a colon, could be taken for another's mark: it stands behind its own letter
    alike = lambda x, own=None: (w := re.sub(r"[\W_]", "", re.split("[:\uff1a]", name := str(x["label"]))[0])).upper() != own and (len(w) == 1 or w.upper() in marks or not w and name.strip()); rooms = [0 if phone else max(X(end) - X(a) - 10, 0) for (_, _, a, _), end in zip(drawn, ends([o[2:] for o in drawn]))]  # noqa: E731
    labs = [str(p["label"]) if width(p["label"], size) <= room and not alike(p, letters(n)) else shorten(f'{letters(n)}: {p["label"]}', room, size) for n, ((_, p, *_), room) in enumerate(zip(drawn, rooms))]  # a phase's name where it stands whole, else its letter with as much of the name as has room, or, as on a phone, the letter alone. Under the chart each letter has its name, without a date
    under = [(letters(n), p["label"]) for n, ((_, p, *_), lab) in enumerate(zip(drawn, labs)) if lab != str(p["label"])]; foot = foot_spots([((X(a) + X(b)) / 2, letters(n)) for n, ((_, p, a, b), lab) in enumerate(zip(drawn, labs)) if str(p["label"]) and not lab], [(x - 5, x + 5) for x in blanks] if phone else [(X(a) + 6, X(a) + 6 + width(lab, size)) for lab, (_, _, a, _) in zip(labs, drawn) if lab], L0 - 6, size); stack = 13 * max([r for _, r, _ in foot] + [0])
    H = max(H, T0 + B0 + caps + 14 + stack)  # a crowd of short phases stacks its letters, and the drawing grows with them
    names = name_spots([(x, top(o), words) for x, words, o in zip(places, said, near)], L0, W, T0 - 26, H - B0 - caps - 26 - stack)
    numbered, ring = phone or crowded(names, L0, W) or any(alike(e) for e in events), 8.5 if len(events) < 100 else 13 if len(events) < 1000 else width(len(events), 12) / 2 + 1
    (spots, rows), high = number_spots(places, L0, W, ring) if numbered else ([], 1), 2 * ring + 3  # a row of numbers
    T0, H = T0 + high * rows - 20, H + high * rows - 20
    c = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="{esc(d["title"])}, {x0} to {x1}">']
    for i, p, a, b in drawn:
        at, wide = across(X(a), X(b) - X(a)); c.append(f'<rect x="{at}" y="{T0}" width="{wide}" height="{H - T0 - B0}" class="ph ph{i % 3}"/>')
    for (_, p, a, _), lab in zip(drawn, labs):
        if lab:
            c.append(f'<text x="{X(a) + 6:.1f}" y="{H - B0 - caps}" class="cap"><title>{esc(p["label"])}</title>{esc(lab)}</text>')
    v = lo
    while v <= hi + 1e-9:
        c.append(f'<line x1="{L0}" x2="{W - R0}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="gl{" g0" if abs(v) < 1e-9 else ""}"/>'
                 f'<text x="{L0 - 8}" y="{Y(v) + 4:.1f}" class="ax" text-anchor="end">{fmtv(round(v, 6))}</text>')
        v += st
    every = year_step(len(S), W - L0 - R0, word) if phone else 1 if len(S) <= 13 else max(2, year_step(len(S), W - L0 - R0, word)); shown = labelled([X(o["year"]) for o in S], every, word)
    for i, o in enumerate(S):
        if i in shown:
            c.append(f'<text x="{X(o["year"]):.1f}" y="{H - B0 + 18}" class="ax" text-anchor="middle">{o["year"]}</text>')
            if o["age"] is not None:
                c.append(f'<text x="{X(o["year"]):.1f}" y="{H - B0 + 32}" class="ax ax3" text-anchor="middle">age {esc(o["age"])}</text>')
    for seg in runs(S):
        band = " ".join(f'{X(o["year"]):.1f},{Y(o["high"]):.1f}' for o in seg) + " " + \
            " ".join(f'{X(o["year"]):.1f},{Y(o["low"]):.1f}' for o in reversed(seg))
        c.append(f'<polygon points="{band}" class="band"/>')
    memo = [o for o in S if o["memo"] and o["known"]]
    if memo:
        c.append('<polyline points="' + " ".join(f'{X(o["year"]):.1f},{Y(o["net"] + o["memo"]):.1f}' for o in memo) + '" class="bl"/>')
    for seg in runs(S):
        c.append('<polyline points="' + " ".join(f'{X(o["year"]):.1f},{Y(o["net"]):.1f}' for o in seg) + '" class="nl"/>')
    for o in S:
        if o["known"]:
            c.append(f'<circle cx="{across(X(o["year"]), X(x0 + 1) - X(x0))[0]}" cy="{Y(o["net"]):.1f}" r="4" class="nd{" nd-open" if o["grade"] != "confirmed" else ""}"/>')
    c, heads = c + [f'<text x="{x:.1f}" y="{H - B0 - 6}" class="ax" text-anchor="middle">?</text>' for x in blanks], []
    for n, (x, words, o) in enumerate(zip(places, said, near), 1):
        if numbered:
            cx, cy = spots[n - 1][0], T0 - ring - 7.5 - high * spots[n - 1][1]; under.append((str(n), words))
            c.append(f'<line x1="{x:.1f}" x2="{cx:.1f}" y1="{top(o) - 5:.1f}" y2="{min(cy + ring, top(o) - 5):.1f}" class="el"/>')
            heads.append(f'<circle cx="{cx:.1f}" cy="{cy}" r="{ring}" class="en"/><text x="{cx:.1f}" y="{cy + 4}" class="et" text-anchor="middle">{n}</text>')
            continue
        at, foot_y, _ = names[n - 1]; c.append(f'<line x1="{x:.1f}" x2="{max(x, L0):.1f}" y1="{top(o) - 6:.1f}" y2="{foot_y:.1f}" class="el"/><text x="{at:.1f}" y="{foot_y - 4:.1f}" class="et" text-anchor="middle">{esc(words)}</text>')
    c += heads + [f'<text x="{x:.1f}" y="{H - B0 - caps - 13 * r}" class="cap" text-anchor="middle">{m}</text>' for x, r, m in foot]  # no line runs through a number
    xs = [X(o["year"]) for o in S]  # a year's box ends halfway to the next year there is, at most 17 from its point, and from 4 above the chart to 17 below: a tap finds the one that is nearest from left to right
    for x, before, after, o in zip(xs, [-math.inf] + xs, xs[1:] + [math.inf], S):
        left, right = max(x - 17, (before + x) / 2), min(x + 17, (x + after) / 2); lack = [] if o["known"] else [*(o["partial"] or {}).get("without", [])]  # five of them and no more: the table has them all
        tip = (f'{o["year"]}: {o["net"]:.2f} {d["unit"]} (range {o["low"]:.2f} to {o["high"]:.2f}; {o["grade"]})' if o["known"] else
               f'{o["year"]}: not known; no figure for {", ".join(lack[:5])}' + f" and {len(lack) - 5} more" * (len(lack) > 5))
        c.append(f'<rect x="{left:.4f}" y="{T0 - 4}" width="{right - left:.4f}" height="{H - T0 - B0 + 21}" class="hit" data-tip="{esc(tip)}"/>')
    c.append("</svg>")
    return "\n".join(c) + keys(under)


# ---------------- chart 2: what it was made of ----------------
def chart_mix(d, S, phone=False):
    W, H, L0, R0, T, B = (PHONE_W, 260, 34, 14, 10, 26) if phone else (960, 340, 60, 20, 14, 40)
    pos = [sum(v for v in o["lines"].values() if v > 0) for o in S]
    neg = [sum(v for v in o["lines"].values() if v < 0) for o in S]
    st = nice(min(neg + [0]), max(pos + [0.01]))
    lo, hi = (min(neg + [0]) // st) * st, (max(pos) // st + 1) * st
    x0, x1 = S[0]["year"], S[-1]["year"]
    word = width(x1, size := 12 if phone else 11) + 6  # a year's label
    L0, R0 = max(0 if phone else L0, left_room(lo, hi, st, size, word)), max(R0, math.ceil(word / 2))
    Y = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)  # noqa: E731
    c = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Composition by year">']
    v = lo
    while v <= hi + 1e-9:
        c.append(f'<line x1="{L0}" x2="{W - R0}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="gl{" g0" if abs(v) < 1e-9 else ""}"/>'
                 f'<text x="{L0 - 8}" y="{Y(v) + 4:.1f}" class="ax" text-anchor="end">{fmtv(round(v, 6))}</text>')
        v += st
    one = (W - L0 - R0) / (x1 - x0 + 1)  # the room of a year; where no two stand side by side a column may take more, up to 12
    own = [L0 + (o["year"] - x0 + 0.5) * one for o in S]; xs = next((xs for xs in (spread(own, L0 + 1, W - R0 - 1, step) for step in (2, 1.5, 1, 0.5)) if max(abs(a - b) for a, b in zip(xs, own)) <= 5), own)  # moved apart, but none further than 5 from its year
    bw, every = 0.7 * min([max(one, 17)] + [b - a for a, b in zip(xs, xs[1:])]), year_step(len(S) + 1, W - L0 - R0, word) if phone else 1 if len(S) <= 13 else max(2, year_step(len(S), W - L0 - R0, word)); shown = labelled(xs, every, word)
    for i, o in enumerate(S):
        p = n = 0.0
        (at, wide), ends, thin = across(xs[i] - bw / 2, bw), {}, 8 / max(8, sum(v != 0 and Y(0) - Y(abs(v)) < 1 for v in o["lines"].values()))  # the least room of a bar: more than eight of less than a unit share eight, so their pile stays on the drawing
        for ln in d["lines"]:
            v = o["lines"].get(ln["key"], 0)
            if not v:
                continue
            if v > 0:
                ya, yb = Y(p + v), Y(p)
                p += v
            else:
                ya, yb = Y(n), Y(n + v)
                n += v
            g, (near, far) = o["cells"][ln["key"]], (-yb, -ya) if v > 0 else (ya, yb)  # counted away from the line of 0
            near = max(min(near + 1, max(near, far - 1.8)), ends.get(v > 0, -math.inf) + 0.2 * (room := max(thin, min(far - near, 1))))  # on its own side of that line, and clear of the bar before it
            far = ends[v > 0] = max(far - 1, near + 0.8 * room)  # a sum of next to nothing has a bar too, and one of less than a unit fills the room it has
            tip = f'{o["year"]}: {ln["label"]} {v:.2f} ({g.get("grade")}, {g.get("basis", "")}; {g.get("source", "")})'
            c.append(f'<rect x="{at}" y="{-far if v > 0 else near:.6f}" width="{wide}" height="{far - near:.6f}" rx="2" class="k{styled(ln.get("colour", 1), "12345")}" data-tip="{esc(tip)}"/>')
        if i in shown:
            c.append(f'<text x="{xs[i]:.1f}" y="{H - B + 18}" class="ax" text-anchor="middle">{o["year"]}</text>')
    c.append("</svg>")
    legend = "".join(f'<span class="lg"><i class="k{styled(ln.get("colour", 1), "12345")}"></i>{esc(ln["label"])}</span>' for ln in d["lines"])
    return "\n".join(c), legend


# ---------------- chart 3: life on one line ----------------
def chart_life(d, S, now, phone=False):
    lanes = d.get("lanes", [])
    if not lanes:
        return ""
    b = d.get("birth")
    begins, days = [bar["from"] for ln in lanes for bar in ln.get("bars", [])], [x["t"] for part in ("dots", "ahead") for x in d.get(part, [])]  # the line begins at the birth, or, without one, at the first year of the list, or at a figure, a place or a day before that, and today at the latest: a birth can be written in a year to come
    t0, t1 = min([(b or S[0])["year"], now] + [o["year"] for o in S if o["known"]] + begins + days), max([now + 10] + [t + 1 for t in begins] + days)  # it ends ten years ahead, or with a later day or beginning; a place that lasts longer is cut there
    W, L0, R0, TOP, LH, OVER = (PHONE_W, 6, 6, 30, 46, 16) if phone else (960, 120, 20, 30, 30, 0)  # on a phone the name of a lane stands over it, so its bars get the whole width
    H = TOP + LH * (len(lanes) + 1) + 70
    BAR, names, marks = LH - 8 - OVER, [], []; short = lambda t: shorten(t, W - 2 * L0 if phone else L0 - 14, 12.5 if phone else 11.5, True)  # noqa: E731
    name = lambda y, t: f'<text x="{L0 if phone else L0 - 10}" y="{y + (11 if phone else 15):.1f}" class="lane-l" text-anchor="{"start" if phone else "end"}"><title>{esc(t)}</title>{esc(short(t))}</text>'  # noqa: E731
    X = lambda t: L0 + (t - t0) / (t1 - t0) * (W - L0 - R0)  # noqa: E731
    c = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Life on one line">',
         f'<rect x="{X(now):.1f}" y="{TOP - 10}" width="{X(t1) - X(now):.1f}" height="{H - TOP - 40}" class="ahead"/>']
    for i, ln in enumerate(lanes):
        y = TOP + i * LH
        c.append(name(y, ln["label"])); bars = sorted(ln.get("bars", []), key=lambda bar: [Fraction(arc_forward.exact(arc_forward.own(bar[end]))) * by for end, by in (("from", 1), ("to", -1))])  # of two jobs at one time the one that begins later, or the shorter of two that begin together, lies on top
        for n, bar in enumerate(bars):
            w = max(X(min(bar["to"], t1)) - X(bar["from"]), 2)
            tip = f'{bar["label"]}: {moment(bar["from"])} to {moment(bar["to"])}'
            c.append(f'<rect x="{X(bar["from"]):.1f}" y="{y + 3 + OVER}" width="{w:.1f}" height="{BAR}" rx="2" class="k{styled(bar.get("colour", 1), "12345")} lb{" fut" if arc_forward.own(bar["from"]) >= now else ""}" data-tip="{esc(tip)}"/>')
            until = min([bar["to"], t1] + [o["from"] for o in bars[n + 1:n + 2]])  # its name ends where the next one begins
            lab = shorten(bar["label"], X(until) - X(bar["from"]) - 6, 12 if phone else 10.5)
            if lab:
                names.append(f'<text x="{X(bar["from"]) + 4:.1f}" y="{y + OVER + 3 + BAR / 2 + 4:.1f}" class="lt" data-tip="{esc(tip)}">{esc(lab)}</text>')
    lane_y = {ln["key"]: TOP + i * LH + OVER + 3 + BAR / 2 for i, ln in enumerate(lanes)}
    for dt in d.get("dots", []):
        y = lane_y.get(dt.get("lane"), TOP)
        tip = f'{moment(dt["t"])}: {dt["label"]}'; marks.append((f'<circle cx="{X(dt["t"]):.1f}" cy="{y:.1f}"', "fam", f'data-tip="{esc(tip)}"/>'))
    for a in d.get("ahead", []):
        y = lane_y.get(a.get("lane"), TOP)
        tip = f'ahead, {moment(a["t"])}: {a["label"]}'; marks.append((f'<circle cx="{X(a["t"]):.1f}" cy="{y:.1f}"', "famr", f'data-tip="{esc(tip)}"/>'))
    c += [f'{at} r="10" class="hit" {tip}' for at, _, tip in marks] + names + [f'{at} r="5" class="hit {kind}" {tip}' for at, kind, tip in marks]  # a day opens within ten units of its middle, but the name of a job or a place, and the dot of another day, open what they stand for: what is seen lies on top
    ys = TOP + len(lanes) * LH
    K = [o for o in S if o["known"]] or [dict(S[-1], net=0)]
    lo, hi = min(o["net"] for o in K), max(o["net"] for o in K)
    Yn = lambda v: ys + LH - 4 - (v - lo) / max(hi - lo, 1e-9) * BAR  # noqa: E731
    c.append(name(ys, d.get("curve_label", "Net worth")))
    for seg in runs(S):
        c.append('<polyline points="' + " ".join(f'{X(o["year"] + 0.99):.1f},{Yn(o["net"]):.1f}' for o in seg) + '" class="nwl"/>')
    tens = [(t, f'age {age_at(b["year"], b["month"], t, 1)}' if b and t > b["year"] else "") for t in range(int(t0) // 10 * 10 + 10, int(t1) + 1, 10)]
    said = [f"{t} \u00b7 {age}" if age and not phone else str(t) for t, age in tens]; word = max([width(w, 12 if phone else 11) for w in said] + [width(age, 12) for _, age in tens if phone]) + 6
    at = [min(max(X(t), word / 2), W - word / 2) for t, _ in tens]  # each label stands whole inside the drawing
    for i in labelled(at, math.ceil(word * (len(at) - 1) / (at[-1] - at[0])) if len(at) > 1 else 1, word):
        x, words, age = at[i], said[i], tens[i][1]; c.append(f'<text x="{x:.1f}" y="{H - 30}" class="ax" text-anchor="middle">{words}</text>')
        if age and phone:
            c.append(f'<text x="{x:.1f}" y="{H - 15}" class="ax ax3" text-anchor="middle">{age}</text>')
    c.append(f'<line x1="{X(now):.1f}" x2="{X(now):.1f}" y1="{TOP - 12}" y2="{H - 42}" class="today"/>'
             f'<text x="{min(X(now) + 6, W - width("today", 12, True)):.1f}" y="{TOP - 14}" class="dl">today</text>')
    c.append("</svg>")
    keyed, days, rows = {ln["key"]: ln for ln in lanes}, [(when, x) for part, when in (("dots", ""), ("ahead", ", ahead")) for x in d.get(part, [])], [(ln["label"], f'{moment(bar["from"])} to {moment(bar["to"])}: {bar["label"]}') for ln in lanes for bar in ln.get("bars", [])]
    rows += [(keyed.get(x.get("lane"), {"label": ""})["label"], f'{moment(x["t"])}{when}: {x["label"]}') for when, x in days]
    rows += [(ln["label"], "nothing on it") for ln in lanes if short(ln["label"]) != str(ln["label"]) and not ln.get("bars") and not any(keyed.get(x.get("lane")) is ln for _, x in days)]  # a name that is cut stands here whole
    c += [f'<details><summary>Every name and date on this line</summary>{keys(rows)}</details>'] * bool(rows)  # a phone has no pointer to hold over a bar, and one bar or day can hide another
    return "\n".join(c)


# ---------------- chart 4 (company): monthly burn and revenue ----------------
def chart_monthly(d, phone=False):
    M = d.get("monthly", [])
    if not M:
        return ""
    W, H, L0, R0, T, B, size = (PHONE_W, 240, 34, 6, 10, 26, 12) if phone else (960, 300, 60, 20, 14, 40, 11); sums = [0, 1e-9, *(m[k] for m in M for k in ("burn", "revenue"))]  # a month in which more came back than went out stands below the line of 0
    st = nice(min(sums), max(sums), 6); lo, hi, names = min(sums) // st * st, (max(sums) // st + 1) * st, [shorten(m["month"], W / 3, size) for m in M]  # a long name stands whole in the tip of its month
    word = max(width(n, size) for n in names) + 6  # a month's label
    L0 = max(0 if phone else L0, left_room(lo, hi, st, size, word))
    X = lambda i: L0 + (i + 0.5) / len(M) * (W - L0 - R0)  # noqa: E731
    Y = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)  # noqa: E731
    bw = (W - L0 - R0) / len(M) * 0.7
    one = bw / 0.7  # the room of a month
    every = next((k for k in (3, 6) if k * one >= word), 12 * math.ceil(word / one / 12))  # so many months have the room of one label
    c = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Monthly burn and revenue">']
    v = lo
    while v <= hi + 1e-9:
        c.append(f'<line x1="{L0}" x2="{W - R0}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="gl"/>'
                 f'<text x="{L0 - 8}" y="{Y(v) + 4:.1f}" class="ax" text-anchor="end">{fmtv(round(v, 6))}</text>')
        v += st
    for i, m in enumerate(M):
        tip = f'{m["month"]}: burn {m["burn"]:g}, revenue {m["revenue"]:g}'; (at, wide), (left, whole) = across(X(i) - bw / 2, bw), across(X(i) - one / 2, one)  # the tip is found over a month's whole height: one without burn has no bar
        c.append(f'<rect x="{at}" y="{Y(max(m["burn"], 0)):.1f}" width="{wide}" height="{abs(Y(0) - Y(m["burn"])):.1f}" rx="1.5" class="bo"/><rect x="{left}" y="{T}" width="{whole}" height="{H - T - B}" class="hit" data-tip="{esc(tip)}"/>')
        if i % every == 0 and X(i) + word / 2 <= W:
            c.append(f'<text x="{X(i):.1f}" y="{H - B + 18}" class="ax" text-anchor="middle">{esc(names[i])}</text>')
    avg = [sum(M[j]["burn"] for j in range(max(0, i - 2), i + 1)) / (i - max(0, i - 2) + 1) for i in range(len(M))]
    c.append('<polyline points="' + " ".join(f"{X(i):.1f},{Y(a):.1f}" for i, a in enumerate(avg)) + '" class="brn"/>')
    c.append('<polyline points="' + " ".join(f'{X(i):.1f},{Y(m["revenue"]):.1f}' for i, m in enumerate(M)) + '" class="rev"/>')
    c.append("</svg>")
    legend = ('<span class="lg"><i class="sw-bo"></i>Burn, month</span><span class="lg"><i class="sw-brn"></i>Burn, 3-month average</span>'
              '<span class="lg"><i class="sw-rev"></i>Revenue</span>')
    return "\n".join(c) + legend


def panel(pid, title, hint, body):
    return (f'<section class="panel" id="{pid}"><div class="panel-head"><h3>{esc(title)}</h3><span class="hint">{esc(hint)}</span></div>'
            f'<div class="panel-body">{body}</div></section>')


def forward_parts(d, S, raw):
    """(person_svg_html, company_html) for the way-forward panels; raises SystemExit(3) when a path is not at today."""
    today = {"year": S[-1]["year"], "net": S[-1]["net"], "low": S[-1]["low"], "high": S[-1]["high"]}
    fw, notes, findings = arc_forward.forward(raw, today)
    cd, _ = arc_forward.company(raw)  # before a path is refused: what is wrong with the company stops the page first, like any other time or sum
    if findings and None in raw:  # no file can hold such a key: who puts it there wants no word of the findings
        raise SystemExit(3)
    if findings:
        print(json.dumps({"refused": True, "findings": findings}, indent=1))
        for f in findings:
            print(f"REFUSED {f['check']}: {f['detail']}", file=sys.stderr)
        raise SystemExit(3)
    person = ""
    if fw["paths"] or fw["goal"]:
        eras = [{"from": p["from"], "to": p["to"], "label": p["label"]} for p in d.get("phases", [])]
        rows = [{"year": o["year"], "net": o["net"], "low": o["low"], "high": o["high"], "age": o["age"]} for o in S if o["known"]]
        person = (screens(lambda phone: arc_forward.svg_from(arc_forward.geometry(rows, eras, {**fw, "since": next(r["year"] for r in d["series"] if r.get("net", 0) is not None)}, phone=phone, **(PHONE if phone else {})), PHONE_W if phone else 960, "The history to today, then the paths to the goal"))  # since: the year that this chart always began with, for the names of the phases (see had_room). One that leaves "net" out was drawn, also where every line of it is open
                  + arc_forward.legend_html(fw) + arc_forward.plan_html(fw, d["unit"]))
        if fw["levers"]:
            person += "<p><b>Levers</b></p><ul class='tight'>" + "".join(
                f"<li>{esc(lv['name'])}" + (f": {esc(lv.get('basis'))}" if lv.get("basis") else "") + "</li>" for lv in fw["levers"]) + "</ul>"
        if notes:
            person += "<p class='foot'>" + " \u00b7 ".join(esc(n) for n in notes) + "</p>"
        person += f"<p class='stale-note'>{esc(arc_forward.NOT_ADVICE)}</p>"
        conf, sharpen = arc_forward.rating(raw, d, notes, True)
        person += (f"<p class='stale-note'><b>How sure the plan is: {esc(conf['level'])}.</b> {esc(conf['reason'])}.</p>")
        if sharpen:
            person += ("<p><b>What would make the plan real</b></p><ol class='q'>" + "".join(
                f"<li>{esc(x['what'])}. Settled by: {esc(x['document'])}. Hand it over: {esc(x['handover'])}. Effect: {esc(x['changes'])}.</li>"
                for x in sharpen) + "</ol>")
    elif notes:  # no word of a plan of which nothing is drawn is on the page, so not these notes either: one can hold the id of a path
        person = "<p class='foot'>The goal or a path of this plan could not be drawn. A goal needs a year and a sum in figures, and a path needs the id required, course or building, two points with figures and a place in the list \"paths\".</p>"
    comp = arc_forward.company_table_html(cd, S[-1]["year"]) if cd else ""
    if comp:
        wide = arc_forward.company_geometry(cd)
        if wide:  # no drawing where no figure has a place on it
            comp = screens(lambda phone: arc_forward.svg_from(arc_forward.company_geometry(cd, **PHONE) if phone else wide, PHONE_W if phone else 960, "The company: money in, value today, revenue each exit path needs")) + arc_forward.company_legend_html(cd) + comp
        comp += f"<p class='stale-note'>{esc(arc_forward.NOT_ADVICE)}</p>"
    return person, comp, (cd or {}).get("company_arc", {}).get("label", "")


def rests_on(d, last):
    """The chain: what today's figure rests on, line by line. The missing link is the line that moves it most, as the
    confidence block names it; once today's figure is settled, it is the first paper that the list of missing ones asks for."""
    named = lambda x: [r for r in x if isinstance(r, dict) and isinstance(r.get("line"), str)] if isinstance(x, list) else []  # noqa: E731
    names, cells = {ln["key"]: str(ln["label"] or ln["key"]) for ln in d["lines"]}, last["cells"]
    hue = {ln["key"]: {"1": "c1", "2": "c0", "3": "c3", "4": "c2", "5": "ink"}.get(str(ln.get("colour", 1))) for ln in d["lines"]}  # as in the charts
    today = (d.get("confidence") or {}).get("today") or {}
    old = {s["line"]: str(s.get("why") or "").split(";")[0] for s in named(today.get("stale"))}  # "read 153 days ago", or that it has no date
    top = today.get("moves_most")
    most = next((k for k in cells if isinstance(top, dict) and k == top.get("line")), None)
    gaps = [g for g in named(d.get("gaps")) if g["line"] in names and isinstance(g.get("document"), str) and g["document"]]
    gap = next((g for g in gaps if not most or g["line"] == most and g.get("year") == last["year"]), None)  # an older paper says nothing about today
    room = 6 if gap and not most else 7
    size = lambda k: (k == most, abs(cells[k].get("mid") or 0))  # noqa: E731
    keep, links = sorted(cells, key=size, reverse=True)[:room if len(cells) <= room else room - 1], []
    for k in (k for k in cells if k in keep):
        c = cells[k]
        says = ["no figure"] if c["grade"] == "open" else [f'{c["mid"]:.2f}' if not 0 < abs(c["mid"]) < .005 else "under 0.01" if c["mid"] > 0 else "under 0.01 owed", c["grade"], *([old.get(k) or "read too long ago"] if c.get("stale") else [])]
        links.append({"t": names.get(k, k), "s": ", ".join(says), "c": hue.get(k), "missing": k == most})
    if len(cells) > len(keep):
        links.append({"t": "The smaller lines", "s": f"{len(cells) - len(keep)} more, in the year table"})
    paper = gap["document"] if gap else f"a dated figure for {names.get(most, most)}" if most else ""
    here = paper.startswith("already in hand")
    if gap and not most:
        links.append({"t": names[gap["line"]] + (f' in {gap["year"]}' if gap.get("year") else ""), "missing": True,
                      "s": "in hand, not read yet" if here else "no figure yet" if gap.get("tier") == 0 else "not on paper yet"})
    if here:
        paper = "The paper is " + paper.split("; read the ")[0]
    elif paper:  # without what series_build.py puts in brackets, word for word; what the person wrote there stays
        paper = "To settle it: " + re.sub(r" \((?:an agent's estimate, a survey, or the price paid|a statement, or a screenshot of the balance screen|"
                                          r"statement, a screenshot of the balance screen, or the connected account|register\.py line --key [^()]* --opened YEAR)\)", "", paper)
    return look.chain(links, paper and paper + ".") if len(links) > 1 else ""


ODD, LIKE = (AttributeError, LookupError, TypeError), {"series": [{"year": 2023, "net": None, "partial": {"net": 0, "without": ["Cash"]}, "lines": {"cash": {"mid": 0, "grade": "open"}}}, {"year": 2024, "lines": {"cash": {"mid": 1.5, "grade": "confirmed"}}}], "lines": [{"key": "cash", "label": "Cash"}], "forward": {"goal": {"year": 2034, "m": 5}, "paths": [{"id": "course", "points": [{"y": 2024, "p50": 1.5}, {"y": 2034, "p50": 3}]}]}, "phases": [{"from": 2020, "to": 2024.5, "label": "First job"}], "events": [{"t": 2024.5, "label": "First sale"}], "lanes": [{"key": "work", "label": "Work", "bars": [{"from": 2020, "to": 2024.5, "label": "First job"}]}], "dots": [{"t": 2022.5, "label": "New office", "lane": "work"}], "ahead": [{"t": 2030, "label": "A sale", "lane": "work"}], "today_mix": {"mixed": True, "liquid": 1.5, "liquid_lines": ["Cash"], "illiquid": 2, "illiquid_lines": ["Shares"]}, "conflicts": [{"year": 2024, "line": "cash", "kept": {"mid": 1.5, "grade": "confirmed", "basis": "record", "source": "a statement"}, "other": {"mid": 1.7, "grade": "inferred", "basis": "memory", "source": "a talk"}, "difference": 0.2}], "skipped_rows": [{"row": 3, "why": "no date"}], "change": {"today_net": [1.4, 1.5], "confidence": ["low", "medium"], "gaps": [3, 2]}, "eras": [{"from": 2020, "to": 2024, "name": "First job", "what": "Saving"}], "funding": [{"when": "2024-03", "what": "Seed", "kind": "grant", "m": 0.5}], "funding_totals": {"grant": 0.5}, "monthly": [{"month": "2024-03", "burn": 20, "revenue": 5}], "spending": {"months": 3, "run_rate_a_month": 4000, "one_off_total": 900, "by_category": [{"category": "Rent", "a_month": 1500}]}, "next_ten": {"horizons": [{"at": "2027", "likely": "A sale", "guess": "A move"}], "carry": ["Saving"]}, "gaps": [{"effect": "Large", "what": "Shares", "document": "A contract", "handover": "Upload it", "changes": "The total"}], "confidence": {"today": {"level": "low", "reason": "one line is open"}, "history": {"level": "low", "reason": "few papers"}}, "checks": [{"check": "SUMS", "result": "ok"}], "sources": ["a statement"]}  # what Python stops with at a wrong entry, and what each part of a history must be like, for the sentence below: together they draw a page


def build(d, tokens_css, forward_raw=None, theirs=None):
    """The page. Where Python stops at something in the file, it is drawn again with fewer of the parts in LIKE, by halves, until the one that it stops at is found. The sentence names that part and what it must be like, and nothing of what the file has there."""
    def stops(n):  # whether it does with the first n of them alone
        try:
            return not page({"lines": [], **{k: y for k, y in whole.items() if k not in [*LIKE][n:]}}, "")
        except (Exception, SystemExit) as e:
            return isinstance(e, ODD)
    try:
        return page(d if isinstance(d, dict) else {}, tokens_css, forward_raw, theirs)
    except ODD as e:
        plan = d.get("forward") if forward_raw is None else forward_raw; whole = {**d, "forward": {**plan, None: 0} if isinstance(plan, dict) else plan}
        part = [*LIKE][bisect.bisect_left(range(len(LIKE) - 1), True, key=lambda n: stops(n + 1))]
        raise BadInput(f'"{part}" cannot be read as it stands; it must be like {json.dumps(LIKE[part])}' + ', with the keys that the years have in their "lines", each once' * (part == "lines")) from e


def page(d, tokens_css, forward_raw=None, theirs=None):
    for k in ("kind", "title", "unit", "as_of", "lines", "series"):
        if k not in d:
            raise BadInput(f"input is missing {k}")
    if d["kind"] not in ("person", "company"):
        raise BadInput("kind must be person or company")
    d, forward_raw = arc_forward.checked(d if forward_raw is None else {**d, "forward": None}), arc_forward.checked(forward_raw, "/forward")  # a plan of its own takes the place of the one in d
    rows, mix, spent, pair = d["series"] or [], d.get("today_mix") or {}, d.get("spending") or {}, (d.get("change") or {"today_net": [None] * 2}).get("today_net")  # and every sum that the page works with is a number. What is passed over here, or stands as 0, is one that it can do without or shows nothing of
    if wrong := [f'"{key}" in "{part}"' if key != part else f'"{part}"' for part, entries, keys in (
            ("series", [{"net": 0, "low": 0, "high": 0, **row, "memo": 0 if row.get("memo") in (None, "") else row["memo"]} for row in rows if not lacking(row)], "net low high memo"), ("partial", [{**({} if "net" in row else {"net": 0}), **lacking(row)} for row in rows if lacking(row)], "net"), ("lines", [{**v, **{k: 0 for k in ("low", "high") if k in row or k not in v or part}} for row in rows for part in [lacking(row)] for v in (row.get("lines") or {}).values()], "mid low high"),
            ("today_mix", [mix] * bool(mix.get("mixed")), "liquid illiquid"), ("change", [{"today_net": x} for x in (pair if isinstance(pair, list) and pair[1:] else "?")[:2] if x is not None], "today_net"), ("conflicts", d.get("conflicts") or [], "difference"), *((side, [c[side] for c in d.get("conflicts") or []], "mid") for side in ("kept", "other")), ("monthly", d.get("monthly") or [], "burn revenue"), ("funding", d.get("funding") or [], "m"),
            ("funding_totals", [{"funding_totals": x} for x in (d.get("funding") and d.get("funding_totals") or {}).values()], "funding_totals"), ("spending", [{"refundable_total": 0, **spent}] * bool(spent), "run_rate_a_month one_off_total refundable_total"), ("by_category", spent.get("by_category") or [], "a_month")) for key in keys.split() if not all(arc_forward._num(x.get(key)) for x in entries)]:
        raise BadInput(f"a sum is missing or no number: {', '.join(wrong)}; write it in figures and without quote marks, like 1234.5")
    S = year_series(d)
    if (keys := [ln["key"] for ln in d["lines"]]) and (len({*keys}) < len(keys) or any(o["cells"].keys() - keys for o in S)):  # a figure in a total stands in one column of the table, no more and no fewer: where a key is left out, misspelled or named twice it stops here, and build names the part
        raise LookupError
    as_y, as_m = int(d["as_of"][:4]), int(d["as_of"][5:])
    now = as_y + (as_m - 0.5) / 12
    K = [o for o in S if o["known"]]
    last = S[-1]
    peak, low = (max(K, key=lambda o: o["net"]), min(K, key=lambda o: o["net"])) if K else (None, None)
    u = d["unit"]
    conf = (d.get("confidence") or {}).get("today") or {}
    if conf:
        sure = (f'<div class="kpi sure sure-{styled(conf["level"], arc_forward.LEVELS)}"><div class="k">How sure</div><div class="v">{esc(conf["level"].title())}</div>'
                f'<div class="d">{esc(conf["reason"])}</div></div>')
    else:
        sure = (f'<div class="kpi"><div class="k">How sure</div><div class="v">Not rated</div>'
                f'<div class="d">run series_build.py to grade it</div></div>')
    all_open = not last["known"] and not last["partial"]["net"] and all(v.get("grade") == "open" for v in last["cells"].values())
    if all_open:
        now_v, now_d = "Not known", "no current figure"
    elif not last["known"]:
        now_v = "Not known"
        now_d = f'the lines with a figure add to {last["partial"]["net"]:.1f}, without {len(last["partial"]["without"])} line(s)'
    else:
        now_v, now_d = f'{last["net"]:.1f}', f'{last["low"]:.1f} to {last["high"]:.1f}'
    pk = (f'<div class="v">{peak["net"]:.1f}</div><div class="d up">{peak["year"]}</div>' if peak else
          '<div class="v">Not known</div><div class="d">no year has a full total</div>')
    lw = (f'<div class="v">{low["net"]:.1f}</div><div class="d down">{low["year"]}</div>' if low else
          '<div class="v">Not known</div><div class="d">no year has a full total</div>')
    kpis = (f'<section class="kpi-grid"><div class="kpi hero"><div class="k">Now ({esc(d["as_of"])})</div><div class="v">{now_v}</div>'
            f'<div class="d">{esc(u)} \u00b7 {now_d}</div></div>{sure}'
            f'<div class="kpi"><div class="k">Peak</div>{pk}</div>'
            f'<div class="kpi"><div class="k">Low</div>{lw}</div></section>')
    answer, kpis = kpis + rests_on(d, last), ""
    if len(K) < len(S):
        kpis += (f'<p class="stale-note"><b>Years without a total:</b> {", ".join(str(o["year"]) for o in S if not o["known"])}. '
                 'A line had no figure, so these years are shown as not known and never count as a peak or a low.</p>')
    mx = d.get("today_mix") or {}
    if mx.get("mixed"):
        kpis += (f'<p class="stale-note"><b>This total mixes cash with holdings that cannot be sold quickly.</b> '
                 f'Cash or sold within days: {mx["liquid"]:.2f} ({esc(", ".join(mx["liquid_lines"]))}). '
                 f'Holdings and debts that cannot: {mx["illiquid"]:.2f} ({esc(", ".join(mx["illiquid_lines"]))}).'
                 + (f' Guessed from the line names, not stated: {esc(", ".join(mx["guessed"]))}.' if mx.get("guessed") else "") + '</p>')
    if d.get("conflicts"):
        kpis += (f'<p class="stale-note"><b>Readings that disagree:</b> {len(d["conflicts"])}. A later figure from a less trusted '
                 'source is kept aside, not used; see the table under \u201cReadings that disagree\u201d.</p>')
    if d.get("skipped_rows"):
        kpis += (f'<p class="stale-note"><b>Rows left out:</b> ' + "; ".join(
            f'row {esc(s["row"])}: {esc(s["why"])}' for s in d["skipped_rows"]) + '. Void each one and add it again with the right date.</p>')
    open_now = [k for k, v in last["cells"].items() if v.get("grade") == "open"]
    if open_now:
        names = ", ".join(next((ln["label"] for ln in d["lines"] if ln["key"] == k), k) for k in open_now)
        kpis += (f'<p class="stale-note"><b>Not known today:</b> {esc(names)}. '
                 + ("Today\u2019s figure is not known until these have a current balance." if all_open else "Today\u2019s figure leaves them out; it is not a total until they have a current balance." if {*open_now} <= {*last["without"]} else "") + "</p>")
    stale = last.get("stale") or []
    if stale:
        names = ", ".join(next((ln["label"] for ln in d["lines"] if ln["key"] == k), k) for k in stale)
        kpis += (f'<p class="stale-note"><b>Stale today:</b> {esc(names)}. The reading is older than its limit, '
                 f'so today\u2019s figure is less sure until a fresh one arrives.</p>')
    ch = d.get("change")
    if ch:
        f2 = lambda v: "not known" if v is None else f"{v:.2f}"  # noqa: E731
        kpis += (f'<p class="stale-note"><b>Since the last run:</b> today {f2(ch["today_net"][0])} \u2192 {f2(ch["today_net"][1])} {esc(u)}; '
                 f'how sure {esc(str(ch["confidence"][0]))} \u2192 {esc(str(ch["confidence"][1]))}; open items {esc(ch["gaps"][0])} \u2192 {esc(ch["gaps"][1])}.</p>')
    tabs, parts = [], []

    def add(pid, title, hint, body):
        if body:
            tabs.append(f'<a class="tab" href="#{pid}">{esc(title)}</a>')
            parts.append(panel(pid, title, hint, body))

    if d["kind"] == "person":
        add("life", "Life on one line", "places, family, work; faded after today; check every place and date", screens(lambda phone: chart_life(d, S, now, phone)) if d.get("lanes") else "")
    leg = '<span class="lg"><i class="sw-nl"></i>' + esc(d.get("curve_label", "Net worth")) + ' (band = low to high)</span>'
    if any(o["memo"] for o in S):
        leg += f'<span class="lg"><i class="sw-bl"></i>{esc(d.get("memo_label", "memo"))}</span>'
    leg += '<span class="lg"><i class="sw-open"></i>a year resting on memory, interpolation or an open figure</span>'
    add("arc", "The arc", "hover over a year, or tap it, for its range and grade", screens(lambda phone: chart_arc(d, S, phone)) + leg)
    if (own := forward_raw is not None) or d.get("forward"):
        person, comp, clabel = forward_parts(d, S, forward_raw if own else d["forward"])
        if own and not comp and "<svg" not in person:
            raise BadInput("the forward file has nothing to draw: no path in a list \"paths\", no goal with a year and a sum, and of a company no step of money, no price and no path to a sale. Who gets what at a sale is shown beside one of these only")
        add("forward", "The way forward", "starts at today's point on the arc; goal, milestones, worked back", person)
        add("company-forward", clabel or "The company's way forward", "money in, value today, revenue each exit path needs", comp)
    if d.get("eras"):
        rows = "".join(f'<tr><td>{esc(e["from"])}</td><td>{esc(e["to"])}</td><td><b>{esc(e["name"])}</b></td><td>{esc(e["what"])}</td></tr>' for e in d["eras"])
        add("eras", "Eras", "the four turns of the story, read off the curve",
            f'<div class="scroll"><table class="eras"><thead><tr><th>From</th><th>To</th><th>Era</th><th>What happened</th></tr></thead><tbody>{rows}</tbody></table></div>')
    add("mix", "What it was made of", "each line stacked; debts below zero", screens(lambda phone: "".join(chart_mix(d, S, phone))))
    if d.get("funding"):
        rows = "".join(f'<tr><td>{esc(f["when"])}</td><td>{esc(f["what"])}</td><td><span class="badge">{esc(f["kind"])}</span></td>'
                       f'<td class="num">{f["m"]:.2f}</td><td>{esc(f.get("grade", ""))}</td></tr>' for f in d["funding"])
        tot = d.get("funding_totals")
        if not tot:
            tot = {}
            for f in d["funding"]:
                tot[f["kind"]] = tot.get(f["kind"], 0) + Fraction(arc_forward.exact(f["m"]))  # to the last digit, as the sum of a year's lines. Both read as the same figure in the file does: 2.67 for 2.675, which a computer keeps a little lower
            tot = {kind: arc_forward.Typed(arc_forward.digits(m)) for kind, m in tot.items()}
        totals = " \u00b7 ".join(f"{k} {v:.2f}" for k, v in tot.items())
        add("funding", "Funding, by source", "grants, outside money, founder money and revenue kept apart; a management view, the books stay as they are",
            f'<div class="scroll"><table><thead><tr><th>When</th><th>What</th><th>Source</th><th class="num">{esc(u)}</th><th>Grade</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div><p>Totals by source: <b>{esc(totals)}</b></p>')
    months = "".join(f'<tr><td>{esc(m["month"])}</td><td class="num">{m["burn"]:g}</td><td class="num">{m["revenue"]:g}</td></tr>' for m in d.get("monthly") or [])  # on a phone many of them are too narrow to tap
    add("burn", "Burn and revenue", f"{esc(d.get('monthly_unit', 'thousands'))} a month, from bank records", screens(lambda phone: chart_monthly(d, phone)) + '<details><summary>Show the table</summary><div class="scroll">' f'<table><thead><tr><th>Month</th><th class="num">Burn</th><th class="num">Revenue</th></tr></thead><tbody>{months}</tbody></table></div></details>' if months else "")
    sp = d.get("spending")
    if sp:
        add("spend", "Household spending", "moves between your own accounts and company payments are kept out",
            f'<p>Run-rate: <b>{sp["run_rate_a_month"]:,.0f} {esc(sp.get("currency", ""))} a month</b> over {esc(sp["months"])} month(s). '
            f'One-off purchases kept out of the run-rate: <b>{sp["one_off_total"]:,.0f}</b>. '
            f'Refundable deposits kept out: <b>{sp.get("refundable_total", 0):,.0f}</b>.</p>'
            + ('<div class="scroll"><table><thead><tr><th>Category</th><th class="num">A month</th></tr></thead><tbody>'
               + "".join(f'<tr><td>{esc(c["category"])}</td><td class="num">{c["a_month"]:,.0f}</td></tr>' for c in sp.get("by_category", []))
               + '</tbody></table></div>' if sp.get("by_category") else ''))
    nt = d.get("next_ten")
    if nt:
        hz = "".join(f'<tr><td>{esc(h["at"])}</td><td>{esc(h["likely"])}</td><td>{esc(h["guess"])}</td></tr>' for h in nt.get("horizons", []))
        lists = "".join(f'<p><b>{k.title()}</b></p><ul class="tight">' + "".join(f"<li>{esc(x)}</li>" for x in nt.get(k, [])) + "</ul>"
                        for k in ("carry", "change", "stop") if nt.get(k))
        add("next", "Next ten years", "likely changes versus guesses",
            f'<table><thead><tr><th>When</th><th>Likely</th><th>A guess</th></tr></thead><tbody>{hz}</tbody></table>{lists}')
    cols = "".join(f'<th class="num">{esc(ln["label"])}</th>' for ln in d["lines"])
    agecol = "<th class=num>Age</th>" if any(o["age"] is not None for o in S) else ""
    rows = "".join(
        f'<tr><td>{o["year"]}</td>{"<td class=num>" + esc("" if o["age"] is None else o["age"]) + "</td>" if agecol else ""}'
        + (f'<td class="num"><b>{o["net"]:.2f}</b></td><td class="num">{o["low"]:.2f} to {o["high"]:.2f}</td>' if o["known"] else
           f'<td class="num"><b>not known</b></td><td class="num" title="the lines with a figure">{o["partial"]["net"]:.2f} without '
           f'{esc(", ".join(o["partial"]["without"]))}</td>')
        + f'<td>{esc(o["grade"])}</td>'
        f'<td>{esc(o.get("confidence") or "")}</td>'
        f'<td>{esc(", ".join(f"{b} {n}" for b, n in sorted(o["bases"].items())))}</td>'
        + "".join('<td class="num"></td>' if (c := o["cells"].get(ln["key"])) is None else f'<td class="num{" stale" if ln["key"] in o["stale"] else ""}" title="{esc(c.get("grade", ""))}: {esc(c.get("source", ""))}{(", read " + esc(c["read_on"])) if c.get("read_on") else ""}">{c["mid"]:.2f}{" (stale)" if ln["key"] in o["stale"] else ""}</td>' for ln in d["lines"]) + "</tr>" for o in S)  # a year can lack a line of the list
    add("data", "Year by year", "every figure carries a grade and a basis",
        f'<details><summary>Show the table</summary><div class="scroll"><table><thead><tr><th>Year</th>{agecol}<th class="num">Total</th>'
        f'<th class="num">Range</th><th>Grade</th><th>How sure</th><th>Basis (lines)</th>{cols}</tr></thead><tbody>{rows}</tbody></table></div></details>')
    if d.get("conflicts"):
        lab = {ln["key"]: ln.get("label", ln["key"]) for ln in d["lines"]}
        side = lambda s: f'{s["mid"]:.2f} ({esc(s["grade"])}, {esc(s["basis"])}; {esc(s["source"])}' + (  # noqa: E731
            f'; {esc(s["document"])}' if s.get("document") else "") + ")"
        rows_c = "".join(f'<tr><td>{c["year"]}</td><td>{esc(lab.get(c["line"], c["line"]))}</td><td>{side(c["kept"])}</td>'
                         f'<td>{side(c["other"])}</td><td class="num">{c["difference"]:+.2f}</td></tr>' for c in d["conflicts"])
        add("conflicts", "Readings that disagree", "the better-sourced reading is used until a document says otherwise",
            '<div class="scroll"><table><thead><tr><th>Year</th><th>Line</th><th>Used</th><th>Also on file, not used</th>'
            f'<th class="num">Gap ({esc(u)})</th></tr></thead><tbody>{rows_c}</tbody></table></div>')
    if d.get("gaps"):
        def gap_row(g):
            if g.get("document"):
                return (f'<tr><td class="num">{esc(g.get("rank", ""))}</td><td><b>{esc(g["effect"])}</b> {esc(g["what"])}</td>'
                        f'<td>{esc(g["document"])}</td><td>{esc(g["handover"])}</td><td>{esc(g["changes"])}</td></tr>')
            return f'<tr><td class="num">{esc(g.get("rank", ""))}</td><td colspan="4">{esc(g.get("effect", ""))} {esc(g.get("question", ""))}</td></tr>'
        h = (d.get("confidence") or {}).get("history") or {}
        lead = (f'<p>History: <b>{esc(h["level"])}</b>, because {esc(h["reason"])}. '
                f'Each document below turns an estimate into a record; the first one moves the picture most.</p>') if h else ""
        add("sharpen", "What would make this real", "the documents that settle each estimate, largest effect first",
            lead + '<div class="scroll"><table class="sharpen"><thead><tr><th class="num">#</th><th>What is missing</th><th>The document that settles it</th>'
            '<th>How to hand it over</th><th>What it changes</th></tr></thead><tbody>' + "".join(gap_row(g) for g in d["gaps"]) + "</tbody></table></div>")
    checks = d.get("checks") or []
    chk = (" \u00b7 ".join(f'{esc(c["check"].replace("_", " ").lower())}: {esc(c["result"])}' for c in checks)) if checks else ""
    stamp = " \u00b7 ".join(esc(f"{k} {d[k]}") for k in ("run_id", "generated_at") if d.get(k))
    foot = ('<p class="foot">' + " \u00b7 ".join(esc(s) for s in d.get("sources", [])) + "</p>"
            + (f'<p class="foot">Checks: {chk}</p>' if chk else "") + (f'<p class="foot">{stamp}</p>' if stamp else ""))
    band = look.band("Life Arc" if d["kind"] == "person" else "Company Arc", d["as_of"], not theirs)
    if "dark" in tokens_css:  # colours of theirs without a set for the night give a page that stays light: no switch
        band = band.replace("</header>", '<button class="btn btn-outline" id="theme">Light / dark</button></header>')
    body = (band + f'<main class="main"><h1 class="page">{esc(d["title"])}</h1><p class="sub">{esc(d.get("subtitle", ""))}</p>'
            f'{answer}<nav class="tabs">{"".join(tabs)}</nav>{kpis}{"".join(parts)}{foot}'
            + ("" if theirs else '<p class="ml-foot">Missing Links</p>') + "</main>")
    if half := re.search('[\ud800-\udfff]', body):  # looked for here, so that the check of a plan finds it too, and before the page that was there is emptied
        raise BadInput(f"a text holds half of a character, {half[0]!r}, as where an emoji was cut in two, and no page can show that; correct it first")
    css = "".join((ASSETS / name).read_text(encoding="utf-8") for name in ("tokens.css", "arc.css"))
    js = (ASSETS / "arc.js").read_text(encoding="utf-8")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(d["title"])}</title><style>{tokens_css}\n{look.PARTS}\n{css}</style></head><body>{body}<div class="tip" id="tip"></div><script>{js}</script></body></html>')


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render an arc series JSON as one self-contained light-and-dark HTML page. "
                                             "Exit 0 ok, 2 bad input, 3 refused (forward plan not anchored at today).")
    ap.add_argument("series", help="series JSON from series_build.py")
    ap.add_argument("out", help="HTML file to write")
    ap.add_argument("--tokens", help="your own colours: a CSS file that sets colours, nothing else (see look.py)")
    ap.add_argument("--forward", help="forward-plan JSON (goal, paths, plan, company_arc, milestones, payout)")
    a = ap.parse_args(argv)
    try:
        d = json.loads(Path(a.series).read_text(encoding="utf-8"), parse_float=arc_forward.Typed)  # it can hold the plan as well
        fwd = json.loads(Path(a.forward).read_text(encoding="utf-8"), parse_float=arc_forward.Typed) if a.forward else None
        if a.forward and not isinstance(fwd, dict):  # of null the page would take the plan that this file is there to replace
            raise BadInput("the forward file is not a JSON object")
        doc = build(d, look.tokens(a.tokens), fwd, a.tokens)
    except (BadInput, look.BadInput, OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}), file=sys.stderr)
        return 2
    except SystemExit as e:
        return int(e.code or 0)
    Path(a.out).write_text(doc, encoding="utf-8", newline="\n")
    print(json.dumps({"written": a.out, "bytes": len(doc.encode("utf-8")), "kind": d["kind"], "years": len(d["series"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
