"""register.py writes the working folder from plain arguments; the register is append-only."""
import json
import tempfile
import unittest
from pathlib import Path

from _util import run


class Register(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.f = Path(self.tmp.name) / "me"

    def tearDown(self):
        self.tmp.cleanup()

    def test_init_add_build(self):
        code, _, err = run("register.py", "init", "--folder", self.f, "--currency", "GBP", "--as-of", "2026-11", "--birth", "1990-06",
                           "--lines", "cash:Cash,funds:Funds", "--today", "2026-12-20")
        self.assertEqual(code, 0, err)
        code, _, err = run("register.py", "add", "--folder", self.f,
                           "--reading", "2024|cash|8000|10000|12000|inferred|memory|interview",
                           "--reading", "2026|cash|20000|20000|20000|confirmed|record|bank app|2026-11-28",
                           "--reading", "2026|funds|50000|50000|50000|confirmed|record|platform statement|2026-11-28",
                           "--today", "2026-12-20")
        self.assertEqual(code, 0, err)
        self.assertEqual(len((self.f / "rows.jsonl").read_text(encoding="utf-8").splitlines()), 3)
        code, out, err = run("series_build.py", "--rows", self.f / "rows.jsonl", "--meta", self.f / "meta.json", "--fx", self.f / "fx.json")
        self.assertEqual(code, 0, err)
        d = json.loads(out)
        # today: 20 + 50 = 70 thousand, all confirmed and read 2 days before 30 Nov -> high
        self.assertEqual(d["series"][-1]["net"], 70.0)
        self.assertEqual(d["confidence"]["today"]["level"], "high")
        # funds has no figure before 2026: open, first on the list
        self.assertEqual(d["gaps"][0]["effect"], "Not known:")

    def test_remembered_figure_cannot_be_confirmed(self):
        run("register.py", "init", "--folder", self.f, "--currency", "GBP", "--as-of", "2026-11", "--lines", "cash:Cash")
        code, _, _ = run("register.py", "add", "--folder", self.f, "--reading", "2024|cash|1|1|1|confirmed|memory|interview")
        self.assertEqual(code, 2)
        self.assertEqual((self.f / "rows.jsonl").read_text(encoding="utf-8"), "")

    def test_init_does_not_overwrite(self):
        args = ("init", "--folder", self.f, "--currency", "GBP", "--as-of", "2026-11", "--lines", "cash:Cash")
        self.assertEqual(run("register.py", *args)[0], 0)
        self.assertEqual(run("register.py", *args)[0], 2)

    def init(self):
        code, _, err = run("register.py", "init", "--folder", self.f, "--currency", "GBP", "--as-of", "2026-11",
                           "--lines", "cash:Cash:liquid,home:Home", "--today", "2026-12-20")
        self.assertEqual(code, 0, err)

    def add(self, *readings, doc=None):
        args = ["add", "--folder", self.f, "--today", "2026-12-20"]
        for r in readings:
            args += ["--reading", r]
        if doc:
            args += ["--document", doc]
        return run("register.py", *args)

    def test_confirmed_needs_a_document_or_live_basis(self):
        self.init()
        for basis in ("estimate", "user-stated", "memory", "interpolated"):
            code, _, err = self.add(f"2020|cash|1|1|1|confirmed|{basis}|my guess")
            self.assertEqual(code, 2, basis)
        self.assertEqual((self.f / "rows.jsonl").read_text(encoding="utf-8"), "")
        code, _, _ = self.add("2020|cash|1|1|1|inferred|memory|interview")
        self.assertEqual(code, 0)
        self.assertIn('"basis": "user-stated"', (self.f / "rows.jsonl").read_text(encoding="utf-8"))

    def test_impossible_and_future_dates_are_refused_and_nothing_is_written(self):
        self.init()
        for bad in ("2031|cash|1|1|1|inferred|user-stated|x",                 # a year after today
                    "2026|cash|1|1|1|confirmed|record|x|2026-13-45",          # no 13th month
                    "2026|cash|1|1|1|confirmed|record|x|2027-03-01",          # dated after today (20 Dec 2026)
                    "2024|cash|1|1|1|confirmed|record|x|2023-06-30"):         # dated before the year it reads
            code, _, err = self.add(bad)
            self.assertEqual(code, 2, bad)
            self.assertIn("error", err)
        self.assertEqual((self.f / "rows.jsonl").read_text(encoding="utf-8"), "")

    def test_document_is_named_and_hashed_not_copied(self):
        self.init()
        paper = Path(self.tmp.name) / "statement-2025.pdf"
        paper.write_bytes(b"abc")
        code, out, err = self.add("2025|cash|900|900|900|confirmed|record|bank statement|2026-01-05", doc=paper)
        self.assertEqual(code, 0, err)
        row = json.loads((self.f / "rows.jsonl").read_text(encoding="utf-8"))
        # sha256("abc") is the well-known ba7816bf...15ad
        self.assertEqual(row["document"], {"name": "statement-2025.pdf",
                                           "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"})
        self.assertFalse((self.f / "statement-2025.pdf").exists())
        self.assertEqual(json.loads(out)["run_id"][:3], "rg-")

    def test_a_paper_is_stamped_only_on_the_reading_it_supports(self):
        # cold run 3 found --document stamped on every reading of a batch; the gaps list then called papers "in hand"
        self.init()
        paper = Path(self.tmp.name) / "broker-2020.txt"
        paper.write_bytes(b"abc")
        code, _, err = self.add("2020|cash|1|1|1|confirmed|record|statement", "2021|cash|2|2|2|inferred|user-stated|x", doc=paper)
        self.assertEqual(code, 2)
        self.assertIn("doc=PATH", err)
        self.assertEqual((self.f / "rows.jsonl").read_text(encoding="utf-8"), "")
        code, _, err = self.add(f"2020|cash|1|1|1|confirmed|record|statement|doc={paper}", "2021|cash|2|2|2|inferred|user-stated|x")
        self.assertEqual(code, 0, err)
        rows = [json.loads(x) for x in (self.f / "rows.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(rows[0]["document"]["name"], "broker-2020.txt")
        self.assertNotIn("document", rows[1])

    def test_line_opened_and_liquid(self):
        self.init()
        code, out, err = run("register.py", "line", "--folder", self.f, "--key", "home", "--opened", "2019", "--liquid", "no",
                             "--today", "2026-12-20")
        self.assertEqual(code, 0, err)
        meta = json.loads((self.f / "meta.json").read_text(encoding="utf-8"))
        home = next(x for x in meta["lines"] if x["key"] == "home")
        self.assertEqual((home["opened"], home["liquid"]), (2019, False))
        self.assertEqual(meta["lines"][0]["liquid"], True)  # from init's cash:Cash:liquid
        code, _, _ = run("register.py", "line", "--folder", self.f, "--key", "home", "--opened", "2030", "--today", "2026-12-20")
        self.assertEqual(code, 2)

    def test_void_corrects_without_editing(self):
        self.init()
        self.add("2025|cash|900|900|900|inferred|user-stated|x")
        code, out, err = run("register.py", "void", "--folder", self.f, "--row", "1", "--reason", "wrong year", "--today", "2026-12-20")
        self.assertEqual(code, 0, err)
        lines = (self.f / "rows.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(json.loads(lines[1]), {"type": "void", "row": 1, "reason": "wrong year"})
        self.assertEqual(run("register.py", "void", "--folder", self.f, "--row", "9")[0], 2)


if __name__ == "__main__":
    unittest.main()
