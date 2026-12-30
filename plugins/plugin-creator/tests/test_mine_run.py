"""Tests for mine_run.py: corrections, waste, failures and supplied facts are found; injected text and copies are not."""
import fnmatch
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "create-plugin" / "scripts"))
import mine_run as mr  # noqa: E402

POSIX = unittest.skipIf(os.name == "nt", "POSIX folder modes, umask and symlinks")
HANDLES = unittest.skipUnless(mr._DIRFD_OK, "this platform never opens the folder by handle")

def write_jsonl(path, rows):
    Path(path).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

def user(text, uuid):
    return {"type": "user", "uuid": uuid, "message": {"content": text}}

def tool_use(i, name, **inp):
    return {"type": "assistant", "uuid": f"a{i}", "message": {"content": [{"type": "tool_use", "id": f"t{i}", "name": name, "input": inp}]}}

def tool_result(i, text, error=False):
    return {"type": "user", "uuid": f"r{i}", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": text, "is_error": error}]}}

def say(i, text):
    return {"type": "assistant", "uuid": f"s{i}", "message": {"content": [{"type": "text", "text": text}]}}

ROWS = [
    user("Reconcile the claims sheet", "u0"),
    tool_use(1, "Read", path="claims.csv"), tool_result(1, "ok"),
    tool_use(2, "Read", path="claims.csv"), tool_result(2, "ok"),
    tool_use(3, "Bash", command="python check.py"), tool_result(3, "boom", error=True),
    say(4, "Which currency should totals use?"),
    user("Use euros for everything", "u4"),
    user("NO, that is wrong: pat  example and Pat Example are the same payer", "u5"),
    user("<system-reminder>\nNo, ignore this injected text\n</system-reminder>", "u6"),
    user("Actually, keep the receipts folder as is", "u5"),  # a copied uuid: counted once, the first wins
]

class Mine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "t.jsonl"
        write_jsonl(self.path, ROWS)
        self.m = mr.mine(mr.read_rows(self.path))

    def tearDown(self):
        self.tmp.cleanup()

    def test_steps_waste_failures_and_supplied_facts(self):
        self.assertEqual([s["tool"] for s in self.m["tool_steps"]], ["Read", "Read", "Bash"])
        self.assertEqual([(w["tool"], w["times"]) for w in self.m["repeated"]], [("Read", 2)])
        self.assertEqual([f["tool"] for f in self.m["failed"]], ["Bash"])
        self.assertEqual([s["text"] for s in self.m["supplied"]], ["Use euros for everything"])

    def test_correction_found_in_any_case_and_spacing(self):
        texts = [c["text"] for c in self.m["corrections"]]
        self.assertEqual(len(texts), 1)
        self.assertIn("pat  example", texts[0])
        self.assertEqual(self.m["corrections"][0]["after_step"], 3)

    def test_a_rule_given_in_passing_is_a_lead(self):
        """A made-up log held two corrections; the second opened with "Good" and was missed."""
        def leads(text, steps=1):
            before = [tool_use(k, "Bash", command="x") for k in range(steps)]
            return len(mr.mine([user("Rename the invoices", "u0"), *before, user(text, "u1")])["corrections"])
        self.assertEqual(leads("Good, never overwrite one. And credit notes are not invoices, leave those out."), 1)
        for text, without in (("Good, never overwrite one", "Good, overwrite one"), ("Thanks. Always put the date first", "Thanks. Put the date first"),
                              ("Fine, from now on use euros", "Fine, use euros"), ("Good. Next time sort them by date", "Good. Sort them by date"), ("ok, leave the drafts out", "ok, the drafts")):
            self.assertEqual((leads(text), leads(without)), (1, 0), text)      # these words find it, and no others in the sentence
        for text in ("Great, thanks as always", "Never mind, it is fine", "Leave it as it is", "Please also total by month"):
            self.assertEqual(leads(text), 0, text)
        self.assertEqual(leads("Never overwrite a file", steps=0), 0)      # part of the first ask, nothing to correct yet

    def test_injected_text_and_copied_rows_are_dropped(self):
        everything = json.dumps(self.m)
        self.assertNotIn("injected", everything)
        self.assertNotIn("receipts folder", everything)

    def test_plain_request_is_not_a_correction(self):
        m = mr.mine(mr.read_rows(self.path)[:1] + [tool_use(1, "Read", path="x")] + [user("Please also total by month", "u9")])
        self.assertEqual(m["corrections"], [])

    def test_cli_writes_private_report_and_exit_codes(self):
        out = Path(self.tmp.name) / "out"
        with redirect_stdout(io.StringIO()):
            self.assertEqual(mr.main(["mine", str(self.path), "--out", str(out)]), 0)
        self.assertTrue((out / "mine.json").is_file() and (out / "mine.md").is_file())
        self.assertIn("private", (out / "mine.md").read_text(encoding="utf-8"))
        with redirect_stderr(io.StringIO()):
            self.assertEqual(mr.main(["mine", str(Path(self.tmp.name) / "none.jsonl"), "--out", str(out)]), 2)

    def test_half_of_an_emoji_stops_nothing(self):
        """A log holds one where a text was cut in the middle of it, and then no report was written."""
        write_jsonl(self.path, [*ROWS, user("No, that is wrong \ud83d", "u9")])
        out = Path(self.tmp.name) / "out"
        with redirect_stdout(io.StringIO()):
            self.assertEqual(mr.main(["mine", str(self.path), "--out", str(out)]), 0)
        self.assertEqual(json.loads((out / "mine.json").read_text(encoding="utf-8"))["corrections"][-1]["text"], "No, that is wrong \ud83d")
        self.assertIn("No, that is wrong \\ud83d", (out / "mine.md").read_text(encoding="utf-8"))

    def test_malformed_transcript_fails_and_writes_nothing(self):
        bad, out = Path(self.tmp.name) / "bad.jsonl", Path(self.tmp.name) / "out2"
        for body in ("not json\n[1]\n", "{}\n", '{"x": 1}\n', '{"type": "summary"}\n', '{"type": "user", "message": "hi"}\n'):
            bad.write_text(body, encoding="utf-8")  # no real user or assistant row, or one that is not shaped like a row
            with redirect_stderr(io.StringIO()):
                self.assertEqual(mr.main(["mine", str(bad), "--out", str(out)]), 2, body)
            self.assertFalse(out.exists())

    def test_calls_differing_after_200_characters_are_not_repeats(self):
        long = "x" * 250
        m = mr.mine([user("go", "u0"), tool_use(1, "Bash", command=long + "A"), tool_result(1, "ok"),
                     tool_use(2, "Bash", command=long + "B"), tool_result(2, "ok")])
        self.assertEqual(m["repeated"], [])

    @POSIX
    def test_folder_symlink_or_symlinked_parent_refused_and_loose_folder_never_changed(self):
        base = Path(self.tmp.name)
        real = base / "real"
        real.mkdir()
        (base / "link").symlink_to(real)
        with self.assertRaises(ValueError):
            mr.write_private(base / "link", {"a.txt": "x"})
        with self.assertRaises(ValueError):
            mr.write_private(base / "link" / "sub", {"a.txt": "x"})
        self.assertEqual(list(real.iterdir()), [])
        loose = base / "loose"
        loose.mkdir()
        loose.chmod(0o755)
        with self.assertRaises(ValueError) as cm:
            mr.write_private(loose, {"a.txt": "x"}, force=True)
        self.assertIn("new folder", str(cm.exception))
        self.assertEqual(loose.stat().st_mode & 0o777, 0o755)  # not ours, so not changed
        self.assertEqual(list(loose.iterdir()), [])
        tight = base / "tight"
        tight.mkdir()
        tight.chmod(0o700)
        mr.write_private(tight, {"a.txt": "x"})
        self.assertEqual(tight.stat().st_mode & 0o777, 0o700)
        strict = base / "strict"
        strict.mkdir()
        strict.chmod(0o500)  # tighter than 700 is still ours to leave alone
        with self.assertRaises(OSError):
            mr.write_private(strict, {"a.txt": "x"})
        self.assertEqual(strict.stat().st_mode & 0o777, 0o500)
        strict.chmod(0o700)
        afile = base / "afile"
        afile.write_text("x", encoding="utf-8")
        with self.assertRaises(ValueError):
            mr.write_private(afile, {"a.txt": "x"})
        self.assertEqual(afile.read_text(encoding="utf-8"), "x")

    @POSIX
    def test_new_folder_is_700_whatever_the_umask(self):
        import os
        old = os.umask(0)
        try:
            mr.write_private(Path(self.tmp.name) / "fresh", {"a.txt": "x"})
        finally:
            os.umask(old)
        self.assertEqual((Path(self.tmp.name) / "fresh").stat().st_mode & 0o777, 0o700)

    @HANDLES
    def test_every_step_after_the_open_is_relative_to_the_folder_handle(self):
        import os
        from unittest import mock
        out = Path(self.tmp.name) / "rel"
        seen = []
        for fn in ("link", "replace", "unlink"):
            real = getattr(os, fn)
            def spy(*a, _real=real, _fn=fn, **k):
                seen.append((_fn, a, k))
                return _real(*a, **k)
            self._spies = getattr(self, "_spies", []) + [mock.patch.object(os, fn, spy)]
        for sp in self._spies:
            sp.start()
        try:
            mr.write_private(out, {"a.txt": "old"})
            mr.write_private(out, {"a.txt": "new"}, force=True)
        finally:
            for sp in self._spies:
                sp.stop()
        self.assertTrue(seen)
        for fn, a, k in seen:
            self.assertTrue(all(isinstance(x, str) and "/" not in x for x in a), (fn, a))  # bare names, never paths
            self.assertTrue(k.get("dir_fd") is not None or k.get("src_dir_fd") is not None, (fn, a, k))

    def test_failed_publish_of_the_second_report_restores_the_earlier_pair(self):
        import os
        from unittest import mock
        out = Path(self.tmp.name) / "pub"
        mr.write_private(out, {"a.txt": "old-a", "b.txt": "old-b"})
        real = os.replace
        calls = []
        def failing(*a, **k):
            calls.append(a)
            if len(calls) == 2:
                raise OSError("disk full")
            return real(*a, **k)
        with mock.patch("os.replace", failing):
            with self.assertRaises(OSError):
                mr.write_private(out, {"a.txt": "new-a", "b.txt": "new-b"}, force=True)
        self.assertEqual((out / "a.txt").read_text(encoding="utf-8"), "old-a")
        self.assertEqual((out / "b.txt").read_text(encoding="utf-8"), "old-b")
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["a.txt", "b.txt"])  # no temp, no backup
        mr.write_private(out, {"a.txt": "new-a", "b.txt": "new-b"}, force=True)
        self.assertEqual((out / "b.txt").read_text(encoding="utf-8"), "new-b")
        if os.name != "nt":
            self.assertEqual((out / "a.txt").stat().st_mode & 0o777, 0o600)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["a.txt", "b.txt"])

    def test_failed_publish_of_the_second_report_leaves_nothing_in_an_empty_folder(self):
        import os
        from unittest import mock
        out = Path(self.tmp.name) / "empty"
        out.mkdir(mode=0o700)
        real = os.link
        calls = []
        def failing(*a, **k):
            calls.append(a)
            if len(calls) == 2:
                raise OSError("disk full")
            return real(*a, **k)
        with mock.patch("os.link", failing):
            with self.assertRaises(OSError):
                mr.write_private(out, {"a.txt": "a", "b.txt": "b"})
        self.assertEqual(list(out.iterdir()), [])

    def test_no_force_never_overwrites_a_writer_that_appears_late(self):
        import os
        from unittest import mock
        out = Path(self.tmp.name) / "pub"
        mr.write_private(out, {"a.txt": "old-a", "b.txt": "old-b"})
        with self.assertRaises(ValueError):
            mr.write_private(out, {"a.txt": "new-a", "b.txt": "new-b"})
        real_link = os.link
        def racing(src, dst, *a, **k):
            (out2 / dst).write_text("other", encoding="utf-8")
            return real_link(src, dst, *a, **k)
        out2 = Path(self.tmp.name) / "pub2"
        out2.mkdir(mode=0o700)
        with mock.patch("os.link", racing):
            with self.assertRaises(ValueError):
                mr.write_private(out2, {"a.txt": "new-a"})
        self.assertEqual((out2 / "a.txt").read_text(encoding="utf-8"), "other")
        self.assertEqual([p.name for p in out2.iterdir()], ["a.txt"])  # temp removed

    def test_platform_without_folder_handles_writes_the_same_bytes_on_plain_paths(self):
        import os
        from unittest import mock
        files = {"a.txt": "alpha", "b.txt": "beta"}
        posix, plain = Path(self.tmp.name) / "posix", Path(self.tmp.name) / "plain"
        mr.write_private(posix, files)
        with mock.patch.object(mr, "_DIRFD_OK", False):
            mr.write_private(plain, files)
            if os.name != "nt":
                self.assertEqual((plain / "a.txt").stat().st_mode & 0o777, 0o600)
            with self.assertRaises(ValueError):  # same refusals: exists without force, symlinked target
                mr.write_private(plain, files)
            mr.write_private(plain, {"a.txt": "new", "b.txt": "beta"}, force=True)
            (plain / "b.txt").unlink()
            try:
                (plain / "b.txt").symlink_to(posix / "b.txt")
            except (OSError, NotImplementedError):
                (plain / "b.txt").write_text("beta", encoding="utf-8")  # no symlinks here: skip only that check
            else:
                with self.assertRaises(ValueError):
                    mr.write_private(plain, files, force=True)
        for name in files:
            self.assertEqual((posix / name).read_bytes(), files[name].encode())
        self.assertEqual((plain / "a.txt").read_bytes(), b"new")
        self.assertEqual((posix / "b.txt").read_bytes(), b"beta")
        self.assertEqual(sorted(p.name for p in posix.iterdir()), ["a.txt", "b.txt"])

    @HANDLES
    def test_a_folder_swapped_after_the_open_is_refused_and_never_chmodded(self):
        import os
        from unittest import mock
        out = Path(self.tmp.name) / "swap"
        real = os.open
        def swapping(path, *a, **k):
            fd = real(path, *a, **k)
            if str(path) == str(out):
                out.rename(out.with_name("moved"))
                out.mkdir(mode=0o755)
                out.chmod(0o755)
            return fd
        with mock.patch("os.open", swapping):
            with self.assertRaises(ValueError):
                mr.write_private(out, {"a.txt": "x"})
        self.assertEqual(out.stat().st_mode & 0o777, 0o755)
        self.assertEqual(list(out.iterdir()), [])

    def test_a_second_run_in_the_folder_is_refused_and_the_lock_is_released(self):
        out = Path(self.tmp.name) / "lock"
        mr.write_private(out, {"a.txt": "old"})
        (out / mr._LOCK).write_text("", encoding="utf-8")
        with self.assertRaises(ValueError):
            mr.write_private(out, {"a.txt": "new"}, force=True)
        self.assertEqual((out / "a.txt").read_text(encoding="utf-8"), "old")
        (out / mr._LOCK).unlink()
        mr.write_private(out, {"a.txt": "new"}, force=True)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["a.txt"])

    def test_an_earlier_copy_that_cannot_be_removed_does_not_fail_the_write(self):
        """Both new reports were in place, and the call still ended as a failed write."""
        from unittest import mock
        unlink = os.unlink

        def stuck(path, *args, **kwargs):
            if str(path).endswith(".bak"):
                raise PermissionError("held open")
            return unlink(path, *args, **kwargs)
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(io.StringIO()) as err:
            out = Path(tmp) / "o"
            out.mkdir(mode=0o700)
            for name in ("mine.json", "mine.md"):
                (out / name).write_text("old", encoding="utf-8")
            with mock.patch.object(os, "unlink", stuck):
                mr.write_private(out, {"mine.json": "new", "mine.md": "new"}, force=True)
            self.assertEqual([(out / n).read_text(encoding="utf-8") for n in ("mine.json", "mine.md")], ["new", "new"])
            left = sorted(p.name for p in out.glob(".*.bak"))
            self.assertEqual(len(left), 2)
            self.assertTrue(all(name in err.getvalue() for name in left), err.getvalue())
            self.assertFalse((out / mr._LOCK).exists())

    def test_the_readme_says_what_a_stopped_run_can_leave(self):
        """"Puts the earlier pair back if a write fails" promised more than the code can do."""
        readme = " ".join((Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8").split())
        self.assertNotIn("puts the earlier pair back if a write fails", readme)
        self.assertIn("a run stopped part way can leave one new and one old report", readme)

    def test_a_restore_that_fails_is_reported_not_swallowed(self):
        import os
        from unittest import mock
        out = Path(self.tmp.name) / "lost"
        mr.write_private(out, {"a.txt": "old-a", "b.txt": "old-b"})
        real = os.replace
        calls = []
        def failing(*a, **k):
            calls.append(a)
            if len(calls) == 2 or len(calls) == 3:  # the second publish, then the restore of the first
                raise OSError("disk full" if len(calls) == 2 else "denied")
            return real(*a, **k)
        with mock.patch("os.replace", failing):
            with self.assertRaises(ValueError) as cm:
                mr.write_private(out, {"a.txt": "new-a", "b.txt": "new-b"}, force=True)
        msg = str(cm.exception)
        self.assertIn("could not be undone", msg)
        self.assertIn("a.txt", msg)
        baks = [p for p in out.iterdir() if p.name.endswith(".bak")]
        self.assertEqual(len(baks), 1)  # the earlier copy of the report that could not be put back is kept
        self.assertEqual(baks[0].read_text(encoding="utf-8"), "old-a")
        self.assertIn(baks[0].name, msg)

    @POSIX
    def test_a_restrictive_umask_does_not_remove_the_owners_read_bit(self):
        import os
        out = Path(self.tmp.name) / "umask"
        out.mkdir(mode=0o700)
        old = os.umask(0o277)
        try:
            mr.write_private(out, {"a.txt": "x"})
        finally:
            os.umask(old)
        self.assertEqual((out / "a.txt").stat().st_mode & 0o777, 0o600)
        self.assertEqual((out / "a.txt").read_text(encoding="utf-8"), "x")

    @POSIX
    def test_report_is_private_never_through_a_symlink_and_never_over_an_old_one(self):
        out = Path(self.tmp.name) / "priv"
        with redirect_stdout(io.StringIO()):
            self.assertEqual(mr.main(["mine", str(self.path), "--out", str(out)]), 0)
        self.assertEqual(out.stat().st_mode & 0o777, 0o700)
        self.assertEqual((out / "mine.json").stat().st_mode & 0o777, 0o600)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(mr.main(["mine", str(self.path), "--out", str(out)]), 2)  # exists, no --force
        with redirect_stdout(io.StringIO()):
            self.assertEqual(mr.main(["mine", str(self.path), "--out", str(out), "--force"]), 0)
        target = Path(self.tmp.name) / "elsewhere.json"
        target.write_text("keep", encoding="utf-8")
        (out / "mine.json").unlink()
        (out / "mine.json").symlink_to(target)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(mr.main(["mine", str(self.path), "--out", str(out), "--force"]), 2)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    @POSIX
    def test_folder_is_made_700_and_never_chmodded(self):
        import os
        from unittest import mock
        out = Path(self.tmp.name) / "mk"
        made = []
        real = os.mkdir
        def spy(path, mode=0o777, **k):
            made.append(mode)
            return real(path, mode, **k)
        with mock.patch("os.mkdir", spy), mock.patch("os.chmod") as ch, mock.patch("os.fchmod", wraps=os.fchmod) as fch:
            mr.write_private(out, {"a.txt": "x"})
        self.assertIn(0o700, made)
        ch.assert_not_called()
        self.assertTrue(all(c.args[1] == 0o600 for c in fch.call_args_list))  # files only, never the folder

    @POSIX
    def test_umask_stripping_owner_access_refused(self):
        import os
        out = Path(self.tmp.name) / "nope"
        old = os.umask(0o277)
        try:
            with self.assertRaises(ValueError) as cm:
                mr.write_private(out, {"a.txt": "x"})
        finally:
            os.umask(old)
        self.assertIn("umask", str(cm.exception))
        self.assertFalse(out.exists())  # the empty folder this call made is removed

    @POSIX  # Windows refuses to rename a folder that holds an open file
    def test_plain_path_swap_before_publish(self):
        import os
        from unittest import mock
        out = Path(self.tmp.name) / "fb"
        real = os.fdopen
        done = []
        def swapping(*a, **k):
            fh = real(*a, **k)
            if not done:
                done.append(1)
                out.rename(out.with_name("moved"))
                out.mkdir(mode=0o700)
            return fh
        with mock.patch.object(mr, "_DIRFD_OK", False), mock.patch("os.fdopen", swapping):
            with self.assertRaises(ValueError) as cm:
                mr.write_private(out, {"a.txt": "x"})
        self.assertIn("changed during the write", str(cm.exception))
        self.assertEqual(list(out.iterdir()), [])  # the swapped-in folder got nothing

    def _swap_run(self, name, trigger):
        """Plain-path write of two reports; `trigger(kind, real_fn, swap, state, ...)` may swap the folder once."""
        from unittest import mock
        out = Path(self.tmp.name) / name
        state = {"seen": None}
        real_link, real_unlink = os.link, os.unlink
        def swap():
            moved = out.with_name("moved")
            out.rename(moved)
            out.mkdir(mode=0o700)
            state["seen"] = sorted(x.name for x in moved.iterdir())
            for n in state["seen"]:
                (out / n).write_text("decoy", encoding="utf-8")
        with mock.patch.object(mr, "_DIRFD_OK", False), \
                mock.patch("os.link", lambda *a, **k: trigger("link", real_link, swap, state, *a, **k)), \
                mock.patch("os.unlink", lambda *a, **k: trigger("unlink", real_unlink, swap, state, *a, **k)):
            try:
                mr.write_private(out, {"a.txt": "x", "b.txt": "y"})
            except (ValueError, OSError):
                pass
        return out, state

    def test_plain_path_swap_after_publish_loses_nothing_in_the_swapped_folder(self):
        def trigger(kind, real, swap, state, *a, **k):
            r = real(*a, **k)
            if kind == "link" and not state.get("done"):
                state["done"] = True
                swap()
            return r
        out, state = self._swap_run("pub", trigger)
        self.assertIsNotNone(state["seen"])
        self.assertEqual(sorted(x.name for x in out.iterdir()), state["seen"])  # no temp name unlinked by path

    def test_plain_path_swap_during_cleanup_stops_the_deletions(self):
        def trigger(kind, real, swap, state, *a, **k):
            if kind == "link" and state.get("n", 0) >= 1:
                state["failed"] = True
                raise OSError("link refused")
            if kind == "link":
                state["n"] = 1
            r = real(*a, **k)
            if kind == "unlink" and state.get("failed") and str(a[0]).endswith(".tmp") and not state.get("done"):
                state["done"] = True  # the first cleanup deletion has just happened
                swap()
            return r
        out, state = self._swap_run("cln", trigger)
        self.assertIsNotNone(state["seen"])
        self.assertEqual(sorted(x.name for x in out.iterdir()), state["seen"])  # the lock and the rest were left alone

    def test_folder_with_inode_zero_is_told_apart_by_creation_time(self):
        from types import SimpleNamespace
        from unittest import mock
        out = Path(self.tmp.name) / "z0"
        real, real_open, state = os.stat, os.open, {"swapped": False}
        def fake(path, *a, **k):
            r = real(path, *a, **k)
            if str(path) != str(out) or not a == () or k:
                return r
            return SimpleNamespace(st_mode=r.st_mode, st_ino=0, st_dev=r.st_dev, st_ctime_ns=1,
                                   st_birthtime_ns=200 if state["swapped"] else 100)
        def opened(path, *a, **k):
            if str(path).endswith(mr._LOCK):
                state["swapped"] = True  # a different folder is at the path from here on
            return real_open(path, *a, **k)
        with mock.patch.object(mr, "_DIRFD_OK", False), mock.patch("os.stat", fake), mock.patch("os.open", opened):
            with self.assertRaises(ValueError) as cm:
                mr.write_private(out, {"a.txt": "x"})
        self.assertIn("changed during the write", str(cm.exception))
        self.assertFalse((out / "a.txt").exists())

    def test_plain_path_swap_before_the_lock_creates_no_lock_file(self):
        from unittest import mock
        out = Path(self.tmp.name) / "pl"
        moved = Path(self.tmp.name) / "pl-moved"
        real, state = mr._no_symlinks, {"n": 0}
        def swap_then_check(p):
            state["n"] += 1
            if state["n"] == 2:  # the check just before the lock file is made: the folder was replaced first
                out.rename(moved)
                out.mkdir(mode=0o700)
            return real(p)
        with mock.patch.object(mr, "_DIRFD_OK", False), mock.patch.object(mr, "_no_symlinks", swap_then_check):
            with self.assertRaises(ValueError):
                mr.write_private(out, {"a.txt": "x"})
        self.assertEqual(list(out.iterdir()), [])
        self.assertFalse((moved / mr._LOCK).exists())

    def test_rollback_after_a_swap_names_what_was_left(self):
        from unittest import mock
        out = Path(self.tmp.name) / "rb"
        out.mkdir(mode=0o700)
        (out / "a.txt").write_text("old-a", encoding="utf-8")
        (out / "b.txt").write_text("old-b", encoding="utf-8")
        (out / "c.txt").write_text("old-c", encoding="utf-8")
        real, real_replace, state = mr._no_symlinks, os.replace, {"failed": False}
        def replace(src, dst, *a, **k):
            if "c.txt" in str(dst):
                state["failed"] = True
                raise OSError("disk full")
            return real_replace(src, dst, *a, **k)
        def check(p):
            if state["failed"]:  # from the failure on, the folder no longer passes the check
                raise ValueError("swapped")
            return real(p)
        with mock.patch.object(mr, "_DIRFD_OK", False), mock.patch("os.replace", replace), \
                mock.patch.object(mr, "_no_symlinks", check):
            with self.assertRaises(ValueError) as cm:
                mr.write_private(out, {"a.txt": "new-a", "b.txt": "new-b", "c.txt": "new-c"}, force=True)
        msg = str(cm.exception)
        self.assertIn("could not be undone", msg)
        for n in ("a.txt", "b.txt"):  # every report already published is named
            self.assertIn(n + " (not restored", msg)
        listed = msg.split("copies kept in", 1)[1]
        for n in ("a.txt", "b.txt"):  # exactly one kept backup per file, named in full
            (kept,) = [f.name for f in out.iterdir() if fnmatch.fnmatch(f.name, f".{n}.*.bak")]
            self.assertIn(kept, listed)
        self.assertIsInstance(cm.exception.__cause__, OSError)  # chained from the original failure

    def test_windows_note_text(self):
        old = mr._windows_note(True, "/x/f", nt=True)
        new = mr._windows_note(False, "/x/f", nt=True)
        self.assertIn("/x/f", old)
        self.assertIn("not checked on Windows", old)
        self.assertIn("parent's permissions", new)
        self.assertIsNone(mr._windows_note(True, "/x/f", nt=False))

    def test_windows_note_is_printed_by_the_write(self):
        from unittest import mock
        err = io.StringIO()
        with mock.patch.object(mr, "_windows_note", lambda e, o: "note: here"), redirect_stderr(err):
            mr.write_private(Path(self.tmp.name) / "wn", {"a.txt": "x"})
        self.assertIn("note: here", err.getvalue())

    @unittest.skipUnless(hasattr(os, "fchmod"), "this platform has no os.fchmod")
    def test_fchmod_failure_closes_the_descriptor(self):
        import os
        from unittest import mock
        out = Path(self.tmp.name) / "fc"
        closed, temps = [], []
        real, real_open = os.close, os.open
        def spy(fd):
            closed.append(fd)
            return real(fd)
        def opened(path, *a, **k):
            fd = real_open(path, *a, **k)
            if str(path).endswith(".tmp"):
                temps.append(fd)
            return fd
        with mock.patch("os.fchmod", side_effect=OSError("denied")), mock.patch("os.close", spy), \
                mock.patch("os.open", opened):
            with self.assertRaises(OSError):
                mr.write_private(out, {"a.txt": "x"})
        self.assertEqual(len(temps), 1)
        self.assertIn(temps[0], closed)
        self.assertEqual(list(out.iterdir()), [])

    def test_lock_removal_failure_is_reported(self):
        import os
        from unittest import mock
        out = Path(self.tmp.name) / "lk"
        real = os.unlink
        def failing(path, *a, **k):
            if str(path).endswith(mr._LOCK):
                raise OSError("busy")
            return real(path, *a, **k)
        err = io.StringIO()
        with mock.patch("os.unlink", failing), redirect_stderr(err):
            mr.write_private(out, {"a.txt": "x"})
        self.assertIn(mr._LOCK, err.getvalue())
        self.assertEqual((out / "a.txt").read_text(encoding="utf-8"), "x")
