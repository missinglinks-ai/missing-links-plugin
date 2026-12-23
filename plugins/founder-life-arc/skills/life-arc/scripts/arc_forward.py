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
import hashlib
import html
import json
import math
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

PATHS = {"required": ("m", None, None), "course": ("p50", "p10", "p90"), "building": ("base", "low", "high")}
TAGS = {"required": "Required", "course": "On course", "building": "Building"}
CLS = {"required": "fr", "course": "fc", "building": "fb"}
esc = lambda s: html.escape(str(s), quote=True)  # noqa: E731


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


# ------------------------------------------------------------------ reading the forward file

def required_points(y0, v0, y1, v1, step=5):
    """The straight compound line from today's point to the goal, as points; a straight line if today is not positive."""
    y0, y1 = int(y0), int(y1)
    if y1 <= y0:
        return []
    years = sorted({y0, y1} | {y for y in range(y0, y1) if (y - y0) % step == 0})
    a, b = Decimal(str(v0)), Decimal(str(v1))
    pts = []
    for y in years:
        f = Decimal(y - y0) / Decimal(y1 - y0)
        if a > 0 and b > 0:
            v = a * (b / a) ** f
        else:
            v = a + (b - a) * f
        pts.append({"y": y, "m": float(v.quantize(Decimal("0.0001")))})
    return pts


def forward(raw, today):
    """(fw, notes, findings). today = {"year", "net", "low", "high"} from the history series.

    Every path must start at today's point: its first year is today's year and its centre (or band) holds today's net
    within today's low-to-high range. A path that does not is refused, never silently moved."""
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
    elif g:
        notes.append("the goal has no numeric year and value; not drawn")
    have = {p.get("id") for p in raw.get("paths") or [] if isinstance(p, dict)}
    src = [p for p in raw.get("paths") or [] if isinstance(p, dict)]
    if goal and "required" not in have:
        src.insert(0, {"id": "required", "label": "What the goal requires", "grade": "inferred",
                       "basis": "a steady compound line from today's point to the goal, worked out here",
                       "points": required_points(today["year"], today["net"], goal["year"], goal["m"])})
    lo_t, hi_t = min(today["low"], today["net"]), max(today["high"], today["net"])
    slack = max(abs(today["net"]) * 0.005, 0.005)
    for pa in src:
        pid = pa.get("id")
        if pid not in PATHS:
            notes.append(f"path {str(pid)[:30]} not drawn (unknown id; use required, course or building)")
            continue
        mid, lo, hi = PATHS[pid]
        pts = []
        for q in pa.get("points") or []:
            if not isinstance(q, dict) or not _num(q.get("y")):
                continue
            pt = {"y": float(q["y"]), "m": float(q[mid]) if _num(q.get(mid)) else None}
            if lo and _num(q.get(lo)) and _num(q.get(hi)):
                pt["lo"], pt["hi"] = float(q[lo]), float(q[hi])
            if pt["m"] is not None or "lo" in pt:
                pts.append(pt)
        pts.sort(key=lambda x: x["y"])
        if len(pts) < 2:
            notes.append(f"path {pid} not drawn (fewer than two numeric points)")
            continue
        first = pts[0]
        if int(first["y"]) != int(today["year"]):
            findings.append({"check": "FORWARD_NOT_AT_TODAY", "path": pid,
                             "detail": f"path {pid} starts in {first['y']:g}, not at today's point ({today['year']})"})
            continue
        centre = first["m"] if first["m"] is not None else (first["lo"] + first["hi"]) / 2
        if not (lo_t - slack <= centre <= hi_t + slack):
            findings.append({"check": "FORWARD_NOT_AT_TODAY", "path": pid,
                             "detail": f"path {pid} starts at {centre:g}, outside today's range {today['low']:g} to {today['high']:g}"})
            continue
        paths.append({"id": pid, "label": str(pa.get("label") or pid)[:160], "grade": str(pa.get("grade") or "")[:60],
                      "basis": str(pa.get("basis") or "")[:200], "points": pts})
    plan = [p for p in raw.get("plan") or [] if isinstance(p, dict) and _num(p.get("year"))]
    return {"as_of": str(raw.get("as_of") or ""), "goal": goal, "paths": paths, "plan": sorted(plan, key=lambda p: p["year"]),
            "levers": [lv for lv in raw.get("levers") or [] if isinstance(lv, dict) and lv.get("name")][:6]}, notes, findings


