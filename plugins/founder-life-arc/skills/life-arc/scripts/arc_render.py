#!/usr/bin/env python3
"""arc_render.py - render a person arc or a company arc as one self-contained, light-and-dark HTML page.

    python arc_render.py series.json page.html [--tokens brand.css] [--forward forward.json]

The input is the series JSON written by series_build.py (see the examples in ../assets). "kind" switches the sections:
  person   life on one line (places, family, work), the arc with ages from the birth month, eras, what it was made of,
           household spending, next ten years, the year table with grades, the gaps
  company  the arc of net assets with pivots as phases, eras, what it was made of, funding by source (a management view;
           the books are never changed), monthly burn with a 3-month average and revenue, the year table, the gaps
  --forward (or a "forward" key in the input) adds "The way forward": the history to today, then the paths to the goal,
           all starting at today's point, the plan worked back from the goal, and the company's chart when given.

The page carries its CSS and JS inline, uses no web font, no logo, no external file and makes no network request.
Colours come only from the tokens file: the neutral one in ../assets, or the user's own brand tokens via --tokens.
Exit codes: 0 ok, 2 bad input, 3 refused (a forward path does not start at today's point). Standard library only.
"""
import argparse
import html
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import arc_forward  # noqa: E402

ASSETS = HERE.parent / "assets"
GRADES = ("confirmed", "inferred", "open")
esc = lambda s: html.escape(str(s), quote=True)  # noqa: E731


class BadInput(Exception):
    pass


def age_at(by, bm, year, month):
    return year - by - (1 if month < bm else 0)


def year_series(d):
    """Rows for drawing. Uses net/low/high from series_build when present; otherwise sums the lines."""
    out = []
    birth = d.get("birth")
    as_of = str(d.get("as_of", ""))
    if len(as_of) != 7:
        raise BadInput("as_of must be YYYY-MM")
    as_y, as_m = int(as_of[:4]), int(as_of[5:])
    for row in d.get("series") or []:
        ls = row.get("lines") or {}
        for k, v in ls.items():
            if v.get("grade") not in GRADES:
                raise BadInput(f"{row.get('year')} {k}: grade must be one of {', '.join(GRADES)}")
        net = row["net"] if "net" in row else sum(v["mid"] for v in ls.values())
        low = row["low"] if "low" in row else sum(v.get("low", v["mid"]) for v in ls.values())
        high = row["high"] if "high" in row else sum(v.get("high", v["mid"]) for v in ls.values())
        grade = row.get("grade") or GRADES[max(GRADES.index(v["grade"]) for v in ls.values())]
        age = row.get("age")
        if age is None and birth:
            age = age_at(birth["year"], birth["month"], row["year"], as_m if row["year"] == as_y else 12)
        bases = {}
        for v in ls.values():
            b = v.get("basis", "estimate")
            bases[b] = bases.get(b, 0) + 1
        out.append(dict(year=row["year"], age=age, net=net, low=low, high=high, grade=grade, memo=row.get("memo"),
                        lines={k: v["mid"] for k, v in ls.items()}, cells=ls, bases=bases,
                        confidence=row.get("confidence"), stale=[k for k, v in ls.items() if v.get("stale")],
                        known=net is not None, partial=row.get("partial")))
    if len(out) < 2:
        raise BadInput("the series needs at least two years")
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
    span = max(hi - lo, 1e-9)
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


