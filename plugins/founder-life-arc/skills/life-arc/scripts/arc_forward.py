#!/usr/bin/env python3
"""arc_forward.py - the forward-plan panel: the history arc to today, then the way to the goal.

A library for arc_render.py (it inlines the SVG this module draws) with a small command line for checking a forward
file on its own. Two charts:
  person   the history line to today, then three paths that all start at today's point:
           required (what the goal needs), course (on course today, a low-to-high band), building (with a planned change)
  company  money put in and value today, then the revenue a year each exit path needs, and the sale at each exit year
Plus two tables: the plan worked back from the goal (milestones by year, what each year needs) and the company's
milestones and payout. Colours come from the page's tokens only.

    python arc_forward.py --check forward.json --series series.json

Exit codes: 0 ok, 2 bad input, 3 refused (a path does not start at today's point). Standard library only.
"""
import argparse
import calendar, contextlib, unicodedata
import hashlib
import html
import json
import math
import re
import sys
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Context, Decimal
from fractions import Fraction
from importlib import util
from pathlib import Path

PATHS = {"required": ("m", None, None), "course": ("p50", "p10", "p90"), "building": ("base", "low", "high")}
TAGS = {"required": "Required", "course": "On course", "building": "Building"}
CLS = {"required": "fr", "course": "fc", "building": "fb"}
esc = lambda s: html.escape(str(s), quote=True)  # noqa: E731


MOST, LEAST = 1e21, Decimal("1e-15")  # no person's or company's money is more, in the smallest unit of any currency, nor less, short of nothing: a cent is 1e-14 of a trillion
TIMES = {"/series": "year", "/birth": "year", "/events": "t", "/dots": "t", "/ahead": "t", "/phases": "from to", "/lanes/bars": "from to", "/eras": "from to", "/gaps": "year", "/conflicts": "year", "/forward/goal": "year", "/forward/plan": "year", "/forward/paths/points": "y", "/forward/milestones/paths": "exit_year"}  # where a history and its plan hold a year, or a point within one; a field called so anywhere else is a name or a note of the person's own. For "when" see _t
NAME = "[^/]*"  # one of the person's own in such a place, of a line or a source. A "/" in it is taken for a "~": no field has either in its name, so no name passes for one
SUMS = f"/series/((partial/)?(net|low|high)|memo|lines/{NAME}/(low|mid|high))|/(today_mix/(il)?liquid|change/today_net|conflicts/(difference|(kept|other)/mid)|funding/m|funding_totals/{NAME}|monthly/(burn|revenue))|/spending/(run_rate_a_month|one_off_total|refundable_total|by_category/a_month)|/forward/(goal/m|company_arc/steps/m|payout/rows/(pct|m))"  # where they hold a sum of money, or a share of one
FIGURES = rf"{SUMS}|/series/age|/forward/(paths/points/(m|p10|p50|p90|base|low|high)|payout/at_m|plan/target_m|milestones/(multiples/x|paths/(multiple|revenue_m_by_year/\d{NAME})))"  # and these, where true and false say no more than null. A key there that no figure begins is no year
WORDS, LISTS, TEXTS = "/forward/(payout/(rows/who|open)|paths/id)", "/forward/(paths(/points)?|plan|levers)", "/(sources|next_ten/(carry|change|stop)|series/partial/without|today_mix/(liquid_lines|illiquid_lines|guessed))"  # a name and a question: the page prints either whole, also one that is a list or an object. But as an id such a one is none, for what is in it is no word that a note may print. In the second whatever says something (see says) is an entry, and in the brackets of a list also an object with nothing in it. Without brackets a milestone or a point is a list of one, as is a text in the third, which holds words, and what says nothing an empty one (see listed)
written, own = lambda x: getattr(x, "written", str(x)), lambda t: getattr(t, "own", t)  # a number to the last digit it is written with (see Typed), or that Python shows of it: of 2023 and a row of nines a computer makes 2024. A nought is 0, also with an exponent that Decimal cannot read. And a time as a computer reads it in the file, before year_in cuts it: the order of two, and what else a page always chose by it, goes by this one
had_room = lambda e, first, last, reach, left, right: (X := lambda t: left + (t - first) / max(reach - first, 1) * (right - left))(min(own(e["to"]), last)) - X(max(own(e["from"]), first)) - 10  # noqa: E731  the room that a chart always had for the name of this phase: by the sums of its one drawing, before a phone had one, and by the dates in the file. Where that was too little the page had no name, and whether a reader may see it now is the owner's to decide
exact, full, digits = lambda x: Decimal(written(x)) if x else Decimal(0), lambda x: f"{y:,f}" if (y := Decimal(repr(x + 0)).normalize()).adjusted() > -7 else str(y), lambda x: str(Context(x.numerator.bit_length() + x.denominator.bit_length() + 1).divide(x.numerator, x.denominator))  # as it is written; every digit a computer keeps of it, so that no two numbers read the same (a -0 plus 0 is 0); and every digit of a Fraction, such as a sum of figures of the file
over, is_time, is_sum, quoted = lambda x: abs(x) > MOST or abs(x) == MOST and exact(x).copy_abs() > MOST, lambda x: 1 <= x <= 10000 and 1 <= exact(x) < 10000, lambda x: x >= LEAST and exact(x) >= LEAST, lambda x: f': "{written(x)}"' if re.fullmatch(r"[-\d .,:/]{1,40}", written(x)) else ""  # more than the most there is; a year from 1 to 9999, or a point within one; the least sum of money there is, or more; and a wrong time in a message: figures and the signs of a date, and never words of the person's own
stray, listed = lambda x: x.get("year") is None and not says(x.get("milestone")) and x.keys() - {"year", "milestone", "target_m", "needs", "grade", "settles"}, lambda x, place: x if isinstance(x, list) or not (re.fullmatch(LISTS, place) or isinstance(x, str) and re.fullmatch(TEXTS, place)) or place == "/forward/plan" and isinstance(x, dict) and stray(x) else [{"/forward/paths": {"id": ...}, "/forward/levers": ...}.get(place, x)] * says(x)  # an object with no year and nothing to read under "milestone", but with a field that no milestone has, is none that can be read: what it is may stand under that field, as in {"2030": "First sale"}. Within the brackets of a list and without them it is refused (see rating). With one of the two such a field is passed over. An empty object is not refused: within brackets it is a milestone that is open, and without them it counts as none. Paths and levers without the brackets of a list are not read: whether a reader may see a word of them is the owner's to decide. They leave a mark (...), of which the notes say that it is no list


def says(x):  # whether there is anything to read in it, however deep in lists and notes: blank words, null, true, false and 0 say nothing
    inside = [x]
    for y in inside:  # it grows on the way
        inside += [*y, *y.values()] if isinstance(y, dict) else y if isinstance(y, list) else []
    return any(re.sub(NO_ROOM + r"|[\s\u115f\u1160\u2800\u3164\uffa0]", "", y) if isinstance(y, str) else y and y is not True and not isinstance(y, (dict, list)) for y in inside)  # the last five are blank letters


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and not over(x)


