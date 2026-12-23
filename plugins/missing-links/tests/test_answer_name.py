#!/usr/bin/env python3
"""The answer-name step: the name and the at of a person's answer, before it is written.

  python3 plugins/missing-links/tests/test_answer_name.py
Run from the repository root. The fixtures hold short stamps and hex pieces, so no
long run of digits or letters sits here. No test may print a path, a key or a file
name a script refused, so each refusal test also asserts the key is absent.
"""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import unittest
import unittest.mock
from datetime import datetime, timezone
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
ROOT = PLUGIN.parent.parent
ANSWER_SCRIPT = PLUGIN / "skills" / "missing-links" / "scripts" / "answer_name.py"
ANSWER_MD = PLUGIN / "skills" / "missing-links" / "references" / "answer-name.md"
DIRECTORY = ROOT / "directory" / "missing-links"


def load_module(path, name):
    """Load one of the scripts in-process, so its inputs can be faked in a test."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_script(names, key, kind):
    """Run the naming step as the chat does: the lane's names on standard input,
    one per line, and no folder path."""
    return subprocess.run([sys.executable, "-B", str(ANSWER_SCRIPT), key, kind],
                          input="".join(n + "\n" for n in names),
                          capture_output=True, text=True)


class AnswerName(unittest.TestCase):
    """The naming step: never a name before the key's newest answer, never a name
    the lane already holds, and only the key's own answers counted, by one full
    match on the whole name."""

    KEY = "report-20261215-0724-login"

    @classmethod
    def setUpClass(cls):
        cls.mod = load_module(ANSWER_SCRIPT, "answer_name_under_test")

    @staticmethod
    def moment(second, fraction=0.0):
        """07:30:<second>.<fraction> on 15 Dec 2026, UTC: the moment of a tap."""
        return datetime(2026, 12, 15, 7, 30, second,
                        int(fraction * 1_000_000), tzinfo=timezone.utc)

    def test_two_answers_of_one_key_never_share_a_second(self):
        # The person taps Still broken, then It works, inside one second: the second
        # answer takes the next second, so two answers of one key from one chat never
        # share a second. Between two chats no order is promised (the pack's tie rule).
        names = [self.KEY + ".still-failing-20261215-073001-0f1e." "md"]
        waits = []
        out = self.mod.decide(names, self.KEY, "accepted",
                              self.moment(1, 0.5), waits.append, lambda: "a3f2")
        self.assertEqual(out["name"],
                         self.KEY + ".accepted-20261215-073002-a3f2." "json")
        self.assertEqual(out["at"], "2026-12-15T07:30:02Z")
        self.assertEqual(len(waits), 1)
        self.assertAlmostEqual(waits[0], 0.5)
        names.append(out["name"])
        self.assertEqual(self.mod.answers_of(names, self.KEY),
                         [self.KEY + ".still-failing-20261215-073001-0f1e." "md",
                          out["name"]])

    def test_the_second_answer_takes_the_next_second(self):
        # It works tapped after Still broken, inside one second: the new answer takes
        # the next second and sorts after the earlier one. Only one chat's answers
        # are ordered this way; no order is promised between two chats.
        names = [self.KEY + ".accepted-20261215-073001-0f1e." "json"]
        out = self.mod.decide(names, self.KEY, "still-failing",
                              self.moment(1, 0.5), lambda s: None, lambda: "a3f2")
        self.assertEqual(out["name"],
                         self.KEY + ".still-failing-20261215-073002-a3f2." "md")
        names.append(out["name"])
        self.assertEqual(self.mod.answers_of(names, self.KEY),
                         [self.KEY + ".accepted-20261215-073001-0f1e." "json",
                          out["name"]])

    def test_a_second_no_answer_of_this_key_carries_needs_no_wait(self):
        names = [self.KEY + ".accepted-20261215-072959-0f1e." "json"]
        waits = []
        out = self.mod.decide(names, self.KEY, "still-failing",
                              self.moment(1), waits.append, lambda: "a3f2")
        self.assertEqual(out["name"],
                         self.KEY + ".still-failing-20261215-073001-a3f2." "md")
        self.assertEqual(waits, [])

    def test_an_answer_ten_minutes_in_the_future_is_never_preceded(self):
        # Another device's clock is set ahead: its answer carries a stamp ten minutes
        # later than now. The new answer is still named one second after it, so it is
        # the newest one and the card shows it, and no ten-minute wait happens.
        names = [self.KEY + ".accepted-20261215-074001-0f1e." "json"]
        waits = []
        out = self.mod.decide(names, self.KEY, "still-failing",
                              self.moment(1, 0.5), waits.append, lambda: "a3f2")
        self.assertEqual(out["name"],
                         self.KEY + ".still-failing-20261215-074002-a3f2." "md")
        self.assertEqual(out["at"], "2026-12-15T07:40:02Z")
        self.assertEqual(waits, [])

    def test_tapping_the_newest_kind_again_writes_nothing(self):
        # A different answer writes a new file; the same answer as the newest one
        # writes nothing new.
        names = [self.KEY + ".accepted-20261215-073001-0f1e." "json"]
        out = self.mod.decide(names, self.KEY, "accepted",
                              self.moment(1), lambda s: None, lambda: "a3f2")
        self.assertEqual(out, {"write": False,
                               "newest": self.KEY + ".accepted-20261215-073001-0f1e." "json",
                               "at": "2026-12-15T07:30:01Z"})
        out = self.mod.decide(names, self.KEY, "still-failing",
                              self.moment(1, 0.5), lambda s: None, lambda: "a3f2")
        self.assertTrue(out["write"])

    def test_two_answers_of_one_kind_in_the_newest_second_count_as_that_kind(self):
        # The tie rule: two answers of the same kind in the newest second count as
        # that kind, so another of that kind writes nothing, and a different kind is
        # named one second after them.
        same = [self.KEY + ".still-failing-20261215-073001-0f1e." "md",
                self.KEY + ".still-failing-20261215-073001-b7c1." "md"]
        out = self.mod.decide(same, self.KEY, "still-failing",
                              self.moment(2), lambda s: None, lambda: "a3f2")
        self.assertEqual(out["write"], False)
        self.assertIn(out["newest"], same)
        self.assertEqual(out["at"], "2026-12-15T07:30:01Z")
        out = self.mod.decide(same, self.KEY, "accepted",
                              self.moment(2), lambda s: None, lambda: "a3f2")
        self.assertEqual(out["name"],
                         self.KEY + ".accepted-20261215-073002-a3f2." "json")

    def test_answers_of_different_kinds_in_the_newest_second_settle_later(self):
        # The tie rule: the newest second holds one answer of each kind, so the
        # verdict is unclear and the card offers the taps again; this step suppresses
        # neither tap, and the new answer takes the next second, which settles it.
        names = [self.KEY + ".accepted-20261215-073001-0f1e." "json",
                 self.KEY + ".still-failing-20261215-073001-b7c1." "md"]
        for kind, ext in (("accepted", "json"), ("still-failing", "md")):
            out = self.mod.decide(names, self.KEY, kind,
                                  self.moment(1, 0.5), lambda s: None, lambda: "a3f2")
            self.assertEqual(out["name"],
                             f"{self.KEY}.{kind}-20261215-073002-a3f2.{ext}")

    def test_a_taken_name_is_never_drawn_again(self):
        # Two same-kind answers sharing a second can draw the same hex: the drawn
        # name is taken, so new hex are drawn, and no answer is written over another.
        taken = self.KEY + ".accepted-20261215-073001-a3f2." "json"
        drawn = iter(("a3f2", "b7c1"))
        name = self.mod.name_for([taken], self.KEY, "accepted",
                                 "20261215-073001", lambda: next(drawn))
        self.assertEqual(name, self.KEY + ".accepted-20261215-073001-b7c1." "json")

    def test_no_free_name_after_many_draws_is_said_plainly(self):
        taken = self.KEY + ".accepted-20261215-073001-a3f2." "json"
        self.assertIsNone(self.mod.name_for([taken], self.KEY, "accepted",
                                            "20261215-073001", lambda: "a3f2"))
        out = io.StringIO()
        with unittest.mock.patch.object(self.mod, "decide",
                                        lambda *a, **k: None), \
                unittest.mock.patch("sys.stdin", new=io.TextIOWrapper(io.BytesIO(b""))), \
                contextlib.redirect_stdout(out):
            rc = self.mod.main([self.KEY, "accepted"])
        self.assertEqual(rc, 2)
        self.assertEqual(out.getvalue().strip(),
                         "no free name could be drawn; nothing is written")

    def test_answers_order_by_their_names_not_the_input_order(self):
        # The order comes from the stamps in the names, whatever order the lane's
        # listing arrived in; a file's own times are never read.
        first = self.KEY + ".accepted-20261215-072959-0f1e." "json"
        second = self.KEY + ".still-failing-20261215-073001-0f1e." "md"
        third = self.KEY + ".still-failing-20261215-073003-0f1e." "md"
        self.assertEqual(self.mod.answers_of([third, first, second], self.KEY),
                         [first, second, third])

    def test_only_the_keys_own_answers_are_counted(self):
        # Another key's answer, a longer key, a dotted key, a follow-up, a report and
        # a name whose kind and extension disagree are never this key's answers: one
        # full match on the whole name, and the captured key must equal this key.
        others = [
            self.KEY + "-2.accepted-20261215-073001-0f1e." "json",
            self.KEY + "x.still-failing-20261215-073001-0f1e." "md",
            self.KEY + ".extra.accepted-20261215-073001-0f1e." "json",
            "report-20261215-0724-login-two.accepted-20261215-073001-0f1e." "json",
            "incident-20261215-0724-login.still-failing-20261215-073001-0f1e." "md",
            self.KEY + ".follow-up." "md",
            "report-20261215-0730-other." "json",
            self.KEY + ".accepted-20261215-073001-0f1e." "md",
        ]
        own = self.KEY + ".still-failing-20261215-073001-0f1e." "md"
        self.assertEqual(self.mod.answers_of(others + [own], self.KEY), [own])
        self.assertEqual(self.mod.answers_of(others, self.KEY), [])

    def test_an_incident_key_gets_both_answers(self):
        # A key the start page's own pack named, in a lane set up before this
        # release: both answers can be named for it, the same as for a report-
        # key, so its receipt card can record either verdict.
        key = "incident-20261215-0724-login"
        names = [key + ".accepted-20261215-073001-0f1e." "json"]
        out = self.mod.decide(names, key, "still-failing",
                              self.moment(1, 0.5), lambda s: None, lambda: "a3f2")
        self.assertEqual(out["name"],
                         key + ".still-failing-20261215-073002-a3f2." "md")
        names.append(out["name"])
        out = self.mod.decide(names, key, "accepted",
                              self.moment(2, 0.5), lambda s: None, lambda: "b7c1")
        self.assertEqual(out["name"],
                         key + ".accepted-20261215-073003-b7c1." "json")

    def test_names_whose_stamps_are_not_real_dates_never_count(self):
        # Month 13, day 32, hour 25 and February the 30th match the shape of a
        # stamp but are not a real date and time: such a name does not count as
        # an answer, and the naming step still prints a valid name instead of
        # crashing when the newest stamp is parsed.
        for stamp in ("20261332-250000", "20260230-120000", "20261215-250000"):
            with self.subTest(stamp=stamp):
                bad = self.KEY + ".accepted-" + stamp + "-ab12." "json"
                self.assertEqual(self.mod.answers_of([bad], self.KEY), [])
                out = self.mod.decide([bad], self.KEY, "still-failing",
                                      self.moment(1), lambda s: None, lambda: "a3f2")
                self.assertTrue(out["write"])
        r = run_script([self.KEY + ".accepted-20261332-250000-ab12." "json"],
                       self.KEY, "still-failing")
        self.assertEqual(r.returncode, 0)
        self.assertTrue(json.loads(r.stdout)["write"])


class AnswerNameCommandLine(unittest.TestCase):
    KEY = "report-20261215-0724-login"

    def test_the_script_names_an_answer_from_names_on_standard_input(self):
        # The chat lists the folder by whatever road it has and passes the names on
        # standard input; the script takes no folder path.
        r = run_script([self.KEY + ".still-failing-20261215-073001-0f1e." "md"],
                       self.KEY, "accepted")
        self.assertEqual(r.returncode, 0)
        line = json.loads(r.stdout)
        self.assertTrue(line["write"])
        self.assertRegex(line["name"], "^report-20261215-0724-login"
                                      r"\.accepted-\d{8}-\d{6}-[0-9a-f]{4}\.json$")
        self.assertRegex(line["at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_an_incident_key_is_named_like_a_report_key(self):
        # The start page's earlier name for a report reaches the same step, so
        # an existing incident- report's card can record either verdict.
        r = run_script([], "incident-20261215-0724-login", "accepted")
        self.assertEqual(r.returncode, 0)
        line = json.loads(r.stdout)
        self.assertTrue(line["write"])
        self.assertRegex(line["name"], "^incident-20261215-0724-login"
                                      r"\.accepted-\d{8}-\d{6}-[0-9a-f]{4}\.json$")

    def test_the_newest_answer_of_the_tapped_kind_writes_nothing(self):
        newest = self.KEY + ".accepted-20261215-073001-1a2b." "json"
        r = run_script([newest], self.KEY, "accepted")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout),
                         {"write": False, "newest": newest,
                          "at": "2026-12-15T07:30:01Z"})

    def test_a_key_that_is_not_a_report_key_is_refused(self):
        # A path separator, a dot pair, a backslash or an empty string can put a file
        # outside the lane or break its name; each is refused with one short message
        # that names no key, and no name is printed.
        bad = ["../x", "report-20261215-1404/../a",
               "report-20261215-1404\\login", ""]
        for key in bad:
            with self.subTest(key=key):
                r = run_script([], key, "accepted")
                out = r.stdout + r.stderr
                self.assertEqual(r.returncode, 2)
                self.assertEqual(
                    out.strip(),
                    "the report's key is not one this step can use; "
                    "nothing is written")
                self.assertNotIn("Traceback", out)
                if key:
                    self.assertNotIn(key, out)

    def test_a_key_longer_than_120_characters_is_refused(self):
        # The limit's edge: 120 characters are accepted, 121 are refused. Both keys
        # are built from pieces, so no long run of one letter sits here.
        edge = "report-20261215-1404" + "-" + "a" * 100
        self.assertEqual(len(edge), 121)
        r = run_script([], edge, "accepted")
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(edge, out)
        ok = "report-20261215-1404" + "-" + "a" * 99
        self.assertEqual(len(ok), 120)
        r = run_script([], ok, "accepted")
        self.assertEqual(r.returncode, 0)
        self.assertTrue(json.loads(r.stdout)["write"])

    def test_the_last_valid_time_is_refused_not_crashed(self):
        # A change of verdict is named one second after the newest answer; at the
        # last valid second there is none, so it is refused with one short message
        # that names no key, and no name is printed.
        r = run_script([self.KEY + ".accepted-99991231-235959-0f1e." "json"],
                       self.KEY, "still-failing")
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 2)
        self.assertEqual(out.strip(),
                         "the newest answer is at the last valid time; "
                         "nothing is written")
        self.assertNotIn("Traceback", out)
        self.assertNotIn(self.KEY, out)

    def test_an_unreadable_names_stream_is_exit_2_and_names_nothing(self):
        class Broken:
            def read(self):
                raise OSError("no stream")

        mod = load_module(ANSWER_SCRIPT, "answer_name_cli_under_test")
        out = io.StringIO()
        with unittest.mock.patch("sys.stdin", new=Broken()), \
                contextlib.redirect_stdout(out):
            rc = mod.main([self.KEY, "accepted"])
        self.assertEqual(rc, 2)
        self.assertEqual(out.getvalue().strip(),
                         "the names could not be read; nothing is written")

    def run_bytes(self, args, data=b"", **env):
        """Run the script with exactly these bytes on standard input."""
        return subprocess.run([sys.executable, "-B", str(ANSWER_SCRIPT)] + args,
                              input=data, capture_output=True,
                              env={**os.environ, **env})

    def test_a_command_line_that_is_not_a_key_and_a_kind_is_refused_in_one_line(self):
        two = "this step takes the report's key and the kind of answer; nothing is written"
        bad_key = "the report's key is not one this step can use; nothing is written"
        bad_kind = "the kind of answer is not one this step can use; nothing is written"
        for args, line in (([], two), (["--help"], two), (["-h"], two), ([self.KEY], two),
                           ([self.KEY, "accepted", "more"], two),
                           (["--help", "accepted"], bad_key),
                           ([self.KEY, "maybe-later"], bad_kind),
                           ([self.KEY, "--help"], bad_kind)):
            with self.subTest(args=args):
                r = self.run_bytes(args)
                out = r.stdout.decode()
                self.assertEqual((r.returncode, out, r.stderr), (2, line + "\n", b""))
                for word in ("usage", "maybe-later", self.KEY):
                    self.assertNotIn(word, out)

    def test_only_a_line_feed_ends_a_name(self):
        # One unrelated name holding a character that splitlines would end a line
        # at: it stays one name, so its tail never counts as an answer.
        last = self.KEY + ".accepted-99991231-235959-0f1e." "json"
        for sep in ("\u2028", "\u2029", "\x85", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\r"):
            with self.subTest(sep=repr(sep)):
                r = self.run_bytes([self.KEY, "still-failing"],
                                   ("notes" + sep + last + "\n").encode())
                self.assertEqual(r.returncode, 0)
                self.assertTrue(json.loads(r.stdout)["write"])

    def test_names_that_end_in_carriage_return_line_feed_are_read(self):
        name = self.KEY + ".accepted-20261215-073001-0f1e." "json"
        r = self.run_bytes([self.KEY, "accepted"], (name + "\r\n").encode())
        line = json.loads(r.stdout)
        self.assertFalse(line["write"])
        self.assertEqual(line["newest"], name)

    def test_names_that_are_not_utf8_are_refused_not_crashed(self):
        for env in ({"LC_ALL": "C"}, {"PYTHONIOENCODING": "utf-8:strict"}):
            with self.subTest(env=env):
                r = self.run_bytes([self.KEY, "accepted"], b"caf\xe9\n", **env)
                self.assertEqual((r.returncode, r.stdout, r.stderr),
                                 (2, b"the names could not be read; nothing is written\n", b""))

    def test_a_missing_names_stream_is_exit_2(self):
        mod = load_module(ANSWER_SCRIPT, "answer_name_cli_under_test")
        out = io.StringIO()
        with unittest.mock.patch("sys.stdin", new=None), contextlib.redirect_stdout(out):
            rc = mod.main([self.KEY, "accepted"])
        self.assertEqual(rc, 2)
        self.assertEqual(out.getvalue(), "the names could not be read; nothing is written\n")

    def test_the_at_of_an_early_year_keeps_four_digits(self):
        name = self.KEY + ".accepted-00010101-000000-0f1e." "json"
        r = self.run_bytes([self.KEY, "accepted"], (name + "\n").encode())
        line = json.loads(r.stdout)
        self.assertFalse(line["write"])
        self.assertEqual(line["at"], "0001-01-01T00:00:00Z")


class Mirror(unittest.TestCase):
    def test_the_answer_name_copies_hold_the_same_code(self):
        code = ANSWER_SCRIPT.read_bytes()
        text = ANSWER_MD.read_bytes()
        block = text.split(b"```python\n", 1)[1].rsplit(b"\n```", 1)[0]
        self.assertEqual(block, code)

    def test_the_directory_edition_carries_no_naming_step(self):
        # The Directory edition writes nothing, so it names no answer and holds no copy of the code.
        self.assertFalse((DIRECTORY / "skills/missing-links/references/answer-name.md").exists())
        for p in DIRECTORY.rglob("*.md"):
            text = p.read_text(encoding="utf-8")
            self.assertNotIn("answer_name", text, p)
            self.assertNotIn("```python", text, p)


if __name__ == "__main__":
    unittest.main()
