"""Tests for plugin_preflight.py: a clean package passes and each planted defect turns its check red."""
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
import plugin_preflight as pf  # noqa: E402

GOOD_SKILL = "---\nname: demo\ndescription: Does a demo job. Use for demo asks.\n---\n# Demo\n"
README = "# Demo\n\nThe scripts run on your computer and read only the folder you name. No network.\n"
TESTFILE = "import unittest\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        self.assertTrue(True)\n"

def make(root: Path, **over):
    files = {".claude-plugin/plugin.json": json.dumps({"name": "demo", "version": "0.1.0", "description": "A demo."}),
             "README.md": README, "skills/demo/SKILL.md": GOOD_SKILL, "tests/test_ok.py": TESTFILE}
    files.update(over)
    for rel, body in files.items():
        if body is None:
            continue
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return root

def states(root, rules=None, private=None, base=None):
    results = pf.check_layout(root, base, rules or {}) + pf.check_junk(root) + pf.scan(root, private, rules or {})
    return {name: (state, detail) for name, state, detail in results}

class Preflight(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def red(self, name, **kw):
        self.assertEqual(states(self.root, **kw)[name][0], "FAIL", states(self.root, **kw)[name])

    def test_clean_package_has_no_fail(self):
        make(self.root)
        bad = {k: v for k, v in states(self.root).items() if v[0] == "FAIL"}
        self.assertEqual(bad, {})

    def test_manifest_missing_field(self):
        make(self.root, **{".claude-plugin/plugin.json": json.dumps({"name": "demo"})})
        self.red("layout-manifest")

    def test_version_not_bumped_or_not_semver(self):
        make(self.root)
        self.red("layout-version", base="0.1.0")
        make(self.root, **{".claude-plugin/plugin.json": json.dumps({"name": "demo", "version": "1.0", "description": "d"})})
        self.red("layout-version")

    def test_skill_frontmatter_shapes(self):
        for body in ("# no frontmatter\n", GOOD_SKILL.replace("name: demo", "name: Other"),
                     GOOD_SKILL.replace("Does a demo job. Use for demo asks.", "x" * 1100),
                     "---\nname: demo\n---\n"):
            make(self.root, **{"skills/demo/SKILL.md": body})
            self.red("skills-frontmatter")

    def test_top_level_rules_and_junk_files(self):
        make(self.root, **{"extra/x.md": "x", "skills/demo/__pycache__/x.pyc": "x"})
        self.assertEqual(states(self.root)["layout-top-level"][0], "UNRUN")
        self.red("layout-top-level", rules={"allowed_top": [".claude-plugin", "README.md", "skills", "tests"]})
        self.red("junk-files")
        make(self.root, **{"skills/demo/references/x.md": "Contact the Qwerty team\n"})
        self.assertEqual(states(self.root)["repo-hygiene"][0], "UNRUN")
        self.red("repo-words", rules={"repo_hygiene": [{"name": "words", "pattern": r"\bqwerty\b"}]})

    def test_shapes_planted(self):
        planted = {"shape-email": "mail someone" + "@" + "mail.test.org", "shape-secret": "key sk" + "-" + "a" * 24,
                   "shape-home-path": "see /ho" + "me/someone/notes", "shape-phone": "call +44 20 7946" + " 0958",
                   "private-page-link": "see https://claude" + ".ai/chat/abc", "private-trigger-or-session-id": "id trig" + "_01AbCdEf",
                   "private-fixed-recipient-send": "call whatsapp" + "_send now", "private-approval-trace": "approved" + " by someone"}
        for check, text in planted.items():
            make(self.root, **{"skills/demo/references/x.md": text + "\n"})
            self.red(check)
        make(self.root, **{".claude-plugin/plugin.json": json.dumps({"name": "demo", "version": "0.1.0", "description": "d", "homepage": "https://acme.test/x"}),
                           "skills/demo/references/x.md": "ask help" + "@" + "acme.test\n"})
        self.assertEqual(states(self.root)["shape-email"][0], "FAIL")  # a homepage never widens the mail allow-list
        make(self.root, **{"skills/demo/references/x.md": "write to someone" + "@" + "example.com or noreply" + "@" + "x.org\n"})
        self.assertEqual(states(self.root)["shape-email"][0], "PASS")

    def test_quote_beside_a_time_warns_unless_made_up(self):
        line = 'She wrote "I paid the deposit on Friday" at 10:15\n'
        make(self.root, **{"skills/demo/references/x.md": line})
        self.assertEqual(states(self.root)["private-quote-with-time"][0], "WARN")
        make(self.root, **{"skills/demo/references/x.md": "A made-up example.\n" + line})
        self.assertEqual(states(self.root)["private-quote-with-time"][0], "PASS")

    def outside(self, name, text):
        p = self.root.parent / (self.root.name + name)
        p.write_text(text, encoding="utf-8")
        self.addCleanup(p.unlink)
        return p

    def test_undisclosed_network_use_and_a_no_network_claim(self):
        lines = ("import urllib" + ".request", "import http" + ".client", "from http import client", "import socket", "import smtplib")
        for line in lines:
            make(self.root, **{"skills/demo/scripts/get.py": line + "\n", "README.md": "# Demo\n\nIt runs locally.\n"})
            self.red("private-undisclosed-network")
            make(self.root, **{"README.md": README})  # "No network." contradicted by the script
            self.red("private-undisclosed-network")
        make(self.root, **{"README.md": "# Demo\n\nIt runs locally and can fetch a page over the network.\n"})
        self.assertEqual(states(self.root)["private-undisclosed-network"][0], "PASS")

    def test_symlink_not_followed_and_unreadable_file_reported(self):
        make(self.root)
        (self.root / "link.txt").symlink_to(self.outside("-o.txt", "outside\n"))
        self.assertNotIn("link.txt", [p.name for p, _ in pf.text_files(self.root)])
        self.red("scan-complete")
        (self.root / "link.txt").unlink()
        self.assertEqual(states(self.root)["scan-complete"][0], "PASS")
        from unittest import mock
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError):
            self.red("scan-complete")

    def test_symlinked_manifest_or_folder_is_not_read(self):
        make(self.root, **{".claude-plugin/plugin.json": None})
        real = self.outside("-o.json", json.dumps({"name": "x", "version": "1.0.0", "description": "d"}))
        (self.root / ".claude-plugin").mkdir(exist_ok=True)
        (self.root / ".claude-plugin" / "plugin.json").symlink_to(real)
        state, detail = states(self.root)["layout-manifest"]
        self.assertEqual((state, "1.0.0" in detail), ("FAIL", False))
        (self.root / ".claude-plugin" / "plugin.json").unlink()
        (self.root / ".claude-plugin").rmdir()
        (self.root / ".claude-plugin").symlink_to(real.parent)  # a linked folder on the way
        self.red("layout-manifest")

    def test_unreadable_folder_fails_scan_complete(self):
        make(self.root)
        (self.root / "locked").mkdir()
        real = os.scandir

        def scandir(p):
            if os.fspath(p).endswith("locked"):
                raise PermissionError(13, "denied", os.fspath(p))
            return real(p)
        from unittest import mock
        with mock.patch("os.scandir", scandir):
            state, detail = states(self.root)["scan-complete"]
        self.assertEqual(state, "FAIL")
        self.assertIn("locked", detail)

    def test_requested_private_list_that_cannot_be_read_fails(self):
        make(self.root)
        empty = self.outside("-empty.txt", "# nothing\n")
        for name, value in (("PF_UNSET", ""), ("PF_GONE", str(empty) + ".none"), ("PF_EMPTY", str(empty))):
            os.environ[name] = value
            self.addCleanup(os.environ.pop, name, None)
            private, why = pf.read_private(name)
            self.assertEqual((private, bool(why)), (None, True), name)
            self.assertEqual(pf.scan(self.root, private, {}, why)[-3][1], "FAIL", name)
        self.assertEqual(pf.read_private(None), (None, None))  # none asked for: UNRUN, not FAIL

    def test_bad_base_version_and_rules_are_bad_input(self):
        make(self.root)
        bad = self.outside("-rules.json", '{"repo_hygiene": [{"name": "w", "pattern": "("}]}')
        with redirect_stderr(io.StringIO()):
            self.assertEqual(pf.main([str(self.root), "--base-version", "v1"]), 2)
            self.assertEqual(pf.main([str(self.root), "--rules", str(bad)]), 2)

    def test_jsonl_and_other_data_files_are_scanned(self):
        for name in ("data/rows.jsonl", "data/rows.csv", "data/notes.txt", "data/c.yaml", "data/p.html", "data/x.json"):
            make(self.root, **{name: '{"to": "someone' + '@' + 'mail.test.org"}\n'})
            self.red("shape-email")
            (self.root / name).unlink()
        (self.root / "data").mkdir(exist_ok=True)
        (self.root / "data" / "blob.bin").write_bytes(b"\x00\xff someone" + b"@mail.test.org")
        self.assertEqual(states(self.root)["shape-email"][0], "PASS")  # a binary is skipped

    def test_private_list_is_read_as_patterns_and_never_printed(self):
        make(self.root, **{"skills/demo/references/x.md": "the Zorblax plan\n"})
        pats = [pf.private_pattern(r"\bzorblax\b")]
        state, detail = states(self.root, private=pats)["names-private-list"]
        self.assertEqual(state, "FAIL")
        self.assertNotIn("orblax", detail)
        self.assertEqual(states(self.root)["names-private-list"][0], "UNRUN")
        self.assertIsNone(pf.private_pattern(r"Zorbl\w+").search("zorblax"))
        self.assertIsNotNone(pf.private_pattern("zorblax").search("The ZORBLAX"))

    def test_tests_run_and_a_failing_test_is_red(self):
        make(self.root)
        self.assertEqual(pf.run_tests(self.root, None)[0][1], "PASS")
        make(self.root, **{"tests/test_ok.py": TESTFILE.replace("assertTrue(True)", "assertTrue(False)")})
        self.assertEqual(pf.run_tests(self.root, None)[0][1], "FAIL")
        self.assertEqual(pf.run_tests(self.root / "none", None)[0][1], "UNRUN")

    def test_tests_are_opt_in_and_run_in_a_reduced_copy(self):
        probe = ("import os, sys, unittest\n\nclass T(unittest.TestCase):\n    def test_env(self):\n"
                 "        self.assertTrue({'PATH', 'HOME', 'TMPDIR'} >= {k for k in os.environ if not k.startswith(('LC_', 'LANG'))})\n"
                 "        self.assertNotIn('SECRET_PROBE', os.environ)\n        self.assertEqual(os.environ['HOME'], os.environ['TMPDIR'])\n"
                 "        self.assertNotEqual(os.getcwd(), %r)\n        self.assertTrue(sys.flags.isolated)\n")
        make(self.root, **{"tests/test_ok.py": probe % str(self.root)})
        os.environ["SECRET_PROBE"] = "x"
        try:
            with redirect_stdout(io.StringIO()) as out:
                pf.main([str(self.root), "--no-validate"])
            self.assertIn("UNRUN tests: package tests were not run", out.getvalue())
            self.assertEqual(pf.run_tests(self.root)[0][1], "PASS", pf.run_tests(self.root))
            with redirect_stdout(io.StringIO()) as out:
                pf.main([str(self.root), "--no-validate", "--run-tests"])
            self.assertIn("PASS  tests:", out.getvalue())
        finally:
            del os.environ["SECRET_PROBE"]
        self.assertFalse(list(self.root.rglob("__pycache__")))  # the run left nothing in the package

    def test_cli_exit_codes_and_also_command_status(self):
        res = pf.run_also([sys.executable + " -c pass", sys.executable + " -c raise(SystemExit(3))", "'unbalanced"], self.root)
        self.assertEqual([r[1] for r in res], ["PASS", "FAIL", "FAIL"])
        make(self.root)
        flags = ["--no-validate"]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(pf.main([str(self.root), *flags]), 0)
            (self.root / ".claude-plugin" / "plugin.json").unlink()
            self.assertEqual(pf.main([str(self.root), *flags]), 1)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(pf.main([str(self.root / "missing")]), 2)
            self.assertEqual(pf.main([str(self.root), "--rules", str(self.root / "nope.json")]), 2)

    def test_invalid_private_pattern_makes_the_list_unusable(self):
        lst = self.root.parent / (self.root.name + "-list.txt")
        lst.write_text("Zed[0-9\n", encoding="utf-8")
        os.environ["PF_TEST_LIST"] = str(lst)
        try:
            pats, why = pf.read_private("PF_TEST_LIST")
        finally:
            del os.environ["PF_TEST_LIST"]
            lst.unlink()
        self.assertIsNone(pats)
        self.assertIn("not valid patterns", why)

    def test_private_links_in_tests_are_caught(self):
        make(self.root, **{"tests/test_x.py": "URL = 'see https://claude" + ".ai/chat/abc'\n"})
        self.red("private-page-link")

    def test_tests_are_not_run_in_a_package_with_a_symlink(self):
        make(self.root)
        outside = self.root.parent / (self.root.name + "-outside")
        outside.mkdir()
        (self.root / "tests" / "linked").symlink_to(outside, target_is_directory=True)
        try:
            (name, state, detail), = pf.run_tests(self.root)
        finally:
            (self.root / "tests" / "linked").unlink()
            outside.rmdir()
        self.assertEqual(state, "FAIL")
        self.assertIn("symlink", detail)

    def test_symlink_check_is_made_on_the_copy_and_tests_never_start(self):
        from unittest import mock
        make(self.root, **{"tests/test_x.py": "import unittest\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        pass\n"})
        outside = self.root.parent / (self.root.name + "-o2")
        outside.mkdir()
        (self.root / "tests" / "linked.py").symlink_to(outside)
        seen = []
        real = pf.files_of
        def spy(pkg, errors=None):
            seen.append(Path(pkg))
            return real(pkg, errors)
        try:
            with mock.patch.object(pf, "files_of", spy), mock.patch.object(pf.subprocess, "run") as run:
                (name, state, detail), = pf.run_tests(self.root)
        finally:
            (self.root / "tests" / "linked.py").unlink()
            outside.rmdir()
        self.assertEqual(state, "FAIL")
        run.assert_not_called()
        self.assertTrue(seen and all(self.root not in (x, *x.parents) for x in seen), seen)  # walked the copy, not the source