def checked(x, place="", deep=0):
    """What a history holds, or at the place "/forward" its plan, with the times as year_in gives them, and with "" for words that show nothing, and for true and false in the place of a name, a question or a figure that is no sum, or with null under five names of a figure that may be missing. Stops in the places of FIGURES at one that no sum of money reaches, for there is no scale for it, and at NaN, and in those of SUMS at true and false. A name and a question with anything to read in them (see says) stay as they are. Nothing else that is drawn lies fifty levels deep, and a note can lie deeper than Python follows."""
    if re.fullmatch(WORDS, place):
        return "" if not says(x) or place.endswith("/id") and isinstance(x, (dict, list)) else x
    if isinstance(x, dict) and deep < 50:  # a "/" in a key is part of its name. Rows set aside for a wrong year or sum are only listed, and without lanes, as for a company, no day is drawn
        aside = [] if place else ["skipped_rows"] + ["lanes", "dots", "ahead"] * (x.get("kind") != "person" or not isinstance(x.get("lanes"), list) or not x["lanes"])
        return {k: y if k in aside and not isinstance(y, str) else checked(listed(y, at), at, deep + 1) if k not in TIMES.get(place, "").split() else year_in(y, k, words=place in ("/eras", "/gaps")) for k, y in x.items() for at in [place + "/" + str(k).replace("/", "~")]}
    if isinstance(x, list) and deep < 50:
        out, years = [{} if place == "/forward/paths" and not isinstance(y, dict) else checked(y, place, deep + 1) if isinstance(y, (dict, list)) or not own else y for y in x if not (own := re.fullmatch(LISTS, place)) or isinstance(y, dict) or says(y)], [o.get("year") for o in x] if place == "/series" else []
        if None in years or [exact(y) for y in years] != sorted({int(y) for y in years}) or years and not all(o.get("lines") or o.get("grade") for o in out):  # two rows in one year would be drawn on one another
            raise ValueError('the rows of the history, in "series", must each stand for the end of one year, as a whole number, in order and none twice, and have its lines or a grade')
        return out
    key, flag = place.rpartition("/")[2], isinstance(x, bool)
    if re.fullmatch(SUMS, place) if flag else isinstance(x, (int, float)) and (x != x or over(x) or not x and re.match("-?[0.]*[1-9]", written(x))) and re.fullmatch(FIGURES, place):
        raise ValueError(f"the figure {written(x)[:40].lower()} is {'no number' if x != x or flag else 'larger than any sum of money' if x else 'so small that a computer makes 0 of it'}, so no chart can show it; correct it first")
    return (Typed(repr(x)) if type(x) is float else x) if not (flag and re.fullmatch(FIGURES, place) or isinstance(x, str) and not says(x)) else None if key in ("age", "net", "m", "pct", "multiple") else ""


def year_in(x, key="year", words=False):
    """A whole year as 2024, also where it is written 2024.0 or "2024", and a time within a year to four digits, less than an hour, cut there: the one in the file stays with it as its own. Stops at a time that is no year, such as the seconds a computer counts: a chart that reached to it would never be done. Where no time is drawn, an era can end "today"."""
    t = int(x) if isinstance(x, str) and re.fullmatch("[0-9]{4}", x) else x  # four figures and no more: each year has one spelling, so no two keys are one year
    if t is None or words and isinstance(t, str):
        return checked(t)
    if not _num(t) or not is_time(t):
        raise ValueError(f'"{key}" is not a year{quoted(x)}; write it as a number, like 2024, or 2024.5 for the middle of that year')
    t, read = exact(t).quantize(Decimal("0.0001"), ROUND_DOWN), own(t); return type("Time", (int if t == int(t) else float,), {"own": read})(t)


class Typed(float):
    """A number of the file with a point or an exponent in it, or a sum of such, which also knows how it is written: a computer keeps some sixteen of its digits, and the page shows as many of those as a place has room for, or all where that would say 0. A total by source of which a computer makes 0 stands as it is written."""
    def __new__(cls, written):
        x = super().__new__(cls, written); x.written = written; return x

    def __format__(self, how):
        return said if re.search("[1-9a-z]", said := super().__format__(how)) or not re.match("-?[0.]*[1-9]", self.written) else "+" * (how[:1] == "+" and self > 0) + (full(self) if self else self.written)


def moment(t):
    """A year, or a point within one with two digits after it, cut there and not rounded: 2024.999 lies in 2024."""
    return format(Decimal(str(t)).quantize(Decimal("0.01"), ROUND_DOWN) + 0, "f").rstrip("0").rstrip(".")


# ------------------------------------------------------------------ the room words take (arc_render.py uses it too)

LETTERS = ((0.36, " ijlI.,:;'\u2018\u2019\u00b7"), (0.48, "rtf()[]!-/\\"), (0.5, '"'), (0.84, "w&+=<>~^#\u2013"), (1.1, "WMm@%\u2014\u2026\u00e6\u0153\u0149"), (1.81, "\u2031\u2167\u27f7\u27fa\u2a0c\ufb17\u1671\u1672\u1673\u1674\u1675\u1676\u1685\u168a\u168f\u1694\U0001f634"), (2.7, "\U0001f850\U0001f852"))  # all that take more than 1.45
NO_ROOM = "[\u00ad\u0300-\u0362\u061c\u180b-\u180f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufe00-\ufe0f\ufeff\U0001d173-\U0001d17a\U000e0000-\U000e0fff]"  # signs that are never shown, and the accents that take no room in any of the five


def width(words, size, bold=False):
    """The most room these words take in letters of this size. The page is shown in the reader's own font, so every character counts as wide as the widest of five common ones draws it (DejaVu Sans, Inter, and those cut like Arial, Helvetica and Calibri), or wider. One that none of them has counts as 1.45 of the size: few letters are wider, but a whole phrase in one sign can be, and may then be cut at the edge. A sign that is never shown, an accent, and a mark over a letter of its own script take none."""
    total, script = 0.0, ""
    for ch in re.sub(NO_ROOM, "", unicodedata.normalize("NFC", str(words))):
        before, script = script, unicodedata.name(ch, "").split(" ")[0]  # DEVANAGARI for each letter and mark of that script
        if unicodedata.category(ch) == "Mn" and before == script != "NKO":  # one with no such letter under it is drawn with a ring, or in a box; DejaVu Sans Bold sets those of N'Ko beside the letter
            continue
        total += next((em for em, chars in LETTERS if ch in chars), None) or ((0.84 if ch.isupper() else 0.67) if ch < "\u0080" or ch in "\u201c\u201d\u2022\u20ac" else (0.84 if ch.islower() else 1.1) if ch < "\u0180" else 1.45)
    return total * size * (1.12 if bold else 1)


