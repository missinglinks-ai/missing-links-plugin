"""Tests for arc_render.py and arc_forward.py: the page is self-contained, the forward plan starts at today, refusals hold."""
import json
import tempfile
import unittest
from pathlib import Path

from _util import CA, FP, LA, run, write_json, write_jsonl

import arc_forward as af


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

    def test_forward_not_at_today_is_refused(self):
        plan = json.loads((FP / "forward-plan.example.json").read_text(encoding="utf-8"))
        plan["paths"][0]["points"][0] = {"y": 2025, "p10": 9.0, "p50": 9.0, "p90": 9.0}  # today is 4.1, range 3.87 to 4.33
        write_json(self.d / "bad.json", plan)
        code, _, err = run("arc_forward.py", "--check", self.d / "bad.json", "--series", self.d / "person.json")
        self.assertEqual(code, 3)
        code, _, err = run("arc_render.py", self.d / "person.json", self.d / "bad.html", "--forward", self.d / "bad.json")
        self.assertEqual(code, 3)
        self.assertFalse((self.d / "bad.html").exists())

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

    def test_required_path_straight_when_not_positive(self):
        # from -1 in 2025 to 9 in 2035: straight line, 2030 = -1 + 10 * 0.5 = 4
        pts = {p["y"]: p["m"] for p in af.required_points(2025, -1, 2035, 9)}
        self.assertEqual(pts[2030], 4.0)


if __name__ == "__main__":
    unittest.main()
