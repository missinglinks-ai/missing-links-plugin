"""Tests for arc_render.py and arc_forward.py: the page is self-contained, the forward plan starts at today, refusals hold."""
import contextlib, copy, itertools, math, re, shutil, subprocess, sys
import json
import tempfile
import unittest
from html import escape, unescape
from pathlib import Path
from unittest import mock

from _util import CA, FP, LA, SCRIPTS, run, write_json, write_jsonl

import arc_forward as af
import arc_render as ar

LETTERS, DOT, DOTS = [[int(n) for n in row.split()] for row in ("32 41 47 84 65 99 78 30 40 40 51 84 32 46 32 39 64 64 64 64 65 64 64 64 64 64 34 34 84 84 84 56 102 69 69 74 78 67 62 78 76 30 58 68 57 91 76 79 67 79 73 67 65 75 69 99 69 68 69 40 39 40 84 56 50 62 64 58 64 62 38 64 64 28 28 58 28 98 64 62 64 64 42 53 40 64 60 82 60 60 56 64 47 64 84", "35 46 56 84 70 102 88 34 46 46 56 84 38 47 38 43 70 70 70 70 70 70 70 70 70 70 40 40 84 84 84 62 102 78 77 74 84 69 69 83 84 38 59 78 64 100 84 86 74 86 78 73 69 82 78 111 78 74 73 46 43 46 84 56 50 68 72 60 72 68 44 72 72 35 35 67 35 105 72 69 72 72 50 60 48 72 66 93 65 66 59 72 48 72 84")], "\u00b7", "\u2026"  # the room each letter from the space to ~ takes, in hundredths of the letter size, in the widest of five common fonts (Inter, Liberation Sans, DejaVu Sans, Carlito, FreeSans), measured in Chromium. The second row is for bold letters.
MARKS = {DOT: (34, 38), DOTS: (100, 100), "\u2031": (174, 189), "\u20dd": (139, 139), "\u1671": (164, 202), "\u07eb": (0, 88), "\U0001f850": (269, 269), "\u0600": (64, 64), "\u0901": (80, 86), "\u036b": (0, 50), "\u5bb6": (100, 100), "\u2605": (105, 105), "\u00df": (63, 72), "\uff1a": (100, 100)}


