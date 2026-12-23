"""Every script answers --help; optional helpers exit 2 with a plain sentence when their software is absent."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import DU, MD

ALL = [MD / f for f in ("inventory_dedupe.py", "parse_chat_export.py", "build_docket.py", "make_docket.py",
                        "transcribe_voice.py", "to_pdf.py", "render_pages.py")] + [DU / "hearing_log.py", DU / "payment_ledger.py"]
OPTIONAL = {"transcribe_voice.py": "faster_whisper", "to_pdf.py": "playwright", "render_pages.py": "fitz"}


def without(module, script, args):
    """Run a script as if `module` were not installed (sys.modules entry set to None)."""
    code = (f"import sys, runpy; sys.modules[{module!r}] = None; sys.argv = {[str(script)] + args!r}; "
            f"runpy.run_path({str(script)!r}, run_name='__main__')")
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)


class Help(unittest.TestCase):
    def test_help(self):
        for s in ALL:
            r = subprocess.run([sys.executable, str(s), "--help"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, s.name)
            self.assertIn("usage", r.stdout.lower(), s.name)


class OptionalHelpers(unittest.TestCase):
    def test_absent_dependency_exits_2_and_installs_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / "x.pdf"
            f.write_bytes(b"%PDF-1.4")
            h = Path(t) / "x.html"
            h.write_text("<p>x</p>", encoding="utf-8")
            args = {"transcribe_voice.py": [t, "xx"], "to_pdf.py": [str(h), str(Path(t) / "o.pdf")],
                    "render_pages.py": [str(f), t]}
            for name, mod in OPTIONAL.items():
                r = without(mod, MD / name, args[name])
                self.assertEqual(r.returncode, 2, f"{name}: {r.stderr}")
                self.assertIn("not installed", r.stderr)
                self.assertIn("Nothing was installed", r.stderr)


class TranscriptResume(unittest.TestCase):
    def test_names_with_spaces_are_kept_whole(self):
        sys.path.insert(0, str(MD))
        import transcribe_voice as tv
        lines = ["\n", "=== voice note from Joss.opus  (12s, forced cs) ===\n", "text\n",
                 "=== PTT-20330310-WA0007.opus  (4s, forced cs) ===\n", "=== not a header\n"]
        self.assertEqual(tv.done_names(lines), {"voice note from Joss.opus", "PTT-20330310-WA0007.opus"})


class NoTracebacks(unittest.TestCase):
    def test_bad_input_is_one_line_exit_2(self):
        with tempfile.TemporaryDirectory() as t:
            missing = str(Path(t) / "absent")
            cases = [[MD / "inventory_dedupe.py", missing, str(Path(t) / "r.json")],
                     [MD / "parse_chat_export.py", missing + ".txt", "--date-order", "dmy"],
                     [MD / "build_docket.py", missing + ".json", str(Path(t) / "p.html")],
                     [MD / "make_docket.py", missing, missing + ".json", str(Path(t) / "out"), "--date-order", "dmy"],
                     [DU / "hearing_log.py", missing + ".json", "mark-swept", "--swept", "2033-04-20",
                      "--next-check-by", "2033-05-01"]]
            for c in cases:
                r = subprocess.run([sys.executable, *map(str, c)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 2, f"{c[0].name}: {r.stdout} {r.stderr}")
                self.assertNotIn("Traceback", r.stderr, c[0].name)


if __name__ == "__main__":
    unittest.main()
