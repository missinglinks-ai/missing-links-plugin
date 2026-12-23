# Every chat line, name and date in this file and in the fixtures is made up.
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import FIX, MD

SCRIPT = str(MD / "parse_chat_export.py")
ANDROID = FIX / "first-build" / "evidence" / "chat-keeper" / "WhatsApp Chat with Joss Amberly.txt"
IPHONE = FIX / "update" / "new-evidence" / "chat-lawyer-mobile" / "WhatsApp Chat with Counsel Neema Okafor.txt"


def run(*args):
    r = subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, encoding="utf-8")
    return r, (json.loads(r.stdout) if r.returncode == 0 else None)


class OutputFolder(unittest.TestCase):
    def test_tsv_folder_is_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            tsv = Path(tmp) / "new" / "chats" / "keeper.tsv"
            r, out = run(str(ANDROID), "--date-order", "dmy", "--tsv", str(tsv))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(tsv.exists())

    def test_lawyer_mobile_number_is_in_the_fixture(self):
        self.assertIn("ending 5126", IPHONE.read_text(encoding="utf-8"))


class DashShape(unittest.TestCase):
    def test_known_answer(self):
        # Worked by hand from the fixture: 14 lines, one is a continuation ("keeps the big book..."),
        # so 13 messages; line 1 is a system line; attachments: WA0001, WA0002, WA0003, WA0005,
        # WA0004 (5 files) plus one "<Media omitted>".
        r, out = run(str(ANDROID), "--date-order", "dmy", "--media-dir", str(ANDROID.parent),
                     "--number-last4", "3318", "--now", "2033-03-15T00:00:00Z")
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = out["rows"]
        self.assertEqual(out["messages"], 13)
        self.assertEqual(out["attachments"], 5)
        self.assertEqual(out["attachments_missing"], [])
        self.assertTrue(rows[0]["system"])
        self.assertEqual(rows[0]["speaker"], "")
        self.assertEqual(rows[1]["time"], "2033-03-02T10:14:00")
        self.assertEqual(rows[1]["speaker"], "Joss Amberly")
        self.assertEqual(rows[2]["file"], "DOC-20330302-WA0001.txt")
        self.assertEqual(rows[2]["media_type"], "document")
        self.assertTrue(rows[4]["text"].endswith("keeps the big book, they can print a new one."))
        self.assertIn("\n", rows[4]["text"])
        audio = [r for r in rows if r["media_type"] == "audio"]
        self.assertEqual([a["file"] for a in audio], ["PTT-20330306-WA0003.opus", "PTT-20330310-WA0004.opus"])
        self.assertEqual(rows[11]["media_type"], "omitted")

    def test_same_file_other_order_is_refused_not_guessed(self):
        # 13/03 cannot be month 13: with --date-order mdy the script must stop, not guess.
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "c.txt"
            p.write_text("13/03/2033, 09:00 - A: hi\n", encoding="utf-8")
            r, _ = run(str(p), "--date-order", "mdy")
            self.assertEqual(r.returncode, 2)
            self.assertIn("date-order", r.stderr)

    def test_date_order_is_required(self):
        r, _ = run(str(ANDROID))
        self.assertEqual(r.returncode, 2)

    def test_am_pm_and_two_digit_year(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "c.txt"
            p.write_text("3/21/33, 2:05\u202fpm - Ana Pell: see you\n3/21/33, 12:10 am - Ana Pell: late\n",
                         encoding="utf-8")
            r, out = run(str(p), "--date-order", "mdy")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual([x["time"] for x in out["rows"]], ["2033-03-21T14:05:00", "2033-03-21T00:10:00"])


class BracketShape(unittest.TestCase):
    def test_known_answer(self):
        # 6 lines, the last is a continuation -> 5 messages, one attachment (a photo) present on disk.
        with tempfile.TemporaryDirectory() as t:
            tsv = Path(t) / "lawyer.tsv"
            r, out = run(str(IPHONE), "--date-order", "dmy", "--media-dir", str(IPHONE.parent), "--tsv", str(tsv))
            self.assertEqual(r.returncode, 0, r.stderr)
            rows = out["rows"]
            self.assertEqual(out["messages"], 5)
            self.assertEqual(rows[0]["time"], "2033-04-14T18:02:11")
            self.assertEqual(rows[3]["file"], "00000007-PHOTO-2033-04-14-18-05-30.jpg")
            self.assertEqual(rows[3]["media_type"], "image")
            self.assertTrue(rows[3]["media_found"])
            self.assertIn("certified death certificate", rows[4]["text"])
            lines = tsv.read_text(encoding="utf-8").splitlines()
            self.assertEqual(lines[0], "time\tspeaker\tmedia_type\tfile\ttext")
            self.assertEqual(len(lines), 6)

    def test_missing_media_is_reported(self):
        with tempfile.TemporaryDirectory() as t:
            r, out = run(str(IPHONE), "--date-order", "dmy", "--media-dir", t)
            self.assertEqual(out["attachments_missing"], ["00000007-PHOTO-2033-04-14-18-05-30.jpg"])

    def test_not_a_chat(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.txt"
            p.write_text("just some notes\nno timestamps\n", encoding="utf-8")
            r, _ = run(str(p), "--date-order", "dmy")
            self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