def room(words, size, bold=False):
    return sum(MARKS[ch][bold] if ch in MARKS else LETTERS[bold][ord(ch) - 32] for ch in words) * size / 100


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = Path(cls.tmp.name)
        code, _, err = run("series_build.py", "--rows", LA / "person.rows.example.jsonl", "--meta", LA / "person.meta.example.json",
                           "--fx", LA / "fx.example.json", "--out", cls.d / "person.json")
        assert code == 0, err
        code, _, err = run("series_build.py", "--rows", CA / "company.rows.example.jsonl", "--meta", CA / "company.meta.example.json",
                           "--out", cls.d / "company.json")
        assert code == 0, err

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def no_network(self, html):
        # nothing on the page may load from elsewhere
        for bad in ("http:", "https:", "@import", "url(", "src=\"//", "href=\"//"):
            self.assertNotIn(bad, html.lower())

    def test_help(self):
        for s in ("series_build.py", "arc_render.py", "arc_forward.py"):
            code, out, _ = run(s, "--help")
            self.assertEqual(code, 0)
            self.assertIn("usage", out)

    def test_person_page(self):
        out = self.d / "person.html"
        code, _, err = run("arc_render.py", self.d / "person.json", out)
        self.assertEqual(code, 0, err)
        html = out.read_text(encoding="utf-8")
        self.no_network(html)
        self.assertIn("What would make this real", html)
        self.assertIn("How sure", html)
        self.assertIn("Stale today:", html)  # the example's home value was read in June, past the 45-day limit
        self.assertNotIn("<img", html)  # no logo on a private page
        self.assertIn("This total mixes cash with holdings that cannot be sold quickly", html)
        # the next-ten block renders both of its columns (kept as a regression check)
        self.assertIn("Next ten years", html)
        self.assertIn("Likely", html)
        self.assertIn("A guess", html)

    def test_company_page(self):
        out = self.d / "company.html"
        code, _, err = run("arc_render.py", self.d / "company.json", out)
        self.assertEqual(code, 0, err)
        html = out.read_text(encoding="utf-8")
        self.no_network(html)
        self.assertIn("Funding, by source", html)

    def test_forward_page_and_plan_confidence(self):
        out = self.d / "fw.html"
        code, _, err = run("arc_render.py", self.d / "person.json", out, "--forward", FP / "forward-plan.example.json")
        self.assertEqual(code, 0, err)
        html = out.read_text(encoding="utf-8")
        self.no_network(html)
        self.assertIn("How sure the plan is: low.", html)  # one open milestone -> low
        self.assertIn("Not advice and not a forecast", html)
        code, out, _ = run("arc_forward.py", "--check", FP / "forward-plan.example.json", "--series", self.d / "person.json")
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertEqual(d["paths"][0], "required")
        self.assertEqual(d["confidence"]["level"], "low")
        self.assertTrue(d["sharpen"][0]["what"].startswith("2034"))  # the open decision ranks first

    def drawings(self, page):
        """{panel: (the wide drawing's part, the phone's part)} for every chart on a page."""
        parts, out = re.split(r'<section class="panel" id="([^"]+)">', re.sub(r"([\w-]+)='([^'<>]*)'", r'\1="\2"', page)), {}  # the plan's charts are written with single quotes
        for pid, body in zip(parts[1::2], parts[2::2]):
            both = re.search(r'<div class="wide">(.*?)</div><div class="narrow">(.*?</svg>.*?)</div>', body, re.S); self.assertTrue(both or 'class="chart"' not in body, f"{pid} has a chart with no drawing for a phone"); out.update({pid: both.groups()} if both else {})
        return out

    def words(self, drawing, phone):
        """(left, right, height, words, letter size) of all that is written, as wide as the widest common font draws it."""
        for tag, words in re.findall(r"<text ([^>]*)>(?:<title>[^<]*</title>)?([^<]*)</text>", drawing):
            kind = (a := dict(re.findall(r'([\w-]+)="([^"]*)"', tag)))["class"].split()[0]; size = float(a["font-size"]) if kind not in (small := {"ax": 11, "cap": 11, "et": 10.5, "lt": 10.5, "dl": 12, "lane-l": 11.5}) else small[kind] if not phone else 12.5 if kind == "lane-l" else 12
            yield (left := float(a["x"]) - (wide := room(unescape(words), size, kind in ("dl", "lane-l", "ml", "gt", "pl") or phone and kind == "et")) * {"middle": 0.5, "end": 1}.get(a.get("text-anchor"), 0)), left + wide, float(a["y"]), unescape(words), size

    def page(self, d, *extra):
        """The drawings of the page made for this life or company."""
        self.assertEqual((got := write_json(self.d / "one.json", d) or run("arc_render.py", self.d / "one.json", self.d / "one.html", *extra))[0], 0, got[2]); return self.drawings((self.d / "one.html").read_text(encoding="utf-8"))

    def refused(self, words, *args):
        """The program stops on these files with exit code 2 and these words, not with an error of Python's own."""
        self.assertTrue((got := run(*args))[0] == 2 and words in got[2] and "Traceback" not in got[2], got)

    def stands_whole_and_apart(self, drawing, phone):
        """Nothing that is written runs off an edge, and no two words lie on each other, nor stand closer side by side than 1.5, as far as the outline of a phase's letters reaches. A capital letter is about 0.73 of its size high, and a g hangs about 0.21 below the line."""
        said, foot = sorted([*self.words(drawing, phone), *{(float(x) - 7, float(x) + 7, float(y) + 10.9, "the goal's mark", 14.9) for x, y in re.findall(r'points="([\d.]+),([\d.]+)[^"]*" class="goal"', drawing)}]), float(re.search(r'viewBox="0 0 \d+ ([\d.]+)"', drawing)[1]); spots = [tuple(map(float, spot.split(","))) for line in re.findall(r' points="([^"]*)"', drawing) for spot in line.split()]
        for a in [{k: float(v) for k, v in re.findall(r' (x|y|width|height|x1|y1|x2|y2|cx|cy|r)="([^"]*)"', shape)} for shape in re.findall('<(?:rect|line|circle(?![^>]*"hit")) [^>]*>', drawing)]:  # but for the unseen ring around a day, which only takes its taps
            spots += [(a["x1"], a["y1"]), (a["x2"], a["y2"])] if "x1" in a else [(a["cx"] + n * a["r"], a["cy"] + n * a["r"]) for n in (-1, 1)] if "r" in a else [(a["x"], a["y"]), (a["width"], a["height"]), (a["x"] + a["width"], a["y"] + a["height"])]
        self.assertTrue(all(-0.11 <= x <= (352 if phone else 960) + 0.11 and -0.11 <= y <= foot + 0.11 for x, y in spots), "a bar, a line or a dot runs off the drawing, or has a size below nothing")
        for i, (left, right, y, words, size) in enumerate(said):
            self.assertTrue(-0.1 <= left and right <= (352 if phone else 960) + 0.1 and 0.73 * size <= y <= foot - 0.21 * size, (left, right, y, words))
            for _, _, y2, words2, size2 in itertools.takewhile(lambda other: other[0] < right + 1.5, said[i + 1:]):
                self.assertFalse(y - 0.73 * size < y2 + 0.21 * size2 and y2 - 0.73 * size2 < y + 0.21 * size, f"{words} lies on {words2}")

    def both(self, drawings, **case):
        """(is it the phone's?, the drawing) for the two drawings of a chart, each of which has to stand whole and apart."""
        for phone, drawing in zip((False, True), drawings):
            with self.subTest(phone=phone, **case):
                self.stands_whole_and_apart(drawing, phone)
            yield phone, drawing

    def long_life(self):
        """46 made-up years with 14 events, 8 phases, debts and a goal: the crowded case."""
        lines, series = [{"key": "cash", "label": "Cash", "colour": 1}, {"key": "debt", "label": "Loan", "colour": 3}], []
        for i, year in enumerate(range(1980, 2026)):
            cash, debt = 20 + i * 24, -min(400, i * 9); cells = {"cash": {"mid": cash, "low": cash * 0.8, "high": cash * 1.2, "grade": "confirmed", "basis": "record"}, "debt": {"mid": debt, "low": debt, "high": debt, "grade": "inferred", "basis": "estimate"}}
            series.append({"year": year, "lines": cells, "net": cash + debt, "low": cash * 0.8 + debt, "high": cash * 1.2 + debt})
        d = json.loads((self.d / "person.json").read_text(encoding="utf-8")); d.update(title="Sample long life", birth={"year": 1958, "month": 5}, as_of="2025-11", lines=lines, series=series, gaps=[], today_mix={}, eras=[], confidence={}, conflicts=[], dots=[], ahead=[{"t": 2031, "label": "sample plan", "lane": "place"}], phases=[{"from": 1980 + i * 6, "to": min(1986 + i * 6, 2025), "label": f"Stretch {i + 1} with a long name"} for i in range(8)], events=[{"t": 1981 + i * 3.2 if i < 9 else 2016 + i * 0.6, "label": f"sample event {i + 1}"} for i in range(14)], lanes=[{"key": "place", "label": "Places", "bars": [{"from": 1958 + i * 7.5, "to": 1965.5 + i * 7.5, "label": f"Sample town {i + 1}", "colour": 1} for i in range(9)]}]); return d

    def test_every_chart_has_a_drawing_a_phone_can_show(self):
        write_json(self.d / "goal.json", {"goal": {"year": 2045, "m": 4000, "words": "a sample goal"}, "paths": [], "plan": []}); person, company = (json.loads((self.d / f"{name}.json").read_text(encoding="utf-8")) for name in ("person", "company"))
        pages = {"person": self.page(person, "--forward", FP / "forward-plan.example.json"), "company": self.page(company), "long": self.page(self.long_life(), "--forward", self.d / "goal.json")}; self.assertTrue({"life", "arc", "mix", "forward", "company-forward"} <= {*pages["person"]} and {"arc", "mix", "burn"} <= {*pages["company"]})
        for pid, (phone, drawing) in [(pid, one) for page, charts in pages.items() for pid, drawings in charts.items() for one in self.both(drawings, page=page, chart=pid)]:
            self.assertIn('viewBox="0 0 %d ' % (352 if phone else 960), drawing); lines, figures = (re.findall(x, drawing) for x in ('class="gl( g0)?"', 'class="ax"[^>]* text-anchor="end"[^>]*>([^<]*)<'))
            self.assertEqual((len(lines), lines.count(" g0")), (len(figures), int("0" in figures and pid != "burn")))  # a line for each figure, a strong one at 0

    def test_the_phone_drawing_keeps_every_name_and_date(self):
        (d := json.loads((self.d / "person.json").read_text(encoding="utf-8")))["events"] += [{"t": 2024.50009, "label": "sample evening"}, {"t": 2024.5, "label": "sample noon"}]  # two within one hour, the later one first
        for doc in (d, self.long_life()):
            arc, life = (unescape(self.page(doc)[pid][1]) for pid in ("arc", "life")); feet = re.findall(r'y1="(\S+)" y2="\S+" class="el"', arc); self.assertTrue(doc is not d or feet[-2] != feet[-1], feet)  # the earlier one stands on the height of 2024, and the later one on that of 2025
            for n, x in [*enumerate(sorted(doc["events"], key=lambda x: x["t"]), 1), *((ar.letters(n), x) for n, x in enumerate(doc["phases"]))]:
                self.assertIn(f'<li><b>{n}</b> {x["label"]}</li>', arc)
            for said in [f'{bar["from"]:g} to {bar["to"]:g}: {bar["label"]}' for lane in doc["lanes"] for bar in lane["bars"]] + [x["label"] for x in doc["dots"] + doc["ahead"]]:
                self.assertIn(said, life)

    def test_the_lists_under_the_curve_give_no_date(self):
        """The list gave the beginning and the end of a phase, also where they lie outside the chart, and the time of an event. The chart shows them by their place alone. One from after the last year stood on the edge like one of that year: it says now that it is later, and one from before the first year that it is earlier."""
        (d := self.long_life())["phases"] = [{"from": 1931.5, "to": 1990, "label": "Sample stretch with a name that is too long for the wide drawing, whatever letters it has, and then for a phone as well"}, {"from": 1890, "to": 1900, "label": "Sample stretch before the chart"}, {"from": 2021.25, "to": 2024.75, "label": "Sample short stretch"}, {"from": 2010, "to": 2077.5, "label": "Sample late stretch that goes on and on"}]  # the last one begins before the one above it, and has the room up to that
        for wide, phone in ((self.page(d)["arc"]), (self.page(dict(d, events=d["events"][:2]))["arc"])):
            for drawing in (wide, phone):
                shown = re.sub(r'<text [^>]*class="ax[^>]*>[^<]*</text>|data-tip="[^"]*"|aria-label="[^"]*"', "", drawing)  # the years under the chart, the tips of the years and the title
                self.assertEqual(re.findall(r">[^<]*\d{4}[^<]*<", shown) + re.findall("before the chart", drawing), [])
            self.assertEqual(([f"<li><b>{said}</li>" in wide for said in ("B</b> Sample short stretch", "C</b> Sample late stretch that goes on and on")], wide.count("</li>") > 3), ([True] * 2, "<li><b>14</b> sample event 14</li>" in wide))
        for days, (phone, drawing) in ((days, one) for days in ([1971, 1979.9, 1980, 2025.9, 2026, 2090.5], [1971, 2090.5], [1980, 2025.9]) for one in self.both(self.page(dict(d, phases=[], events=[{"t": t, "label": f"Sample {n}"} for n, t in enumerate(days)]))["arc"])):  # with numbers, and with words over the wide drawing
            x = {year: float(at) for at, year in re.findall(r'<text x="(\S+)" [^>]*>(\d{4})<', drawing)}; self.assertEqual((re.findall(r">(?:<b>\d</b>)? ?(Sample \d[^<]*)<", drawing), [abs(float(at) - min(max(x["1980"] + (t - 1980) / 45 * (x["2025"] - x["1980"]), x["1980"] - 4), 351 if phone else 959)) < 0.11 for t, at in zip(days, re.findall(r'<line x1="(\S+)" [^>]*class="el"', drawing))]), ([f"Sample {n}" + (" (before 1980)" if t < 1980 else " (after 2025)" if t >= 2026 else "") for n, t in enumerate(days)], [True] * len(days)))  # each where the scale puts it, but no further than just beside the first year and the right edge

    def test_years_with_a_gap_between_them_stand_apart(self):
        """Rows for 1980 and for 2023 to 2025 got a label each, and the last three lay on each other. Where none is missing, every year has one, or every second, fifth, tenth or twentieth."""
        d, rows = self.long_life(), {o["year"]: o for o in self.long_life()["series"]}
        for years in ([1980, 2023, 2024, 2025], [1980, 1981, 2025], [*range(1980, 1990), *range(2018, 2026)], [1980, *range(2005, 2026)], [*range(1996, 2026)]):
            charts = self.page(dict(d, series=[rows[y] for y in years]))
            for phone, drawing in itertools.chain(*(self.both(charts[pid], years=years, chart=pid) for pid in ("arc", "mix"))):
                self.assertTrue((shown := [int(y) for y in re.findall(r'text-anchor="middle">(\d{4})<', drawing)])[0] == years[0] and shown[-1] == 2025 and (shown[0] == 1980 or shown[1] - shown[0] in (1, 2, 5, 10, 20)), shown)
        d.update(phases=[], events=[], lanes=[], dots=[], ahead=[])
        for goal, years, born, age in ((9999, range(1, 9991, 9), None, None), (2030, range(1896, 2026), {"year": 2025, "month": 3}, None), (2100, range(1900, 2026), None, 33.7)):  # under the plan's own chart each label had the room of a year of one digit, and then of the last age alone, though one long before the birth is longer
            for phone, drawing in self.both(self.page(dict(d, as_of=f"{years[-1]}-11", birth=born, series=[dict(rows[2025], year=year, age=age) for year in years], forward={"goal": {"year": goal, "m": 5000, "words": "a sample goal"}}))["forward"], goal=goal):
                self.assertTrue(f">{years[0]}<" in drawing and f">{goal}<" in drawing and not re.search("age [^<]{6}", drawing))

    def test_names_over_the_wide_curve_stand_whole_and_apart(self):
        """An event in the first or last year used to turn every name into a number, two names on a falling curve could come to stand on one height, and a name in wide letters ran off the edge. One in the last year, or before the first, had its line off the drawing."""
        d = dict(self.long_life(), birth=None, phases=[], lines=[]); flat, fall, two = [100] * 10, [100] * 5 + [93.7] * 5, lambda nets, *marks: dict(d, series=[dict(d["series"][0], year=2016 + i, net=n, low=n, high=n) for i, n in enumerate(nets)], events=[{"t": at, "label": name} for at, name in marks])
        for case, doc, as_names in (("at both ends", two(flat, (2016, "Sample company opened"), (2025, "Sample house bought")), True), ("in wide letters", two(flat, (2016, "MMW Sample"), (2025, "WWW Holdings Sample")), True), ("on a fall", two(fall, (2020, "Sample shares sold"), (2021, "Sample year abroad")), False), ("outside", two(flat, (1999, "Sample first job"), (2025.9, "Sample house sold")), True), ("so broad that it would lie over the scale", two(flat, (2016, "Sample"), (2025, "Sample " + "n" * 121)), False)):
            for edge, drawing in zip((960, 352), drawings := self.page(doc)["arc"]):
                self.assertEqual([0 < float(a) < edge and edge / 16 <= float(b) < edge for a, b in re.findall(r'<line x1="(\S+)" x2="(\S+)" [^>]*class="el"', drawing)], [True] * 2, case)  # its name is right of the scale, which has a sixteenth or more
            self.assertEqual((len([w for w in self.words(drawings[0], False) if "Sample" in w[3]]), 'class="en"' in drawings[0]), (2 if as_names else 0, not as_names), case); self.stands_whole_and_apart(drawings[0], False)

    def test_every_year_under_the_life_line_stands_whole_and_apart(self):
        """A birth in 1979 put the first year over the left edge, and in a life from 1920 to 2040 the label of 2030 took the room of the last one."""
        for born, month, plan in [(1980 + i, 1 + i, 2031) for i in range(10)] + [(1979, 12, 2040), (1970, 1, 2040), (1938, 6, 2036), (1926, 2, 2040), (1919, 3, 2040)]:
            (d := dict(self.long_life(), birth={"year": born, "month": month}, ahead=[{"t": plan, "label": "sample plan", "lane": "place"}]))["lanes"][0]["bars"] = [{"from": born, "to": 2025, "label": "Sample town", "colour": 1}]
            for phone, drawing in self.both(self.page(d)["life"], born=born):
                tens = [int(w[3][:4]) for w in sorted(self.words(drawing, phone)) if re.match(r"\d{4}\b", w[3])]
                self.assertEqual((tens[0], tens[-1], len(tens) > 3, 'class="ax ax3"' in drawing), (born // 10 * 10 + 10, max(plan, 2035) // 10 * 10, True, phone), tens)  # the ages have a row of their own on a phone

    def test_long_names_on_the_life_line_stay_on_the_drawing(self):
        """A long name of a lane ran off a phone's drawing. It is cut with an ellipsis, and stands whole in the list under it."""
        d, long = self.long_life(), "Where we lived, worked and brought up the children, WITH EVERY MOVE"; d["lanes"][0]["label"], d["lanes"][0]["bars"][4]["label"], d["lanes"][0]["bars"][5:5] = long, "WWWWWWWWWWWWWWWWWW, a sample town", [dict(d["lanes"][0]["bars"][4], label="Sample twin")]
        d["lanes"] += [{"key": "none", "label": (bare := "What we sold, gave away or lost over the years & NEVER BOUGHT AGAIN")}, {"key": "few", "label": "Health", "bars": []}, {"key": "again", "label": long}, {"key": "none", "label": long}, {"key": "full", "label": long + "!", "bars": [{"from": 2001, "to": 2003, "label": "Sample job"}]}]
        life = self.page(dict(d, dots=[{"t": 1990, "label": "sample day", "lane": "place"}, {"t": 1995, "label": "sample twin", "lane": "none"}, {"t": 1996, "label": "sample stray", "lane": "gone"}]))["life"]
        for phone, drawing in self.both(life):
            self.assertRegex(drawing, f'class="lane-l"[^>]*><title>{long}</title>Where we li{"ved, worked and brought up t" * phone}{DOTS}</text>')
            self.assertEqual(([words for words in (long, "W, a sample town", "Sample twin", ": sample day", ": sample plan", "<b></b> 1996: sample stray") if words not in drawing.partition("<details>")[2]], re.findall("<li><b>([^<]*)</b> nothing on it</li>", drawing), "<details>" in "".join(self.page(dict(d, lanes=[{"key": "few", "label": "Health"}], ahead=[]))["life"])), ([], [escape(bare), long], False))  # of two places with the same dates one hides the other, and the later of two lanes with one key has the days. With nothing on the whole line there is no list

    def test_a_tap_on_the_name_of_a_job_shows_its_own_dates(self):
        """A job that came later in the file and began earlier was drawn over the one whose name still showed, and took its taps. And a name ran on under the next one. A day took them too, ten units around its dot."""
        d, jobs = self.long_life(), [{"from": a, "to": b, "label": name} for a, b, name in ((2002, 2024, "First"), (2010, 2021, "Side"), (2010, 2016, "Short"), (2018, 2022, "Last"))]; d.update(dots=[{"t": t, "label": "sample day", "lane": "work"} for t in (2003, 2004)], ahead=[{"t": 2031, "label": "sample plan", "lane": "work"}])
        for order in itertools.permutations(jobs):
            d["lanes"] = [{"key": "work", "label": "Work", "bars": list(order)}]
            for phone, drawing in self.both(self.page(d)["life"], order=[job["label"] for job in order]):
                marks = re.findall(r'<(?:rect|circle|text) c?x="([\d.]+)" c?y="[\d.]+" (?:width="([\d.]+)" height="[\d.]+" rx="2" |(r="\d+" class="[^"]*)|class=)[^>]* data-tip="([^"]*)"(?:/>|>([^<]*)</text>)', drawing)  # all that opens its own words, what lies on top last: the bars, ten units around each day, the names, and the dots of the days
                bars, names, days = [(float(x), float(x) + float(w), tip) for x, w, _, tip, _ in marks if w], [(float(x), name, tip) for x, *_, tip, name in marks if name], ["2003: sample day", "2004: sample day", "ahead, 2031: sample plan"]
                self.assertEqual([name or (day, tip) if name or day else "a bar" for _, _, day, tip, name in marks], ["a bar"] * 4 + [('r="10" class="hit', day) for day in days] + ([name for _, name, _ in names] if phone else ["First", "Short", "Last"]) + [(f'r="5" class="hit {kind}', day) for kind, day in zip(("fam", "fam", "famr"), days)])  # "Side" has the same first day as a shorter one
                for name, at, own in [(name, at, own) for x, name, own in names for at in (x, x + room(name, 12 if phone else 10.5))]:
                    self.assertEqual(([tip for a, b, tip in bars if a <= at <= b][-1], own[:2]), (own, name[:2]), order)
        for first, later in [((af.Typed(f"2020.5{'0' * 30}1"), 2022), (af.Typed(f"2020.5{'0' * 30}9"), 2024)), ((2020, af.Typed(f"2022.5{'0' * 30}9")), (2020, af.Typed(f"2022.5{'0' * 30}1")))]:  # moments apart, by the last of the figures in the file
            for bars in itertools.permutations([{"from": first[0], "to": first[1], "label": "First"}, {"from": later[0], "to": later[1], "label": "On top"}]):
                self.assertEqual(re.findall('<rect [^>]*data-tip="(First|On top): ', ar.build(dict(d, lanes=[{"key": "work", "label": "Work", "bars": list(bars)}]), "")), ["First", "On top"] * 2)

    def test_a_life_line_with_no_birth_starts_at_its_first_place(self):
        """With no date of birth the line began at the first figure, and a place or a day before it ran off the left edge, as one from before a known birth did. With a birth in a year to come it was drawn back to front."""
        d, old = dict(self.long_life(), dots=[{"t": 1955.5, "label": "sample day", "lane": "place"}]), {"year": 1900, "grade": "open"}
        for born, first, more, (phone, drawing) in ((born, first, more, both) for born, first, more in ((None, "1910", {}), (1970, "1960", {}), (1970, "1910", {"series": [{**old, "net": 1}, *d["series"]]}), (2084, "1960", {}), (2084, "2030", {"series": [old, {**old, "year": 2025}], "lanes": [{"key": "place", "label": "Home"}], "dots": [], "ahead": []})) for both in self.both(self.page({**d, "birth": born and {"year": born, "month": 5}, "series": [old, *d["series"]], **more})["life"], born=born, first=first)):
            bars, days = ([float(x) for x in re.findall(form, drawing)] for form in (r'<rect x="([\d.-]+)" y="[\d.]+" width="[\d.]+" height="[\d.]+" rx="2"', r'<circle cx="([\d.-]+)"'))
            self.assertEqual((len(bars), len(days), all(x >= (6 if phone else 120) for x in bars + days), re.findall(r"\bage (-?\d+)", drawing)[:1] in ([["9"], ["19"], ["29"]] if born == 1970 else [[]]), re.search(r'middle">(\d{4})', drawing)[1]), (0 if "lanes" in more else 9, 0 if "lanes" in more else 4, True, True, first), (bars, days))  # the day and what is ahead, each with a larger spot to tap. The years up to the birth have no age: the first that has one is 1980, or 1990 or 2000 where the line is so long that it does not name every decade. A year before it begins the line only where it is known

    def test_a_place_that_lasts_longer_is_cut_where_the_life_line_ends(self):
        """A place written up to 9999, for "still there", drew the line on for 8,000 years and left the whole life at the left edge."""
        for begins, ends, last in ((2019, 9999, 2030), (2044, 2060, 2040), (2025 + 11.5 / 12, 2060, 2030)):  # the last of them in the very middle of the month of today, so it is still ahead
            (d := self.long_life() | {"as_of": "2025-12"})["lanes"][0]["bars"][-1].update({"from": begins, "to": ends})
            for phone, drawing in self.both(self.page(d)["life"], begins=begins):
                self.assertEqual((tens := re.findall(r'class="ax" text-anchor="middle">(\d{4})', drawing))[:1] + tens[-1:], ["1960", str(last)])
                bars = [(float(x), float(w)) for x, w in re.findall(r'<rect x="([\d.-]+)" y="[\d.]+" width="([\d.]+)" height="[\d.]+" rx="2"', drawing)]
                self.assertEqual(([x >= 0 and x + w <= (352 if phone else 960) for x, w in bars], drawing.count(' lb fut"')), ([True] * 9, int(begins > 2025)), bars)
                self.assertIn(f"</b> {str(begins)[:7]} to {ends}: ", drawing)  # in the list under it

    def test_a_time_that_is_no_year_is_refused_in_words(self):
        """A day written as the seconds a computer counts drew the line on for millions of years, and the page was never done. A goal with a list for its year was left out."""
        life, plan = (json.loads(f.read_text(encoding="utf-8")) for f in (self.d / "person.json", FP / "forward-plan.example.json"))
        for doc, part, key in ((life, lambda d: d["dots"][0], "t"), (life, lambda d: d["ahead"][0], "t"), (life, lambda d: d["events"][0], "t"), (life, lambda d: d["birth"], "year"), (life, lambda d: d["lanes"][0]["bars"][0], "from"), (life, lambda d: d["lanes"][0]["bars"][0], "to"), (life, lambda d: d["phases"][0], "to"), (life, lambda d: d["eras"][0], "to"), (life, lambda d: d["series"][0], "year"), (plan, lambda d: d["goal"], "year"), (plan, lambda d: d["paths"][0]["points"][-1], "y"), (plan, lambda d: d["milestones"]["paths"][0], "exit_year")):
            for wrong in (17 * 10 ** 8, 2024_05_12, 10000, 0.5, 0, -1, True, [], [2024], {}, af.Typed("0." + "9" * 20), af.Typed("2e4")) + (() if "name" in part(doc) else ("20240512", "2024.05", "May 2034", "a sample \ud83d", "", "02024", " 2024", "\u0662\u0660\u0662\u0664")):  # an era may end "today"
                bad, said = copy.deepcopy(doc), f': "{af.written(wrong)}"' if re.fullmatch(r"[-\d. ]+", af.written(wrong)) else ""  # its figures, but no words
                part(bad)[key] = wrong
                with self.subTest(key=key, wrong=wrong), self.assertRaisesRegex(ValueError, re.escape(f'"{key}" is not a year{said}; write it as a number')):
                    af.checked(bad, "" if doc is life else "/forward")
        for wrong, more in itertools.product(("0000", "20310512", "2031E", "02031", " 2031", "\u0662\u0660\u0663\u0661"), ({}, {"exit_year": None})):  # these years are the keys, and two that make one year lost a figure; with a figure or without, and in a path with no year for its sale
            bad = copy.deepcopy(plan); bad["milestones"]["paths"][0].update(more, revenue_m_by_year={"2031": 1, wrong: None if more else 1})
            with self.assertRaisesRegex(ValueError, '"year" is not a year' + f': "{wrong}"' * ("E" not in wrong) + "; write"):
                af.company(bad)
        self.assertIn("the goal has no numeric year and value; not drawn", af.forward({"goal": "3 by 2035"}, dict(year=2025, net=1, low=1, high=1))[1]); life["ahead"][0]["t"] = plan["goal"]["year"] = 20245; write_json(self.d / "slip.json", life); write_json(self.d / "slip-plan.json", plan)
        for args in (("arc_render.py", self.d / "slip.json", self.d / "slip.html"), ("arc_forward.py", "--check", self.d / "slip-plan.json", "--series", self.d / "person.json")):
            self.refused('is not a year: \\"20245\\"; write it as a number, like 2024, or 2024.5', *args)

    def test_what_has_no_time_is_refused_in_words(self):
        """An event with null for its time passed the check of a plan, and then stopped the page. The check builds the page now, so the two end alike."""
        life, plan, page = (self.d / name for name in ("timeless.json", "timeless-plan.json", "timeless.html")); both = ("arc_render.py", life, page, "--forward", plan), ("arc_forward.py", "--check", plan, "--series", life); write_json(plan, {"goal": {"year": 2034, "m": 5000}})
        for ok in ({"lanes": []}, {"lanes": " ", "birth": {}}, {"kind": "company", "birth": None}, {"dots": [], "ahead": "", "birth": " "}, {"dots": " ", "ahead": []}):  # these have no line for a day or a place, or no day, so none is missed. A birth with nothing in it is none
            write_json(life, {**self.long_life(), "dots": [{"t": None, "label": "sample day"}, {"t": "unknown", "label": "sample day"}], "ahead": [{"label": "sample plan"}], **ok}); self.assertEqual([run(*args)[0] for args in both], [0, 0])
        self.assertEqual(subprocess.run([sys.executable, "-B", "-I", SCRIPTS / both[1][0], *both[1][1:]], capture_output=True).returncode, 0)  # in isolated mode the check finds the page's script too
        named = [{"series": [2024, 2025]}, {"events": [{"t": None, "label": "sample day"}]}, {"gaps": [7]}, {"lines": [7]}, {"lanes": [[]]}]
        for odd in (*named, {"series": [{"year": row["year"], "lines": {**row["lines"], "loose": {"mid": None, "grade": "open"}}} for row in self.long_life()["series"]]}, {"title": "a sample \ud83d"}, *({"as_of": x} for x in ("2025", "2025-13", "2025-00", "0000-05")), *({"birth": {"year": 1990, **x} if isinstance(x, dict) else x} for x in ({}, {"month": 0}, {"month": 13}, {"month": True}, {"month": 12.125}, {"month": 5, "year": None}, "May 1990", False, 0, []))):  # and so on: what stops the page stops the check
            life.write_text(json.dumps(dict(self.long_life(), **odd)).replace("12.125", "12.0000000000000001"), encoding="utf-8")  # which is no 12, but for a computer
            self.assertEqual([(code, f'\\"{[*odd][0]}\\" cannot be read as it stands; it must be like [{{' in err, "as_of must be" in err, "must have its year, and its month from 1 to 12" in err, "half of a character, '\\\\ud83d'" in err and "sample" not in err, page.stat().st_size > 9999) for code, _, err in (run(*args) for args in both)], [(2, odd in named, "as_of" in odd, "birth" in odd, "title" in odd, True)] * 2)  # the page that was there stays

    def test_a_history_has_one_row_for_a_years_end(self):
        """The columns of 2024 and of 2024.5 lay on one another, and a tap on one showed the other. series_build.py writes whole years in order, and today's last: in 2026 the page called the figure of 2025 "now", and a plan could start there."""
        d = self.long_life()
        for years, as_of, words in (*((x, "2025-11", 'the rows of the history, in \\"series\\", must each stand for the end of one year, as a whole number, in order and none twice, and have its lines or a grade') for x in ((2023, 2024, 2024.5), (2023, 2024, 2024), (2024, 2023, 2025), (2023, 2024, 2025.00001), (2023, None, 2025), (2023, "", 2025))), *(((2023, 2024, 2025), x, f"the history ends in 2025, but as_of is {x}; its last row stands for today, so it has to be the year {x[:4]}: build it again") for x in ("2026-04", "2024-12"))):
            write_json(self.d / "rows.json", dict(d, as_of=as_of, series=[{k: v for k, v in dict(d["series"][-1], year=year).items() if v != ""} for year in years]))  # "" for a row with no year at all
            for args in (("arc_render.py", self.d / "rows.json", self.d / "rows.html"), ("arc_forward.py", "--check", FP / "forward-plan.example.json", "--series", self.d / "rows.json")):
                self.refused(words, *args)

    def test_a_part_that_cannot_be_read_is_named_with_what_it_must_be_like(self):
        """With two years in the place of its rows a history stopped with words of Python's own, which say neither what is wrong nor how to write it. Whatever stands in the place of a list, a row or a field, or is left out, the page says so in words of its own, or draws."""
        life = {"kind": "person", "title": "a sample", "unit": "USD m", "as_of": "2024-12", **ar.LIKE}; self.assertRaisesRegex(ar.BadInput, "^input is missing kind$", ar.build, 5, ""); cash = life["series"][1]["lines"]["cash"]; more = [{**life, "series": [{**row, "lines": own} if row["year"] == year else row for row in life["series"]]} for year, own in ((2024, {"cahs": cash}), (2024, {"cash": cash, "home": {**cash, "mid": 10}}), (2023, {"cash": cash, "home": {"mid": 0, "grade": "open"}}))]; [self.assertRaisesRegex(ar.BadInput, '^"lines" .*, with the keys that the years have in their "lines", each once$', ar.build, one, "") for one in [*more, {**life, "lines": life["lines"] * 2}]]; self.assertIn("<b>11.50</b>", ar.build({**more[1], "lines": [], "forward": None}, "")); self.assertEqual(ar.build({**life, "lines": [*life["lines"], {"key": "home", "label": "Home"}]}, "").count('<td class="num"></td></tr>'), 2)  # a misspelled key: the year lacks the one line and has another that nothing would show. Or it has a line more than the list, and a total of 11.50 over a column of 1.50. Or the list names it twice, and two columns show what counts once. A list that names none leaves the totals alone, and a year that only lacks a line has an empty cell there
        self.assertEqual([ar.build({**life, **other}, "").count('class="panel"') for other in ({}, {"series": [{**life["series"][0], "partial": {"net": 0, "without": {"Cash": 1}}}, life["series"][1]]}, {"lines": [], "series": [{"year": y, "net": 1.5, "grade": "open"} for y in (2023, 2024)]})], [12] * 3)  # what the sentences show draws. So do names that are the keys of an object, and rows that have a grade and no lines
        spots = lambda x: [()] + [(k, *more) for k in (x if isinstance(x, dict) else range(len(x)) if isinstance(x, list) else ()) for more in spots(x[k])]  # noqa: E731
        for part, at, wrong in ((part, (part, *at), wrong) for part in "series lines phases events lanes dots ahead today_mix conflicts skipped_rows change eras funding funding_totals monthly spending next_ten gaps confidence checks sources".split() for at in spots(ar.LIKE[part]) for wrong in (5, None, True, "a sample", [5], {"a sample": 5}, "gone")):  # a plan is checked for itself
            spot = bad = copy.deepcopy({k: x for k, x in life.items() if k not in ar.LIKE or k in ("series", "lines", "lanes", "funding", "gaps", part)})
            for k in at[:-1]:
                spot = spot[k]
            spot.pop(at[-1]) if wrong == "gone" else spot.__setitem__(at[-1], wrong)
            try:
                ar.build(bad, "")
            except ValueError as e:
                self.assertTrue(str(e) == f'"{part}" cannot be read as it stands; it must be like {json.dumps(ar.LIKE[part])}' + ', with the keys that the years have in their "lines", each once' * (part == "lines") or not re.search("cannot be read as it stands| (argument|object|literal) ", str(e)), (at, wrong, e))
        two = lambda year, key, first, second: [{key: af.Typed(f"{year}.5" + "0" * 15 + "1"), **second}, {key: af.Typed(f"{year}.4" + "9" * 16), **first}]  # noqa: E731  to a computer both are one time
        plan = lambda m: {"paths": [{"id": "course", "points": [*two(2024, "y", {"p50": m}, {"p50": 9}), {"y": 2030, "p50": 3}]}], "plan": two(2030, "year", {"milestone": "step one"}, {"milestone": "step two"})}  # noqa: E731
        self.assertEqual(re.findall("(?:sale|step) (?:one|two)", ar.build({**life, "events": two(2024, "t", {"label": "sale one"}, {"label": "sale two"}), "forward": plan(1.5)}, "")), ["sale one", "sale two"] * 2 + ["step one", "step two"])
        for part, wrong, inside, own in (("lanes", 5, None, plan(8)), *(("phases", [{"from": 1990, "to": 2000}], *where) for where in ((plan(1.5), None), (None, plan(1.5))))):  # the page comes to a path that is refused only later, so nothing is said of it. And only a plan asks for the name of a phase before the chart
            with mock.patch("builtins.print") as said, self.assertRaisesRegex(ar.BadInput, f'^"{part}" cannot be read as it stands'):
                ar.build({**life, "forward": inside, part: wrong}, "", own)
            said.assert_not_called()
        write_json(self.d / "far.json", plan(8)); write_json(self.d / "life.json", life); code, out, err = run("arc_forward.py", "--check", self.d / "far.json", "--series", self.d / "life.json"); self.assertEqual((code, [f["check"] for f in json.loads(out)["findings"]], err), (3, ["FORWARD_NOT_AT_TODAY"], ""))  # and the check, which draws the page too, says it once

    def test_a_sale_and_a_goal_within_a_year_stand_there(self):
        """A sale dated 2031.75 stood at 2031, and so did the end of the path to a goal in 2036.5: at 2036. And a figure that nobody gave was a 0: "to sell for 0"."""
        rev = {**{str(y): y - 2025 for y in range(2026, 2032)}, "2032": None}
        for case, x, payout, sale, times, told in (*((" ", blank, None, "be sold", "", ("", "", "a sample basis")) for blank in (" ", True)), ("base", 4, {"at_m": 20, "rows": [{"who": "Sample A", "m": " "}, {"who": "Sample B", "pct": 40, "m": 8}, {"who": " \u200b", "pct": "\u3164", "m": 3}]}, "sell for 20", " at 4 times revenue (the multiple is an assumption)", (", base 4x", "<li>4 times revenue</li>", "base price, 4 times revenue: a sample basis"))):
            drawings, html = self.company_plan({"when": "2024-05", "what": "sample seed", "m": 1}, payout=payout, goal={"year": 2036.5, "m": 9}, milestones={"paths": [{"case": case, "multiple": x, "exit_year": 2031.75, "revenue_m_by_year": rev}], "multiples": [{"case": "high", "x": 10}, {"x": x}, {"case": case, "x": x, "basis": "a sample basis"}]})
            for words in (f"revenue a year the company needs to {sale} in 2031.75{times}</span>", f">exit 2031.75 (6.75 yr){told[0]}<", f"<li>high price, 10 times revenue</li>{told[1]}<li>{told[2]}</li></ul>"):  # nothing stands for what is missing, no comma either
                self.assertIn(words, html)
        self.assertIn("</b> Sample A; Sample B 40% = 8; Not named = 3.", html); life, plan = (json.loads(f.read_text(encoding="utf-8")) for f in (self.d / "person.json", FP / "forward-plan.example.json"))
        for k, part in (("company_arc", "steps"), ("milestones", "paths"), ("milestones", "multiples"), ("payout", "rows")):  # beside a list that is left out, but for the multiples, nothing of its part is on the page, no price of a sale either
            built = lambda xs: ar.build(life, "", {**plan, k: {**{name: x for name, x in plan[k].items() if name != part}, **xs}})  # noqa: B023, E731
            (none, *same), (gone, *too) = ([built(xs) for xs in way] for way in (({part: []}, {part: [None, ""]}), ({}, {part: None}, {part: " "})))
            self.assertEqual((same, too, gone), ([none], [gone] * 2, none if part == "multiples" else ar.build(life, "", {name: x for name, x in plan.items() if name != k})), part)
            for wrong in ({"who": "Sample A", "pct": 60}, "Sample A 60%", 5, ["Sample A 60%"], [{}, ["Sample A", 60]], {}, 0, False, [0], [None, []]):  # beside such a name the page said "nobody is named yet"
                self.assertRaisesRegex(ValueError, f'^"{part}" in "{k}" must be a list of entries in braces; write it so, or leave it out$', built, {part: wrong})
        self.assertNotIn("37.625", ar.build(life, "", {**plan, "payout": {"at_m": 37.625, "open": "a sample question"}}))
        for price, sale in ((None, "be sold"), (" ", "be sold"), ("about 20", "be sold"), (20, "sell for 20")):  # who gets what stands there with a price, and only then
            page = ar.build(life, "", {**plan, "payout": {"at_m": price, "rows": [{"who": "Sample A", "pct": 60}]}})
            self.assertEqual((f"needs to {sale} in " in page, "at a sale of 20:</b> Sample A 60%.</p>" in page, "Sample A" in page), (True, *[price == 20] * 2))
        for k, words, price in itertools.product(("pct", "m"), ("1 2 3", "a fifth"), (20, None, " ", "about 20")):  # without a price it is not on the page, and passed
            self.assertRaisesRegex(ValueError, "^a share or a sum in who gets what at a sale is no figure", ar.build, life, "", {**plan, "payout": {"at_m": price, "rows": [{"who": "Sample A", k: words}]}})
        for at, words, drawing in [(at, words, drawing) for pid, at, words in (("company-forward", 2031.75, ">sale 20, 2031.75<"), ("forward", 2036.5, "")) for drawing in self.drawings(html)[pid]]:
            years = [(int(y), float(x)) for x, y in re.findall(r'<text x="([\d.]+)" y="[\d.]+" class="ax" font-size="[\d.]+" text-anchor="middle">(\d{4})<', drawing)]; (a, xa), (b, xb), x = years[0], years[-1], float(re.search(r'<polygon points="([\d.]+),[^"]*" class="goal"', drawing)[1])
            self.assertTrue(abs(x - xa - (at - a) * (xb - xa) / (b - a)) < 0.2 and words in drawing, (x, years))
            self.assertTrue(words or abs(float(re.search(r'<polyline points="[^"]* ([\d.]+),[\d.]+" class="fr"', drawing)[1]) - x) < 0.11)  # a person's path ends there

    def test_no_name_of_a_phase_lies_on_the_goals_mark(self):
        """One that just has room up to today ran into the mark of a goal four days later, at the foot of the plan's chart. It is left out there, and only there."""
        for phone, begin in itertools.product((False, True), (2009, 2016)):
            charts = [af.geometry([{"year": y, "net": 600, "low": 500, "high": 700} for y in range(1980, 2026)], [{"from": begin, "to": 2025, "label": "a" * n + "i" * k}], {"goal": {"year": 2025.01, "m": m}}, phone=phone, **(ar.PHONE if phone else {})) for m in (5, 600) for n in range(1, 45) for k in range(3)]
            foot, higher = (max(a["x"] + ar.width(a["t"], a["fs"]) - mark["x"] for chart in half for kind, mark in chart if kind == "diamond" for _, a in chart if a.get("t", "").strip("i").strip("a") == "" != a.get("t", "")) for half in (charts[:132], charts[132:]))
            self.assertTrue(-15 < foot <= -7 < higher, (foot, higher))  # where the longest name ends, beside the middle of the mark

    def test_every_path_is_drawn_from_todays_point(self):
        """One that starts later this year began to the right of today's point, and one with another first figure over or under it, beside words that say it starts there. Of one with a range alone after today's figure only the name was drawn, or its range passed by a midpoint that stands before it, and of 21 with one id the names ran over the top of a phone's drawing."""
        for start in (2025, 2025.75):
            points = [{"y": start, "p10": 690, "p50": 750, "p90": 800}, {"y": 2030, "p10": 700, "p50": 900, "p90": 900}]  # today's figure is 700, between 480 and 920
            write_json(self.d / "late.json", {"paths": [{"id": "course", "points": points}] * 21})
            for phone, drawing in self.both(self.page(self.long_life(), "--forward", self.d / "late.json")["forward"], start=start):
                past, path, band = ([tuple(map(float, p.split(","))) for p in re.search(f'points="([^"]*)" class="{cls}"', drawing)[1].split()] for cls in ("nl", "fc", "fca"))
                self.assertEqual((path[0], band[0], band[-1], len(path), len(band), path[1][0] > path[0][0], path[1][1] < path[0][1]), (*past[-1:] * 3, 3, 6, start > 2025, True))  # its own first figure stands at its own time
        (fw, notes, found), (_, none, _) = (af.forward({"paths": paths}, dict(year=2025, net=700, low=480, high=920)) for paths in (af.checked([{}, {"id": ["course"]}, {"id": {"Sample": "a word"}}, {"id": 5}], "/forward/paths") + [{"id": "course", "points": [{"y": 2025, "p10": 700, "p50": 700, "p90": 800}, {"y": 2027, "p10": 0, "p50": 750}, {"y": 2028, "p10": 0, "p50": 760}, points[1]]}] * 3 + [{"id": "course", "points": [{"y": 2025, "p50": 5}, points[1]]}, {"id": "building", "points": [{"y": 2025, "base": 700}, {"y": 2030, "base": 760, "high": 900}]}], [{"id": "required", "points": [{"y": 2025, "m": 700, "p10": 5}, {"y": 2030, "m": 900}]}, {"id": "course", "points": [{"y": 2025, "p10": "a sample", "p50": 700}, points[1]]}, {"id": "building", "points": [{"y": 2025, "base": 700, "low": None, "high": ""}, {"y": 2030, "low": 600, "high": 900}]}]))
        self.assertEqual((fw["paths"][0]["points"][:3], none, notes, [f["detail"][:23] for f in found]), ([{"y": 2025, "m": 700, "lo": 700, "hi": 800}, {"y": 2027, "m": 750}, {"y": 2028, "m": 760}], ["path course: a range is drawn only where both of its ends are numbers"], [f"path {words} not drawn (unknown id; use required, course or building)" for words in ("without an id",) * 3 + ("5",)] + ["path course: a range is drawn only where both of its ends are numbers"] + ["path course not drawn (there is one with this id already)"] * 2 + ["path building: a range is drawn only where both of its ends are numbers"], ["path course starts at 5"]))  # the range that the file gives for today stays. And of a list or an object in the place of an id no note says a word
        for pid, keys, point in (*(("course", ("p10", "p50", "p90"), row) for row in ((100, 900, 200), (100, 99.9, 200), (200, 100, None), (None, 100, 50), (10 ** 16 + 1, None, 10 ** 16))), *(("building", ("low", "base", "high"), row) for row in ((200, None, 100), (200, 100, None), (None, 100, 50), (600, af.Typed("700." + "0" * 20 + "1"), 700), (af.Typed("700." + "0" * 20 + "1"), 700, 800), (600, 700, af.Typed("699." + "9" * 20))))):  # also where one of the three is missing, and by the digits of the file: in the last row of the first path and the last three of the second a computer takes two for the same figure
            self.assertRaisesRegex(ValueError, f"^{' <= '.join(keys)} does not hold for 2030.5 on the path {pid}; correct it first$", af.forward, {"paths": [{"id": pid, "points": [{"y": 2025, keys[1]: 700}, {"y": 2030.5, **dict(zip(keys, point))}]}]}, dict(year=2025, net=700, low=480, high=920))
        for between, goal in itertools.product(([], [{"y": 2028, "p50": 650}]), ({}, {"goal": {"year": 2060, "m": 4000}}, {"goal": {"year": 2028, "m": 1500}}, {"goal": {"year": 2031, "m": 1000}})):
            write_json(self.d / "late.json", {"paths": [{"id": "course", "points": [{"y": 2025, "p50": 700}, *between, {"y": 2030, "p10": 800, "p90": 1200}]}], **goal})
            for phone, drawing in self.both(self.page(self.long_life(), "--forward", self.d / "late.json")["forward"], between=between, **goal):
                today, by, end, high, low, left, name = re.search(r'points="[^"]* (\S+)" class="nl".* points="\1 (\S+ )?([\d.]+),(\S+) [\d.]+,(\S+) \2?\1" class="fca".* x="(\S+)" y="(\S+)" class="pl fct', drawing).groups()
                self.assertEqual(f'points="{today} {(by or "").strip()}" class="fc"' in drawing, bool(between))  # the range opens from the midpoint before it
                marks, words = (re.findall(x, drawing) for x in (r'points="([\d.]+),[^"]*" class="goal"/>', r' x="([\d.]+)" y="[\d.]+" class="pl (?:g|fr)t'))
                self.assertEqual([round(float(b) - float(a), 1) for a, b in [(end, left), *itertools.product(marks, words)]], [12.0] * (1 + 2 * len(goal)))  # each at its own end, "Goal" and the name of the path to it too
                self.assertAlmostEqual(float(name), (float(high) + float(low)) / 2 + (4.32 if phone else 4.14), delta=17 if "2031" in str(goal) else 0.11)  # beside the middle of the range that it ends in, or a line above it where the goal's mark is
        for points, drawn in (([(2030, 1000), (2035, 100, 200)], [(1000, 1000), (None, 100)]), ([(2030, 60, 140), (2030, 100), (2030, 60, 140)], [(None, 60), (100, None), (None, 60)]), *(([(2027, 60, 140), (2029, 100), (2030, m), (2031, 60, 220)], [(None, 60), (100, low), (m, low and m), (None, 60)]) for m, low in ((59, 100), (60, None), (120, None), (200, None), (201, 100))), *(([(2030, low, high), (2035, 900)], [(m, low), (900, None)]) for low, high, m in ((100, 200, 150), (400, 499, 449.5), (400, 500, None), (500, 600, None), (501, 600, 550.5))), ([(2027, 100, 500), (2030, 100, 200), (2035, 900)], [(300, 100), (150, 100), (900, None)]), ([(2030.00009, 300), (2030.00001, 200), (2035, 100, 200)], [(200, 200), (300, 300), (None, 100)])):  # and two points within one hour, or two milestones, keep the order of their times
            path = {"id": "course", "points": [dict(zip(("y", "p50") if len(p) == 2 else ("y", "p10", "p90"), p)) for p in ((2025, 100), *points)]}; fw = af.forward(af.checked({"paths": [path], "plan": [{"year": 2030.00009}, {"year": 2030.00001}]}, "/forward"), dict(year=2025, net=100, low=90, high=110))[0]
            self.assertEqual(([(q["m"], q.get("lo")) for q in fw["paths"][0]["points"]], [af.own(p["year"]) for p in fw["plan"]]), ([(100, 100), *drawn], [2030.00001, 2030.00009]))  # nor does it pass one by between two ranges, nor the line a range between two midpoints, and where they hold what stands there they stay straight
        self.assertEqual([[q["m"] for p in af.forward({"paths": [{"id": "course", "points": [{"y": 2025, **dict(zip(("p10", "p90", "p50") if start[1:] else ("p50",), start))}, {"y": 2030, "p50": 1}]}]}, dict(year=2025, net=net, low=low, high=high))[0]["paths"] for q in p["points"]] for net, low, high, *start in ((0, 0, 0, 0.004), (0, 0, 0, 0.006), (0, 0, 0, af.Typed("0.0050000000000000001")), (0, 0, 0, 0, 0.01), (0, 0, 0, 0, af.Typed("0.0100000000000000001")), (1.4, 1.4, 1.4, 1.407), (1.4, 1.4, 1.4, af.Typed("1.40700000000000000001")), (1000, 1000, 1000, 996), (1000, 1000, 1000, 994), (-1000, -1000, -1000, -996), (100, 90, 110, 89.5), (100, 90, 110, 89.4), (100, 105, 110, 100), (100, 90, 95, 100), (0, 0, af.Typed("0.10000000000000000001"), af.Typed("0.10500000000000000001")), (1000, 1000, 1000, 1000, 1100, 1000))], [[0, 0.004, 1], [], [], [0, None, 1], [], [1.4, 1.407, 1], [], [1000, 996, 1], [], [-1000, -996, 1], [100, 89.5, 1], [], [100, 1], [100, 1], [0, 0.105, 1], [1000, 1]])  # one that starts a little beside today's range is led there too, by half a percent of today's figure at most, or 0.005 where that is more, to the last digit that the file has: a computer makes 0.005 of the third, and puts 1.407 beyond half a percent of 1.4
        self.assertEqual([([[q["y"] for q in p["points"]] for p in fw["paths"]], [f["detail"] for f in found]) for year in ("2024." + "9" * 17, "2025." + "9" * 17, "2024.9999") for fw, _, found in [af.forward(af.checked({"paths": [{"id": "course", "points": [{"y": af.Typed(year), "p50": 700}, {"y": 2030, "p50": 900}]}]}, "/forward"), dict(year=2025, net=700, low=480, high=920))]], [([[2025, 2030]], []), *(([], [f"path course starts in {year}, not at today's point (2025)"]) for year in (2026, 2024.99))])  # whether it starts today goes by the time as a computer reads it, 2025 and 2026 in the first two, and nothing of it stands before today
        write_json(self.d / "late.json", {"paths": [{"id": name, "points": [{"y": 2025, key: 700}, {"y": end, key: 5}]} for name, key, end in (("course", "p50", 2028), ("building", "base", 2032))], "goal": {"year": 2028, "m": 5}})
        for phone, drawing in self.both(self.page(self.long_life(), "--forward", self.d / "late.json")["forward"], ends="at one place"):  # near the foot of the chart and the margin, so on a phone one of the names finds its room in the margin only
            names, top = {word: float(y) for y, word in re.findall(r' y="([\d.]+)" class="pl [^>]*>([^<]*)<', drawing)}, re.search(r'points="[\d.]+,([\d.]+) [^"]*" class="goal"', drawing)[1]
            self.assertEqual((sorted(names), round(names["Goal"] - float(top) - 9)), (["Building", "Goal", "On course", "Required"], -17 * phone))  # and the word Goal stands at its mark, or a line higher where "Building" is in its way

    def test_markup_in_a_file_is_shown_and_not_run(self):
        """The dates of an era went onto the page as they stood in the file, and so did a colour, a month, an age and five other values. A colour of two words was two classes, and "1 narrow" hid its bar on a wide screen. One of "pi" made the class of a panel."""
        def places(x, at=()):
            inside = x.items() if isinstance(x, dict) else enumerate(x[:1]) if isinstance(x, list) else None; return [at] if inside is None else [p for k, y in inside for p in places(y, (*at, k))]
        more, lost = {"skipped_rows": [{"row": 3, "why": "sample"}], "change": {"today_net": [1, 2], "confidence": ["low", "low"], "gaps": [{"a": 1}, {"b": 2}]}}, []
        for name in ("person", "company"):
            doc = dict(json.loads((self.d / f"{name}.json").read_text(encoding="utf-8")), **more)
            for at in places(doc):
                *_, part = itertools.accumulate(at[:-1], lambda x, k: x[k], initial=(bad := copy.deepcopy(doc)))
                shown = isinstance(part[at[-1]], str) and not re.fullmatch(r"kind|as_of|lines\.0\.key|series\.0\.lines\.\w+\.grade", path := ".".join(map(str, at)))  # words of the person's own
                for part[at[-1]], sign in (("\"'><b/id=live>", "<b/id=live"), (f"{part[at[-1]]} narrow", 'class="(?!narrow")[^"]*narrow'), ("pi", '<(i|rect)[^>]*class="kpi')):
                    with contextlib.suppress(*() if shown else (ar.BadInput, ValueError, TypeError, KeyError)):  # text where a figure, a year or a set word belongs: main() stops with exit code 2
                        page = ar.build(bad, ""); self.assertEqual((re.search(sign, page), escape(bad["title"], quote=True) in page), (None, True), at)  # the title is on it as it was written
                        lost += [path] * (shown and "id=live" in sign and escape(part[at[-1]], quote=True) not in page)
        self.assertEqual([path for path in lost if not re.match(r"(lanes|dots|ahead)\.0\.(key|lane)|currency|script|inputs_sha256|lines\.0\.liquid_basis|gaps\.0\.(line|question)|confidence\.(?!today\.reason|history)|spending\.(?!currency|by_category)|checks\.0\.detail|funding\.0\.(basis|source)|burn_summary", path)], [])  # and so are they all, but for those that the page has no place for
        page = ar.build(json.loads((self.d / "person.json").read_text(encoding="utf-8")), "")  # the five colours and the three grades each have their look, and nothing else in their place has one
        self.assertEqual([set(re.findall(f"{at}(\\w+)", page)) for at in ('rx="2" class="k(?!. lb)', '<i class="k', 'class="k(?=. lb)', "sure sure-")] + [ar.styled(x, "12345") for x in (" 2 pi", "pi 2", 12, 1.0, None, "")], [set("12345")] * 3 + [{"medium"}, "2", 0, 0, 0, 0, 0])

    def test_a_step_with_no_certain_date_is_refused_in_words(self):
        """20240512 and "Dec 2024" stood in the middle of their year and 2024-13 in January 2025, so an older round could pass for today's."""
        plan = {"company_arc": {"steps": [{"when": "2024-08", "what": "sample round A", "m": 4, "type": "value"}, {"what": "sample round B", "m": 9, "type": "value"}]}}
        for wrong, m in itertools.product(("20240512", 2024_05_12, 17 * 10 ** 8, 17 * 10 ** 8 + 0.5, "2024-13", "2024-02-30", "2024-5", "0000-05", "Dec 2024", "05/2024", "2024.05", "2020-2022", 1e20, 0.5, -3, af.Typed("0." + "9" * 20)), (None, 9)):
            plan["company_arc"]["steps"][1].update(when=wrong, m=m)
            with self.subTest(wrong=wrong, m=m), self.assertRaisesRegex(ValueError, re.escape("has no certain place on the chart" + f': "{af.written(wrong)}"' * (wrong not in ("Dec 2024", 1e20)) + "; write it like")):
                af.company(plan)
        for when, t in (("2024-05-12", 2024 + 4 / 12 + 11 / 372), ("2023-02-15", 2023.125), ("2024-02-29", 2024 + 1 / 12 + 28 / 348), ("2024-06-30", 2024.5 - 1 / 360), ("2024-05", 2024 + 4 / 12), (" 2024 ", 2024.5), (2024, 2024.5), (2024.0, 2024.5), (2024.4, 2024.4), (999.5, 999.5), (999, 999.5)):
            plan["company_arc"]["steps"][1]["when"] = when; self.assertAlmostEqual(next(s["t"] for s in af.company(plan)[0]["company_arc"]["value"] if s["m"] == 9), t, msg=when)
        for when, t, day in (("2024." + "0" * 13 + "1", 2024, "2024-03"), ("2023." + "9" * 17, 2024, "2024-01-01"), ("2024.0", 2024.5, "2024-03"), ("1.0", 1.5, "2024-03"), ("2024.08" + "3" * 11 + "0", float("2024.08" + "3" * 11), "2024-02-01"), ("2024.08" + "3" * 40, 2024 + 1 / 12, "2024-02"), ("2023.125", 2023.125, "2023-02-16"), ("2024.125", 2024.125, "2024-02-15")):  # to the last digit of the file: a computer makes a whole year of 2024 and a hair, and in the middle of it a price of January passed for a later one than March's. In the next one February begins a hair later. And the middle of that month lies before its 16th, but in a leap year after its 15th
            company = af.company({"company_arc": {"steps": [{"when": day, "what": "sample round A", "m": 4, "type": "value"}, {"when": af.Typed(when), "what": "sample round B", "m": 9, "type": "value"}]}})[0]
            self.assertEqual([[float(s["t"]) for s in company["company_arc"]["value"] if s["m"] == 9], company["company_arc"]["value"][-1]["m"]], [[t], 9 if when in ("2024.0", "2024.125") else 4], when)
            self.assertRegex(af.company_table_html(company, 2026), "<li>worth [49] today: sample round " + ("B" if when in ("2024.0", "2024.125") else "A") + "</li></ul>", when)
        for written, t in (("9999." + "9" * 17, 9999.9999), ("2024." + "0" * 13 + "1", 2024), ("2024.41666", 2024.4166)):  # every other time is cut after four digits when it is read, so a goal a hair after today's year is none, and the last day of 9999 lies in 9999
            self.assertEqual(repr(af.checked({"goal": {"year": af.Typed(written)}}, "/forward")["goal"]["year"]), repr(t))

    def test_one_life_has_one_page_however_its_file_is_written(self):
        """2010.0 as the first year stopped the plan's chart, "2024" left the goal out, a program that calls build() itself got 2024.09 of 2024.1, and a line named "year", a note named "from", "/mid" or "forward/goal", one with false in it for a "net", one beside a revenue with 1e22 in it, a slip in a plan that another one replaces, or a note of many levels, stopped the page. A multiple stood there with every digit of the file, and a gap of 0.004 between two papers as +0.00."""
        def spelt(x, how, key=""):
            return {k: spelt(v, how, k) for k, v in x.items()} if isinstance(x, dict) else [spelt(v, how, key) for v in x] if isinstance(x, list) else how(x) if key in ("year", "t", "y", "from", "to", "exit_year", "when") and x == int(x) else x
        docs, pages = [json.loads(f.read_text(encoding="utf-8")) for f in (self.d / "person.json", FP / "forward-plan.example.json")], []
        docs[1]["company_arc"]["steps"], docs[0]["dots"][0]["t"], docs[0]["lanes"][0]["bars"][-1]["from"], docs[1]["milestones"]["paths"][0]["exit_year"], docs[1]["paths"][0]["points"][1]["p50"], docs[1]["milestones"]["paths"][0]["multiple"], docs[1]["milestones"]["multiples"][2]["x"], docs[0]["conflicts"] = [dict(s, when=int(s["when"][:4])) for s in docs[1]["company_arc"]["steps"]], 2024.1, 2019.4, 2033.4, None, 4.5, 10.5, [{"year": 2020, "line": "cash", "difference": x, **{which: {"mid": 1.5, "grade": "inferred", "basis": "record", "source": "a sample paper"} for which in ("kept", "other")}} for x in (0.004, -0.004)]; odd = dict(json.loads(json.dumps(docs[0]).replace('"cash"', '"year"').replace('"grade"', own := '"note": {"net": false, "m": true, "mid": NaN, "low": 1e22, "series": {"net": true, "age": -1e400}}, "network": NaN, "memory": true, "/mid": false, "/m": NaN, "a/net": 1e22, "grade"')), forward={"goal": {"year": 20245, "m": 3}}, birth={k: float(x) for k, x in docs[0]["birth"].items()}, notes={"from": "a sample paper", "t": 17 * 10 ** 8, "deep": json.loads("[" * (n := 800 if sys.version_info < (3, 12) else 2000) + "]" * n)}, **{"lanes/bars": {"from": "a sample note"}, "forward/goal": {"year": "a sample note"}}); noted = {**json.loads(json.dumps(docs[1]).replace('"grade"', own)), "paths/points": {"y": "a sample note", "deep": json.loads('{"a": ' * n + "1" + "}" * n)}}
        noted["milestones"]["paths"][0]["revenue_m_by_year"].update({"from": "a sample estimate", "note": 1e22, "of 2031": float("nan"), "/2031": True}); noted["milestones"]["year"], noted["paths"][0]["to"], noted["paths"][0]["points"][1]["p50"] = *["a sample estimate"] * 2, True
        for life, plan in (docs, spelt(docs, float), spelt(docs, str), (odd, noted)):
            write_json(self.d / "spelt.json", plan); self.page(life, "--forward", self.d / "spelt.json"); pages.append((self.d / "one.html").read_text(encoding="utf-8"))
            self.assertEqual(run("arc_forward.py", "--check", self.d / "spelt.json", "--series", self.d / "one.json")[0], 0)
        longer = lambda x: json.loads(re.sub(r'": -?\d+\.\d+', lambda m: m[0] + ("0" * 17 + "1") * (float(m[0][3:]) != 0), json.dumps(x)), parse_float=af.Typed)  # noqa: E731  4.5 with seventeen noughts and a 1 behind it, which a computer shows as 4.5. A 0.0 with them is a sum, and gets a bar
        self.assertEqual({*pages, *(ar.build(how(docs[0]), (LA / "tokens-neutral.css").read_text(encoding="utf-8"), how(docs[1])) for how in (dict, longer))}, {pages[0]})
        self.assertEqual(([words in pages[0] for words in ("2024.1: ", ": 2019.4 to ", "exit 2033.4 ", ">+0.004<", ">-0.004<")], af.checked({"eras": [{"from": " ", "to": "today"}], "skipped_rows": " ", "series": {"aged": True}}), af.checked(whole := {"payout": {"open": [{"a sample": True}, " ", 0], "rows": [{"who": {"a sample": [None, ""]}}]}}, "/forward"), af.checked({"plan": " ", "levers": {}, "paths": [{"points": False}, None, {}, [0], 7]}, "/forward"), af.checked({"plan": (step := {"year": 2030}), "levers": {"name": "a sample"}, "paths": [{"points": {"y": 2030}}]}, "/forward")), ([True] * 5, {"eras": [{"from": "", "to": "today"}], "skipped_rows": "", "series": {"aged": True}}, whole, {"plan": [], "levers": [], "paths": [{"points": []}, {}, {}]}, {"plan": [step], "levers": [...], "paths": [{"points": [{"y": 2030}]}]}))

    def test_a_plan_file_without_a_plan_is_refused(self):
        """Of a file that holds null the page took the plan that stands in the life's own file, and of an empty one it had no plan and did not say so."""
        write_json(self.d / "both.json", dict(self.long_life(), forward={"goal": {"year": 2034, "m": 3}}))
        alone = {"at_m": 20, "rows": [{"who": "Sample A", "pct": 60, "m": 12}], "open": "a sample question"}; empty = [{}, {"note": "a sample"}, {"goal": None, "paths": [], "payout": {"at_m": 20, "rows": []}}, {"goal": {"words": "a sample goal"}}, {"levers": [{"name": "a sample"}]}, {"levers": {"name": "a sample"}}, {"paths": {"id": "course", "points": [{"y": 2025, "p50": 700}, {"y": 2030, "p50": 900}]}}, *(dict(arc, payout=alone) for arc in ({}, {"company_arc": {"steps": []}}, {"company_arc": {"steps": [{"when": "2024-05", "what": "sample seed"}], "label": "a sample", "grade": "open"}, "milestones": {"paths": [], "grade": "open", "multiples": [{"case": "base", "x": 4, "basis": "a sample"}]}})), {"company_arc": {"steps": []}}, {"plan": [{"year": 2030, "net": 4}]}, {"paths": [{"id": "course", "points": []}], "milestones": {"paths": []}}]; both = (("arc_render.py", self.d / "both.json", self.d / "own.html", "--forward", self.d / "own.json"), ("arc_forward.py", "--check", self.d / "own.json", "--series", self.d / "both.json"))  # who gets what at a sale stays in the file where no sum of the company stands beside it
        for none in [None, [], "", 0, "a sample plan"] + empty:
            write_json(self.d / "own.json", none)
            for args in both:
                self.refused("the forward file " + ("has nothing to draw: no path in a list" if isinstance(none, dict) else "is not a JSON object"), *args)
        self.assertFalse((self.d / "own.html").exists()); write_json(self.d / "both.json", dict(self.long_life(), series=[{k: row[k] for k in ("year", "lines")} for row in self.long_life()["series"]]))  # no totals: the page adds up the lines, and the check stopped
        path = lambda *starts: {"paths": [{"id": "course", "points": [{"y": start, "p50": 700}, {"y": 2030, "p50": 900}]} for start in starts]}  # noqa: E731
        for one, code in (({"goal": {"year": 2034, "m": 3}, "payout": alone}, 0), *((dict(arc, payout=alone), 0) for arc in (*({"company_arc": {"steps": [{"when": "2024-05", "m": 1, "type": kind}]}} for kind in ("money", "value")), {"milestones": {"paths": [{"case": "base", "exit_year": 2031, "revenue_m_by_year": {"2030": 3}}]}})), *((dict(more, company_arc={"steps": [{"when": "2024-05", "m": 1}]}, plan=steps), 0) for steps in ([], 0, [None], [{}], [{"target_m": 3}], "a sample plan", [{"grade": []}], [{"2030": 4}], 7) for more in ({}, {"goal": {"words": "a sample goal"}, "levers": [{"name": "a sample"}]}, {"levers": [{"name": "a sample"}]})), *((dict(arc, **{part: wrong}), 0) for arc in ({"company_arc": {"steps": [{"when": "2024-05", "m": 1}]}},) for part, wrong in (("paths", 7), ("levers", 7), ("paths", [{"id": ["course"], "points": 7}]), ("paths", [{"id": "course", "points": True}]))), (path(2025), 0), *((dict(more, paths=path(start)["paths"][0], levers={"name": "a sample"}), 0) for more in ({"company_arc": {"steps": [{"when": "2024-05", "m": 1}]}}, {"goal": {"year": 2034, "m": 3}}) for start in (2025, 2026)), *((dict(one, plan=wrong), code) for one in (path(2025), {"goal": {"year": 2034, "m": 3}}) for wrong, code in ((0, 0), ([None], 0), ([{}], 0), ([0, True, " ", []], 0), (7, 2), ([7], 2), ([{"year": 2030, "milestone": "First sale"}, {"2031": "a sample"}], 2), *((step, code) for mile, code in (({"2030": "First sale"}, 2), ({"2030": 4, "2032": 8}, 2), ({" ": None}, 2), ({"year": None, "milestone": True, "name": "First sale"}, 2), *(({name: "First sale", "needs": "a buyer", "grade": "confirmed"}, 2) for name in ("999", "March2030", "2030 to 2032", "next spring")), ({"milestone": "First sale", "grade": "open", "2030 to 2032": 4}, 0), ({"year": 2030, "net": 4}, 0)) for step in (mile, [mile])))), (path(2026), 3), (path(2025, 2026), 3), (path(2026, 2025), 3), *((dict(path(start), plan=wrong), code) for start, code in ((2025, 2), (2026, 3)) for wrong in ("a sample plan", [{"grade": []}], 7))):
            write_json(self.d / "own.json", one)  # one thing to draw is enough, and where it is the company's, who gets what at a sale stands beside it. A path that does not begin today is refused as such, also where the milestones cannot be read, and an object in the place of one is judged alike with the brackets of a list and without
            self.assertEqual([(got, '"check": ' in said, ('"confidence": null' in said) != (" was not worked out" in said), "a milestone of the plan cannot be read; write each as an object, like {" in err) for got, said, err in (run(*args) for args in both)], [(code, code == 3, False, code == 2)] * 2)  # both name what they refuse, and the check says why it gives no rating
            page, drawn = "" if code else (self.d / "own.html").read_text(encoding="utf-8"), not code and ("year" in (one.get("goal") or {}) or one.get("paths") == path(2025)["paths"])
            self.assertEqual([said in page for said in ("ow sure the plan is: ", "could not be drawn. A goal needs", "a sample goal", "Levers</", "Sample A", "a sample question")], [drawn, not code and not drawn and ("goal" in one or "paths" in one), False, False, *[not code and "payout" in one and not drawn] * 2])  # the page has none of the words of a plan of which nothing is drawn, and says so only of a goal or a path
        write_json(self.d / "own.json", own := {"goal": {"year": 2034, "m": 3}, "paths": {"id": "a sample id", "label": "a sample label"}, "levers": {"name": "a sample lever", "basis": "a sample basis"}}); self.assertEqual((re.findall("a sample (?:id|label|lever|basis)", page := ar.build(self.long_life(), "", own)), [page.count(f"&quot;{k}&quot; is no list") for k in ("levers", "paths")], json.loads(run(*both[1])[1])["notes"]), ([], [1, 1], [f'"{k}" is no list, so nothing in it is shown; put square brackets around it' for k in ("paths", "levers")])); self.assertEqual([["levers" in note for note in af.forward(af.checked({"paths": paths, "levers": {"name": "a sample"}, **goal}, "/forward"), dict(year=2025, net=700, low=480, high=920))[1]] for paths, goal in (([{"id": "a sample id"}], {}), ([{"id": "a sample id"}, *path(2025)["paths"]], {}), ([{"id": "required"}], {"goal": {"year": 2034, "m": 3}}))], [[False], [False, True], [False, True]]); odd = [7, [7], *([{k: v for k, v in {"document": "a sample paper", "tier": 0, "year": 2025, "what": "a sample", "handover": "say it", "changes": "today", "effect": "today"}.items() if k != gone}] for gone in ("what", "handover", "changes"))]
        self.assertEqual([[(got, '"check": ' in said, "for the gaps of the history cannot be read" in said, "milestone" in err) for got, said, err in (run(*args) for args in both)] for gaps, more in (*((gaps, {}) for gaps in odd), ([{"year": 0}], {}), ([], {"plan": [{"year": 0}]}), *(([], {"company_arc": {"steps": steps}}) for steps in ("a sample", [{"when": "2024-13", "m": 1}], [{"when": "2024-05", "m": 0}])), ([], {"milestones": {"paths": [{"case": "a sample", "exit_year": 2031, "revenue_m_by_year": {"2024.5": 3}}]}}), ([], {"payout": {"at_m": 20, "rows": [{"who": "Sample A", "pct": "a sample"}]}})) for start in (2025, 2026) for _ in [(write_json(self.d / "own.json", {**path(start), **more}), write_json(self.d / "both.json", dict(self.long_life(), gaps=gaps)))]], [[(2, False, False, False)] * 2, [(3, True, False, False), (3, True, True, False)]] * len(odd) + [[(2, False, False, False)] * 2] * 14)  # with a path that begins today such gaps stop both, in words of Python's own that blame no milestone. A refused path is told by both: the page leaves before it comes to the gaps, and the check stopped at them. A time or a sum that is refused comes before it, the company's too
        for k, said in (*((k, f"input is missing {k}") for k in ("kind", "title", "unit", "as_of", "lines", "series")), ("", "the forward file is not a JSON object")):  # the check stops at what a history lacks in the page's words, and before what is wrong with the plan, but for one that is no object
            write_json(self.d / "own.json", {"paths": [], "plan": [{"grade": []}]} if k else None); write_json(self.d / "both.json", {name: value for name, value in self.long_life().items() if k and name != k}); self.assertEqual([json.loads(run(*args)[2])["error"].split(": ")[-1] for args in both], [said] * 2)
        bare, told = ar.build(self.long_life(), ""), re.compile('<a class="tab" href="#forward">The way forward</a>|<section class="panel" id="forward">.{120,200}<div class="panel-body"><p class=.foot.>The goal or a path of this plan could not be drawn[.] A goal needs a year and a sum in figures, and a path needs the id required, course or building, two points with figures and a place in the list "paths"[.]</p></div></section>')
        for none in empty:  # in the life's own file they stop nothing, and the page is the one without a plan, but that it says of a goal or a path that it could not be drawn
            self.assertEqual(told.subn("", ar.build(dict(self.long_life(), forward=none), "")), (bare, 2 * bool(none.get("goal") or none.get("paths"))))
        self.assertEqual(*([ar.build(self.long_life(), "", {"goal": {"year": 2034, "m": 3}, "plan": written(step)}) for step in ({"milestone": "First sale"}, {"year": None, "milestone": None, "grade": "open"}, {"needs": "a buyer"}, {"target_m": 3}, {"settles": "a sale"}, {"year": 2030, "2031": 4}, *({"milestone": "First sale", name: "a sample"} for name in ("FY2027 HQ", "2030", "a note")))] for written in (dict, lambda step: [step]))); self.assertEqual(*(ar.build(dict(life := self.long_life(), sources=word, next_ten=dict.fromkeys(("carry", "change", "stop"), word), today_mix={"mixed": True, "liquid": 1, "illiquid": 1, **dict.fromkeys(("liquid_lines", "illiquid_lines", "guessed"), word)}, series=life["series"][:-1] + [dict(life["series"][-1], net=None, partial={"net": 1, "without": word})]), "") for word in ("a sample line", ["a sample line"]))); self.assertEqual(af.moment(-.0001), "0"); self.assertEqual([re.findall("[^<>]+(?=: First sale is open[.])", ar.build(self.long_life(), "", {"goal": {"year": 2034, "m": 3}, "plan": [{**year, "milestone": "First sale", "grade": "open"}]})) for year in ({}, {"year": None}, {"year": 2030})], [["a year"], ["a year"], ["2030"]])  # one milestone needs no brackets, with a year or without, nor where the name of a field of its own has a year in it, and one text in the place of words none. A year that is null is none on the page too
        write_json(self.d / "own.json", {"goal": {"year": 2034, "m": 3}, "paths": [{"id": "required"}]}); self.assertEqual([">today: " in drawing for _, drawing in self.both(self.page(self.long_life(), "--forward", self.d / "own.json")["forward"])], [True] * 2)  # a goal alone has room for its name too
        drawings, html = self.company_plan({"when": "2024-05", "m": 1}, goal={"words": "a sample goal"}, plan=[{"year": 2030, "milestone": "a sample step"}], payout={"at_m": 20, "rows": [], "open": ["a sample question", {"How many shares remain?": 0, "Who signs?": None}]})  # beside a company that has a drawing too
        self.assertTrue(len(drawings) == 2 and "could not be drawn" in html and not re.search("a sample (goal|step)", html) and "a sample question" not in self.company_plan({"when": "2024-05", "m": 1}, payout={"at_m": 20, "open": "a sample question"})[1] and "</b> nobody is named yet. Open: ['a sample question', {'How many shares remain?': 0, 'Who signs?': None}].</p>" in html.replace("&#x27;", "'"))

    def test_the_last_days_of_a_year_are_not_shown_in_the_next(self):
        """2024.999 was shown with six figures, which makes 2025 of it, so a job began a year late."""
        d, late = self.long_life(), {"from": 2023.999, "to": 2024.999, "label": "sample stretch"}
        d.update(skipped_rows=[{"row": 2, "type": "balance", "line": "cash", "year": 10 ** 30, "why": "a sample year that cannot be"}], phases=[late], dots=[{"t": 2020.999, "label": "sample day", "lane": "place"}], ahead=[{"t": 2030.999, "label": "sample plan", "lane": "place"}])  # the row set aside is only listed, so it stops nothing
        d["lanes"][0]["bars"] = [late]; write_json(self.d / "late.json", {"goal": {"year": 2034.999, "m": 5000, "words": "a sample goal"}}); self.page(d, "--forward", self.d / "late.json")
        html, said = (self.d / "one.html").read_text(encoding="utf-8"), ("sample stretch: 2023.99 to 2024.99", "<b>Places</b> 2023.99 to 2024.99: sample stretch", "2020.99: sample day", "ahead, 2030.99: sample plan", "2030.99, ahead: sample plan", "(5000 by 2034.99)", "row 2: a sample year that cannot be"); self.assertEqual([words for words in said if words not in html], [])

    def test_figures_on_the_plans_company_chart_stand_apart(self):
        """Money put in close together, and two paths side by side, used to write their figures on each other. The list under them gave the day of each payment and every digit of the sum, which the drawing and its tips never showed."""
        money, paths = [{"when": f"{2015 + i // 2}-{3 + i % 2 * 6:02d}-17", "what": f"sample step {i + 1}", "m": (0.1, 0.15 + 4e-10, 0.2)[i % 3]} for i in range(9)], [{"case": "base", "multiple": 4, "exit_year": end, "revenue_m_by_year": {str(y): round(0.21 * grow ** (y - 2026), 2) for y in range(2026, end + 1)}} for end, grow in ((2034, 1.52), (2037, 1.4))]
        drawings, html = self.company_plan(*money, {"when": "2025-11", "what": "today, a sample price", "m": 0.2, "type": "value"}, payout={"at_m": 20, "rows": []}, milestones={"paths": paths})
        for phone, drawing in self.both(drawings):
            self.assertLessEqual({"worth 0.2 today", "sale 20, 2034", "sale 20, 2037"}, {w[3] for w in self.words(drawing, phone)})
            self.assertEqual(re.findall("<title>(sample step .)</title>", drawing), [s["what"] for s in money])
        self.assertIn("".join(f"<li>{s['m']:g} in: {s['what']}</li>" for s in money) + "<li>worth 0.2 today: today, a sample price</li></ul>", html)  # a figure with no room on the drawing is still on the page
        self.assertFalse(any(words in html for words in (str(money[1]["m"]), *(s["when"] for s in money))))

    def company_plan(self, *steps, **more):
        """The two drawings of a company with these steps in a person's plan, and the page they stand on."""
        write_json(self.d / "steps.json", dict(more, company_arc={"steps": list(steps)})); charts = self.page(json.loads((self.d / "person.json").read_text(encoding="utf-8")), "--forward", self.d / "steps.json"); return charts.get("company-forward", ()), (self.d / "one.html").read_text(encoding="utf-8")  # none where no figure has a place on it

    def test_the_ring_and_the_list_take_the_same_price_for_todays(self):
        """Two rounds in one month stood on one spot: the ring took the first for today's price, and the list the second. An older price is not on the page."""
        for first, second, last in (("2024-03-20", "2024-03-04", 4), ("2024-03-04", "2024-03-20", 9), ("2024-03-04", "2024-03-04", 9), ("2024-03", "2024-03", 9)):
            drawings, html = self.company_plan({"when": first, "what": "sample round A", "m": 4, "type": "value"}, {"when": second, "what": "sample round B", "m": 9, "type": "value"})
            self.assertEqual([*(re.findall(r">worth (\d+) today<", drawing) for drawing in drawings), re.findall(r"<li>worth (\d+) today: ", html), "sample round " + ("B" if last == 4 else "A") in html], [[str(last)]] * 3 + [False], (first, second))

    def test_the_scale_of_the_company_chart_fits_any_sum(self):
        """Over 1,000 the company's own figures were its scale, and two that are close lay on each other. An older price and a sale that no path leads to, which are not drawn, were on it too."""
        old = {"when": "2015-05", "m": 3e-9, "type": "value"}
        for low, high, scale in ((0.2, 30, "0.2 0.5 1 2 5 10 20"), (100000, 100001, "100000"), (3.1, 3.1, "3.1"), (0.004, 0.005, "0.005"), (2500, 60000, "2000 5000 10000 20000 50000"), (1e-7, 1e7, None), (1e-15, 1e21, None)):
            drawings, _ = self.company_plan(old, {"when": "2022-05", "what": "sample seed", "m": low}, {"when": "2025-11", "what": "sample round", "m": high, "type": "value"}, payout={"at_m": 3e-12, "rows": []})
            for phone, drawing in self.both(drawings, low=low, high=high):
                marks = re.findall(r'<text [^>]*class="ax"[^>]*text-anchor="end">([^<]*)</text>', drawing); self.assertTrue(marks == (scale.split() if scale else marks) and 1 <= len(marks) <= 25 and ">2015<" not in drawing, marks)
        for end, sale, share in ((9999, None, 0.4), (2029, 20, 0.2), (2029, 1e-15, 0.2)):  # nor are years without revenue drawn, or the year of a sale that has no sum: they left two dots on one spot
            plan = {"paths": [{"case": "base", "multiple": 4, "exit_year": end, "revenue_m_by_year": {"1000": 0, "2026": 1, "2027": 2, "9000": 0}}] * 2}  # the second sale was named below the drawing
            for phone, drawing in self.both(self.company_plan(payout={"at_m": sale, "rows": []}, milestones=plan)[0], end=end, sale=sale):
                first, second = map(float, re.findall(r'<circle cx="([\d.]+)"[^>]* class="fcd"', drawing))
                self.assertTrue(share < (second - first) / (352 if phone else 960) < 2 * share, (first, second))
        self.assertEqual([[af.Words([], 40, 40).put("n", 12, "ax", (*spot, "start")) for spot in pair] for pair in (((9, 10), (9, 11)), ((9, 38), (9, 37)), ((-1, 20), (0, 20)), ((32, 20), (31, 20)))], [[False, True]] * 4)  # over the top, the foot, the left or the right edge a word is left out

    def test_a_step_of_nothing_or_less_is_refused_in_words(self):
        """Money paid back has no place on a scale of times ten, and the page stopped with "math domain error". Nor has less than any sum of money: the smallest numbers there are left the scale without a height."""
        for none in ("0", "-0.5", "5e-324", "1e-323", "1e-16", "9." + "9" * 16 + "e-16"):  # a computer makes the least sum itself of the last
            sale = '{"payout": {"at_m": %s, "rows": []}, "milestones": {"paths": [{"exit_year": 2030, "revenue_m_by_year": {"2027": 1}}]}}'  # its mark was missing without a word
            for what, plan in [("a step", '{"company_arc": {"steps": [{"when": "2022-05", "m": 1}, {"when": "2024-05", "m": %s' + kind + "}]}}") for kind in ("", ', "type": "value"')] + [("the sale", sale)]:
                (self.d / "steps.json").write_text(plan % none, encoding="utf-8")
                for args in (("arc_render.py", self.d / "person.json", self.d / "steps.html", "--forward", self.d / "steps.json"), ("arc_forward.py", "--check", self.d / "steps.json", "--series", self.d / "person.json")):
                    self.refused(f"{what} of the company is {none}, and", *args)
        plans = self.company_plan({"when": "2022-05", "m": 0, "type": "value"}, {"when": "2024-05", "m": 4, "type": "value"}, payout={"at_m": 0, "rows": []}), self.company_plan(milestones={"paths": [{"case": "base", "multiple": 4, "exit_year": 2030, "revenue_m_by_year": {"2027": 0, "2028": 0}}]})
        self.assertEqual([len(drawings) for drawings, *_ in plans], [2, 0])  # an older price is not on the page, whatever it is, and years without any revenue have the table and no empty drawing
        self.assertTrue(all('class="k5d"' in drawing for _, drawing in self.both(self.company_plan({"when": "2022-05", "what": "sample cent", "m": 1e-14})[0])))  # a cent, in trillions

    def test_a_figure_no_money_reaches_is_refused_in_words(self):
        """Between -1e308 and 1e308 there is no scale, and the page stopped with an error of Python's own."""
        life, plan, huge, page = self.d / "person.json", FP / "forward-plan.example.json", self.d / "huge.json", self.d / "huge.html"; past, burn, goal, path = (json.loads(f.read_text(encoding="utf-8")) for f in (life, self.d / "company.json", plan, plan))
        past["series"][0]["net"], burn["monthly"][0]["burn"], goal["goal"]["m"] = -1e308, 1e308, 10 ** 400; path["paths"][0]["points"][-1].update(p10=-1e308, p90=1e308)
        own, planned = [("arc_render.py", huge, page)], [("arc_render.py", life, page, "--forward", huge), ("arc_forward.py", "--check", huge, "--series", life)]; named, *sums = ({"series": [{"year": year, **row} for year in (2024, 2025)]} for row in ({"net": 1, "lines": {"skipped_rows": {"mid": 1e308}}}, *({**ends, "lines": {line["key"]: {"mid": 1, "grade": "inferred", **(one if n < some else {})} for n, line in enumerate(past["lines"])}} for one, some, ends in (({"mid": 6e20}, 2, {"low": 0, "high": 1}), ({"low": -6e20}, 2, {}), ({"high": 6e20}, 2, {}), ({"mid": af.MOST}, 1, {})))))  # a line of money may have any name, and of lines within reach the sum can lie beyond it: a path to a goal went without a true word
        for case, doc, runs in (("a year", past, own), ("a line", {**past, **named}, own), *(("a sum of lines", {**past, **two}, [*own, ("arc_forward.py", "--check", plan, "--series", huge)]) for two in sums), ("a month", burn, own), ("the goal", goal, planned), ("a path", path, planned)):
            write_json(huge, doc)
            for args in runs:
                self.refused("is larger than any sum of money", *args)
        goal["goal"]["m"], past["series"][0]["net"], most = 1234.5678, 1234.5678, ("1" + "0" * 21 + ".01", "larger than any sum of money")  # a cent more than the most there is, in the plan or in the history: a computer makes the most itself of it
        for doc, args, (figure, why) in ((doc, args, one) for one in (most, ("NaN", "no number"), ("true", "no number"), *((tiny, "so small that a computer makes 0 of it") for tiny in ("1e-324", "-0.02e-" + "9" * 20))) for doc, args in ((goal, planned[1]), (past, ("arc_forward.py", "--check", plan, "--series", huge)), (past, own[0]))):
            huge.write_text(json.dumps(doc).replace("1234.5678", figure), encoding="utf-8"); self.refused(f"the figure {figure.lower()} is {why}", *args)
        self.assertFalse(page.exists()); past["series"][0].update(net=-af.MOST, low=-af.MOST, high=1, lines=sums[0]["series"][0]["lines"])  # the most there is still has a chart, and so has a year whose own sums are within reach
        self.stands_whole_and_apart(self.page(past)["arc"][0], False)
        added = lambda *lines, **more: ar.year_series(af.checked({"as_of": "2025-12", "series": [{"year": year, **more, "lines": {str(n): {**dict(zip(("mid", "low", "high"), map(af.Typed, x.split()))), "grade": "inferred"} for n, x in enumerate(lines)}} for year in (2024, 2025)]}))[0]  # noqa: E731
        self.assertEqual([[added(*lines)[k] for k in ("net", "low", "high")] for lines in (("8.68287e20", "9.09747e20", "-7.78034e20"), ("0.1", "0.2"), ("0e-" + "9" * 20, "-0.0", "3"), ("1.5", "-1.5"))], [[whole] * 3 for whole in (af.MOST, 0.3, 3, 0)])  # a computer that adds them one by one ends above the most there is, and at 0.30000000000000004
        for start, *lines, said in (("1.407", "1.3" + "9" * 40, "1.407, outside today's range 1.4 to 1.4"), ("1.407", "1.3", "0.0" + "9" * 40, "1.407, outside today's range 1.4 to 1.4"), ("895", "1000 900." + "0" * 40 + "1", "895, outside today's range 900 to 1000"), ("1105", "1000 1000 1099." + "9" * 40, "1105, outside today's range 1000 to 1100"), ("0.005" + "0" * 40 + "1", "0", "0.005, outside today's range 0 to 0"), ("0.005" + "000125" + "0" * 40 + "1", "1.25E-7", "0.00500013, outside today's range 1.25e-07 to 1.25e-07")): self.assertEqual(af.forward(af.checked({"paths": [{"id": "course", "points": [{"y": 2024.00009, "p50": (now := added(*lines))["net"]}, {"y": 2024.00001, "p50": af.Typed(start)}, {"y": 2030, "p50": 1}]}]}, "/forward"), now)[2], [{"check": "FORWARD_NOT_AT_TODAY", "path": "course", "detail": f"path course starts at {said} (to six digits)"}])  # nor may a path start beside that sum by a hair too much, and it is told with six digits. Of two points within an hour the earlier one is the start, whichever stands first in the file
        at = lambda place, x: json.loads('{"%s": %s%s' % (place.replace(">", '": {"'), x, "}" * (1 + place.count(">"))), object_hook=lambda given: {k: [y] if k == "paths" else y for k, y in given.items()})  # noqa: E731
        for place, x in (*itertools.product(("series>net", "series>low", "series>high", "series>memo", "series>partial>net", "series>partial>low", "series>partial>high", "series>lines>net>low", "series>lines>cash>mid", "series>lines>a / sample/>high", "change>today_net", "today_mix>liquid", "today_mix>illiquid", "conflicts>difference", "conflicts>kept>mid", "conflicts>other>mid", "monthly>burn", "monthly>revenue", "funding>m", "funding_totals>a / sample", "spending>by_category>a_month", "spending>run_rate_a_month", "spending>one_off_total", "spending>refundable_total", "forward>goal>m", "forward>company_arc>steps>m", "forward>payout>rows>pct", "forward>payout>rows>m"), ("true", "false", "NaN")), *itertools.product(others := ("series>age", *(f"forward>paths>points>{k}" for k in ("m", "p10", "p50", "p90", "base", "low", "high")), "forward>payout>at_m", "forward>plan>target_m", "forward>milestones>multiples>x", "forward>milestones>paths>multiple", "forward>milestones>paths>revenue_m_by_year>2031"), ("NaN",))):  # true counted as 1
            self.assertRaisesRegex(ValueError, f"^the figure {x.lower()} is no number, so no chart can show it; correct it first$", af.checked, at(place, x))
        for place, flag in itertools.product(others, ("true", "false")):  # neither says more than null there, and one in a point of a path stopped the whole page
            self.assertEqual(*(af.checked(at(place, x)) for x in (flag, '""')))
        self.assertEqual([[added("6e20", "6e20", net=5, **ends)[k] for k in ("net", "low", "high")] for ends in ({}, {"high": 6})] + [[added("1e21", "1", net=10 ** 21)[k] for k in ("net", "low", "high")]], [[5, 5, 5], [5, 5, 6], [10 ** 21] * 3])  # for a total of the file's own the lines are added up for its range alone, and where it lies outside of that no page shows their sum
        for (said, *lines), more in (*itertools.product((("so small that a computer makes 0 of it", "1e-323", "-9e-324"), ("larger than any sum of money", "6e20", "6e20")), ({}, {"partial": {"without": ["a sample"]}})), (("larger than any sum of money", "6e20", "6e20"), {"net": 5, "low": 4})): self.assertRaisesRegex(ValueError, f"^what the lines of 2024 add up to is {said}, so no chart can show it", added, *lines, **more)
        self.assertEqual(re.findall(r'(?:<td class="num">|Totals by source: <b>)([^<]*)</(?:td><td></td></tr>|b>)', ar.build(dict(self.long_life(), funding=[{"when": "2025", "what": "a sample", "kind": kind, "m": af.Typed(m)} for kind, m in (("one", "1e-323"), ("one", "-9e-324"), ("none", "0e-9"), ("two", "1.33"), ("two", "1.345"), ("same", "2.675"))]), "")), ["1E-323", "-1E-323", "0.00", "1.33", "1.34", "2.67", "one 1E-324 \u00b7 none 0.00 \u00b7 two 2.67 \u00b7 same 2.67"])  # a total by source has no such limit, says no 0.00 of what is not 0, and reads as the same figure in the file does

    def test_a_sum_that_is_no_number_is_refused_by_its_name(self):
        """The page stopped with words of Python's own, which say neither where the sum stands nor how to write it."""
        sums = lambda names, **more: {**dict.fromkeys(names.split(), 1), **more}  # noqa: E731
        kept, other, cell = (sums(names, grade="inferred", basis="a sample", source="a sample") for names in ("mid", "mid", "mid low high")); one = {"conflicts": sums("difference", year=2024, line="cash", kept=kept, other=other), "monthly": sums("burn revenue", month="2025-01"), "funding": sums("m", when="2025", what="a sample", kind="a sample"), "by_category": sums("a_month", category="a sample")}
        parts = {"kept": kept, "other": other, "lines": cell, "partial": sums("net", without=["a sample"]), "series": sums("net low high memo", year=2024, grade="open", lines={"cash": {**cell, "low": "a sample", "high": None}}), "today_mix": sums("liquid illiquid", mixed="yes", liquid_lines=[], illiquid_lines=[]), "change": {"today_net": [None, 1], "confidence": ["low"] * 2, "gaps": [0, 0]}, "funding_totals": {"a sample": 1}, "spending": sums("run_rate_a_month one_off_total refundable_total", months=3, by_category=[one["by_category"]]), **one}
        d = dict(self.long_life(), lines=self.long_life()["lines"][:1], series=[{"year": 2022, "lines": {"cash": dict(kept)}}, {"year": 2023, "net": None, "low": "a sample", "memo": "a sample", "partial": parts["partial"], "grade": "open", "lines": {"cash": cell}}, parts["series"], {"year": 2025, "lines": {"cash": cell}}], **{name: [one[name]] if name in one else parts[name] for name in ("conflicts", "today_mix", "change", "monthly", "funding", "funding_totals", "spending")})
        for unused in ({}, {"today_mix": {"liquid": "a sample"}, "funding": [], "funding_totals": {"a sample": "a sample"}, "spending": sums("run_rate_a_month one_off_total", months=3, by_category=[one["by_category"]])}, *({"series": [{**row, "memo": none} for row in d["series"]]} for none in (None, " ")), bare := {"series": [{k: x for k, x in row.items() if x is not None and k != "memo"} for row in d["series"]]}, {"series": [{**d["series"][1], "year": 2024}, {"year": 2025, "net": None, "memo": "a sample", "partial": parts["partial"], "grade": "open", "lines": {"cash": {**cell, "low": "a sample", "high": None}}}]}):  # a year that is not known can leave its null out. The last is a history without a single total
            self.page({**d, **unused})  # what no chart needs can be words: the range of a line beside one of the year's own or in a year without a total, the range and the memo of such a year, and here a mix that is none and the totals of no funding. A line without a range, and a sum that comes back that is left out, are none
            self.assertEqual('<i class="sw-bl"></i>' in (self.d / "one.html").read_text(encoding="utf-8"), "series" not in unused)  # the key names the dashed line of the memo only where it is drawn
        for part, spot, doc in (*((*x, d) for x in parts.items()), ("partial", parts["partial"], {**d, **bare}), ("partial", alone := sums("net"), {**d, "series": [d["series"][0], {"year": 2023, "partial": alone, "lines": {"cash": cell}}, *d["series"][2:]]})):  # the last is a year whose lines are all known: null says no more there than nothing
            for key, wrong in itertools.product([key for key, x in spot.items() if x in (1, [None, 1])], ("12", [12], {"m": 12}, [], {}, *[None] * (part in ("lines", "monthly", "spending", "change", "partial") and spot is not alone), *["left out"] * (part == "partial" and doc is d))):
                with mock.patch.dict(spot, {key: [None, wrong] if (part, wrong) == ("change", "12") else wrong}), self.assertRaisesRegex(ar.BadInput, "^a sum is missing or no number: " + f'"{key}" in ' * (part != "funding_totals") + f'"{part}"; write it in figures and without quote marks, like 1234.5$', msg=(part, key, wrong)):
                    wrong == "left out" and spot.pop(key); ar.build(doc, "")

    def test_a_plan_that_stays_below_zero_draws(self):
        """Debts of 5 now and of 4.9 later left the scale without a single step, and the page was refused. A large debt that never changed left the arc's without a height, and a history of nothing had the lines of its scale off the drawing."""
        d = json.loads((self.d / "person.json").read_text(encoding="utf-8"))
        for owed, more, scale in ((-5, 0.1, ["-5", "-4"]), (-1e8, 0.1, ["-1e+08", "-8e+07"]), (0, 0.1, ["0", "1"]), (1e-9, 1e-8, ["0", "1"])):
            d["series"] = [dict(row, net=owed, low=owed, high=owed, memo=None) for row in d["series"]]; write_json(self.d / "debt.json", {"paths": [{"id": "building", "points": [{"y": d["series"][-1]["year"], "base": owed}, {"y": 2030, "base": owed + more}]}]}); page = self.page(d, "--forward", self.d / "debt.json")
            for phone, drawing in self.both(page["forward"]):
                self.assertEqual(('class="gl g0"' in drawing, ">1<" in drawing), (True, more < 0.1))  # sums that small lie on the 0 of a scale to 1: the larger one stood at the top, over a scale of 0 alone
            for phone, drawing in self.both(page["arc"]):
                self.assertEqual(re.findall('class="ax" text-anchor="end">([^<]*)<', drawing), scale)

    def test_months_under_the_burn_chart_stand_apart(self):
        """Forty years of months had a label every four years, closer together than a phone has room for."""
        d = json.loads((self.d / "company.json").read_text(encoding="utf-8"))
        for count in (3, 26, 60, 130, 480, 1500):
            d["monthly"] = [{"month": f"{1900 + i // 12}-{i % 12 + 1:02d}", "burn": (odd := {1: 1234567.5, 2: 123456.78, 3: 25 * 10 ** 9, 4: 0.1 + 0.2}).get(i * (count == 26), 10 + i % 7), "revenue": odd.get(i * (count == 26), i % 5)} for i in range(count)]; figures = [(m["month"], *(f"{m[k]:g}" for k in ("burn", "revenue"))) for m in d["monthly"]]
            for phone, drawing in self.both(self.page(d)["burn"], months=count):
                self.assertEqual(re.findall(r'data-tip="([^":]*): burn (\S+), revenue ([^"]*)"', drawing), figures)
                bars, months = ([tuple(map(float, r)) for r in re.findall(rf'x="(\S+)" y="(\S+)" width="(\S+)" height="(\S+)"[^>]* class="{cls}"', drawing)] for cls in ("bo", "hit"))
                for (x, y, w, h), (left, top, one, high), after in zip(bars, months, months[1:]):  # a month's column ends where the next begins, with its bar in the middle and down to the line of 0
                    self.assertTrue(max(abs(x + w / 2 - left - one / 2), abs(y + h - top - high), abs(left + one - after[0])) < 0.11, (x, y, w, h, left, top, one, high, after))
                fits = next(k for k in (3, 6, *range(12, 999, 12)) if k * one >= af.width("1900-01", 12 if phone else 11) + 6); shown = [f"{1900 + i // 12}-{i % 12 + 1:02d}" for i in range(0, count, fits)]
                self.assertIn(re.findall(r">(\d{4}-\d\d)<", drawing), (shown, shown[:-1]))  # the last one may have no room
            self.assertEqual(re.findall('<tr><td>(.*?)</td><td class="num">(.*?)</td><td class="num">(.*?)</td></tr>', (self.d / "one.html").read_text(encoding="utf-8").partition('id="burn"')[2].partition("</section>")[0]), figures)  # and every month its figures in words, with six digits as in its tip: many are too narrow for a finger
        back = [{"month": "2025-01", "burn": -1800, "revenue": -100}, {"month": "2025-02", "burn": 300, "revenue": 100}]  # more came back than went out: the bar had a height below nothing, and the lines ran off the drawing
        for phone, drawing in self.both(self.page(dict(d, monthly=back))["burn"]):
            (top, high), (under, tall) = ((float(y), float(h)) for y, h in re.findall(r'y="(\S+)" width="\S+" height="(\S+)"[^>]* class="bo"', drawing)[::-1])
            self.assertEqual((abs(top + high - under) < 0.11 and abs(high * 6 - tall) < 0.4, re.findall('class="ax" text-anchor="end">([^<]*)<', drawing)), (True, ["-2000", "-1500", "-1000", "-500", "0", "500"]), (top, high, under, tall))  # one stands on the line of 0, and the other hangs from it
        long = "The month of the sample move to a larger office, as the bank writes it"  # as a label it took the room of the bars on a phone, and all of them had no width
        d["monthly"] = [dict(m, month=long, burn=0) for m in d["monthly"][:12]]  # a month without any burn had no height, and so no tip
        for phone, drawing in self.both(self.page(d)["burn"]):
            self.assertTrue(min(float(w) for w in re.findall(r'width="([\d.]+)"[^>]* class="bo"', drawing)) > 10 and re.search(f">The month of[^<]*{DOTS}<", drawing))
            tips = re.findall(rf' width="([\d.]+)" height="(\d+)" class="hit" data-tip="{long}: burn 0, revenue \d"', drawing)
            self.assertTrue(len(tips) == 12 and all(float(w) > 20 and int(h) > 200 for w, h in tips), tips)
        life = self.long_life(); write_json(self.d / "goal.json", {"goal": {"year": 2034, "m": 90}})
        for phone, drawing in self.both(self.page(life, "--forward", self.d / "goal.json")["forward"]):
            self.assertIn(">age 76<", drawing)  # the plan's chart counts on from today's 67
        life.update(birth=None, series=[dict(row, age=long if i else None) for i, row in enumerate(life["series"])]); page = self.page(life, "--forward", self.d / "goal.json")
        for doc, aged in ((life, True), *((dict(d, series=[dict(row, **age) for row in d["series"]]), False) for age in ({}, {"age": " "}, {"age": True})), (dict(life, forward={"goal": {"year": 2034, "m": 90}}, series=[*life["series"][:-1], dict(life["series"][-1], age=af.Typed("1e-323"))]), True)):  # a year without an age had no cell for it, and its figures stood under the wrong names; and an age of next to nothing stopped the plan's chart
            table = ar.build(doc, "").split(' id="data"')[1].split("</table>")[0]
            self.assertEqual((len({len(re.findall("<t[hd][ >]", row)) for row in table.split("</tr>")[:-1]}), ">Age<" in table, "None" in table), (1, aged, False))
        for phone, drawing in self.both(page["forward"]):
            self.assertNotIn(">age ", drawing)  # words give it nothing to count on from: the page stopped
        for phone, drawing in self.both(page["arc"]):
            self.assertGreater(max(spots := [float(x) for x in re.findall(r'<circle cx="([\d.]+)" cy="[\d.]+" r="4"', drawing)]) - min(spots), 200)

    def test_the_scale_has_a_few_steps_for_any_sum(self):
        """Sums over 9,000, as in thousands or in yen, used to draw a line for every thousand, and those under 0.1 none but that of 0. A scale from -1.25 to 0 wrote -0 at its end."""
        for top, share in itertools.product((4e-5, 0.003, 0.05, 0.12, 0.4, 9, 900, 9000, 60_000, 5_000_000, 7e12, 9e299, 1e302, 1e307), (0, 3)):
            ticks = af._ticks(low := -top / share if share else 0, top); self.assertTrue(3 <= len(ticks) <= 11 and ticks[0] <= low and ticks[-1] <= top < ticks[-1] + ticks[1] - ticks[0], ticks)
        self.assertEqual((af._ticks(0, 4e-6), " ".join(a["t"] for _, a in af.geometry([{"year": y, "net": v, "low": v, "high": v} for y, v in ((2001, -1.25), (2002, 0))], [], None) if (a.get("cls"), a.get("anchor")) == ("ax", "end"))), (af._ticks(0, 1), "-1.4 -1.2 -1 -0.8 -0.6 -0.4 -0.2 0"))

    def test_every_letter_fits_the_room_it_is_given(self):
        """The page is shown in the reader's own font, so a letter is given as much room as the widest common one takes."""
        for bold, ch in itertools.product((False, True), [*map(chr, range(32, 127)), *MARKS]):  # and one of another script, a sign, or a mark with no letter under it
            self.assertGreaterEqual(af.width(ch, 100, bold) + 1e-9, room(ch, 100, bold), (ch, bold))
        self.assertEqual([af.width(w, 10) for w in ("e\u0301", "x\u0301", "\u0915\u0941\u0901", "a\u200d\ufe0f", "\u07ca\u07eb")], [af.width(w, 10) for w in ("\u00e9", "x", "\u0915", "a", "\u5bb6\u5bb6")])  # a letter with an accent, with two marks of its own script, or with signs that are never shown, and one of N'Ko, whose mark stands beside it
        measured = []  # a name was measured once for every letter it had too many, so a very long one took minutes
        with mock.patch.object(af, "width", lambda *a, real=af.width: measured.append(a) or real(*a)):
            cut = af.shorten("Sample, town " * 9000, 100, 11)
        self.assertTrue(re.match(rf"Sample, \w[\w ,]*\w{DOTS}$", cut) and 100 - 11 < af.width(cut, 11) <= 100 and len(measured) < 30, cut)

    def test_a_life_with_many_events_keeps_every_number_on_the_drawing(self):
        """One row holds 18 numbers on a phone: the 19th pushed the first ones off the left edge. Over 999 the rings stayed as wide as for three figures, and of 10,000 in one year the first began left of the drawing."""
        for count in (18, 19, 26, 60, 120, 1200, 10_000):
            d = dict(self.long_life(), events=[{"t": 1980.5 + i * 44 / count, "label": f"sample event {i + 1}"} for i in range(count)])
            d.update({} if count < 10_000 else {"birth": None, "series": [dict(o, net=1, low=1, high=1) for o in d["series"][-2:]], "events": [dict(e, t=2024) for e in d["events"]]})  # all in the first of two years, close to the left edge: the scale is short, and no age stands under the year
            for phone, drawing in self.both(self.page(d)["arc"], events=count):
                spots = sorted((float(y), float(x), float(r)) for x, y, r in re.findall(r'<circle cx="([\d.-]+)" cy="([\d.-]+)" r="([\d.]+)" class="en"', drawing))
                self.assertTrue(len(spots) in (count, count * phone) and all(r + 0.4 < x < (352 if phone else 960) - r - 0.4 and y >= r for y, x, r in spots), spots)  # a wide drawing with room writes the names
                self.assertTrue(all(x2 - x >= 2 * r if y == y2 else y2 - y >= 2 * r for (y, x, r), (y2, x2, _) in zip(spots, spots[1:])), spots)

    def test_every_phase_with_no_room_for_its_name_has_letters_of_its_own(self):
        """The 27th phase was a second A, so the chart pointed to two lines in its key. Letters lay on each other or on a ?, and stood above the drawing. At the left edge those of the 27th phase and later lay on the scale, as did the line of an event before the first year."""
        for count, first, step, long in ((8, 1980, 5.35, 5.35), (26, 1980, 1.6, 2.2), (27, 1980, 1.6, 2.2), (45, 1980, 0.95, 2.2), (40, 1990, 0.025, 2.2), (49, 1980, 0.0004, 0.84)):  # those of less than a year have a name of one sign, for more has no room there
            names, last = [f"Stretch {i + 1}" if long > 1 else chr(0x4e00 + i) for i in range(count)], first + (count - 1) * step + long; (d := self.long_life())["events"][0]["t"] = 1971; d["phases"] = [{"from": first + i * step, "to": first + i * step + long, "label": name} for i, name in enumerate(names)] + [{"from": last - 0.01, "to": last, "label": ""}]  # the last one has no name
            for row in d["series"][4:6]:
                row.update(net=None, low=None, high=None, partial={"net": 0, "low": 0, "high": 0, "without": ["cash"]})
            for phone, arc in self.both(self.page(d)["arc"], phases=count + 1):
                said, (tall, left, right) = [*self.words(arc, phone)], [float(re.search(at, arc)[1]) for at in (r'viewBox="0 0 \d+ ([\d.]+)"', '<line x1="([^"]*)"[^>]* class="gl', '<line x1="[^"]*" x2="([^"]*)"[^>]* class="gl')]  # how tall it is, and where its years begin and end
                self.assertTrue(all(10 <= w[2] <= tall for w in said) and all(left - 4 <= float(x) <= right for x in re.findall('<line x1="([^"]*)"[^>]* class="el"', arc)), tall)
                key, marks = [(m, names.index(name)) for m, name in re.findall("<li><b>([A-Z]+)</b> ([^<]*)</li>", arc)], {w[3]: w for w in said if re.fullmatch("[A-Z]+", w[3])}
                self.assertEqual((sorted(marks), [i for _, i in key]), (sorted(m for m, _ in key), [*range(count if phone or count > 8 else 0)]))  # eight names stand whole on the wide one, and more have no room there
                self.assertTrue(all(abs(sum(marks[m][:2]) / 2 - max(left + (first - 1980 + i * step + long / 2) / 45 * (right - left), left - 6 + af.width(m, marks[m][4]) / 2)) < 0.1 for m, i in key), marks)  # over the middle of its phase, or beside the scale
                self.assertEqual(sum(w[3] == "?" for w in said), 1 if phone else 2)  # two years side by side share one where there is no room

    def test_question_marks_of_years_side_by_side_stand_apart(self):
        """100 years stand three units apart on a phone, and eight years without a figure drew eight ? on each other. The tip of such a year named every line there is."""
        d = dict(self.long_life(), birth={"year": 1926, "month": 5}, events=[], lanes=[], ahead=[], phases=[{"from": 1926 + i * 25, "to": 1951 + i * 25, "label": f"Sample stretch {i + 1}"} for i in range(4)]); d["series"] = [dict(d["series"][-1], year=year) for year in range(1926, 2026)]
        for row in d["series"][20:28] + d["series"][60:61] + d["series"][90:93:2]:
            row.update(net=None, low=None, high=None, partial={"net": 0, "low": 0, "high": 0, "without": [f"line {n}" for n in range(8)]})
        for phone, drawing in self.both(self.page(d)["arc"]):
            self.assertEqual(drawing.count(': not known; no figure for line 0, line 1, line 2, line 3, line 4 and 3 more"'), 11)
            middle, marks = {int(y): float(x) + float(w) / 2 for x, w, y in re.findall(r'<rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)" [^>]*data-tip="(\d+): not known', drawing)}, [float(x) for x in re.findall(r'<text x="([\d.]+)"[^>]*>\?<', drawing)]
            for year in (1946, 1986, 2018):  # the first, a lone one and the last have one of their own: the last lost it to the one two years before it
                self.assertTrue(any(abs(x - middle[year]) < 0.2 for x in marks), (year, marks))

    @unittest.skipUnless(shutil.which("node"), "Node is absent: the page's script cannot run here")
    def test_a_tip_stands_whole_in_a_narrow_window(self):
        """On a screen of 320 pixels every tip began at least 10 pixels off its left edge. A tap is a click, and only a moving pointer was listened to. The end of a tip higher than the window could not be read. On an iPhone a tap elsewhere left it open. In one browser the tap's own leave shut it at once, and a tap on today's year opened the one before, whose box is smaller. A tap beside a mark, which the browser took for one on it, never closed its tip."""
        page = """let where, beside; const [W, wide, x, kind, words] = JSON.parse(process.argv[1]), on = {}, box = {style: {}, offsetHeight: 40, offsetWidth: wide, clientHeight: 38, scrollHeight: words, scrollTop: 9, addEventListener: (k, f) => { on['tip ' + k] = f; }}; const el = {dataset: {tip: 'sample'}, addEventListener: (k, f) => { on[k] = f; }}; const document = {getElementById: id => id === 'tip' ? box : {}, querySelectorAll: () => [el], addEventListener: (k, f) => { on.anywhere = [k, f]; }, elementFromPoint: (x, y) => x === 7 && y === 8 && {closest: these => these.split(', ').includes(where) ? beside : null}}, innerWidth = W, innerHeight = 700, window = {PointerEvent: 1}, addEventListener = (k, f) => { on['window ' + k] = f; }; {%s} on[kind]({clientX: x, clientY: 690}); const said = [parseFloat(box.style.left), parseFloat(box.style.top), box.style.display, box.style.pointerEvents, box.scrollTop]; const press = (pointerType, ...at) => { [where, beside] = at; on.anywhere[1]({pointerType, clientX: 7, clientY: 8}); return box.style.display; }; said.push(press('touch', '.tip', box), press('mouse', '[data-tip]', el), press('mouse', 'main', el)); box.style.display = 'block'; said.push(press('touch', '[data-tip]', el)); box.style.display = 'block'; on['window resize'](); said.push(box.style.display); for (const [pointerType, relatedTarget, move] of [['touch'], ['pen'], ['mouse', box], ['mouse'], ['pen', {}], ['pen', null, 'pen'], ['touch', null, 'mouse'], ['pen', box, 'pen']]) for (const at of ['pointerleave', 'tip pointerleave']) { on.click({}); if (move) { press('touch', '[data-tip]', {dataset: {tip: 'its own'}}); on.click({detail: 1}); on.pointermove({pointerType: move}); } on[at]({pointerType, relatedTarget}); said.push(box.style.display); }
            for (const [detail, ...at] of [[0, '[data-tip]', {dataset: {tip: 'its own'}}], [1, '[data-tip]', {dataset: {tip: 'its own'}}], [1, '.tip', box], [1, 'main'], [1, 'main']]) { press('touch', ...at); on.pointermove({pointerType: 'touch'}); on.click({detail}); said.push(box.style.display + ' ' + box.textContent); } console.log(JSON.stringify([...said, on.anywhere[0]]));""" % (LA / "arc.js").read_text(encoding="utf-8")
        for (window, wide, x, left), kind in itertools.product(((320, 320, 300, 0), (320, 320, 5, 0), (320, 100, 5, 19), (280, 280, 200, 0), (360, 320, 200, 30), (1280, 320, 1270, 950), (1280, 120, 40, 54)), ("pointermove", "click")):
            with self.subTest(window=window, wide=wide, x=x, kind=kind):
                said = [json.loads(subprocess.run([shutil.which("node"), "-e", page, json.dumps([window, wide, x, kind, words])], capture_output=True, text=True, check=True).stdout) for words in (38, 39)]; taps = ["block", "block", "none", "none", "none", *["block"] * 6, *["none"] * 6, *["block"] * 4, "block sample", "block its own", "block its own", "none its own", "block sample", "pointerdown"]  # on the tip, a mouse on what has one and elsewhere, and a finger on what has one, which may be there to scroll the page; and a phone that is turned; then a mouse that leaves shuts what a tap opened, and a pen that goes on over something else, and what a pen opened that was only held there shuts when it goes, also after a tap elsewhere; then what the browser takes for a tap on the sample: a click with no finger to it, and a finger on another mark, on the tip, and twice on an empty place
                self.assertEqual(said[0], [left, 636, "block", "none", 0, *taps])
                at, top, *how = said[1]  # one with more words than fit opens under the pointer: there was a gap to cross, in which it closed
                self.assertTrue(how == ["block", "auto", 0, *taps] and 0 <= at <= x <= at + wide <= window and 0 <= top <= 690 <= top + 40 <= 700, said[1])

    def test_a_browser_of_2019_runs_the_page_s_script(self):
        """A `?.`, which browsers know since 2020, stopped the whole script in an older one, the button for the colours too. One without pointer events, as Safari before September 2019, goes by those of the mouse. Of newer signs the test looks for four: ?. and ??, &&= and ||=."""
        self.assertNotRegex(js := (LA / "arc.js").read_text(encoding="utf-8"), r"\?\.(?!\d)|\?\?|&&=|\|\|=")
        page = """const on = {}, listen = who => ({style: {}, dataset: {tip: 'sample'}, addEventListener: (k, f) => { on[who + k] = f; }, closest: () => null}), box = {...listen('tip '), closest: () => box}, el = listen(''), window = {}, innerWidth = 1280, innerHeight = 700, addEventListener = () => {}, document = {...listen('page '), body: el, getElementById: id => id === 'tip' ? box : {}, querySelectorAll: () => [el], elementFromPoint: () => null}; {%s} const said = [Object.keys(on).sort()]; for (const [k, e] of [['mousemove'], ['mouseleave', {relatedTarget: box}], ['mouseleave', {}], ['mousemove'], ['page mousedown'], ['click', {}]]) { on[k]({clientX: 1, clientY: 1, ...e}); said.push(box.style.display); } console.log(JSON.stringify(said));""" % js
        if node := shutil.which("node"):
            self.assertEqual(json.loads(subprocess.run([node, "-e", page], capture_output=True, text=True, check=True).stdout), [["click", "mouseleave", "mousemove", "page mousedown", "tip mouseleave"], "block", "block", "none", "block", "none", "block"])

    def test_a_tap_on_a_year_shows_that_year(self):
        """46 years stand closer than the boxes were wide, so the next year's box lay over this year's point. Beside a far older year the boxes were moved off their points, or a point was drawn off its box, and beside a far later one the columns of a hundred years stood up to a century late."""
        d = dict(self.long_life(), birth=None, phases=[], events=[], lanes=[], dots=[], ahead=[])
        for years, least, worth in ((range(1980, 2026), {"arc": 6, "mix": 4}, 700), ((1000, 1001, 9999), {"arc": 17, "mix": 1.4}, -700), ((1000, 9999), {"arc": 34, "mix": 11}, 700), ((1850, *range(1980, 2026)), {"arc": 1.6, "mix": 1.0}, -700), ((*range(1900, 2000), 2200), {"arc": 0.9, "mix": 0.6}, 700), ((1000, 1001, 1002, 9999), {"arc": 0.03, "mix": 1.4}, 700), (range(1, 10000), {"arc": 0.02, "mix": 0.02}, 700), ((*range(1000, 1800), 9999), {"arc": 0.02, "mix": 0.02}, 700)):
            page = self.page(dict(d, as_of=f"{years[-1]}-11", series=[dict(d["series"][-1], year=year, **dict.fromkeys(("net", "low", "high"), worth if year > years[0] else min(worth, 0) / 1e6)) for year in years]))  # the first on the foot of the chart, or on its top, as a debt of next to nothing
            for pid, room_, drawing in [(pid, room_, drawing) for pid, room_ in least.items() for drawing in page[pid]]:
                boxes = sorted({(float(x), float(w), bool(hit) * (float(y) + 3.9), bool(hit) * (float(y) + float(h) - 16.9), int(year)) for x, y, w, h, hit, year in re.findall(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"( class="hit")?[^>]*data-tip="(\d+):', drawing)})
                with self.subTest(rows=len(years), chart=pid, wide='viewBox="0 0 960' in drawing):
                    self.assertTrue([y for *_, y in boxes] == [*years] and min(w for _, w, *_ in boxes) >= room_)  # a column has a part for each line, all at one place
                    self.assertEqual(sum(x - 0.0002 <= float(at) <= x + w + 0.0002 and top <= float(y) <= foot for (at, y), (x, w, top, foot, _) in zip(re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)" r="4" class="nd', drawing), boxes)), len(years) * (pid == "arc"))  # all of its own point lies in it, with half a finger below
                    self.assertTrue(all(x + w <= after + (0.0002 if len(years) > 999 else 0.2) for (x, w, *_), (after, *_) in zip(boxes, boxes[1:])))
                    mid, per = [x + w / 2 for x, w, *_ in boxes], (years[-1] - years[0]) / (boxes[-1][0] + boxes[-1][1] / 2 - boxes[0][0] - boxes[0][1] / 2)
                    self.assertTrue(pid == "arc" or all(abs(at - mid[0] - (year - years[0]) / per) < 5.2 for at, year in zip(mid, years)))  # a column stands near its year

    def test_a_sum_of_next_to_nothing_has_a_bar_of_its_own(self):
        """Of 1 and 5000 stacked in that order, the bar of the 1 lay below the line, where the debts are, and of 1, 1 and 100000 the first two lay on each other. Eleven of them on a column that all but fills the scale stay on the drawing, and so do 1,999: each has a height. Many other lines, larger or empty, make the bar of one small sum no lower, and three hundred like ones fill their column."""
        d, lines = self.long_life(), [{"key": f"sum{i}", "label": f"Sample {i}", "colour": i % 5 + 1} for i in range(2000)]
        for sums, rest in [(sums, (*sums[:2], *[0] * (len(sums) - 2))) for sums in ((1, 5000), (5e-10, -5e-324, 3), (5000, 1), (-1, -5000), (-5000, -1), (-1, 5000), (55, 5000), (-55, -5000), (1, 1, 100000), (-100000, -1, -1), (1, -1, 1, -1, 5000), (99980, *[1] * 11), (-99980, *[-5e-10] * 11), (10**9, *[1] * 1999), (*[90] * 99, 1, *[0] * 99), [50] * 300)]:  # a year with all of them, and one with two
            for phone, drawing in self.both(self.page(dict(d, lines=lines[:len(sums)], funding=[{"when": "2025-01", "what": "a sample", "kind": kind, "m": m} for kind, m in (("grant", 0.0001), ("own", 2**53), ("grant", 0.0024), ("own", 1), ("own", 1.0))], series=[{"year": o["year"], "lines": {f"sum{i}": {"mid": v, "low": v, "high": v, "grade": "confirmed", "basis": "record"} for i, v in enumerate(year)}} for o, year in zip(d["series"][-2:], (sums, rest))]))["mix"], sums=sums[:12]):
                bars, marks = [(float(y), float(y) + float(h)) for y, h in re.findall(r'y="(-?[\d.]+)" width="[\d.]+" height="([\d.]+)" rx="2"', drawing)], {float(n): float(y) for y, n in re.findall(r'y1="([\d.]+)" y2="[\d.]+" class="gl[^>]*><text [^>]*>([^<]*)<', drawing)}; one, two = ([(v, abs(v) * (max(marks.values()) - min(marks.values())) / (max(marks) - min(marks))) for v in year if v] for year in (sums, rest))  # a sum, and how high it is by the scale
                for held, found, least in [(held, found, 8 / max(8, sum(high < 1 for _, high in held))) for held, found in ((one, bars[:len(one)]), (two, bars[len(one):]))]:
                    self.assertTrue(len(found) == len(held) and all((0.98 < (foot - top) / max(least, high) / 0.8 < 1.02 if high < 1 else max(0.8, high - 10) - 0.11 < foot - top < max(0.8, high - 2) + 0.11) and (0 < top and foot < marks[0] + 0.11 if v > 0 else top > marks[0] - 0.11) for (v, high), (top, foot) in zip(held, found)) and all(foot < top + 1e-5 for (_, foot), (top, _) in itertools.pairwise(sorted(found))), (marks, held[:12], found[:12]))  # nor do two of a year lie on each other
                self.assertEqual([[float(said) for said in re.findall(rule, words)] for rule, words in ((r'data-tip="\d+: Sample \d+ (\S{1,30}) \(', drawing), *((rule, (self.d / "one.html").read_text(encoding="utf-8")) for rule in (r'title="confirmed: ">([^<]{1,30})</td>', r'<td class="num"><b>([^<]*)</b></td>', r"<b>grant ([\d.]+) \u00b7 own [\d.]+</b>", r"<b>grant [\d.]+ \u00b7 own ([\d.]+)</b>")))], [[round(v, 2) or v for v in said] for said in ([v for v in (*sums, *rest) if v], (*sums, *rest), (math.fsum(sums), math.fsum(rest)), [0.0025], [2**53 + 2])])  # and neither the tip nor a table says 0.00 of a sum that is not 0. A total by source is no 0.0024999999999999996, and has the two times 1 that a computer loses when it adds them one by one

    def test_a_phase_whose_name_is_cut_stands_whole_under_the_chart(self):
        """The boxes of the years lie over the names of the phases, so a pointer on a cut name never showed the whole one. The list under the chart does, by its letter: 5 and 7 are cut alike."""
        d = dict(self.long_life(), phases=[{"from": a, "to": b, "label": f"Sample stretch {n} {words}"} for n, (a, b, words) in enumerate(((1980, 1986, "with a name too long for it"), (1986, 1988.2, "with no room for three letters"), (1987.2, 1989.4, "with no room for one"), (1988, 2004, "whole"), (2004, 2015, "and more"), (2008, 2025, "later"), (2021, 2025, "& <last>")), 1)])
        write_json(self.d / "goal.json", {"goal": {"year": 2028, "m": 4000, "words": "a sample goal"}, "paths": [], "plan": []})
        wide, phone, plan, _ = [drawing for charts in [self.page(d, "--forward", self.d / "goal.json")] for pid in ("arc", "forward") for _, drawing in self.both(charts[pid])]
        self.assertEqual([name in plan for name in (">Sample stretch 5", ">Sample stretch 6 later<")], [False, True])  # the plan's chart leaves out a name that has no room
        shown, listed = dict(re.findall(r'class="cap"><title>([^<]*)</title>([^<]*)</text>', wide)), re.findall("<li><b>([^<]*)</b> ([^<]*)</li>", wide)
        self.assertEqual(len(shown), 5)  # where the next one begins a year later there is no room for three letters, nor is there after ten months: they have one letter, and it stands clear of the names beside it
        for name, letter in zip((escape(p["label"], quote=True) for p in d["phases"]), "ABCDEFG"):
            self.assertEqual([mark for mark, words in listed if words == name], [letter] * (shown.get(name) != name), name)
            self.assertRegex(shown.get(name, name), f"^({re.escape(name)}|{letter}: Sam.*{DOTS})$")
            self.assertEqual(f">{letter}</text>" in wide, name not in shown, name)
        self.assertNotIn("Sample stretch", "".join(re.findall(r'data-tip="([^"]*)"', wide + phone)))

    def test_a_phase_has_a_name_only_where_the_page_had_the_room_for_it(self):
        """Each chart leaves out a name that was not there before, also from the list, the tips and the drawing for a phone: whether a reader may see it is the owner's to decide. The arc needs 41 of the 880 units of its years for a name of five letters or more. The plan's chart begins with the first year that has a figure, so there a name can have room that has none on the arc. It always began with a year that leaves its total out, also where every line of it is open and it is not drawn now. Both go by the dates in the file, which are cut for the drawing: a phase, a goal or a second path of one name, which is not drawn, can take the room by a hair."""
        for blank, start, end, name, arc, chart, *plan in ((0, 2000.00009, 2002.0966, "illicit stint", False, False), (0, 2018.00009, 2019.6963, "jij", True, False), (0, 2018, 2022.3534, "till it is", True, False, {"goal": {"year": 2029.00009, "m": 4000}}), (0, 2018, 2020, "jij", True, False, {"paths": [{"id": "course", "points": [{"y": 2025, "p50": 700}, {"y": last, "p50": 4000}]} for last in (2028, 2045)]}), (0, 2018, 2020.09, "illicit stint", False, False), (0, 2018, 2020.1, "illicit stint", True, False), (0, 1950, 1982, "illicit stint", False, False), (0, 2023, 2060, "illicit stint", False, False), (0, 2018, 2019.46, "jij", False, False), (0, 2018, 2019.47, "jij", True, False), (0, 2018, 2019.77955, "illi", True, False), (0, 2018, 2019.7, "jij", True, True), (35, 2018, 2018.95, "till fall", False, False), (35, 2018, 2019.06, "till fall", False, True), (-35, 2018, 2019.06, "till fall", False, False)):
            d = self.long_life(); d["phases"] = [{"from": start, "to": end, "label": name}, {"from": 2022, "to": 2025, "label": ""}]
            for i, row in enumerate(d["series"][:abs(blank)]):
                d["series"][i] = {**row, "net": None, "low": None, "high": None, "partial": {"net": 0, "low": 0, "high": 0, "without": ["cash"]}} if blank > 0 else {"year": row["year"], "lines": {key: {**cell, "grade": "open"} for key, cell in row["lines"].items()}}
            self.assertEqual([name in part for part in ar.build(d, "", {"goal": {"year": 2028, "m": 4000}, **dict(*plan)}).split('<section class="panel" id="forward">')], [arc, chart], (blank, start, end, name, plan))

    def test_a_name_that_could_be_taken_for_a_mark_stands_behind_its_own_letter(self):
        """A phase named B stood whole beside the letter B of the next one. The fourth name here is that phase's own letter, 12 is a mark only where there are as many days, and UK is none. A star, two of them, a smile, two question marks and two underscores hold no letter, a sharp s is two in capitals, a colon can be a wide one, and each of these names can stand for a phase and a day at once."""
        names, shown = ("B", "Sample stretch of one year", "(a)", "d", "12", "?", "b: later", "\u5bb6", "", "UK"), lambda twelve: ["A: B", "C: (a)", "d", twelve, "F: ?", "G: b: later", "H: \u5bb6", "UK"]
        d, days, many, nine = self.long_life(), [{"t": 2001, "label": "B"}, {"t": 2020, "label": "sample day"}], [{"from": 1980, "to": 2010, "label": "Ab"}, *({"from": 2010 + i / 3, "to": 2013 + i / 3, "label": f"Stretch {i}"} for i in range(27))], [{"from": a, "to": b, "label": name} for a, b, name in zip((1980, 1988, *range(1989, 2018, 4)), (1988, 1990.2, *range(1993, 2022, 4)), names)]  # the last of the many is AB
        for events, phases, whole, numbered in ((days[1:], nine, shown("12"), False), (d["events"], nine, shown("E: 12"), True), (days[1:], many, ["A: Ab", f"AB: S{DOTS}"], False), (days, nine, shown("12"), True), (days, nine[-1:], ["UK"], True), ([{"t": 2001, "label": "A"}], [{"from": 1980, "to": 2010, "label": "A"}], ["A"], True), *(([{"t": 2001, "label": sign}], [{"from": 1980, "to": 2010, "label": sign}], [f"A: {sign}"], True) for sign in ("\u2605", "\u2605" * 2, ":)", "??", "__", "\u00df", "B\uff1a UK"))):  # and a day named B gets a number, and so does one named A over a phase of that name
            wide, _ = (unescape(drawing) for _, drawing in self.both(self.page(dict(d, events=events, phases=phases))["arc"]))
            self.assertEqual(re.findall(r'class="cap"><title>[^<]*</title>([^<]*)<', wide), whole)
            self.assertEqual(re.findall("<li><b>([^<]*)</b> ([^<]*)</li>", wide), [(ar.letters(n), p["label"]) for n, p in enumerate(phases) if p["label"] not in ("", *whole)] + [(str(n), e["label"]) for n, e in enumerate(events, 1) if numbered])

    def test_the_readme_names_every_module_the_scripts_import(self):
        used, said = {name for f in SCRIPTS.glob("*.py") for names in re.findall(r"^ *(?:import|from) ([\w, ]+?)(?: import .*|  #.*)?$", f.read_text(encoding="utf-8"), re.M) for name in names.split(", ")}, re.search(r"standard library \(([^)]*)\)", (LA.parents[2] / "README.md").read_text(encoding="utf-8"))[1].split(", ")
        self.assertEqual(sorted(said), sorted(used - {f.stem for f in SCRIPTS.glob("*.py")}))

    def test_the_room_of_the_page_picks_the_drawing(self):
        """A narrow panel in a wide window got the wide drawing, because the window's width was asked and not the page's."""
        css = (LA / "arc.css").read_text(encoding="utf-8")
        for rule in (".main{container-type:inline-size;overflow-wrap:break-word}", ".kpi{min-width:0;", ".band,.nl,.bl,.gl,.el,.today,.brn,.rev{pointer-events:none}", *(f"{where}{{.wide{{display:none}} .narrow{{display:block}}}}}}" for where in ("@media screen{@container (max-width:796px)", "@supports not (container-type:inline-size){@media screen and (max-width:860px)"))):
            self.assertIn(rule, css)  # a long sum at the top made the page wider than a phone; a curve may lie over a name or a month
        self.assertRegex(css, r"@media screen\{@container \(max-width:608px\)\{\.panel-head\{flex-direction:column;")  # its hint too
        self.assertRegex(css, r"\.tip\{position:fixed;z-index:3;[^}]*max-height:75%;overflow:auto;")  # over the bar at the top of the page, whose place is 2
        self.assertRegex(css, r"ul\.keys li\{[^}]*overflow-wrap:anywhere\}\s*\.panel-body ul\.keys li\{[^}]*grid-template-columns:fit-content\(40%\) minmax\(0,1fr\)")  # one long word in a name widened the key past the edge of a phone
        self.assertNotRegex(css, r"\.lt\{[^}]*pointer-events")  # the name on a bar opens its dates itself
        self.page(self.long_life()); body = re.search(r'<main class="main">(.*)</main>', (self.d / "one.html").read_text(encoding="utf-8"), re.S)[1]
        self.assertTrue(2 <= body.count('<div class="wide">') == body.count('<div class="narrow">'))

    def test_a_plan_over_a_history_with_blank_years_still_draws(self):
        # without its first reading, Own business has no figure before 2012: those years have no total
        rows = [json.loads(x) for x in (LA / "person.rows.example.jsonl").read_text(encoding="utf-8").splitlines() if x]
        write_jsonl(self.d / "blank.jsonl", [r for r in rows if (r.get("line"), r.get("year")) != ("business", 2010)])
        code, _, err = run("series_build.py", "--rows", self.d / "blank.jsonl", "--meta", LA / "person.meta.example.json",
                           "--fx", LA / "fx.example.json", "--out", self.d / "blank.json")
        self.assertEqual(code, 0, err)
        blank = [o["year"] for o in json.loads((self.d / "blank.json").read_text(encoding="utf-8"))["series"] if o["net"] is None]
        self.assertEqual(blank, [2010, 2011])
        out = self.d / "blank.html"
        code, _, err = run("arc_render.py", self.d / "blank.json", out, "--forward", FP / "forward-plan.example.json")
        self.assertEqual(code, 0, err)
        self.assertIn("How sure the plan is", out.read_text(encoding="utf-8"))
        known = [f"{o['year']}: {o['net']:.2f}" for o in json.loads((self.d / "blank.json").read_text(encoding="utf-8"))["series"] if o["net"] is not None]  # a year without a total has no point on the plan's curve: not at zero, and not anywhere else
        for drawing in self.drawings(out.read_text(encoding="utf-8"))["forward"]:
            self.assertEqual((re.findall(r'class="nd"><title>([^<]*)</title>', drawing), len(re.search(r'<polyline points="([^"]*)" class="nl"', drawing)[1].split())), (known, len(known)))

    def test_the_figure_on_top_is_the_one_in_the_list(self):
        """A last year with a total of 42 and no lines said "Not known" on top, and 42.00 in the list, from 0.00 to 0.00. One with a grade and nothing else, or with lines that are all open, was a year of 0.00 there, and the lowest one. A sum of some lines only was a total where the file left its total out, and one that the page adds up names each line that it is without. A total beside what the lines add to had their range. The note on open lines says the same as the figure, and no more than the file tells. And a year without one of the lines stopped the page."""
        (shut, known, high), part, home = ({"mid": mid, "grade": grade} for mid, grade in ((0, "open"), (1.5, "inferred"), (8, "open"))), {"partial": {"net": 3, "without": ["home"]}}, lambda line: {"lines": {"cash": known, "home": line}}  # noqa: E731
        for row, top, said, note in (*(({"net": net, "partial": given, "grade": "confirmed"}, f"{net}.0, {net}.0 to {net}.0", f"{net}.00 {net}.00 to {net}.00 confirmed", None) for net, given in ((42, part["partial"]), (42, {"net": "unknown", "without": 5}), (0, {"without": 5}))), ({"net": 42, "low": 40, "high": 45, "grade": "open"}, "42.0, 40.0 to 45.0", "42.00 40.00 to 45.00 open", None), ({"grade": "open"}, "Not known, no current figure", "not known 0.00 without any line open", None), ({"net": 42, "lines": {"cash": shut}}, "42.0, 42.0 to 42.0", "42.00 42.00 to 42.00 open", ""), ({"lines": {"cash": shut}, "partial": {"net": 3, "without": ["Cash"]}}, "Not known, the lines with a figure add to 3.0, without 1 line(s)", "not known 3.00 without Cash open", "leaves them out; it is not a total until they have a current balance."), *(({"lines": {"cash": {**known, "low": 3, "high": 4}}, **own}, f"{net:.1f}, {low}.0 to {high}.0", f"{net:.2f} {low}.00 to {high}.00 inferred", None) for own, net, low, high in (({}, 1.5, 3, 4), ({"net": 3.5}, 3.5, 3, 4), ({"net": 2}, 2, 2, 2), ({"net": 42}, 42, 42, 42), ({"net": 42, "low": 40}, 42, 40, 42))),
                                     *(({"lines": {"cash": line}}, "Not known, no current figure", "not known 0.00 without cash open", "is not known until these have a current balance.") for line in (shut, high)), *(({**home(shut), **none}, "1.5, 1.5 to 1.5", "1.50 1.50 to 1.50 open", "leaves them out; it is not a total until they have a current balance.") for none in ({}, {"partial": {"net": None, "without": [""]}}, {"partial": {"low": 1, "high": 2, "note": "reviewed"}})), (home(high), "9.5, 9.5 to 9.5", "9.50 9.50 to 9.50 open", ""), *(({**home(known), "partial": none}, "3.0, 3.0 to 3.0", "3.00 3.00 to 3.00 inferred", None) for none in ({"net": 3, "without": []}, {"net": 3, "without": [" "]}, "home is missing")), *(({**home(shut), "partial": {"net": 0, **names}, **null}, "Not known, the lines with a figure add to 0.0, without 1 line(s)", "not known 0.00 without home open", "leaves them out; it is not a total until they have a current balance.") for names in ({}, {"without": []}, {"without": [""]}) for null in ({}, {"net": None})),
                                     *(({"lines": {"cash": {"mid": mid, "grade": "confirmed"}, "shares": {"mid": 30, "grade": "open"}, **more}, "partial": {"without": names}}, f"Not known, the lines with a figure add to {mid:.1f}, without {said.count(',') + 1} line(s)", f"not known {mid:.2f} without {said} open", "leaves them out; it is not a total until they have a current balance.") for mid, more, names, said in ((100, {}, ["home"], "home, shares"), (1.735, {"gold": shut}, ["car", " ", "boat"], "car, boat, shares, gold"), (1, {"gold": shut}, ["Shares"], "Shares, gold"))), *(({**home(known), "partial": {"without": [line, *again]}}, "Not known, the lines with a figure add to 1.5, without 1 line(s)", f"not known 1.50 without {line} inferred", None) for line, *again in (["home"], ["Cash"], ["home", "home"], ["Cash", "cash", "cash"])), *(({**given, "partial": {"net": net, **names}}, f"Not known, the lines with a figure add to {net}.0, without 0 line(s)" if net or "lines" in given else "Not known, no current figure", f"not known {net}.00 without {grade if net or 'lines' in given else 'any line ' + grade}", None) for given, grade in (({"grade": "open"}, "open"), ({**home(known), "net": None}, "inferred")) for net in (3, 0) for names in ({}, {"without": []}, {"without": [" "]})), ({"lines": {"cash": {**shut, "grade": "inferred"}}, "partial": {"without": ["home"]}}, "Not known, the lines with a figure add to 0.0, without 1 line(s)", "not known 0.00 without home inferred", None),
                                     *(({**part, **more, **null}, "Not known, the lines with a figure add to 3.0, without 1 line(s)", "not known 3.00 without home", note) for null in ({}, {"net": None}) for more, note in (({"grade": "open"}, None), ({"lines": {"cash": shut}}, ""), ({"lines": {"cash": shut, "home": shut}}, ""), ({"lines": {"cash": known}}, None), ({**home(shut), "partial": {"net": 3}}, "leaves them out; it is not a total until they have a current balance."), (home(shut), "leaves them out; it is not a total until they have a current balance."), *(({**ends, **home({**shut, "low": None, "high": "a sample"})}, "leaves them out; it is not a total until they have a current balance.") for ends in ({}, {"low": None, "high": "a sample"}))))):
            page = ar.build({"kind": "person", "title": "a sample", "unit": "USD m", "as_of": "2024-12", "lines": [{"key": k, "label": k.title()} for k in {"cash": 0, **row.get("lines", {})}], "series": [{"year": 2023, "lines": {"cash": known}}, {"year": 2024, **row}]}, "")
            words = lambda form: " ".join(re.sub("<[^>]*>", " ", (re.search(form, page, re.S) or ["", "none"])[1]).split())  # noqa: E731
            self.assertEqual((words('kpi hero">.*?</div>(.*?</div>.*?)</div>').replace(" USD m \u00b7", ","), words("<tr><td[^>]*>(?:<b>)?2024(.*?)</tr>")[:len(said)], words('Low</div>(.*?)</div>'), words("Not known today:</b>[^.]*[.] (.*?)</p>"), page.count('<td class="num"></td>')), (top, said, "0.0" if row.get("net") == 0 else "1.5", "none" if note is None else note and "Today\u2019s figure " + note, abs(len(row.get("lines", ())) - 1)), row)

    def test_a_plan_needs_a_figure_for_today(self):
        """The figure of an earlier year does not stand in for it, also where none has a total."""
        d = json.loads((self.d / "person.json").read_text(encoding="utf-8"))
        for blank in (d["series"][-1:], d["series"]):
            for row in blank:
                row.update(net=" ", low=" ", high=" ", partial={"net": 1, "low": 1, "high": 1, "without": ["funds"]})
            write_json(self.d / "open.json", d); self.refused("today's figure is not known", "arc_render.py", self.d / "open.json", self.d / "open.html", "--forward", FP / "forward-plan.example.json")
        self.assertFalse((self.d / "open.html").exists())

    def test_forward_not_at_today_is_refused(self):
        plan = json.loads((FP / "forward-plan.example.json").read_text(encoding="utf-8"))
        plan["paths"][0]["points"][0] = {"y": 2025, "p10": 9.0, "p50": 9.0, "p90": 9.0}  # today is 4.1, range 3.87 to 4.33
        write_json(self.d / "bad.json", plan)
        code, _, err = run("arc_forward.py", "--check", self.d / "bad.json", "--series", self.d / "person.json")
        self.assertEqual(code, 3)
        code, _, err = run("arc_render.py", self.d / "person.json", self.d / "bad.html", "--forward", self.d / "bad.json")
        self.assertEqual(code, 3)
        self.assertFalse((self.d / "bad.html").exists())

    def test_nothing_is_written_beside_the_scripts(self):
        """The README says so, and Python kept a copy of its own of each script that another one loads. The check draws with the script beside it: with no other module of that name, and with no link to a file elsewhere."""
        there = sorted((own := shutil.copytree(SCRIPTS.parent, self.d / "own", ignore=shutil.ignore_patterns("__pycache__"))).rglob("*"))
        for script, *args in (("arc_render.py", self.d / "person.json", self.d / "own.html"), ("arc_forward.py", "--check", FP / "forward-plan.example.json", "--series", self.d / "person.json")):
            self.assertEqual((subprocess.run([sys.executable, "-I", own / "scripts" / script, *args], capture_output=True).returncode, sorted(own.rglob("*"))), (0, there))
        program = ("import sys; sys.dont_write_bytecode = False; sys.path.insert(0, sys.argv[1]); import arc_render, arc_forward; own = [False, *sys.path]; ways = []\n" "for there in (arc_render, None, object()):\n sys.modules['arc_render'] = there\n ways += [arc_forward.main(sys.argv[2:]), [sys.dont_write_bytecode, *sys.path], sys.modules['arc_render'] is there]\nsys.exit(ways != [0, own, True] * 3)")
        self.assertEqual(subprocess.run([sys.executable, "-c", program, own / "scripts", *args], capture_output=True).returncode, 0)  # a program that uses them keeps its own way, also where another module has that name
        (page := own / "scripts" / "arc_render.py").rename(self.d / "elsewhere"); check = lambda: subprocess.run([sys.executable, "-I", own / "scripts" / script, *args], capture_output=True, text=True); gone = check(); page.symlink_to(self.d / "elsewhere"); linked = check()
        self.assertEqual([(got.returncode, got.stdout, said in got.stderr) for got, said in ((gone, "No such file"), (linked, "is a link to a file elsewhere"))], [(2, "", True)] * 2)

    def test_tokens_that_load_from_elsewhere_are_refused(self):
        (self.d / "t.css").write_text(":root{--bg:#fff} @import 'x.css';", encoding="utf-8")
        code, _, err = run("arc_render.py", self.d / "person.json", self.d / "t.html", "--tokens", self.d / "t.css")
        self.assertEqual(code, 2)

    def test_plan_row_without_milestone_and_past_goal(self):
        plan = json.loads((FP / "forward-plan.example.json").read_text(encoding="utf-8"))
        plan["plan"].append({"year": 2036, "grade": "open"})  # no milestone named: no traceback
        write_json(self.d / "nm.json", plan)
        code, out, err = run("arc_forward.py", "--check", self.d / "nm.json", "--series", self.d / "person.json")
        self.assertEqual(code, 0, err)
        self.assertIn("a milestone with no name", out)
        plan["goal"]["year"] = 2020  # before today (2025): refused as bad input, not silently dropped
        write_json(self.d / "past.json", plan)
        code, _, err = run("arc_forward.py", "--check", self.d / "past.json", "--series", self.d / "person.json")
        self.assertEqual(code, 2)
        self.assertIn("not after today", err)

    def test_plan_sharpen_keeps_only_today(self):
        code, out, _ = run("arc_forward.py", "--check", FP / "forward-plan.example.json", "--series", self.d / "person.json")
        d = json.loads(out)
        # the open 2034 decision, then today's stale Home reading; no history year is listed
        self.assertEqual(len(d["sharpen"]), 2)
        self.assertIn("Home", d["sharpen"][1]["what"])

    def test_conflict_shows_on_the_page(self):
        s = json.loads((self.d / "person.json").read_text(encoding="utf-8"))
        s["conflicts"] = [{"year": 2020, "line": "funds", "difference": 0.5,
                           "kept": {"mid": 1.0, "grade": "confirmed", "basis": "record", "source": "statement", "document": "f.pdf"},
                           "other": {"mid": 1.5, "grade": "inferred", "basis": "user-stated", "source": "interview", "document": None}}]
        write_json(self.d / "cf.json", s)
        code, _, err = run("arc_render.py", self.d / "cf.json", self.d / "cf.html")
        self.assertEqual(code, 0, err)
        html = (self.d / "cf.html").read_text(encoding="utf-8")
        self.assertIn("Readings that disagree", html)
        self.assertIn("+0.50", html)


class Required(unittest.TestCase):
    def test_required_path_known_answer(self):
        # from 4.1 in 2025 to 10 in 2040: r = (10/4.1)^(1/15) - 1 = 6.12% a year; 2030 = 4.1 * 1.0612^5 = 5.52
        pts = {p["y"]: p["m"] for p in af.required_points(2025, 4.1, 2040, 10)}
        self.assertAlmostEqual(pts[2030], 5.52, places=2)
        self.assertEqual(pts[2040], 10.0)
        self.assertEqual([[p["m"] for p in af.required_points(2025, a, 2030.5, 3e-14)][::2] for a in (1e-14, -1e20, af.Typed("1e-9999999"))], [[1e-14, 3e-14], [-1e20, 3e-14], [0, 3e-14]])  # the end was 0, below the mark of the goal; the last stopped with an error of Python's own

    def test_required_path_straight_when_not_positive(self):
        # from -1 in 2025 to 9 in 2035: straight line, 2030 = -1 + 10 * 0.5 = 4
        pts = {p["y"]: p["m"] for p in af.required_points(2025, -1, 2035, 9)}
        self.assertEqual(pts[2030], 4.0)


if __name__ == "__main__":
    unittest.main()