# ------------------------------------------------------------------ person chart: history then the way forward

def _ticks(lo, hi):
    span = max(hi - lo, 1e-6)
    step = next((s for s in (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000) if span / s <= 9), 1000)
    t, out = math.floor(lo / step) * step, []
    while t <= hi + 1e-9:
        out.append(round(t, 6))
        t += step
    return out


def geometry(rows, eras, fw, W=960, H=420, fs=None):
    """rows: [{"year","net","low","high","age"}]; eras: [{"from","to","label"}]. Returns primitives (kind, attrs)."""
    fs = fs or {"ax": 11, "cap": 11, "lab": 11.5}
    y0h, y1h = rows[0]["year"], rows[-1]["year"]
    fpaths = (fw or {}).get("paths") or []
    goal = (fw or {}).get("goal")
    ahead = bool(fpaths or goal)
    x_max = max([y1h] + [p["points"][-1]["y"] for p in fpaths] + ([goal["year"]] if goal else []))
    vals = [r["net"] for r in rows] + [r["low"] for r in rows] + [r["high"] for r in rows]
    fvals = [v for p in fpaths for q in p["points"] for v in (q["m"], q.get("lo"), q.get("hi")) if v is not None] + ([goal["m"]] if goal else [])
    vmin, vmax = min(vals + fvals + [0.0]), max(vals + fvals)
    ticks = _ticks(vmin, vmax * 1.06)
    lo_v, hi_v = ticks[0], max(ticks[-1], vmax)
    L, T = fs["ax"] * 4.6, fs["lab"] * 3.0
    R = W - (fs["lab"] * 9 if ahead else fs["ax"] * 2.6)
    B = H - fs["ax"] * 4.0
    X = lambda yr: L + (yr - y0h) / max(x_max - y0h, 1) * (R - L)  # noqa: E731
    Y = lambda v: B - (v - lo_v) / max(hi_v - lo_v, 1e-9) * (B - T)  # noqa: E731
    P = []
    for i, e in enumerate(eras or []):
        a, b = max(e["from"], y0h), min(e["to"], y1h)
        if b <= a:
            continue
        P.append(("rect", {"x": X(a), "y": T, "w": X(b) - X(a), "h": B - T, "cls": f"ph ph{i % 3}"}))
        if (X(b) - X(a) - 10) >= fs["cap"] * 0.56 * len(e["label"]):
            P.append(("text", {"x": X(a) + 6, "y": B - 8, "t": e["label"], "cls": "cap", "fs": fs["cap"], "anchor": "start"}))
    if ahead:
        P.append(("rect", {"x": X(y1h), "y": T, "w": R - X(y1h), "h": B - T, "cls": "ph ahead"}))
        P.append(("text", {"x": X(y1h) + 6, "y": B - 8, "t": "From here", "cls": "cap", "fs": fs["cap"], "anchor": "start"}))
    for t in ticks:
        P.append(("line", {"x1": L, "x2": R, "y1": Y(t), "y2": Y(t), "cls": "gl g0" if t == 0 else "gl"}))
        P.append(("text", {"x": L - 8, "y": Y(t) + fs["ax"] * 0.36, "t": f"{t:g}", "cls": "ax", "fs": fs["ax"], "anchor": "end"}))
    step = 2 if x_max - y0h <= 30 else 5
    yrs = [y0h, int(x_max)] + ([y1h] if ahead else [])
    for y in range(y0h, int(x_max) + 1):
        if (y - y0h) % step == 0 and all(abs(X(y) - X(k)) >= fs["ax"] * 3.6 for k in yrs):
            yrs.append(y)
    birth = rows[-1]["year"] - rows[-1]["age"] if rows[-1].get("age") is not None else None
    for yr in sorted(set(yrs)):
        P.append(("text", {"x": X(yr), "y": B + fs["ax"] * 1.7, "t": str(yr), "cls": "ax", "fs": fs["ax"], "anchor": "middle"}))
        if birth is not None:
            P.append(("text", {"x": X(yr), "y": B + fs["ax"] * 3.0, "t": f"age {yr - birth}", "cls": "ax ax3", "fs": fs["ax"] * 0.92, "anchor": "middle"}))
    P.append(("area", {"pts": [(X(r["year"]), Y(r["high"])) for r in rows] + [(X(r["year"]), Y(r["low"])) for r in reversed(rows)], "cls": "band"}))
    P.append(("poly", {"pts": [(X(r["year"]), Y(r["net"])) for r in rows], "cls": "nl"}))
    for r in rows:
        P.append(("dot", {"x": X(r["year"]), "y": Y(r["net"]), "r": 3.2, "cls": "nd", "tip": f"{r['year']}: {r['net']:.2f}"}))
    now = rows[-1]
    P.append(("dot", {"x": X(now["year"]), "y": Y(now["net"]), "r": 6, "cls": "mk"}))
    P.append(("text", {"x": X(now["year"]) - 8, "y": Y(now["net"]) - fs["lab"] * 1.0, "t": f"today: {now['net']:.2f}", "cls": "ml",
                       "fs": fs["lab"], "anchor": "end"}))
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
        else:
            end_y = (Y(bp[-1]["hi"]) + Y(bp[-1]["lo"])) / 2
        labels.append((end_y, TAGS[pa["id"]], cls + "t"))
    if goal:
        gx, gy = X(goal["year"]), Y(goal["m"])
        P.append(("diamond", {"x": gx, "y": gy, "r": 7, "cls": "goal"}))
        labels.append((gy, "Goal", "gt"))
    if labels:  # stack the end tags in the right-hand margin so none overlaps
        gap, placed, last = fs["lab"] * 1.4, [], -1e9
        for y, txt, cls in sorted(labels):
            y = max(y, last + gap, T + fs["lab"])
            placed.append((y, txt, cls))
            last = y
        over = last - (B - 4)
        for y, t_, c in placed:
            P.append(("text", {"x": R + 12, "y": y - max(over, 0) + fs["lab"] * 0.36, "t": t_, "cls": "pl " + c, "fs": fs["lab"], "anchor": "start"}))
    P.append(("size", {"h": H}))
    return P