# ---------------- chart 1: the arc ----------------
def chart_arc(d, S):
    W, H, L0, R0, T0, B0 = 960, 400, 60, 20, 40, 56
    x0, x1 = S[0]["year"], S[-1]["year"]
    K = [o for o in S if o["known"]] or [dict(S[-1], net=0, low=0, high=0)]
    vals = [o["low"] for o in K] + [o["high"] for o in K] + [o["net"] + (o["memo"] or 0) for o in K]
    st = nice(min(vals + [0]), max(vals))
    lo, hi = min(0, (min(vals) // st) * st), (max(vals) // st + 1) * st
    X = lambda y: L0 + (y - x0) / max(x1 - x0, 1) * (W - L0 - R0)  # noqa: E731
    Y = lambda v: T0 + (hi - v) / (hi - lo) * (H - T0 - B0)  # noqa: E731
    c = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="{esc(d["title"])}, {x0} to {x1}">']
    for i, p in enumerate(d.get("phases", [])):
        a, b = max(p["from"], x0), min(p["to"], x1)
        if b <= a:
            continue
        c.append(f'<rect x="{X(a):.1f}" y="{T0}" width="{X(b) - X(a):.1f}" height="{H - T0 - B0}" class="ph ph{i % 3}"/>')
        lab = p["label"]
        room = int((X(b) - X(a) - 10) / 6.2)
        if len(lab) > room:
            lab = lab[:max(room - 1, 0)].rstrip(" ,:") + "\u2026" if room > 4 else ""
        if lab:
            c.append(f'<text x="{X(a) + 6:.1f}" y="{H - B0 - 8}" class="cap"><title>{esc(p["label"])}</title>{esc(lab)}</text>')
    v = lo
    while v <= hi + 1e-9:
        c.append(f'<line x1="{L0}" x2="{W - R0}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="gl{" g0" if abs(v) < 1e-9 else ""}"/>'
                 f'<text x="{L0 - 8}" y="{Y(v) + 4:.1f}" class="ax" text-anchor="end">{fmtv(round(v, 6))}</text>')
        v += st
    every = 1 if len(S) <= 13 else 2
    for i, o in enumerate(S):
        if (i % every == 0 and not (o is not S[-1] and i == len(S) - 2 and every == 2)) or o is S[-1]:
            c.append(f'<text x="{X(o["year"]):.1f}" y="{H - B0 + 18}" class="ax" text-anchor="middle">{o["year"]}</text>')
            if o["age"] is not None:
                c.append(f'<text x="{X(o["year"]):.1f}" y="{H - B0 + 32}" class="ax ax3" text-anchor="middle">age {o["age"]}</text>')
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
            c.append(f'<circle cx="{X(o["year"]):.1f}" cy="{Y(o["net"]):.1f}" r="4" class="nd{" nd-open" if o["grade"] != "confirmed" else ""}"/>')
        else:
            c.append(f'<text x="{X(o["year"]):.1f}" y="{H - B0 - 6}" class="ax" text-anchor="middle">?</text>')
    # events: alternate the label height when two are close, so none overlaps
    last_x, level = -1e9, 0
    for e in sorted(d.get("events", []), key=lambda e: e["t"]):
        nv = min(K, key=lambda o: abs(o["year"] - e["t"]))
        top = min(Y(nv["net"]), Y(nv["high"]))
        x = X(e["t"])
        level = (level + 1) % 2 if x - last_x < 7 * len(e["label"]) else 0
        last_x = x
        y2 = max(min(top - 24 - level * 16, H - B0 - 34), T0 - 26)  # keep clear of the phase captions at the foot
        c.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{top - 6:.1f}" y2="{y2:.1f}" class="el"/>'
                 f'<text x="{x:.1f}" y="{y2 - 4:.1f}" class="et" text-anchor="middle">{esc(e["label"])}</text>')
    for o in S:
        tip = (f'{o["year"]}: {o["net"]:.2f} {d["unit"]} (range {o["low"]:.2f} to {o["high"]:.2f}; {o["grade"]})' if o["known"] else
               f'{o["year"]}: not known; no figure for {", ".join((o["partial"] or {}).get("without", []))}')
        c.append(f'<rect x="{X(o["year"]) - 17:.1f}" y="{T0}" width="34" height="{H - T0 - B0}" class="hit" data-tip="{esc(tip)}"/>')
    c.append("</svg>")
    return "\n".join(c)


# ---------------- chart 2: what it was made of ----------------
def chart_mix(d, S):
    W, H, L0, R0, T, B = 960, 340, 60, 20, 14, 40
    pos = [sum(v for v in o["lines"].values() if v > 0) for o in S]
    neg = [sum(v for v in o["lines"].values() if v < 0) for o in S]
    st = nice(min(neg + [0]), max(pos + [0.01]))
    lo, hi = (min(neg + [0]) // st) * st, (max(pos) // st + 1) * st
    x0, x1 = S[0]["year"], S[-1]["year"]
    X = lambda y: L0 + (y - x0 + 0.5) / (x1 - x0 + 1) * (W - L0 - R0)  # noqa: E731
    Y = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)  # noqa: E731
    c = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Composition by year">']
    v = lo
    while v <= hi + 1e-9:
        c.append(f'<line x1="{L0}" x2="{W - R0}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="gl{" g0" if abs(v) < 1e-9 else ""}"/>'
                 f'<text x="{L0 - 8}" y="{Y(v) + 4:.1f}" class="ax" text-anchor="end">{fmtv(round(v, 6))}</text>')
        v += st
    bw = (W - L0 - R0) / (x1 - x0 + 1) * 0.7
    every = 1 if len(S) <= 13 else 2
    for i, o in enumerate(S):
        p = n = 0.0
        for ln in d["lines"]:
            v = o["lines"].get(ln["key"], 0)
            if abs(v) < 1e-9:
                continue
            if v > 0:
                ya, yb = Y(p + v), Y(p)
                p += v
            else:
                ya, yb = Y(n), Y(n + v)
                n += v
            g = o["cells"][ln["key"]]
            tip = f'{o["year"]}: {ln["label"]} {v:.2f} ({g.get("grade")}, {g.get("basis", "")}; {g.get("source", "")})'
            c.append(f'<rect x="{X(o["year"]) - bw / 2:.1f}" y="{ya + 1:.1f}" width="{bw:.1f}" height="{max(yb - ya - 2, 0.8):.1f}" rx="2"'
                     f' class="k{ln.get("colour", 1)}" data-tip="{esc(tip)}"/>')
        if i % every == 0 or o is S[-1]:
            c.append(f'<text x="{X(o["year"]):.1f}" y="{H - B + 18}" class="ax" text-anchor="middle">{o["year"]}</text>')
    c.append("</svg>")
    legend = "".join(f'<span class="lg"><i class="k{ln.get("colour", 1)}"></i>{esc(ln["label"])}</span>' for ln in d["lines"])
    return "\n".join(c), legend


# ---------------- chart 3: life on one line ----------------
def chart_life(d, S, now):
    lanes = d.get("lanes", [])
    if not lanes:
        return ""
    b = d.get("birth")
    t0 = b["year"] if b else S[0]["year"]
    t1 = max([now + 10] + [a["t"] for a in d.get("ahead", [])])
    W, L0, R0, TOP, LH = 960, 120, 20, 30, 30
    H = TOP + LH * (len(lanes) + 1) + 70
    X = lambda t: L0 + (t - t0) / (t1 - t0) * (W - L0 - R0)  # noqa: E731
    c = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Life on one line">',
         f'<rect x="{X(now):.1f}" y="{TOP - 10}" width="{X(t1) - X(now):.1f}" height="{H - TOP - 40}" class="ahead"/>']
    for i, ln in enumerate(lanes):
        y = TOP + i * LH
        c.append(f'<text x="{L0 - 10}" y="{y + 15:.1f}" class="lane-l" text-anchor="end">{esc(ln["label"])}</text>')
        for bar in ln.get("bars", []):
            w = max(X(min(bar["to"], t1)) - X(bar["from"]), 2)
            tip = f'{bar["label"]}: {bar["from"]:g} to {bar["to"]:g}'
            c.append(f'<rect x="{X(bar["from"]):.1f}" y="{y + 3}" width="{w:.1f}" height="{LH - 8}" rx="2"'
                     f' class="k{bar.get("colour", 1)} lb{" fut" if bar["from"] >= now else ""}" data-tip="{esc(tip)}"/>')
            lab = bar["label"]
            if len(lab) * 6.0 > w - 6:
                lab = lab[:max(int((w - 6) / 6.0) - 1, 0)] + "\u2026" if w > 30 else ""
            if lab:
                c.append(f'<text x="{X(bar["from"]) + 4:.1f}" y="{y + 16:.1f}" class="lt">{esc(lab)}</text>')
    lane_y = {ln["key"]: TOP + i * LH + LH / 2 - 1 for i, ln in enumerate(lanes)}
    for dt in d.get("dots", []):
        y = lane_y.get(dt.get("lane"), TOP)
        tip = f'{dt["t"]:g}: {dt["label"]}'
        c.append(f'<circle cx="{X(dt["t"]):.1f}" cy="{y:.1f}" r="5" class="fam"/>'
                 f'<circle cx="{X(dt["t"]):.1f}" cy="{y:.1f}" r="10" class="hit" data-tip="{esc(tip)}"/>')
    for a in d.get("ahead", []):
        y = lane_y.get(a.get("lane"), TOP)
        tip = f'ahead, {a["t"]:g}: {a["label"]}'
        c.append(f'<circle cx="{X(a["t"]):.1f}" cy="{y:.1f}" r="5" class="famr"/>'
                 f'<circle cx="{X(a["t"]):.1f}" cy="{y:.1f}" r="10" class="hit" data-tip="{esc(tip)}"/>')
    ys = TOP + len(lanes) * LH
    K = [o for o in S if o["known"]] or [dict(S[-1], net=0)]
    lo, hi = min(o["net"] for o in K), max(o["net"] for o in K)
    Yn = lambda v: ys + LH - 4 - (v - lo) / max(hi - lo, 1e-9) * (LH - 8)  # noqa: E731
    c.append(f'<text x="{L0 - 10}" y="{ys + 15:.1f}" class="lane-l" text-anchor="end">{esc(d.get("curve_label", "Net worth"))}</text>')
    for seg in runs(S):
        c.append('<polyline points="' + " ".join(f'{X(o["year"] + 0.99):.1f},{Yn(o["net"]):.1f}' for o in seg) + '" class="nwl"/>')
    for t in range(int(t0) // 10 * 10 + 10, int(t1) + 1, 10):
        age = f' \u00b7 age {age_at(b["year"], b["month"], t, 1)}' if b else ""
        c.append(f'<text x="{X(t):.1f}" y="{H - 30}" class="ax" text-anchor="middle">{t}{age}</text>')
    c.append(f'<line x1="{X(now):.1f}" x2="{X(now):.1f}" y1="{TOP - 12}" y2="{H - 42}" class="today"/>'
             f'<text x="{X(now) + 6:.1f}" y="{TOP - 14}" class="dl">today</text>')
    c.append("</svg>")
    return "\n".join(c)


# ---------------- chart 4 (company): monthly burn and revenue ----------------
def chart_monthly(d):
    M = d.get("monthly", [])
    if not M:
        return ""
    W, H, L0, R0, T, B = 960, 300, 60, 20, 14, 40
    hi = max(max(m["burn"] for m in M), max(m["revenue"] for m in M), 1e-9)
    st = nice(0, hi, 6)
    hi = (hi // st + 1) * st
    X = lambda i: L0 + (i + 0.5) / len(M) * (W - L0 - R0)  # noqa: E731
    Y = lambda v: T + (hi - v) / hi * (H - T - B)  # noqa: E731
    bw = (W - L0 - R0) / len(M) * 0.7
    c = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Monthly burn and revenue">']
    v = 0
    while v <= hi + 1e-9:
        c.append(f'<line x1="{L0}" x2="{W - R0}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="gl"/>'
                 f'<text x="{L0 - 8}" y="{Y(v) + 4:.1f}" class="ax" text-anchor="end">{fmtv(round(v, 6))}</text>')
        v += st
    for i, m in enumerate(M):
        tip = f'{m["month"]}: burn {m["burn"]:g}, revenue {m["revenue"]:g}'
        c.append(f'<rect x="{X(i) - bw / 2:.1f}" y="{Y(m["burn"]):.1f}" width="{bw:.1f}" height="{Y(0) - Y(m["burn"]):.1f}" rx="1.5" class="bo"'
                 f' data-tip="{esc(tip)}"/>')
        if i % 3 == 0:
            c.append(f'<text x="{X(i):.1f}" y="{H - B + 18}" class="ax" text-anchor="middle">{m["month"]}</text>')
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
    if findings:
        print(json.dumps({"refused": True, "findings": findings}, indent=1))
        for f in findings:
            print(f"REFUSED {f['check']}: {f['detail']}", file=sys.stderr)
        raise SystemExit(3)
    person = ""
    if fw["paths"] or fw["goal"]:
        eras = [{"from": p["from"], "to": p["to"], "label": p["label"]} for p in d.get("phases", [])]
        rows = [{"year": o["year"], "net": o["net"], "low": o["low"], "high": o["high"], "age": o["age"]} for o in S if o["known"]]
        person = (arc_forward.svg_from(arc_forward.geometry(rows, eras, fw), 960, "The history to today, then the paths to the goal")
                  + arc_forward.legend_html(fw) + arc_forward.plan_html(fw, d["unit"]))
        if fw["levers"]:
            person += "<p><b>Levers</b></p><ul class='tight'>" + "".join(
                f"<li>{esc(lv['name'])}" + (f": {esc(lv.get('basis'))}" if lv.get("basis") else "") + "</li>" for lv in fw["levers"]) + "</ul>"
        if notes:
            person += "<p class='foot'>" + " \u00b7 ".join(esc(n) for n in notes) + "</p>"
        person += f"<p class='stale-note'>{esc(arc_forward.NOT_ADVICE)}</p>"
        conf, sharpen = arc_forward.plan_confidence(raw, d)
        person += (f"<p class='stale-note'><b>How sure the plan is: {esc(conf['level'])}.</b> {esc(conf['reason'])}.</p>")
        if sharpen:
            person += ("<p><b>What would make the plan real</b></p><ol class='q'>" + "".join(
                f"<li>{esc(x['what'])}. Settled by: {esc(x['document'])}. Hand it over: {esc(x['handover'])}. Effect: {esc(x['changes'])}.</li>"
                for x in sharpen) + "</ol>")
    cd, _ = arc_forward.company(raw)
    comp = ""
    if cd:
        comp = (arc_forward.svg_from(arc_forward.company_geometry(cd), 960, "The company: money in, value today, revenue each exit path needs")
                + arc_forward.company_legend_html(cd) + arc_forward.company_table_html(cd, S[-1]["year"])
                + f"<p class='stale-note'>{esc(arc_forward.NOT_ADVICE)}</p>")
    return person, comp, (cd or {}).get("company_arc", {}).get("label", "")


def build(d, tokens_css, forward_raw=None):
    for k in ("kind", "title", "unit", "as_of", "lines", "series"):
        if k not in d:
            raise BadInput(f"input is missing {k}")
    if d["kind"] not in ("person", "company"):
        raise BadInput("kind must be person or company")
    S = year_series(d)
    as_y, as_m = int(d["as_of"][:4]), int(d["as_of"][5:])
    now = as_y + (as_m - 0.5) / 12
    K = [o for o in S if o["known"]]
    last = S[-1]
    peak, low = (max(K, key=lambda o: o["net"]), min(K, key=lambda o: o["net"])) if K else (None, None)
    u = d["unit"]
    conf = (d.get("confidence") or {}).get("today") or {}
    if conf:
        sure = (f'<div class="kpi sure sure-{esc(conf["level"])}"><div class="k">How sure</div><div class="v">{esc(conf["level"].title())}</div>'
                f'<div class="d">{esc(conf["reason"])}</div></div>')
    else:
        sure = (f'<div class="kpi"><div class="k">How sure</div><div class="v">Not rated</div>'
                f'<div class="d">run series_build.py to grade it</div></div>')
    all_open = all(v.get("grade") == "open" for v in last["cells"].values())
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
            f'row {s["row"]}: {esc(s["why"])}' for s in d["skipped_rows"]) + '. Void each one and add it again with the right date.</p>')
    open_now = [k for k, v in last["cells"].items() if v.get("grade") == "open"]
    if open_now:
        names = ", ".join(next((ln["label"] for ln in d["lines"] if ln["key"] == k), k) for k in open_now)
        kpis += (f'<p class="stale-note"><b>Not known today:</b> {esc(names)}. '
                 + ("Today\u2019s figure is not known until these have a current balance." if len(open_now) == len(last["cells"])
                    else "Today\u2019s figure leaves them out; it is not a total until they have a current balance.") + "</p>")
    stale = last.get("stale") or []
    if stale:
        names = ", ".join(next((ln["label"] for ln in d["lines"] if ln["key"] == k), k) for k in stale)
        kpis += (f'<p class="stale-note"><b>Stale today:</b> {esc(names)}. The reading is older than its limit, '
                 f'so today\u2019s figure is less sure until a fresh one arrives.</p>')
    ch = d.get("change")
    if ch:
        f2 = lambda v: "not known" if v is None else f"{v:.2f}"  # noqa: E731
        kpis += (f'<p class="stale-note"><b>Since the last run:</b> today {f2(ch["today_net"][0])} \u2192 {f2(ch["today_net"][1])} {esc(u)}; '
                 f'how sure {esc(str(ch["confidence"][0]))} \u2192 {esc(str(ch["confidence"][1]))}; open items {ch["gaps"][0]} \u2192 {ch["gaps"][1]}.</p>')
    tabs, parts = [], []

    def add(pid, title, hint, body):
        if body:
            tabs.append(f'<a class="tab" href="#{pid}">{esc(title)}</a>')
            parts.append(panel(pid, title, hint, body))

    if d["kind"] == "person":
        add("life", "Life on one line", "places, family, work; faded after today; check every place and date", chart_life(d, S, now))
    leg = '<span class="lg"><i class="k1"></i>' + esc(d.get("curve_label", "Net worth")) + ' (band = low to high)</span>'
    if any(o["memo"] for o in S):
        leg += f'<span class="lg"><i class="sw-bl"></i>{esc(d.get("memo_label", "memo"))}</span>'
    leg += '<span class="lg"><i class="sw-open"></i>a year resting on memory, interpolation or an open figure</span>'
    add("arc", "The arc", "hover a year for its range and grade", chart_arc(d, S) + leg)
    if forward_raw is None:
        forward_raw = d.get("forward")
    if forward_raw:
        person, comp, clabel = forward_parts(d, S, forward_raw)
        add("forward", "The way forward", "starts at today's point on the arc; goal, milestones, worked back", person)
        add("company-forward", clabel or "The company's way forward", "money in, value today, revenue each exit path needs", comp)
    if d.get("eras"):
        rows = "".join(f'<tr><td>{e["from"]}</td><td>{e["to"]}</td><td><b>{esc(e["name"])}</b></td><td>{esc(e["what"])}</td></tr>' for e in d["eras"])
        add("eras", "Eras", "the four turns of the story, read off the curve",
            f'<div class="scroll"><table class="eras"><thead><tr><th>From</th><th>To</th><th>Era</th><th>What happened</th></tr></thead><tbody>{rows}</tbody></table></div>')
    mix, legend = chart_mix(d, S)
    add("mix", "What it was made of", "each line stacked; debts below zero", mix + legend)
    if d.get("funding"):
        rows = "".join(f'<tr><td>{esc(f["when"])}</td><td>{esc(f["what"])}</td><td><span class="badge">{esc(f["kind"])}</span></td>'
                       f'<td class="num">{f["m"]:.2f}</td><td>{esc(f.get("grade", ""))}</td></tr>' for f in d["funding"])
        tot = d.get("funding_totals")
        if not tot:
            tot = {}
            for f in d["funding"]:
                tot[f["kind"]] = tot.get(f["kind"], 0) + f["m"]
        totals = " \u00b7 ".join(f"{k} {v:.2f}" for k, v in tot.items())
        add("funding", "Funding, by source", "grants, outside money, founder money and revenue kept apart; a management view, the books stay as they are",
            f'<div class="scroll"><table><thead><tr><th>When</th><th>What</th><th>Source</th><th class="num">{esc(u)}</th><th>Grade</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div><p>Totals by source: <b>{esc(totals)}</b></p>')
    add("burn", "Burn and revenue", f"{esc(d.get('monthly_unit', 'thousands'))} a month, from bank records", chart_monthly(d))
    sp = d.get("spending")
    if sp:
        add("spend", "Household spending", "moves between your own accounts and company payments are kept out",
            f'<p>Run-rate: <b>{sp["run_rate_a_month"]:,.0f} {esc(sp.get("currency", ""))} a month</b> over {sp["months"]} month(s). '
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
    rows = "".join(
        f'<tr><td>{o["year"]}</td>{"<td class=num>" + str(o["age"]) + "</td>" if o["age"] is not None else ""}'
        + (f'<td class="num"><b>{o["net"]:.2f}</b></td><td class="num">{o["low"]:.2f} to {o["high"]:.2f}</td>' if o["known"] else
           f'<td class="num"><b>not known</b></td><td class="num" title="the lines with a figure">{o["partial"]["net"]:.2f} without '
           f'{esc(", ".join(o["partial"]["without"]))}</td>')
        + f'<td>{o["grade"]}</td>'
        f'<td>{esc(o.get("confidence") or "")}</td>'
        f'<td>{esc(", ".join(f"{b} {n}" for b, n in sorted(o["bases"].items())))}</td>'
        + "".join(f'<td class="num{" stale" if ln["key"] in o["stale"] else ""}" title="{esc(o["cells"][ln["key"]].get("grade", ""))}: {esc(o["cells"][ln["key"]].get("source", ""))}'
                  f'{(", read " + esc(o["cells"][ln["key"]]["read_on"])) if o["cells"][ln["key"]].get("read_on") else ""}">'
                  f'{o["lines"].get(ln["key"], 0):.2f}{" (stale)" if ln["key"] in o["stale"] else ""}</td>' for ln in d["lines"]) + "</tr>" for o in S)
    agecol = "<th class=num>Age</th>" if S[0]["age"] is not None else ""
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
                return (f'<tr><td class="num">{g.get("rank", "")}</td><td><b>{esc(g["effect"])}</b> {esc(g["what"])}</td>'
                        f'<td>{esc(g["document"])}</td><td>{esc(g["handover"])}</td><td>{esc(g["changes"])}</td></tr>')
            return f'<tr><td class="num">{g.get("rank", "")}</td><td colspan="4">{esc(g.get("effect", ""))} {esc(g.get("question", ""))}</td></tr>'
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
    body = (f'<header class="topbar"><b>{esc(d["title"])}</b><div class="actions"><button class="btn btn-outline" id="theme">Light / dark</button></div></header>'
            f'<main class="main"><h1 class="page">{esc(d["title"])}</h1><p class="sub">{esc(d.get("subtitle", ""))}</p>'
            f'<nav class="tabs">{"".join(tabs)}</nav>{kpis}{"".join(parts)}{foot}</main>')
    css = (ASSETS / "arc.css").read_text(encoding="utf-8")
    js = (ASSETS / "arc.js").read_text(encoding="utf-8")
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{esc(d["title"])}</title><style>{tokens_css}\n{css}</style>'
            '<script>(function(){if(matchMedia("(prefers-color-scheme: dark)").matches)document.documentElement.setAttribute("data-theme","dark");})();</script>'
            f'</head><body>{body}<div class="tip" id="tip"></div><script>{js}</script></body></html>')


