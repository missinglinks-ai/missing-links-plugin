"""A docket (or register) file of the wrong shape exits 2 with a plain message, never a traceback. Invented data."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import DU, MD

BODIES = ("[]", "[1, 2]", '"x"', "7", "null", '{"meta": 5}', '{"meta": []}', '{"documents": 5}',
          '{"documents": [3]}', '{"hearings": {"a": 1}}', '{"chronology": "x"}', '{"asks": [null]}')


class Shape(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        (self.root / "ev").mkdir()
        self.rec = self.root / "docket.json"

    def go(self, *cmd):
        return subprocess.run([sys.executable, "-B", *map(str, cmd)], capture_output=True, text=True)

    def check(self, r, body):
        self.assertEqual(r.returncode, 2, (body, r.stdout, r.stderr))
        self.assertNotIn("Traceback", r.stderr + r.stdout, body)
        self.assertTrue(r.stderr.strip(), body)

    def test_hearing_log_wrong_shape_exits_2(self):
        for body in BODIES:
            self.rec.write_text(body, encoding="utf-8")
            self.check(self.go(DU / "hearing_log.py", self.rec, "mark-swept", "--swept", "2033-04-01",
                               "--next-check-by", "2033-05-01"), body)

    def test_build_docket_wrong_shape_exits_2(self):
        for body in BODIES:
            self.rec.write_text(body, encoding="utf-8")
            self.check(self.go(MD / "build_docket.py", self.rec, self.root / "o.html", "--today", "2033-05-04"), body)

    def test_make_docket_wrong_shape_exits_2(self):
        for body in BODIES:
            self.rec.write_text(body, encoding="utf-8")
            self.check(self.go(MD / "make_docket.py", self.root / "ev", self.rec, self.root / "out",
                               "--today", "2033-05-04"), body)

    def test_inventory_dedupe_wrong_register_exits_2(self):
        reg = self.root / "reg.json"
        for body in ("{}", '"x"', "7", "null", "[1, 2]", '[null]', '[{"paths": 5}]', '[{"id": "D1", "paths": [3]}]'):
            reg.write_text(body, encoding="utf-8")
            r = self.go(MD / "inventory_dedupe.py", self.root / "ev", reg)
            self.assertNotIn("Traceback", r.stderr, body)
            self.assertIn(r.returncode, (0, 2), (body, r.stderr))
            if body not in ("[]",):
                self.assertEqual(r.returncode, 2, (body, r.stdout, r.stderr))


if __name__ == "__main__":
    unittest.main()