def legend_html(fw):
    out = []
    g = (fw or {}).get("goal")
    if g:
        out.append(f"<span class='lg'><i class='sw-goal'></i><b>Goal</b>&nbsp;{esc(g['words'] or '')} ({g['m']:g} by {g['year']:g})</span>")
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
    s = str(when)
    m = re.fullmatch(r"(\d{4})-(\d{2})(?:-\d{2})?", s)
    if m:
        return int(m.group(1)) + (int(m.group(2)) - 1) / 12.0
    m = re.search(r"(\d{4})", s)
    return int(m.group(1)) + 0.5 if m else None


def company(raw):
    """(data or None, notes) from the forward file's company_arc, milestones and payout keys."""
    raw, d, notes = raw or {}, {}, []
    ba = raw.get("company_arc")
    if isinstance(ba, dict) and isinstance(ba.get("steps"), list):
        money, value = [], []
        for s in ba["steps"]:
            if not isinstance(s, dict) or not _num(s.get("m")) or _t(s.get("when")) is None:
                continue
            what = str(s.get("what") or "")
            item = {"t": _t(s["when"]), "m": s["m"], "what": what}
            (value if s.get("type") == "value" or re.match(r"(?i)today\b", what) else money).append(item)
        d["company_arc"] = {"label": str(ba.get("label") or ""), "grade": str(ba.get("grade") or ""), "money": money, "value": value}
    ms = raw.get("milestones")
    if isinstance(ms, dict) and isinstance(ms.get("paths"), list):
        paths = []
        for p in ms["paths"]:
            if not isinstance(p, dict) or not isinstance(p.get("revenue_m_by_year"), dict) or not _num(p.get("exit_year")):
                continue
            rev = {int(y): v for y, v in p["revenue_m_by_year"].items() if re.fullmatch(r"\d{4}", str(y)) and _num(v)}
            if rev:
                paths.append({"case": str(p.get("case") or ""), "multiple": p.get("multiple"), "exit_year": int(p["exit_year"]),
                              "rev": dict(sorted(rev.items()))})
        d["milestones"] = {"label": str(ms.get("label") or ""), "grade": str(ms.get("grade") or ""), "paths": paths,
                           "multiples": [m for m in ms.get("multiples") or [] if isinstance(m, dict)]}
    po = raw.get("payout")
    if isinstance(po, dict) and isinstance(po.get("rows"), list) and _num(po.get("at_m")):
        d["payout"] = po
    if not d.get("company_arc") and not (d.get("milestones") or {}).get("paths"):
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
    ts = [s["t"] for s in ba.get("money", []) + ba.get("value", [])] + [y for p in paths for y in p["rev"]] + [p["exit_year"] for p in paths]
    vals = [v for v in [s["m"] for s in ba.get("money", []) + ba.get("value", [])] + [v for p in paths for v in p["rev"].values()]
            + ([target] if _num(target) else []) if v > 0]
    if not ts or not vals:
        return []
    x0, x1 = math.floor(min(ts)), max(ts) + 0.4
    lo, hi = min(vals), max(vals)
    ticks = [t for t in (0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000) if lo / 1.5 <= t <= hi * 1.6] or [lo, hi]
    flo, fhi = math.log10(min(lo / 1.3, ticks[0])), math.log10(max(hi * 1.25, ticks[-1]))
    L, T, R = fs["ax"] * 4.2, fs["lab"] * 1.6, W - fs["lab"] * 3.2
    B = H - fs["ax"] * 2.6
    X = lambda t: L + (t - x0) / (x1 - x0) * (R - L)  # noqa: E731
    Y = lambda v: B - (math.log10(v) - flo) / (fhi - flo) * (B - T)  # noqa: E731
    P = []
    for t in ticks:
        P.append(("line", {"x1": L, "x2": R, "y1": Y(t), "y2": Y(t), "cls": "gl"}))
        P.append(("text", {"x": L - 6, "y": Y(t) + fs["ax"] * 0.36, "t": f"{t:g}", "cls": "ax", "fs": fs["ax"], "anchor": "end"}))
    for yr in range(int(x0), int(x1) + 1):
        if (yr - int(x0)) % 2 == 0 or yr == int(x1):
            P.append(("text", {"x": X(yr), "y": B + fs["ax"] * 1.6, "t": str(yr), "cls": "ax", "fs": fs["ax"], "anchor": "middle"}))
    today = max((s["t"] for s in ba.get("value", [])), default=None)
    if today:
        P.append(("rect", {"x": X(today), "y": T, "w": R - X(today), "h": B - T, "cls": "ph ahead"}))
    for i, s in enumerate(ba.get("money", [])):
        x, y = X(s["t"]), Y(s["m"])
        P.append(("dot", {"x": x, "y": y, "r": fs["ax"] * 0.35, "cls": "k5d", "tip": s["what"]}))
        P.append(("text", {"x": x, "y": y + (fs["lab"] * 1.4 if i % 2 else -fs["lab"] * 0.7), "t": f"{s['m']:g} in", "cls": "ax",
                           "fs": fs["lab"] * 0.92, "anchor": "middle"}))
    if ba.get("value"):
        s = max(ba["value"], key=lambda q: q["t"])
        x, y = X(s["t"]), Y(s["m"])
        P.append(("dot", {"x": x, "y": y, "r": fs["ax"] * 0.5, "cls": "mk", "tip": s["what"]}))
        P.append(("text", {"x": x - 6, "y": y - fs["lab"] * 0.8, "t": f"worth {s['m']:g} today", "cls": "ml", "fs": fs["lab"], "anchor": "end"}))
    for k, p in enumerate(paths):
        cls = "fc" if k == 0 else "fb"
        pv = [(yr, v) for yr, v in p["rev"].items() if v > 0]
        P.append(("poly", {"pts": [(X(yr), Y(v)) for yr, v in pv], "cls": cls}))
        for yr, v in pv:
            x, y = X(yr), Y(v)
            P.append(("dot", {"x": x, "y": y, "r": fs["ax"] * 0.32, "cls": cls + "d", "tip": f"{yr}: revenue {v:g} a year"}))
            P.append(("text", {"x": x - fs["ax"] * 0.6 if k == 0 else x + fs["ax"] * 0.6, "y": y - fs["lab"] * 0.15 if k == 0 else y + fs["lab"] * 0.9,
                               "t": f"{v:g}", "cls": cls + "t", "fs": fs["lab"] * 0.9, "anchor": "end" if k == 0 else "start"}))
        if _num(target):
            x, y = X(p["exit_year"]), Y(target)
            P.append(("diamond", {"x": x, "y": y, "r": fs["ax"] * 0.6, "cls": "goal"}))
            P.append(("text", {"x": x - fs["ax"] * 0.9, "y": y + fs["lab"] * (0.36 if k == 0 else 1.6), "t": f"sale {target:g}, {p['exit_year']}",
                               "cls": "gt", "fs": fs["lab"], "anchor": "end"}))
    P.append(("size", {"h": H}))
    return P


