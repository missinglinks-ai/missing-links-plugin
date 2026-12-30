import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import FIX, MD

SCRIPT = str(MD / "inventory_dedupe.py")


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)


class Inventory(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ev = self.tmp / "evidence"
        shutil.copytree(FIX / "first-build" / "evidence", self.ev)
        self.reg = self.tmp / "register.json"

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_known_answer_first_run(self):
        # Worked by hand: the fixture holds 8 files (6 in chat-keeper, transcripts.md, the copy).
        # "will page (copy).txt" has the same bytes as
        # DOC-20330305-WA0002.txt, so 7 unique. Audio: the two .opus files -> V001, V002.
        # Papers in relative-path order: chat-keeper/DOC..WA0001 -> D001, DOC..WA0002 (first path
        # of the duplicate pair sorts before "will page") -> D002, DOC..WA0005 -> D003,
        # chat-keeper/WhatsApp Chat... is a chat export -> C1, transcripts.md -> D004.
        r = run(str(self.ev), str(self.reg), "--now", "2033-03-15T00:00:00Z")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual((out["files_seen"], out["unique"]), (8, 7))
        self.assertEqual(out["added"], ["D001", "D002", "D003", "V001", "V002", "C1", "D004"])  # path order
        rows = {x["id"]: x for x in json.loads(self.reg.read_text(encoding="utf-8"))}
        self.assertEqual(rows["D002"]["copies"], 2)
        self.assertEqual(rows["C1"]["name"], "WhatsApp Chat with Joss Amberly.txt")
        self.assertEqual(rows["C1"]["kind"], "chat")
        for k in ("run_id", "inputs_sha256", "generated_at"):
            self.assertIn(k, out)

    def test_second_run_over_grown_folder_keeps_every_id(self):
        run(str(self.ev), str(self.reg))
        before = {x["sha"]: x["id"] for x in json.loads(self.reg.read_text(encoding="utf-8"))}
        reg = json.loads(self.reg.read_text(encoding="utf-8"))
        reg[0]["restricted"] = True  # a hand-added field must survive
        self.reg.write_text(json.dumps(reg), encoding="utf-8")
        # A file whose name sorts FIRST is added: a sort-by-name numbering would shift every ID.
        (self.ev / "AAA new order.txt").write_text("order of 14 April", encoding="utf-8")
        (self.ev / "aaa voice.opus").write_bytes(b"new audio")
        r = run(str(self.ev), str(self.reg))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["added"], ["D005", "V003"])
        after = {x["sha"]: x["id"] for x in json.loads(self.reg.read_text(encoding="utf-8"))}
        for sha, rid in before.items():
            self.assertEqual(after[sha], rid)
        self.assertTrue(json.loads(self.reg.read_text(encoding="utf-8"))[0]["restricted"])

    def test_removed_file_is_kept_and_marked(self):
        run(str(self.ev), str(self.reg))
        (self.ev / "transcripts.md").unlink()
        r = run(str(self.ev), str(self.reg))
        self.assertEqual(json.loads(r.stdout)["now_missing"], ["D004"])

    def test_bad_input(self):
        self.assertEqual(run(str(self.tmp / "nope"), str(self.reg)).returncode, 2)

    def test_missing_output_folder_is_created(self):
        reg = self.tmp / "new" / "deeper" / "register.json"
        r = run(str(self.ev), str(reg))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(reg.exists())
        self.reg.write_text("not json", encoding="utf-8")
        r = run(str(self.ev), str(self.reg))
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stderr)
        self.reg.write_text("{not json", encoding="utf-8")
        self.assertEqual(run(str(self.ev), str(self.reg)).returncode, 2)

    def test_a_bad_register_is_refused_also_with_python_O(self):
        for bad in ("{}", '[{"sha": "x", "id": "X9"}]', '[{"sha": "x", "id": "D1", "paths": 5}]'):
            self.reg.write_text(bad, encoding="utf-8")
            r = subprocess.run([sys.executable, "-O", SCRIPT, str(self.ev), str(self.reg)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, bad + r.stderr)
            self.assertNotIn("Traceback", r.stderr)
            self.assertEqual(self.reg.read_text(encoding="utf-8"), bad)


if __name__ == "__main__":
    unittest.main()