def shorten(words, room, size, bold=False):
    """The words if they fit the room, else as many letters as fit and an ellipsis, else nothing."""
    if width(words := str(words), size, bold) <= room:
        return words
    cut, fits, over = lambda n: words[:n].rstrip(" ,:"), 2, len(words) + 1  # by halves, so a label of any length is measured a few times only
    while over - fits > 1:
        fits, over = (n, over) if width(cut(n := (fits + over) // 2) + "\u2026", size, bold) <= room else (fits, n)
    return cut(fits) + "\u2026" if len(cut(fits)) > 2 else ""


def across(x, w):
    """Where a box begins and how wide it is, to a tenth, or to four digits where it is so small that a tenth could make nothing of it."""
    return tuple(f"{v:.{1 if w >= 1 else 4}f}" for v in (x, max(w, 0)))


def apart(marks, least, X=lambda x: x):
    """The marks that stand clear of each other: each, in the order given, only where it is so far from those before it."""
    out = []
    for m in marks:
        out += [m] if all(abs(X(m) - X(k)) >= least for k in out) else []
    return sorted(out)


def ends(spans):
    """Where the name of each phase must end, given when each begins and ends: where the next one begins, for two may be at one time."""
    order = sorted((a, n) for n, (a, _) in enumerate(spans)); return [min(b, c) for _, b, c in sorted((n, spans[n][1], c) for (_, n), (c, _) in zip(order, order[1:] + [(math.inf, 0)]))]


class Words:
    """The words on a chart. Each goes to the first of its places where it stands whole on the drawing and clear of all others (True), or is left out (False)."""
    def __init__(self, P, W, H):
        self.P, self.W, self.H, self.boxes = P, W, H, []

    def put(self, words, size, cls, *places, bold=False, must=False):
        w = width(words, size, bold)
        for x, y, anchor in places:
            box = ((left := x - w * {"start": 0, "middle": 0.5, "end": 1}[anchor]), y - size * 0.85, left + w, y + size * 0.25)
            if must or (min(left, box[1]) >= 0 and box[2] <= self.W and box[3] <= self.H and not any(box[0] < b[2] + 2 and b[0] < box[2] + 2 and box[1] < b[3] and b[1] < box[3] for b in self.boxes)):
                self.boxes.append(box); self.P.append(("text", {"x": x, "y": y, "t": words, "cls": cls, "fs": size, "anchor": anchor})); return True
        return False


# ------------------------------------------------------------------ reading the forward file

def required_points(y0, v0, y1, v1, step=5):
    """The straight compound line from today's point to the goal, as points; a straight line if today is not positive."""
    if y1 <= y0:
        return []
    years, (a, b) = [*(y0 + n for n in range(0, math.ceil(y1 - y0), step)), y1], (Decimal(repr(float(v))) for v in (v0, v1))  # as a computer keeps them: of 1e-1000000 nothing is left, and no growth leads from that to a goal
    pts = []
    for y in years:
        f = Decimal(y - y0) / Decimal(y1 - y0)
        if a > 0 and b > 0:
            v = a * (b / a) ** f
        else:
            v = a + (b - a) * f
        pts.append({"y": y, "m": float(b if y == y1 else v)})  # the last is the goal itself: from -1e20 up, the digits of a small one are lost on the way
    return pts


def forward(raw, today):
    """(fw, notes, findings). today = {"year", "net", "low", "high"} from the history series.

    Every path must start at today's point: its first year is today's year and its centre (or band) holds today's net
    within today's low-to-high range, or beside it by no more than half a percent of that net or 0.005, whichever is more. A path that does not is refused, and one that starts beside that point, or later that year, is led there from it."""
    notes, findings, paths = [], [], []
    if not isinstance(raw, dict):
        raise ValueError("the forward file is not a JSON object")
    if today.get("net") is None:
        raise ValueError("today's figure is not known (a line has no current figure); record a current balance for each "
                         "line before drawing a plan from today")
    g = raw.get("goal") if isinstance(raw.get("goal"), dict) else {}
    goal = None
    if _num(g.get("year")) and _num(g.get("m")):
        goal = {"year": float(g["year"]), "m": float(g["m"]), "words": str(g.get("words") or "")[:400]}
        if goal["year"] <= today["year"]:
            raise ValueError(f"the goal year {g['year']} is not after today ({today['year']}); name a year still ahead")
    elif raw.get("goal"):
        notes.append("the goal has no numeric year and value; not drawn")
    have = {p.get("id") for p in raw.get("paths") or [] if isinstance(p, dict)}
    src = [p for p in raw.get("paths") or [] if isinstance(p, dict)]
    if goal and "required" not in have:
        src.insert(0, {"id": "required", "label": "What the goal requires", "grade": "inferred",
                       "basis": "a steady compound line from today's point to the goal, worked out here",
                       "points": required_points(today["year"], today["net"], goal["year"], goal["m"])})
    bare = '"%s" is no list, so nothing in it is shown; put square brackets around it'; net, low, high, reach = *(Fraction(exact(today[k])) for k in ("net", "low", "high")), own(g["year"]) if goal else 0  # to the last digit, as the start of a path below: a computer makes 0.005 of 0.0050000000000000001, which is more. And how far the plan goes, see had_room
    for pa in src:
        pid = pa.get("id")
        if pid not in PATHS:
            notes.append(bare % "paths" if pid is ... else f"path {str(pid)[:30] if pid else 'without an id'} not drawn (unknown id; use required, course or building)")
            continue
        mid, lo, hi = PATHS[pid]
        pts = []
        for q in pa.get("points") or []:
            if not isinstance(q, dict) or not _num(q.get("y")):
                continue
            pt = {"y": float(q["y"]), "m": float(q[mid]) if _num(q.get(mid)) else None}
            if [*(given := {k: Fraction(exact(q[k])) for k in (lo, mid, hi) if _num(q.get(k))}).values()] != sorted(given.values()):  # nor is such a row of a history taken, see series_build.py
                raise ValueError(f"{lo} <= {mid} <= {hi} does not hold for {moment(pt['y'])} on the path {pid}; correct it first")
            pt["y"], pt["exact"] = max(pt["y"], int(own(q["y"]))), (own(q["y"]), given.get(mid, sum(given.values()) / 2))  # it stands in the year that a computer reads, 2025 of 2024 and a row of nines. And its time and its figure there, or the middle of its range, before anything of them is cut
            if lo and _num(q.get(lo)) and _num(q.get(hi)):
                pt["lo"], pt["hi"] = float(q[lo]), float(q[hi])
            elif any(q.get(k) not in (None, "") for k in (lo, hi)) and (half := f"path {pid}: a range is drawn only where both of its ends are numbers") not in notes:
                notes.append(half)
            if pt["m"] is not None or "lo" in pt:
                pts.append(pt)
        pts.sort(key=lambda x: exact(x["exact"][0]))
        if len(pts) < 2:
            notes.append(f"path {pid} not drawn (fewer than two numeric points)")
            continue
        first = pts[0]
        start, reach = first["exact"][1], max(reach, *(q.pop("exact")[0] for q in pts))  # the figure at its first time, and how far it goes, also where it is a second path with this id, which is not drawn
        if int(first["y"]) != int(today["year"]):
            findings.append({"check": "FORWARD_NOT_AT_TODAY", "path": pid,
                             "detail": f"path {pid} starts in {moment(first['y'])}, not at today's point ({today['year']})"})
            continue
        if not (min(low, net) - (slack := Fraction(max(abs(net), 1), 200)) <= start <= max(high, net) + slack):
            findings.append({"check": "FORWARD_NOT_AT_TODAY", "path": pid,
                             "detail": f"path {pid} starts at {float(start):g}, outside today's range {float(low):g} to {float(high):g} (to six digits)"})
            continue
        if any(p["id"] == pid for p in paths):  # only now: one that is refused is refused also where it stands second
            notes.append(f"path {pid} not drawn (there is one with this id already)")
            continue
        if (first["y"], first["m"]) != (today["year"], today["net"]):  # the panel says that every path starts at today's point
            pts.insert(0, {"y": today["year"], "m": today["net"]})
        for u, v, lo, hi in (("lo", "hi", "m", "m"), ("m", "m", "lo", "hi")):  # the band, and then the line. Each is straight between two points that have it, but where it would pass one by that stands between them: then it goes through the middle of all those
            at = [i for i, q in enumerate(pts) if q.get(u) is not None]
            for a, b in zip([-1, *at], at):  # and the band opens from the midpoints before the first range
                p, gap, r = pts[a], pts[a + 1:b], pts[b]
                if a < 0 or any(p[u] + (r[u] - p[u]) * (t := (q["y"] - p["y"]) / (r["y"] - p["y"] or 1)) > q[hi] or q[lo] > p[v] + (r[v] - p[v]) * t for q in gap):
                    pts[a + 1:b] = [{**q, **dict.fromkeys((u, v), (q[lo] + q[hi]) / 2)} for q in gap]
        paths.append({"id": pid, "label": str(pa.get("label") or pid)[:160], "grade": str(pa.get("grade") or "")[:60],
                      "basis": str(pa.get("basis") or "")[:200], "points": pts})
    plan = [p for p in raw.get("plan") or [] if isinstance(p, dict) and _num(p.get("year"))]
    return {"as_of": str(raw.get("as_of") or ""), "goal": goal, "paths": paths, "plan": sorted(plan, key=lambda p: exact(own(p["year"]))), "levers": [lv for lv in raw.get("levers") or [] if isinstance(lv, dict) and lv.get("name")][:6], "reach": reach}, notes + [bare % "levers"] * (bool(paths or goal) and ... in (raw.get("levers") or [])), findings


# ------------------------------------------------------------------ person chart: history then the way forward

def _ticks(lo, hi):
    hi = hi if hi - lo > 4e-6 else lo + 1  # as on the arc (see nice in arc_render.py): sums that small lie on the 0 of a scale to 1
    tens = max(math.floor(math.log10(span := hi - lo)) - 1, -6); step = next(m * 10.0 ** e for e in (tens, tens + 1) for m in (1, 2, 5) if span / (m * 10.0 ** e) <= 9)  # ... 0.1, 0.2, 0.5, 1, 2 ...
    t, out = math.floor(lo / step) * step, []
    while t <= hi + 1e-9:
        out.append(round(t, 6))
        t += step
    return out


def geometry(rows, eras, fw, W=960, H=420, fs=None, phone=False):  # phone: with smaller margins
    """rows: [{"year","net","low","high","age"}]; eras: [{"from","to","label"}]. Returns primitives (kind, attrs)."""
    fs = fs or {"ax": 11, "cap": 11, "lab": 11.5}
    y0h, y1h = rows[0]["year"], rows[-1]["year"]
    fpaths = (fw or {}).get("paths") or []
    goal = (fw or {}).get("goal")
    ahead = bool(fpaths or goal)
    x_max = max([y1h] + [p["points"][-1]["y"] for p in fpaths] + ([goal["year"]] if goal else []))
    vals = [r["net"] for r in rows] + [r["low"] for r in rows] + [r["high"] for r in rows]
    fvals = [v for p in fpaths for q in p["points"] for v in (q["m"], q.get("lo"), q.get("hi")) if v is not None] + ([goal["m"]] if goal else [])
    vmin, vmax = min(vals + fvals + [0.0]), max(vals + fvals + [0.0])
    ticks = _ticks(vmin, vmax * 1.06)
    lo_v, hi_v = ticks[0], max(ticks[-1], vmax)
    birth = rows[-1]["year"] - exact(rows[-1]["age"]).quantize(Decimal("0.0001")).normalize() if _num(rows[-1].get("age")) else None  # to four digits, as a time. A file may hold words there
    word = max(width(w, fs["ax"]) for yr in (y0h, int(x_max)) for w in (yr, "" if birth is None else f"age {yr - birth}")) + 6  # a label: the longest is the last or, long before the birth, the first
    L, T, R = max([0 if phone else fs["ax"] * 4.6, word / 2] + [8 + width(f"{t:g}", fs["ax"]) for t in ticks]), fs["lab"] * 3.0, W - max([word / 2] + ([12 + width(t, fs["lab"], True) for t in [TAGS[p["id"]] for p in fpaths] + ["Goal"] * bool(goal)] if ahead else [fs["ax"] * 2.6]))
    B = H - fs["ax"] * 4.0
    X = lambda yr: L + (yr - y0h) / max(x_max - y0h, 1) * (R - L)  # noqa: E731
    Y = lambda v: B - (v - lo_v) / max(hi_v - lo_v, 1e-9) * (B - T)  # noqa: E731
    P = []
    say = Words(P, W, H); say.boxes += [(X(goal["year"]) - 8, Y(goal["m"]) - 8, X(goal["year"]) + 8, Y(goal["m"]) + 8)] if goal else []  # no name lies on its mark
    past = [(i, e, (a, b)) for i, e in enumerate(eras or []) for a, b in [(max(e["from"], y0h), min(e["to"], y1h))] if b > a]
    P += [("rect", {"x": X(a), "y": T, "w": X(b) - X(a), "h": B - T, "cls": f"ph ph{i % 3}"}) for i, _, (a, b) in past]
    for (_, e, (a, _)), end in zip(past, ends([span for *_, span in past])):
        if X(end) - X(a) - 10 >= width(e["label"], fs["cap"]) and had_room(e, (fw or {}).get("since", y0h), y1h, (fw or {}).get("reach", x_max), 11 * 4.6, 960 - 11.5 * 9) >= 11 * 0.56 * len(str(e["label"])):  # the room it needs now, and the one it always needed
            say.put(e["label"], fs["cap"], "cap", (X(a) + 6, B - 8, "start"))
    if ahead:
        P.append(("rect", {"x": X(y1h), "y": T, "w": R - X(y1h), "h": B - T, "cls": "ph ahead"}))
        if R - X(y1h) - 6 >= width("From here", fs["cap"]):
            say.put("From here", fs["cap"], "cap", (X(y1h) + 6, B - 8, "start"))
    for t in ticks:
        P.append(("line", {"x1": L, "x2": R, "y1": Y(t), "y2": Y(t), "cls": "gl g0" if t == 0 else "gl"}))
        say.put(f"{t + 0.0:g}", fs["ax"], "ax", (L - 8, Y(t) + fs["ax"] * 0.36, "end"), must=True)  # a computer can come to -0, and that plus 0 is 0
    step = 2 if x_max - y0h <= 30 else 5
    for yr in apart([int(x_max), y1h, y0h, *range(math.ceil(y0h), int(x_max) + 1, step)], word, X):  # the last year first, then today's and the first, then those between where there is room
        say.put(str(yr), fs["ax"], "ax", (X(yr), B + fs["ax"] * 1.7, "middle"), must=True)
        if birth is not None:
            P.append(("text", {"x": X(yr), "y": B + fs["ax"] * 3.0, "t": f"age {yr - birth}", "cls": "ax ax3", "fs": fs["ax"] * 0.92, "anchor": "middle"}))
    P.append(("area", {"pts": [(X(r["year"]), Y(r["high"])) for r in rows] + [(X(r["year"]), Y(r["low"])) for r in reversed(rows)], "cls": "band"}))
    P.append(("poly", {"pts": [(X(r["year"]), Y(r["net"])) for r in rows], "cls": "nl"}))
    for r in rows:
        P.append(("dot", {"x": X(r["year"]), "y": Y(r["net"]), "r": 3.2, "cls": "nd", "tip": f"{r['year']}: {r['net']:.2f}"}))
    now = rows[-1]
    P.append(("dot", {"x": X(now["year"]), "y": Y(now["net"]), "r": 6, "cls": "mk"}))
    labels = []
    for pa in fpaths:
        cls = CLS[pa["id"]]
        bp = [q for q in pa["points"] if "lo" in q]
        if len(bp) >= 2:
            P.append(("area", {"pts": [(X(q["y"]), Y(q["hi"])) for q in bp] + [(X(q["y"]), Y(q["lo"])) for q in reversed(bp)], "cls": cls + "a"}))
        mp = [q for q in pa["points"] if q["m"] is not None]
        if len(mp) >= 2:
            P.append(("poly", {"pts": [(X(q["y"]), Y(q["m"])) for q in mp], "cls": cls}))
            end_y = Y(mp[-1]["m"])
        if pa["points"][-1]["m"] is None:  # the name stands beside the end of the path, and this one ends in a range alone
            end_y = (Y(bp[-1]["hi"]) + Y(bp[-1]["lo"])) / 2
        labels.append((end_y, TAGS[pa["id"]], cls + "t"))
    if goal:
        gx, gy = X(goal["year"]), Y(goal["m"])
        P.append(("diamond", {"x": gx, "y": gy, "r": 7, "cls": "goal"}))
        labels.append((gy, "Goal", "gt"))
    till = {TAGS[p["id"]]: X(p["points"][-1]["y"]) for p in fpaths} | ({"Goal": gx} if goal else {})
    early, labels = ([one for one in sorted(labels) if (till[one[1]] < R - 1) == before] for before in (True, False))
    if labels:  # stack the end tags in the right-hand margin so none overlaps
        gap, placed, last = fs["lab"] * 1.4, [], -1e9
        for y, txt, cls in sorted(labels):
            y = max(y, last + gap, T + fs["lab"])
            placed.append((y, txt, cls))
            last = y
        over = last - (B - 4)
        for y, t_, c in placed:
            say.put(t_, fs["lab"], "pl " + c, (R + 12, y - max(over, 0) + fs["lab"] * 0.36, "start"), bold=True, must=True)
    for y, t, c in early:  # what ends before the last year has its name at its own end, or up to two lines lower or higher, but over the foot. Only where all that is taken it goes to the margin too
        lines = [min(y, B - 4) + fs["lab"] * 1.4 * n for n in (0, 1, -1, 2, -2, *range(3, 9), *range(-3, -9, -1))]
        say.put(t, fs["lab"], f"pl {c} fl", *((x, at + fs["lab"] * 0.36, "start") for x, some in ((till[t] + 12, lines[:5]), (R + 12, lines)) for at in some if at <= B - 4), bold=True)
    spots = [(X(now["year"]) + 8 * s, Y(now["net"]) + fs["lab"] * h, "end" if s < 0 else "start") for h in (-1, 1.8, -2.4) for s in (-1, 1)]  # a short history leaves no room on the left
    any(say.put(f"today: {t}", fs["lab"], "ml", *spots, bold=True) for t in (f"{now['net']:.2f}", f"{now['net']:.3g}"))  # in short, if it is long
    P.append(("size", {"h": H}))
    return P


def legend_html(fw):
    out = []
    g = (fw or {}).get("goal")
    if g:
        out.append(f"<span class='lg'><i class='sw-goal'></i><b>Goal</b>&nbsp;{esc(g['words'] or '')} ({g['m']:g} by {moment(g['year'])})</span>")
    for pa in (fw or {}).get("paths") or []:
        txt = pa["label"] + (f" ({pa['grade']}" + (f"; {pa['basis']}" if pa["basis"] else "") + ")" if pa["grade"] else "")
        out.append(f"<span class='lg'><i class='sw-{CLS[pa['id']]}'></i><b>{esc(TAGS[pa['id']])}</b>&nbsp;{esc(txt)}</span>")
    return "<div class='legend'>" + "".join(out) + "</div>" if out else ""


def plan_html(fw, unit):
    plan = (fw or {}).get("plan") or []
    if not plan:
        return ""
    rows = "".join(f"<tr><td>{int(p['year'])}</td><td>{esc(p.get('milestone', ''))}</td>"
                   f"<td class='num'>{esc(format(p['target_m'], 'g')) if _num(p.get('target_m')) else ''}</td>"
                   f"<td>{esc(p.get('needs', ''))}</td><td>{esc(p.get('grade', ''))}</td></tr>" for p in plan)
    return ("<p><b>Worked back from the goal</b>: each year's milestone, and what that year needs.</p>"
            f"<div class='scroll'><table><thead><tr><th>Year</th><th>Milestone</th><th class='num'>Target ({esc(unit)})</th>"
            f"<th>What the year needs</th><th>Grade</th></tr></thead><tbody>{rows}</tbody></table></div>")


# ------------------------------------------------------------------ company chart

def _t(when):
    """Where a step of the company stands in time: 2024-05-12, 2024-05, 2024 for the middle of that year, or a number such as 2024.4. None where there is no year at all. A date written in another way is refused: put in the middle of its first four figures, 20240512 or "Dec 2024" could make an older price the last one, and so today's. The place is a fraction: February begins a twelfth into the year, and no row of digits is that. Each month is a twelfth of the year however many days it has, and each day an equal part of its own month: 2023.125 is the middle of February, and the 16th comes after it."""
    s = written(when).strip()
    if isinstance(when, (int, float)) and not isinstance(when, bool):
        if is_time(when):
            return Fraction(exact(when)) + (Fraction(1, 2) if exact(when) == int(when) else 0)  # a whole number is a year, and stands in its middle
    elif not re.search(r"\d{4}", s):
        return None
    m = re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", s)
    try:
        day = datetime(int(m[1]), int(m[2] or 1), int(m[3] or 1))
    except (TypeError, ValueError):  # another way of writing, or a day that is none
        raise ValueError(f'the date of a step of the company has no certain place on the chart{quoted(s)}; write it like 2024-05-12, 2024-05 or 2024') from None
    return day.year + (Fraction(day.month - 1, 12) + Fraction(day.day - 1, 12 * calendar.monthrange(day.year, day.month)[1]) if m[2] else Fraction(1, 2))


def company(raw):
    """(data or None, notes) from the forward file's company_arc, milestones and payout keys."""
    raw, d, notes = raw or {}, {}, []
    for k, part in (("company_arc", "steps"), ("milestones", "paths"), ("milestones", "multiples"), ("payout", "rows")):
        if isinstance(raw.get(k), dict) and (xs := raw[k].get(part)) not in (None, ""):  # beside a list that is left out, null or blank nothing of that part is on the page, but for the multiples
            if not isinstance(xs, list) or any(not isinstance(x, dict) for x in xs if x not in (None, "")):  # a name in another form passed for nobody
                raise ValueError(f'"{part}" in "{k}" must be a list of entries in braces; write it so, or leave it out')
    ba = raw.get("company_arc")
    if isinstance(ba, dict) and isinstance(ba.get("steps"), list):
        money, value = [], []
        for s in ba["steps"]:
            if not isinstance(s, dict) or _t(s.get("when")) is None or not _num(s.get("m")):  # a wrong date is refused with or without a figure
                continue
            what = str(s.get("what") or "")
            item = {"t": _t(s["when"]), "m": s["m"], "what": what}
            (value if s.get("type") == "value" or re.match(r"(?i)today\b", what) else money).append(item)
        value.sort(key=lambda s: s["t"])  # the last one is today's price, and the only one shown; of two on one day, the later line
        d["company_arc"] = {"label": str(ba.get("label") or ""), "grade": str(ba.get("grade") or ""), "money": money, "value": value}
    ms = raw.get("milestones")
    if isinstance(ms, dict) and isinstance(ms.get("paths"), list):
        paths = []
        for p in ms["paths"]:
            if not isinstance(p, dict) or not isinstance(p.get("revenue_m_by_year"), dict):
                continue
            rev = {y: v for y, v in [(year_in(y), v) for y, v in p["revenue_m_by_year"].items() if re.match(r"\s*\d", str(y))] if _num(v)}  # and so is a wrong year
            if rev and _num(p.get("exit_year")):
                paths.append({"case": str(p.get("case") or ""), "multiple": p.get("multiple"), "exit_year": p["exit_year"],
                              "rev": dict(sorted(rev.items()))})
        d["milestones"] = {"label": str(ms.get("label") or ""), "grade": str(ms.get("grade") or ""), "paths": paths,
                           "multiples": [m for m in ms.get("multiples") or [] if isinstance(m, dict)]}
    po = raw.get("payout")
    if isinstance(po, dict) and isinstance(po.get("rows"), list) and _num(po.get("at_m")):
        d["payout"] = po
    if isinstance(po, dict) and any(r.get(k) is not None and not _num(r[k]) for r in po.get("rows") or [] if isinstance(r, dict) for k in ("pct", "m")):  # with a price or without one
        raise ValueError("a share or a sum in who gets what at a sale is no figure; write it as a number, or leave it out")
    ba, sale = d.get("company_arc") or {}, [d["payout"]["at_m"]] if d.get("payout") and _drawn_paths(d) else []
    if none := [f"{what} of the company is {written(m)}" for what, m in [("a step", s["m"]) for s in ba.get("money", []) + ba.get("value", [])[-1:]] + [("the sale", m) for m in sale] if not is_sum(m)]:
        raise ValueError(f"{none[0]}, and a scale that goes in steps of ten has no place for nothing, for less than any sum of money or for money paid back; take it out of the plan, and say so")
    if not (ba.get("money") or ba.get("value") or (d.get("milestones") or {}).get("paths")):  # an empty list adds nothing, and who gets what at a sale stands beside one of these only: alone it does not go onto the page
        return None, notes + ["no company_arc or milestones to draw"]
    return d, notes


def _drawn_paths(d):
    ps = (d.get("milestones") or {}).get("paths") or []
    return (sorted([p for p in ps if p["case"] == "base"], key=lambda p: p["exit_year"]) or sorted(ps, key=lambda p: p["exit_year"]))[:2]


def company_geometry(d, W=960, H=380, fs=None):
    fs = fs or {"ax": 11, "cap": 11, "lab": 11}
    paths = _drawn_paths(d)
    ba = d.get("company_arc") or {}
    target = (d.get("payout") or {}).get("at_m")
    steps = ba.get("money", []) + ba.get("value", [])[-1:]  # what is drawn: of the prices only the last
    ts, vals = [s["t"] for s in steps] + [y for p in paths for y, v in p["rev"].items() if is_sum(v)] + [p["exit_year"] for p in paths if _num(target)], [v for v in [s["m"] for s in steps] + [v for p in paths for v in p["rev"].values()] + ([target] if paths and _num(target) else []) if is_sum(v)]
    if not ts or not vals:
        return []
    x0, x1 = math.floor(min(ts)), max(ts) + 0.4
    lo, hi = min(vals), max(vals)
    ticks = [t for m in (1, 5, 2) for t in (m * 10.0 ** e for e in range(math.floor(math.log10(lo)) - 1, math.ceil(math.log10(hi)) + 1)) if lo / 1.5 <= t <= hi * 1.6] or [lo]
    flo, fhi, T, R = math.log10(min(lo / 1.3, *ticks)), math.log10(max(hi * 1.25, *ticks)), fs["lab"] * 1.6, W - fs["lab"] * 3.2
    B = H - fs["ax"] * 2.6
    Y = lambda v: B - (math.log10(v) - flo) / (fhi - flo) * (B - T)  # noqa: E731
    ticks = apart(ticks, fs["ax"] * 1.3, Y)  # over many powers of ten the fives and the twos give way
    L = max([fs["ax"] * 4.2] + [6 + width(f"{t:g}", fs["ax"]) for t in ticks])
    X = lambda t: L + (t - x0) / (x1 - x0) * (R - L)  # noqa: E731
    P = []
    say = Words(P, W, H)
    for t in ticks:
        P.append(("line", {"x1": L, "x2": R, "y1": Y(t), "y2": Y(t), "cls": "gl"}))
        say.put(f"{t:g}", fs["ax"], "ax", (L - 6, Y(t) + fs["ax"] * 0.36, "end"), must=True)
    for yr in apart([int(x1), *range(int(x0), int(x1) + 1, 2)], width(int(x1), fs["ax"]) + 6, X):
        say.put(str(yr), fs["ax"], "ax", (X(yr), B + fs["ax"] * 1.6, "middle"), must=True)
    last = (ba.get("value") or [None])[-1]  # today's price
    if last:
        P.append(("rect", {"x": X(last["t"]), "y": T, "w": R - X(last["t"]), "h": B - T, "cls": "ph ahead"}))
    ax, lab, dots, todo = fs["ax"], fs["lab"], [], ([], [], [], [])  # all that is drawn first, then the words, the most needed first: the list and the table under the chart have them all

    def dot(x, y, r, cls, tip):
        P.append(("dot", {"x": x, "y": y, "r": r, "cls": cls, "tip": tip})); dots.append((x - r, y - r, x + r, y + r))

    def label(rank, words, size, cls, x, y, off, *places, bold=False):
        """Words for the point x, y: each place is a side of it (-1 left, 0 over or under, 1 right) and a height in letters."""
        todo[rank].append((words, size, cls, [(x + side * off, y + size * h, ("middle", "start", "end")[side]) for side, h in places], bold))

    for i, s in enumerate(ba.get("money", [])):
        x, y = X(s["t"]), Y(s["m"])
        dot(x, y, ax * 0.35, "k5d", s["what"]); label(2, f"{s['m']:g} in", ax, "ax", x, y, ax * 0.7, (0, 1.4 if i % 2 else -0.8), (0, -0.8 if i % 2 else 1.4), (1, 0.36), (-1, 0.36))
    if last:
        x, y = X(last["t"]), Y(last["m"]); dot(x, y, ax * 0.5, "mk", last["what"]); label(0, f"worth {last['m']:g} today", lab, "ml", x, y, 6, (-1, -0.8), (1, -0.8), (-1, 1.6), (1, 1.6), bold=True)
    for k, p in enumerate(paths):
        cls = "fc" if k == 0 else "fb"
        pv = [(yr, v) for yr, v in p["rev"].items() if is_sum(v)]
        P.append(("poly", {"pts": [(X(yr), Y(v)) for yr, v in pv], "cls": cls}))
        for yr, v in pv:
            dot(X(yr), Y(v), ax * 0.32, cls + "d", f"{yr}: revenue {v:g} a year"); label(3, f"{v:g}", lab * 0.9, cls + "t", X(yr), Y(v), ax * 0.6, *(((-1, -0.17), (1, 1.0)) if k == 0 else ((1, 1.0), (-1, -0.17))), (0, -0.8), (0, 1.6))
        if _num(target):
            x, y, r = X(p["exit_year"]), Y(target), ax * 0.6; P.append(("diamond", {"x": x, "y": y, "r": r, "cls": "goal"})); say.boxes.append((x - r, y - r, x + r, y + r))
            label(1, f"sale {target:g}, {moment(p['exit_year'])}", lab, "gt", x, y, ax * 0.9, *((-1, 0.36), (-1, 1.6), (-1, 2.9))[k:], bold=True)
    for rank, labels in enumerate(todo):
        say.boxes += dots if rank == 2 else []  # what it is worth and what it sells for may lie on a dot, the small ones not
        for words, size, cls, places, bold in labels:
            say.put(words, size, cls, *places, bold=bold)
    P.append(("size", {"h": H}))
    return P


def company_legend_html(d):
    out = []
    names = ["Sooner exit", "Later exit"]
    ps = _drawn_paths(d)
    for k, p in enumerate(ps):
        out.append(f"<span class='lg'><i class='sw-{'fc' if k == 0 else 'fb'}'></i><b>{names[k] if len(ps) > 1 else 'Path'}</b>&nbsp;revenue a year the company needs to {'sell for ' + esc(format(d['payout']['at_m'], 'g')) if d.get('payout') else 'be sold'} in {moment(p['exit_year'])}" + (f" at {esc(p['multiple'])} times revenue (the multiple is an assumption)" if p["multiple"] is not None else "") + "</span>")
    out.append("<span class='lg'><i class='sw-k5'></i><b>Dots</b>&nbsp;money put in, by source</span>")
    out.append("<span class='lg'><i class='sw-mk'></i><b>Ring</b>&nbsp;value today at the last priced round; a price, not a market value</span>")
    return "<div class='legend'>" + "".join(out) + "</div>"


def company_table_html(d, as_of_year):
    h = []
    ps = (d.get("milestones") or {}).get("paths") or []
    if ps:
        years = sorted({y for p in ps for y in p["rev"]})
        cols = sorted(ps, key=lambda p: (p["exit_year"], {"low": 0, "base": 1, "high": 2}.get(p["case"], 3)))
        head = "".join("<th class='num'>" + ", ".join(filter(None, (f"exit {moment(p['exit_year'])} ({moment(round(p['exit_year'] - as_of_year, 4))} yr)", " ".join(filter(None, (esc(p["case"]), "" if p["multiple"] is None else esc(p["multiple"]) + "x")))))) + "</th>" for p in cols)
        rows = "".join("<tr><td>" + str(y) + "</td>" + "".join(f"<td class='num'>{esc(format(p['rev'][y], 'g')) if y in p['rev'] else ''}</td>" for p in cols)
                       + "</tr>" for y in years)
        h.append("<p><b>Revenue a year each path needs</b> (the milestone is that year's revenue)</p>"
                 f"<div class='scroll'><table><thead><tr><th>Year</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>")
    ba = d.get("company_arc") or {}  # a phone has no pointer to hold over a dot, so each figure of the drawing stands here with the words of its tip
    steps = [(s, f"{s['m']:g} in") for s in ba.get("money", [])] + [(s, f"worth {s['m']:g} today") for s in ba.get("value", [])[-1:]]
    if steps:
        h.append("<p><b>Money put in, first to last, and what the company is worth</b></p><ul class='tight'>" + "".join(f"<li>{said}" + (f": {esc(s['what'])}" if s["what"] else "") + "</li>" for s, said in sorted(steps, key=lambda x: x[0]["t"])) + "</ul>")
    po = d.get("payout")
    if po:
        parts = "nobody is named yet" if not any(isinstance(r, dict) for r in po["rows"]) else "; ".join(esc(r.get("who") or "Not named") + "".join(a + esc(format(r[k], "g")) + b for k, a, b in (("pct", " ", "%"), ("m", " = ", "")) if r.get(k) is not None)
                          for r in po["rows"] if isinstance(r, dict))
        h.append(f"<p><b>Who gets what at a sale of {esc(format(po['at_m'], 'g'))}:</b> {parts}."
                 + (f" Open: {esc(po['open'])}." if po.get("open") else "") + "</p>")
    how = [f"<li><b>{esc((d.get(k) or {}).get('label') or k)}</b>: {esc((d.get(k) or {}).get('grade'))}</li>"
           for k in ("company_arc", "milestones") if (d.get(k) or {}).get("grade")]
    told = lambda m: ": ".join(filter(None, (", ".join(esc(m[k]) + words for k, words in (("case", " price"), ("x", " times revenue")) if m.get(k) not in (None, "")), esc(m.get("basis") or ""))))  # noqa: E731
    how += [f"<li>{told(m)}</li>" for m in (d.get("milestones") or {}).get("multiples") or [] if told(m)]
    if how and h:  # there is nothing to work out where no figure is
        h.append("<details><summary>How this was worked out</summary><ul class='tight'>" + "".join(how) + "</ul></details>")
    return "".join(h)


# ------------------------------------------------------------------ SVG writer

def svg_from(prims, W, label):
    out, total = [], 400
    for k, a in prims:
        tip = f"<title>{esc(a['tip'])}</title>" if a.get("tip") else ""
        if k == "size":
            total = a["h"]
        elif k == "rect":
            x, w = across(a["x"], a["w"]); out.append(f"<rect x='{x}' y='{a['y']:.1f}' width='{w}' height='{a['h']:.1f}' class='{a['cls']}'>{tip}</rect>")
        elif k == "line":
            out.append(f"<line x1='{a['x1']:.1f}' x2='{a['x2']:.1f}' y1='{a['y1']:.1f}' y2='{a['y2']:.1f}' class='{a['cls']}'/>")
        elif k in ("poly", "area"):
            tag = "polyline" if k == "poly" else "polygon"
            out.append(f"<{tag} points='{' '.join(f'{x:.1f},{y:.1f}' for x, y in a['pts'])}' class='{a['cls']}'/>")
        elif k == "dot":
            out.append(f"<circle cx='{a['x']:.1f}' cy='{a['y']:.1f}' r='{a['r']:.1f}' class='{a['cls']}'>{tip}</circle>")
        elif k == "diamond":
            x, y, r = a["x"], a["y"], a["r"]
            out.append(f"<polygon points='{x:.1f},{y - r:.1f} {x + r:.1f},{y:.1f} {x:.1f},{y + r:.1f} {x - r:.1f},{y:.1f}' class='{a['cls']}'/>")
        elif k == "text":
            out.append(f"<text x='{a['x']:.1f}' y='{a['y']:.1f}' class='{a['cls']}' font-size='{a['fs']:.1f}' text-anchor='{a['anchor']}'>{esc(a['t'])}</text>")
    return (f"<svg viewBox='0 0 {W} {total:.0f}' class='la chart' role='img' aria-label='{esc(label)}'>" + "".join(out) + "</svg>")


LEVELS = ("low", "medium", "high")
NOT_ADVICE = ("Not advice and not a forecast: these paths show what the stated goal and assumptions imply. They are not a "
              "prediction and not a recommendation to buy, sell or borrow; for decisions, see a qualified adviser.")


def plan_confidence(raw, series):
    """How sure the plan is. Rule: the plan can be no surer than today's starting point; any open
    milestone makes it low; otherwise it is at most medium, because every forward figure is an assumption."""
    start = (series.get("confidence") or {}).get("today") or {}
    counts = {"confirmed": 0, "inferred": 0, "open": 0}
    for r in raw.get("plan") or []:
        g = r.get("grade", "open")
        counts[g if g in counts else "open"] += 1
    cap = "low" if counts["open"] else "medium"
    lv = start.get("level", "low")
    level = LEVELS[min(LEVELS.index(lv) if lv in LEVELS else 0, LEVELS.index(cap))]
    reason = (f"today's starting point is {lv}" + (f" ({start['reason']})" if start.get("reason") else "")
              + f"; plan milestones: {counts['confirmed']} confirmed, {counts['inferred']} inferred, {counts['open']} open; "
              "every forward figure is an assumption, so the plan is never rated high")
    sharpen = []
    for r in raw.get("plan") or []:
        if r.get("grade") == "open":
            sharpen.append({"what": f"{r.get('year') or 'a year'}: {r.get('milestone') or 'a milestone with no name'} is open",
                            "document": r.get("settles", "a decision or a figure for this milestone"),
                            "handover": "say it, paste it, or upload the paper that sets it",
                            "changes": "which path the plan follows from that year"})
    now_y = int(str(series.get("as_of", "0"))[:4] or 0)
    for g in series.get("gaps") or []:  # only what moves today's starting point; old years do not move the plan
        if g.get("document") and g.get("tier") in (0, 1) and g.get("year") == now_y:
            sharpen.append({k: g[k] for k in ("what", "document", "handover", "changes")})
    for i, x in enumerate(sharpen, 1):
        x["rank"] = i
    return {"level": level, "reason": reason, "milestones": counts}, sharpen


def rating(raw, series, notes, drawn=False, refused=()):
    """plan_confidence, or a note in its place where the milestones cannot be read, or, of a plan whose path is refused, the gaps of the history. A path or a goal that is drawn stops at such ones, as it always did."""
    readable = all(isinstance(r, dict) and not isinstance(r.get("grade"), (dict, list)) and not stray(r) for r in raw.get("plan") or [])
    with contextlib.suppress(*(AttributeError, KeyError, TypeError) if refused else ()):  # the page leaves at such a path, before it comes to the gaps, so they are not to hide it from the check
        if readable:
            return plan_confidence(raw, series)
    if drawn:
        raise ValueError('a milestone of the plan cannot be read; write each as an object, like {"year": 2030, "milestone": "a first sale", "grade": "open"}')
    notes.append(f"how sure the plan is was not worked out, for {'the gaps of the history' if readable else 'its milestones'} cannot be read"); return None, []


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check a forward-plan file against the history series: every path must start at "
                                             "today's point. Exit 0 ok, 2 bad input, 3 refused.")
    ap.add_argument("--check", required=True, help="forward plan JSON")
    ap.add_argument("--series", required=True, help="series JSON from series_build.py")
    ap.add_argument("--generated-at", help="fixed timestamp for repeatable output (tests)")
    a = ap.parse_args(argv)
    try:
        blobs = [Path(a.check).read_bytes(), Path(a.series).read_bytes()]
        raw, series = (json.loads(blob.decode("utf-8"), parse_float=Typed) for blob in blobs); page = Path(__file__).resolve().with_name("arc_render.py"); kept, sys.dont_write_bytecode = (sys.dont_write_bytecode, [*sys.path]), True  # nothing is written beside the scripts
        try:
            if page.is_symlink():
                raise OSError("the arc_render.py beside this script is a link to a file elsewhere, so it was not run; install the plugin again")
            (spec := util.spec_from_file_location("arc_render", page)).loader.exec_module(arc_render := util.module_from_spec(spec))  # the file beside this one, whatever else goes by that name. It draws with this one, so it is loaded here only
        finally:
            sys.dont_write_bytecode, sys.path[:] = kept
        with contextlib.suppress(SystemExit):
            arc_render.build(series, "", {**raw, None: 0} if isinstance(raw, dict) else forward(raw, {}))  # the page itself, thrown away, and first: what stops it stops this, in the same words. The findings it leaves with come below
        raw, s = checked(raw, "/forward"), arc_render.year_series(series := checked({**series, "forward": None}))[-1]  # the plan on trial, not the one the history may hold, and today's figure as the page has it, also where it is worked out from the lines
        fw, notes, findings = forward(raw, {"year": s["year"], "net": s["net"], "low": s["low"], "high": s["high"]})
        conf, sharpen = rating(raw, series, notes, refused=findings)  # milestones that stop the page have stopped this above. So has a time or a sum that is refused, in either file, the company's too. A refused path is answered also where the milestones or the gaps of the history cannot be read, as by the page
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    sha = hashlib.sha256(b"\x00".join(blobs)).hexdigest()
    print(json.dumps({"paths": [p["id"] for p in fw["paths"]], "goal": fw["goal"], "notes": notes, "findings": findings,
                      "confidence": conf, "sharpen": sharpen, "not_advice": NOT_ADVICE,
                      "run_id": "fw-" + sha[:12], "inputs_sha256": sha, "script": "arc_forward 0.1.1",
                      "generated_at": a.generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, indent=1))
    return 3 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
