"""A cited paper must exist in the evidence folder before an entry is treated as established.
All content here is fictional. Runs the build script as a user would and reads its JSON summary."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import MD

SCRIPT = str(MD / "build_docket.py")


def entry(i, cites):
    return {"id": f"E{i:02d}", "date": f"2033-02-{i:02d}", "what": "fictional event", "grade": "confirmed",
            "basis": "document", "evidence": cites, "matter": "general", "support_checked_by": "fictional reviewer"}


def run(files, entries, documents):
    """files: {relative name: text or None for an empty file}; returns (summary dict, exit code)."""
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        ev = root / "evidence"
        ev.mkdir()
        for name, text in files.items():
            (ev / name).write_text(text or "", encoding="utf-8")
        d = {"meta": {"last_swept": "2033-05-01", "evidence_dir": "evidence", "title": "fictional"},
             "documents": documents, "chronology": entries, "decisions": [], "gaps": []}
        (root / "docket.json").write_text(json.dumps(d), encoding="utf-8")
        r = subprocess.run([sys.executable, "-B", SCRIPT, str(root / "docket.json"), str(root / "out.html"),
                            "--today", "2033-05-04"], capture_output=True, text=True)
        return (json.loads(r.stdout) if r.stdout.strip() else {}), r.returncode


def level_of(summary, ref):
    return {e["ref"]: e for e in summary["confidence"].get("entries", [])}.get(ref, {}).get("level")


class CitationMustExist(unittest.TestCase):
    DOCS = [{"id": "D1", "file": "present.txt"}, {"id": "D2", "file": "ghost-paper.txt"},
            {"id": "D3", "file": "blank.txt"}, {"id": "D4", "file": "../outside.txt"}]
    FILES = {"present.txt": "fictional paper text", "blank.txt": None}

    def test_missing_cited_file_is_low_and_listed_first(self):
        s, rc = run(self.FILES, [entry(i, ["D2"]) for i in range(1, 11)], self.DOCS)
        self.assertEqual(rc, 0)
        self.assertEqual(level_of(s, "E01"), "low")
        self.assertNotEqual(s["confidence"]["level"], "high")          # ten "confirmed" lines on a ghost paper
        self.assertEqual(s["what_would_make_this_real"][0]["item"], "ghost-paper.txt")

    def test_empty_file_no_citation_and_escaping_path_are_low(self):
        for cites, why in ((["D3"], "empty file"), ([], "no citation"), (["D4"], "outside the evidence folder")):
            s, _ = run(self.FILES, [entry(1, cites)], self.DOCS)
            self.assertEqual(level_of(s, "E01"), "low", why)
            if cites == ["D4"]:
                self.assertIn(why, json.dumps(s["confidence"]["entries"][0]["failed"]))

    def test_support_read_can_be_high_and_unchecked_support_never_is(self):
        s, _ = run(self.FILES, [entry(i, ["D1"]) for i in range(1, 11)], self.DOCS)
        self.assertEqual((level_of(s, "E01"), s["confidence"]["level"]), ("high", "high"))
        self.assertEqual(s["confidence"]["entries"][0]["support"], "checked by fictional reviewer")
        rows = [{k: v for k, v in entry(i, ["D1"]).items() if k != "support_checked_by"} for i in range(1, 11)]
        s, _ = run(self.FILES, rows, self.DOCS)
        self.assertEqual(s["confidence"]["entries"][0]["support"], "needs reading")
        self.assertEqual((level_of(s, "E01") == "high", s["confidence"]["level"] == "high"), (False, False))
        self.assertEqual(s["confidence"]["weight_by_grade"]["confirmed"], 0.0)


if __name__ == "__main__":
    unittest.main()