def company_legend_html(d):
    out = []
    names = ["Sooner exit", "Later exit"]
    ps = _drawn_paths(d)
    for k, p in enumerate(ps):
        out.append(f"<span class='lg'><i class='sw-{'fc' if k == 0 else 'fb'}'></i><b>{names[k] if len(ps) > 1 else 'Path'}</b>&nbsp;"
                   f"revenue a year the company needs to sell for {esc(format((d.get('payout') or {}).get('at_m', 0), 'g'))} in {p['exit_year']} "
                   f"at {esc(p['multiple'])} times revenue (the multiple is an assumption)</span>")
    out.append("<span class='lg'><i class='sw-k5'></i><b>Grey dots</b>&nbsp;money put in, by source</span>")
    out.append("<span class='lg'><i class='sw-mk'></i><b>Ring</b>&nbsp;value today at the last priced round; a price, not a market value</span>")
    return "<div class='legend'>" + "".join(out) + "</div>"


def company_table_html(d, as_of_year):
    h = []
    ps = (d.get("milestones") or {}).get("paths") or []
    if ps:
        years = sorted({y for p in ps for y in p["rev"]})
        cols = sorted(ps, key=lambda p: (p["exit_year"], {"low": 0, "base": 1, "high": 2}.get(p["case"], 3)))
        head = "".join(f"<th class='num'>exit {p['exit_year']} ({p['exit_year'] - as_of_year} yr), {esc(p['case'])} {esc(p['multiple'])}x</th>" for p in cols)
        rows = "".join("<tr><td>" + str(y) + "</td>" + "".join(f"<td class='num'>{esc(format(p['rev'][y], 'g')) if y in p['rev'] else ''}</td>" for p in cols)
                       + "</tr>" for y in years)
        h.append("<p><b>Revenue a year each path needs</b> (the milestone is that year's revenue)</p>"
                 f"<div class='scroll'><table><thead><tr><th>Year</th>{head}</tr></thead><tbody>{rows}</tbody></table></div>")
    po = d.get("payout")
    if po:
        parts = "; ".join(f"{esc(r.get('who'))} {esc(format(r.get('pct', 0), 'g'))}% = {esc(format(r.get('m', 0), 'g'))}"
                          for r in po["rows"] if isinstance(r, dict))
        h.append(f"<p><b>Who gets what at a sale of {esc(format(po['at_m'], 'g'))}:</b> {parts}."
                 + (f" Open: {esc(po['open'])}." if po.get("open") else "") + "</p>")
    how = [f"<li><b>{esc((d.get(k) or {}).get('label') or k)}</b>: {esc((d.get(k) or {}).get('grade'))}</li>"
           for k in ("company_arc", "milestones") if (d.get(k) or {}).get("grade")]
    how += [f"<li>{esc(m.get('case'))} price, {esc(m.get('x'))} times revenue: {esc(m.get('basis'))}</li>"
            for m in (d.get("milestones") or {}).get("multiples") or []]
    if how:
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
            out.append(f"<rect x='{a['x']:.1f}' y='{a['y']:.1f}' width='{max(a['w'], 0):.1f}' height='{a['h']:.1f}' class='{a['cls']}'>{tip}</rect>")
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
            sharpen.append({"what": f"{r.get('year', 'a year')}: {r.get('milestone') or 'a milestone with no name'} is open",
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


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check a forward-plan file against the history series: every path must start at "
                                             "today's point. Exit 0 ok, 2 bad input, 3 refused.")
    ap.add_argument("--check", required=True, help="forward plan JSON")
    ap.add_argument("--series", required=True, help="series JSON from series_build.py")
    ap.add_argument("--generated-at", help="fixed timestamp for repeatable output (tests)")
    a = ap.parse_args(argv)
    try:
        blobs = [Path(a.check).read_bytes(), Path(a.series).read_bytes()]
        raw = json.loads(blobs[0].decode("utf-8"))
        series = json.loads(blobs[1].decode("utf-8"))
        s = series["series"][-1]
        fw, notes, findings = forward(raw, {"year": s["year"], "net": s["net"], "low": s["low"], "high": s["high"]})
        conf, sharpen = plan_confidence(raw, series)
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
