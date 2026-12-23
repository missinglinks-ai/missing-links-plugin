"""make_docket.py builds every file in one command, creates its folders, and keeps going past a failed step."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import EXAMPLE, FIX, MD

SCRIPT = str(MD / "make_docket.py")


class MakeDocket(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ev = self.tmp / "evidence"
        shutil.copytree(FIX / "first-build" / "evidence", self.ev)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_(self, docket, out, *extra):
        return subprocess.run([sys.executable, SCRIPT, str(self.ev), str(docket), str(out), "--date-order", "dmy",
                               "--today", "2033-05-04", *extra], capture_output=True, encoding="utf-8")

    def test_one_command_builds_everything(self):
        out = self.tmp / "docket" / "nested"
        r = self.run_(EXAMPLE, out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((out / "register.json").exists())
        self.assertTrue((out / "chats" / "WhatsApp Chat with Joss Amberly.tsv").exists())
        self.assertTrue((out / "docket-2033-05-04.html").exists())
        s = json.loads((out / "build-summary.json").read_text(encoding="utf-8"))
        self.assertEqual(s["confidence"]["level"], "low")
        self.assertEqual(s["steps"]["chats"][0]["messages"], 13)
        self.assertIn("How sure: low", r.stdout)
        # a second build on a later day keeps the earlier page
        r = subprocess.run([sys.executable, SCRIPT, str(self.ev), str(EXAMPLE), str(out), "--date-order", "dmy",
                            "--today", "2033-05-05"], capture_output=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((out / "earlier" / "docket-2033-05-04.html").exists())
        self.assertTrue((out / "docket-2033-05-05.html").exists())

    def test_refused_page_still_builds_the_rest_and_says_why(self):
        d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        d["decisions"][0]["grade"] = "confirmed"            # a ruling alone: refused
        bad = self.tmp / "docket.json"
        bad.write_text(json.dumps(d), encoding="utf-8")
        out = self.tmp / "out"
        r = self.run_(bad, out)
        self.assertEqual(r.returncode, 3)
        self.assertIn("Page refused", r.stdout)
        self.assertTrue((out / "register.json").exists())
        self.assertNotIn("Traceback", r.stderr + r.stdout)

    def test_missing_record_is_exit_2_without_traceback(self):
        r = self.run_(self.tmp / "absent.json", self.tmp / "out")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Page not built", r.stdout)
        self.assertNotIn("Traceback", r.stderr + r.stdout)


if __name__ == "__main__":
    unittest.main()