def check_tokens(css):
    """The tokens file may only set variables; anything that would load from elsewhere is refused."""
    low = css.lower()
    for bad in ("@import", "url(", "http:", "https:", "<"):
        if bad in low:
            raise BadInput(f"the tokens file contains {bad!r}; only CSS variables are allowed (no imports, fonts or images)")
    return css


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render an arc series JSON as one self-contained light-and-dark HTML page. "
                                             "Exit 0 ok, 2 bad input, 3 refused (forward plan not anchored at today).")
    ap.add_argument("series", help="series JSON from series_build.py")
    ap.add_argument("out", help="HTML file to write")
    ap.add_argument("--tokens", help="your own brand tokens CSS (same variable names as assets/tokens-neutral.css)")
    ap.add_argument("--forward", help="forward-plan JSON (goal, paths, plan, company_arc, milestones, payout)")
    a = ap.parse_args(argv)
    try:
        d = json.loads(Path(a.series).read_text(encoding="utf-8"))
        tokens = check_tokens(Path(a.tokens or ASSETS / "tokens-neutral.css").read_text(encoding="utf-8"))
        fwd = json.loads(Path(a.forward).read_text(encoding="utf-8")) if a.forward else None
        doc = build(d, tokens, fwd)
    except (BadInput, OSError, ValueError, KeyError, TypeError, IndexError) as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}), file=sys.stderr)
        return 2
    except SystemExit as e:
        return int(e.code or 0)
    Path(a.out).write_text(doc, encoding="utf-8", newline="\n")
    print(json.dumps({"written": a.out, "bytes": len(doc.encode("utf-8")), "kind": d["kind"], "years": len(d["series"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
