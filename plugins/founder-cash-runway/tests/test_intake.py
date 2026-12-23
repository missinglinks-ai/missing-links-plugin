"""Tests for `cashplan.py intake`: file, checksum and record in one step. Made-up files only."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True  # keep the package free of __pycache__ (test_hygiene)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "cash-forecast" / "scripts"))
import cashplan  # noqa: E402
import intake  # noqa: E402

TODAY = "2027-01-15"
STATEMENT = b"MADE-UP BANK\nAccount: Household current\nClosing balance 2027-01-14: 9200.00\n"


def plan_doc():
    return {"schema": "cash-plan/1", "currency": "USD", "horizon_months": 12,
            "pots": [{"id": "home", "floor": "0"}], "classes": ["rent"],
            "accounts": [{"id": "current", "name": "Household current", "pot": "home", "kind": "cash",
                          "tier": "day", "balance": "10000", "as_of": "2027-01-10", "grade": "inferred",
                          "basis": "user-stated", "words": "about 10k", "source": "said in chat"}],
            "recurring": [{"id": "rent", "pot": "home", "class": "rent", "amount": "3000", "every": "month",
                           "day": 1, "grade": "confirmed", "source": "made-up lease"}],
            "scenarios": [{"id": "base", "changes": []}]}


def run(argv):
    buf, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
        code = cashplan.main(argv)
    out = buf.getvalue()
    return code, (json.loads(out) if out.strip() else None), err.getvalue()


def snapshot(folder: Path) -> dict:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class IntakeBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "my cash folder"  # a path with a space
        self.dir.mkdir()
        self.plan = self.dir / "plan.json"
        self.plan.write_text(json.dumps(plan_doc()), encoding="utf-8")
        self.store = self.dir / "documents"
        self.upload = Path(self.tmp.name) / "Jan statement.txt"
        self.upload.write_bytes(STATEMENT)

    def tearDown(self):
        self.tmp.cleanup()

    def intake(self, *extra, file=None, account=True):
        argv = ["intake", "--file", str(file or self.upload), "--institution", "Made-up Bank",
                "--from", "uploaded in chat by the user", "--today", TODAY, "--store", str(self.store)]
        if account:
            argv += ["--plan", str(self.plan), "--account", "current", "--balance", "9200", "--as-of", "2027-01-14"]
        return run(argv + list(extra))


class FileAndRecord(IntakeBase):
    def test_one_call_files_and_records_with_the_reading_linked(self):
        code, out, err = self.intake("--period-from", "2026-12-15", "--period-to", "2027-01-14")
        self.assertEqual(code, 0, err)
        r = out["result"]
        folder = self.store / "made-up-bank" / TODAY
        self.assertTrue(r["filed"])
        self.assertEqual(r["path"], f"made-up-bank/{TODAY}/Jan statement.txt")
        self.assertEqual((folder / "Jan statement.txt").read_bytes(), STATEMENT)  # byte for byte
        digest = hashlib.sha256(STATEMENT).hexdigest()
        self.assertEqual(r["sha256"], digest)
        self.assertEqual(r["reading"]["source"], f"made-up-bank/{TODAY}/Jan statement.txt (sha256 {digest[:12]})")
        self.assertEqual((r["previous"]["balance"], r["difference"]), ("10000", "-800.00"))
        plan = json.loads(self.plan.read_text())
        self.assertEqual((plan["accounts"][0]["balance"], plan["accounts"][0]["grade"]), ("9200", "confirmed"))
        prov = (folder / "PROVENANCE.txt").read_text()
        self.assertIn("source: uploaded in chat by the user | received: 2027-01-15 | file: Jan statement.txt", prov)
        self.assertIn(f"run: {out['run_id']}", prov)
        row = json.loads((self.store / "index.jsonl").read_text().splitlines()[0])
        self.assertEqual(row["readings"][0]["account"], "current")
        self.assertEqual(row["period"], ["2026-12-15", "2027-01-14"])

    def test_sums_are_sha256sum_c_format(self):
        self.intake()
        folder = self.store / "made-up-bank" / TODAY
        lines = (folder / "SHA256SUMS").read_text().splitlines()
        names = sorted(p.name for p in folder.iterdir() if p.name not in ("SHA256SUMS", "PROVENANCE.txt"))
        self.assertEqual([ln.split(" *", 1)[1] for ln in lines], names)
        for ln in lines:
            h, name = ln.split(" *", 1)
            self.assertEqual(h, hashlib.sha256((folder / name).read_bytes()).hexdigest())
        tool = shutil.which("sha256sum")
        if tool:
            r = subprocess.run([tool, "-c", "SHA256SUMS"], cwd=folder, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_file_only(self):
        code, out, _ = self.intake(account=False)
        self.assertEqual(code, 0)
        self.assertEqual(out["result"]["note"], "filed; no balance recorded")
        self.assertEqual(json.loads(self.plan.read_text())["accounts"][0]["balance"], "10000")


class Dedupe(IntakeBase):
    def test_honours_a_folder_that_has_only_sha256sums(self):
        old = self.store / "made-up-bank" / "2026-12-01"
        old.mkdir(parents=True)
        (old / "statement.txt").write_bytes(STATEMENT)
        (old / "SHA256SUMS").write_text(f"{hashlib.sha256(STATEMENT).hexdigest()} *statement.txt\n")
        sums_before = (old / "SHA256SUMS").read_bytes()
        code, out, _ = self.intake()
        self.assertEqual(code, 0)
        r = out["result"]
        self.assertFalse(r["filed"])
        self.assertEqual(r["already_filed"], "already filed on 2026-12-01 at made-up-bank/2026-12-01/statement.txt")
        self.assertFalse((self.store / "made-up-bank" / TODAY).exists())
        self.assertEqual(r["reading"]["value"], "9200")  # the reading is still recorded
        self.assertEqual((old / "SHA256SUMS").read_bytes(), sums_before)  # an old folder's list is never rewritten
        self.assertTrue(intake.verify(self.store)[1])

    def test_honours_an_older_folder_layout(self):
        # Seen on a real store: a list of originals only, text copies named after the stem
        # (statement.txt, statement.raw.txt beside statement.pdf), a provenance note, and an
        # older per-file checksum file. All of it verifies clean; a stray file does not.
        old = self.store / "made-up-bank" / "2026-09-28"
        old.mkdir(parents=True)
        pdf, other = b"%PDF-1.4 made-up statement\n", b"%PDF-1.4 second made-up statement\n"
        (old / "May statement.pdf").write_bytes(pdf)
        (old / "May statement.txt").write_text("text copy\n")
        (old / "May statement.raw.txt").write_text("raw text copy\n")
        (old / "PROVENANCE.txt").write_text("source: made-up note\n")
        (old / "SHA256SUMS").write_text(f"{hashlib.sha256(pdf).hexdigest()} *May statement.pdf\n")
        (old / "June statement.pdf").write_bytes(other)
        (old / "June statement.pdf.sha256").write_text(f"{hashlib.sha256(other).hexdigest()}  June statement.pdf\n")
        report, clean = intake.verify(self.store)
        self.assertTrue(clean, report)
        self.assertEqual(report[0]["text_copies_not_checksummed"], ["May statement.raw.txt", "May statement.txt"])
        upload = Path(self.tmp.name) / "again.pdf"
        upload.write_bytes(other)
        code, out, _ = run(["intake", "--store", str(self.store), "--institution", "Made-up Bank",
                            "--from", "made-up test", "--file", str(upload), "--today", TODAY])
        self.assertEqual(code, 0)
        self.assertEqual(out["result"]["already_filed"],
                         "already filed on 2026-09-28 at made-up-bank/2026-09-28/June statement.pdf")
        (old / "stray.bin").write_bytes(b"x")
        report, clean = intake.verify(self.store)
        self.assertFalse(clean)
        self.assertEqual(report[0]["unlisted"], ["stray.bin"])

    def test_same_name_different_bytes_gets_a_suffix(self):
        self.intake(account=False)
        other = Path(self.tmp.name) / "other" / "Jan statement.txt"
        other.parent.mkdir()
        other.write_bytes(STATEMENT + b"page 2\n")
        code, out, _ = self.intake(file=other, account=False)
        self.assertEqual(code, 0)
        self.assertEqual(out["result"]["path"], f"made-up-bank/{TODAY}/Jan statement-2.txt")
        folder = self.store / "made-up-bank" / TODAY
        self.assertEqual((folder / "Jan statement.txt").read_bytes(), STATEMENT)
        self.assertEqual((folder / "PROVENANCE.txt").read_text().count("source: "), 2)


class AllOrNothing(IntakeBase):
    def test_refused_reading_leaves_the_store_byte_identical(self):
        self.intake(account=False)  # an earlier document already filed
        doc = plan_doc()
        doc["accounts"][0].update({"grade": "confirmed", "basis": "live", "words": None})
        self.plan.write_text(json.dumps(doc))
        before, plan_before = snapshot(self.store), self.plan.read_bytes()
        second = Path(self.tmp.name) / "Feb statement.txt"
        second.write_bytes(b"MADE-UP BANK\nClosing 9100\n")
        code, out, _ = self.intake(file=second)  # a statement may not replace a live reading
        self.assertEqual(code, 3)
        self.assertTrue(out["result"]["rolled_back"])
        self.assertEqual(snapshot(self.store), before)
        self.assertEqual(self.plan.read_bytes(), plan_before)
        self.assertFalse((self.dir / "register.jsonl").exists())

    def test_eight_digit_account_refused(self):
        code, _, err = run(["intake", "--file", str(self.upload), "--institution", "x", "--from", "y", "--store", str(self.store),
                            "--plan", str(self.plan), "--account", "12345678", "--balance", "1",
                            "--as-of", TODAY, "--today", TODAY])
        self.assertEqual(code, 2)
        self.assertIn("never an account number", err)
        self.assertFalse(self.store.exists())

    def test_folder_or_link_refused(self):
        code, _, _ = self.intake(file=self.dir, account=False)
        self.assertEqual(code, 2)
        link = Path(self.tmp.name) / "link.txt"
        try:
            os.symlink(self.upload, link)
        except (OSError, NotImplementedError):
            self.skipTest("this system cannot make a symbolic link")
        code, _, _ = self.intake(file=link, account=False)
        self.assertEqual(code, 2)
        self.assertFalse(self.store.exists())


class VerifyIndexCoverage(IntakeBase):
    def test_verify_catches_changed_and_missing(self):
        self.intake(account=False)
        second = Path(self.tmp.name) / "b.txt"
        second.write_bytes(b"made-up second document\n")
        self.intake(file=second, account=False)
        code, out, _ = run(["intake", "--verify", "--store", str(self.store)])
        self.assertEqual(code, 0)
        folder = self.store / "made-up-bank" / TODAY
        (folder / "Jan statement.txt").write_bytes(b"altered")
        (folder / "b.txt").unlink()
        code, out, _ = run(["intake", "--verify", "--store", str(self.store)])
        self.assertEqual(code, 3)
        row = out["result"]["folders"][0]
        self.assertEqual((row["changed"], row["missing"]), (["Jan statement.txt"], ["b.txt"]))

    def test_index_rebuilds_from_the_folders(self):
        self.intake("--period-from", "2026-12-15", "--period-to", "2027-01-14")
        kept = (self.store / "index.jsonl").read_text()
        (self.store / "index.jsonl").unlink()
        intake.write_index(self.store)
        self.assertEqual((self.store / "index.jsonl").read_text(), kept)

    def test_coverage_gap_is_reported_and_asked_for(self):
        oct_ = Path(self.tmp.name) / "oct.txt"
        oct_.write_bytes(b"made-up October statement\n")
        self.intake("--period-from", "2026-12-15", "--period-to", "2027-01-14")
        code, out, _ = self.intake("--period-from", "2026-10-01", "--period-to", "2026-11-30", "--replace",
                                   file=oct_)
        self.assertEqual(code, 0)
        gaps = [(g["from"], g["to"]) for g in out["result"]["coverage_gaps"]]
        # 12 months back from 15 Jan 2027 starts 16 Jan 2026; covered 1 Oct-30 Nov and 15 Dec-14 Jan.
        self.assertEqual(gaps, [("2026-01-16", "2026-09-30"), ("2026-12-01", "2026-12-14")])
        code, out, _ = run(["sharpen", "--plan", str(self.plan), "--today", TODAY])
        asks = [i["why"] for i in out["result"]["sharpen"] if i["kind"] == "coverage"]
        self.assertIn("no statement on file covers 2026-12-01 to 2026-12-14", asks)


if __name__ == "__main__":
    unittest.main()
