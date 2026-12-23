"""The page builder's optional detection engine. Every name and figure here is made up (example.com, 555 numbers).
Engine tests run only where Node 20+ and the Disclosure engine are found (set DOCKET_DISCLOSURE_ENGINE to its folder)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _paths import ENGINE_UNDER_TEST, MD

sys.path.insert(0, str(MD))
import build_docket as b  # noqa: E402

MAIL = "jo.bloggs" + "@example.com"
QUOTED = '"case contact"' + "@example.com"
PHONE = "+65 8123 " + "4567"
SENTENCE = f"Please email {MAIL} or call {PHONE} before the hearing."
DIGEST = "a1b2c3d4" * 8

NODE = b._node()  # the version check lives in detect_spans.mjs


def _node_major():
    try:
        out = subprocess.run([NODE, "--version"], capture_output=True, text=True, timeout=10).stdout
        return int(out.strip().lstrip("v").split(".")[0])
    except (OSError, ValueError, subprocess.SubprocessError, TypeError):
        return 0


NODE20 = bool(NODE) and _node_major() >= 20
ENGINE = b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": ENGINE_UNDER_TEST}) if ENGINE_UNDER_TEST else None
HAVE = bool(NODE20 and ENGINE)
WHY = "needs Node 20+ and the Disclosure engine (set DOCKET_DISCLOSURE_ENGINE)"


class Clean(unittest.TestCase):
    def setUp(self):
        b._MASKED.clear()
        self.addCleanup(b._MASKED.clear)


class FallbackUnchanged(Clean):
    def test_no_engine_or_no_node_leaves_the_built_in_screen_alone(self):
        rec = {"a": [SENTENCE, "Call 555 010/2026", QUOTED]}
        for node, engine in ((None, None), ("node", None), (None, "somewhere")):
            with mock.patch.object(b, "_node", return_value=node), mock.patch.object(b, "_engine_dir", return_value=engine):
                self.assertFalse(b.prime_engine(rec))
            self.assertEqual(b._MASKED, {})
            for t in rec["a"]:
                self.assertEqual(b.shown(t), b._screen(t))
        self.assertTrue(b.shown(SENTENCE).startswith("(withheld"))
        self.assertEqual(b.shown(QUOTED), QUOTED)   # a limit of the built-in screen, still open

    def test_node_is_found_on_the_path_and_its_version_is_the_scripts_business(self):
        with mock.patch.object(b.shutil, "which", return_value="/x/node"), \
                mock.patch.object(b.subprocess, "run") as run:
            self.assertEqual(b._node(), "/x/node")
            run.assert_not_called()
        with mock.patch.object(b.shutil, "which", return_value=None):
            self.assertIsNone(b._node())
        # a Node below 20 (script exit 3) is a failed run like any other
        with mock.patch.object(b.subprocess, "run", return_value=mock.Mock(returncode=3, stdout="")), \
                mock.patch.object(b, "_stage_engine", side_effect=lambda e: tempfile.mkdtemp()):
            self.assertFalse(b.prime_engine({"a": ["long enough text"]}, node="node", engine="engine"))


class Discovery(Clean):
    def fake(self, root, name, version):
        p = Path(root) / "plugins" / "cache" / "mkt" / "disclosure-plugin" / version / "vendor" / name
        (p / "src").mkdir(parents=True)
        (p / "src" / "index.js").write_text("", encoding="utf-8")
        return str(p)

    def test_env_var_wins_then_newest_installed_version(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as cfg:
            old = self.fake(Path(home) / ".claude", "sensitive-data-detectors", "1.2.0")
            new = self.fake(Path(home) / ".claude-other", "sensitive-data-detectors", "1.10.0")
            via_cfg = self.fake(cfg, "sensitive-data-detectors", "1.3.0")
            env = {"HOME": home, "USERPROFILE": home}
            trust = frozenset(b._engine_digest(x) for x in (old, new, via_cfg))
            with mock.patch.dict(os.environ, env, clear=False), mock.patch.object(b, "_TRUSTED_ENGINES", trust):
                self.assertEqual(b._engine_dir({}), new)
                self.assertEqual(b._engine_dir({"CLAUDE_CONFIG_DIR": cfg}), new)
                self.assertEqual(b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": via_cfg}), via_cfg)
                # a given folder without src/index.js is skipped, the search goes on
                self.assertEqual(b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": home}), new)
            self.assertNotEqual(old, new)

    def test_a_final_release_beats_its_pre_release_and_numbers_compare_as_numbers(self):
        with tempfile.TemporaryDirectory() as home:
            made = {v: self.fake(Path(home) / ".claude", "sensitive-data-detectors", v)
                    for v in ("1.2.0-beta", "1.2.0", "1.10.0-rc.1", "1.9.0")}
            trust = frozenset(b._engine_digest(x) for x in made.values())
            with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}, clear=False), \
                    mock.patch.object(b, "_TRUSTED_ENGINES", trust):
                self.assertEqual(b._engine_dir({}), made["1.10.0-rc.1"])
                for v in ("1.10.0-rc.1", "1.9.0"):
                    __import__("shutil").rmtree(Path(made[v]).parents[1])
                self.assertEqual(b._engine_dir({}), made["1.2.0"])

    def test_pre_releases_of_one_core_sort_by_their_text(self):
        k = b._version_key
        self.assertLess(k("1.2.0-alpha"), k("1.2.0-beta"))
        self.assertLess(k("1.2.0-beta"), k("1.2.0-rc.1"))
        self.assertLess(k("1.2.0-rc.1"), k("1.2.0"))
        self.assertEqual(sorted(["1.2.0", "1.2.0-b", "1.2.0-a"], key=k), ["1.2.0-a", "1.2.0-b", "1.2.0"])
        self.assertEqual(sorted(["1.2.0-b", "1.2.0-a"], key=k), sorted(["1.2.0-a", "1.2.0-b"], key=k))

    def test_nothing_installed_means_none(self):
        with tempfile.TemporaryDirectory() as home:
            with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}, clear=False):
                self.assertIsNone(b._engine_dir({}))


def _copy_engine(dst):
    shutil.copytree(ENGINE, dst, symlinks=True)
    return str(dst)


class Pinned(Clean):
    """Only an engine whose files match a known release is used (a folder from the environment or a plugin cache)."""
    def test_unknown_folder_is_refused_and_the_digest_names_the_content(self):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "sensitive-data-detectors"
            (fake / "src").mkdir(parents=True)
            (fake / "src" / "index.js").write_text("export const detect = () => [];", encoding="utf-8")
            self.assertEqual(len(b._engine_digest(str(fake))), 64)
            self.assertIsNone(b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": str(fake)}))
            with mock.patch.object(b, "_TRUSTED_ENGINES", frozenset({b._engine_digest(str(fake))})):
                self.assertEqual(b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": str(fake)}), str(fake))
                (fake / "src" / "index.js").write_text("export const detect = () => [1];", encoding="utf-8")
                self.assertIsNone(b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": str(fake)}))

    @unittest.skipUnless(ENGINE, "needs the genuine engine copy (set DOCKET_DISCLOSURE_ENGINE)")
    def test_genuine_copy_accepted_changed_byte_or_symlink_refused(self):
        self.assertEqual(b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": ENGINE}), ENGINE)
        with tempfile.TemporaryDirectory() as d:
            one = _copy_engine(Path(d) / "one")
            self.assertEqual(b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": one}), one)
            f = Path(one) / "src" / "detector.js"
            f.write_bytes(f.read_bytes() + b" ")
            self.assertIsNone(b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": one}))
            three = _copy_engine(Path(d) / "three")  # the engine loads code from vendor too, so it is pinned as well
            lib = next(q for q in sorted((Path(three) / "vendor").rglob("*")) if q.is_file())
            lib.write_bytes(lib.read_bytes() + b" ")
            self.assertIsNone(b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": three}))
            two = _copy_engine(Path(d) / "two")
            try:
                os.symlink(Path(two) / "src" / "index.js", Path(two) / "src" / "extra.js")
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            self.assertIsNone(b._engine_digest(two))
            self.assertIsNone(b._engine_dir({"DOCKET_DISCLOSURE_ENGINE": two}))


class Staged(Clean):
    """prime_engine checks and runs a private copy, whatever the folder's origin."""
    REC = {"a": ["a sentence long enough"]}

    def setUp(self):
        super().setUp()
        self.made = []
        real = tempfile.mkdtemp

        def spy(*a, **k):
            path = real(*a, **k)
            if k.get("prefix") == "docket-engine-":   # the copies only, not the test's own folders
                self.made.append(path)
            return path
        p = mock.patch.object(b.tempfile, "mkdtemp", side_effect=spy)
        p.start()
        self.addCleanup(p.stop)

    def fake(self, d, body="export const detect = () => [];"):
        fake = Path(d) / "sensitive-data-detectors"
        (fake / "src").mkdir(parents=True)
        (fake / "src" / "index.js").write_text(body, encoding="utf-8")
        (fake / "package.json").write_text('{"type":"module"}', encoding="utf-8")
        return fake

    def test_a_given_engine_is_checked_inside_prime_engine(self):
        with tempfile.TemporaryDirectory() as d:
            fake = self.fake(d)
            with mock.patch.object(b.subprocess, "run") as run:
                self.assertFalse(b.prime_engine(self.REC, node="node", engine=str(fake)))   # unknown release
                run.assert_not_called()
            self.assertEqual(len(self.made), 1)
            self.assertFalse(os.path.exists(self.made[0]))

    def test_a_changed_source_is_refused_even_when_discovery_returns_it(self):
        with tempfile.TemporaryDirectory() as d:
            fake = self.fake(d)
            trust = frozenset({b._engine_digest(str(fake))})
            with mock.patch.object(b, "_TRUSTED_ENGINES", trust), mock.patch.object(b, "_engine_dir", return_value=str(fake)), \
                    mock.patch.object(b.subprocess, "run", return_value=mock.Mock(returncode=0, stdout='{"spans":[[]]}')) as run:
                self.assertTrue(b.prime_engine(self.REC, node="node"))
                self.assertEqual(run.call_count, 1)
                self.assertNotEqual(run.call_args[0][0][2], str(fake))   # Node ran the copy
                (fake / "src" / "index.js").write_text("export const detect = () => [1];", encoding="utf-8")
                self.assertFalse(b.prime_engine(self.REC, node="node"))
                self.assertEqual(run.call_count, 1)
            self.assertEqual(len(self.made), 2)
            self.assertFalse(any(os.path.exists(m) for m in self.made))

    def test_a_symlink_in_the_source_is_refused_and_leaves_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            fake = self.fake(d)
            trust = frozenset({b._engine_digest(str(fake))})
            try:
                os.symlink(fake / "src" / "index.js", fake / "src" / "extra.js")
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with mock.patch.object(b, "_TRUSTED_ENGINES", trust):
                self.assertIsNone(b._stage_engine(str(fake)))
            self.assertFalse(any(os.path.exists(m) for m in self.made))

    @unittest.skipUnless(HAVE, WHY)
    def test_a_real_run_uses_a_private_copy_and_removes_it(self):
        self.assertTrue(b.prime_engine(self.REC, node=NODE, engine=ENGINE))
        self.assertEqual(len(self.made), 1)
        self.assertFalse(os.path.exists(self.made[0]))

    def test_a_staging_failure_falls_back_to_the_built_in_screen(self):
        with mock.patch.object(b.tempfile, "mkdtemp", side_effect=OSError("no space")):
            self.assertIsNone(b._stage_engine("engine"))
            self.assertFalse(b.prime_engine(self.REC, node="node", engine="engine"))
        self.assertEqual(b._MASKED, {})

    @unittest.skipUnless(HAVE, WHY)
    def test_node_settings_that_load_code_are_not_inherited(self):
        with tempfile.TemporaryDirectory() as d:
            marker = Path(d) / "marker.txt"
            hook = Path(d) / "hook.js"
            hook.write_text("require(\"fs\").writeFileSync(" + json.dumps(str(marker)) + ", \"ran\");", encoding="utf-8")
            with mock.patch.dict(os.environ, {"NODE_OPTIONS": "--require " + str(hook)}):
                self.assertTrue(b.prime_engine({"a": [SENTENCE]}, node=NODE, engine=ENGINE))
            self.assertFalse(marker.exists())
            self.assertNotIn("example.com", b.shown(SENTENCE))

    def test_only_start_up_settings_reach_the_node_run(self):
        extra = {"LD_PRELOAD": "/x/lib.so", "DYLD_INSERT_LIBRARIES": "/x/lib.dylib", "NODE_OPTIONS": "--require /x/h.js",
                 "NODE_PATH": "/x", "npm_config_prefix": "/x", "SOME_TOKEN": "t"}
        with mock.patch.dict(os.environ, extra):
            env = b._node_env()
        self.assertEqual([k for k in env if k in extra], [])
        self.assertEqual(env.get("PATH"), os.environ.get("PATH"))


class ScriptChecks(unittest.TestCase):
    """detect_spans.mjs run directly against a fake engine folder."""
    def run_script(self, body, text="hello world"):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "src").mkdir()
            (Path(d) / "src" / "index.js").write_text(body, encoding="utf-8")
            (Path(d) / "package.json").write_text('{"type":"module"}', encoding="utf-8")
            return subprocess.run([NODE, str(MD / "detect_spans.mjs"), d], input=json.dumps({"texts": [text]}),
                                  capture_output=True, text=True, encoding="utf-8")

    @unittest.skipUnless(NODE20, "needs Node 20 or newer")
    def test_out_of_range_or_malformed_spans_exit_nonzero_with_empty_stdout(self):
        bad = ["[{type:'X',start:0,end:99}]", "[{type:'X',start:-1,end:3}]", "[{type:'X',start:3,end:3}]",
               "[{type:'X',start:1.5,end:3}]", "[{type:'X',start:'1',end:3}]", "[{start:0,end:3}]", "[{type:'',start:0,end:3}]", "[{type:7,start:0,end:3}]", "[null]", "{}", "'x'"]
        for spans in bad:
            r = self.run_script(f"export const detect = () => {spans};")
            self.assertEqual(r.returncode, 4, spans)
            self.assertEqual(r.stdout, "", spans)
        r = self.run_script("export const detect = () => [{type:'X',start:6,end:11}];")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"spans": [[{"type": "X", "start": 6, "end": 11}]]})

    @unittest.skipUnless(NODE20, "needs Node 20 or newer")
    def test_offset_inside_a_surrogate_pair_exits_4(self):
        text = "a\U0001F600b"   # the emoji takes two UTF-16 units: units 1 and 2 are one character, so offset 2 is no boundary
        for a, z in ((2, 3), (0, 2)):
            r = self.run_script(f"export const detect = () => [{{type:'X',start:{a},end:{z}}}];", text)
            self.assertEqual((r.returncode, r.stdout), (4, ""), (a, z))
        r = self.run_script("export const detect = () => [{type:'X',start:1,end:3}];", text)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"spans": [[{"type": "X", "start": 1, "end": 2}]]})


class FakeEngineOutput(Clean):
    """The Python side, with the Node run replaced by a canned answer."""
    def feed(self, texts_to_spans, **kw):
        rec = {str(i): t for i, t in enumerate(texts_to_spans)}
        out = {"spans": [texts_to_spans[t] for t in sorted(texts_to_spans)]}
        res = mock.Mock(returncode=0, stdout=json.dumps(out))
        with mock.patch.object(b.subprocess, "run", return_value=res), \
                mock.patch.object(b, "_stage_engine", side_effect=lambda e: tempfile.mkdtemp()):
            return b.prime_engine(rec, node="node", engine="engine")

    def test_dates_case_numbers_and_digests_stay_unless_a_secret_type(self):
        d, c = "Seen on 2033-04-14.", "List 45/2033 listed."
        h = f"Digest {DIGEST} ok"
        spans = {d: [{"type": "DATE", "start": 8, "end": 18}], c: [{"type": "PHONE_NUMBER", "start": 5, "end": 12}],
                 h: [{"type": "PHONE_NUMBER", "start": 7, "end": 71}]}
        self.assertTrue(self.feed(spans))
        self.assertEqual(b._MASKED, {})
        for t in spans:
            self.assertEqual(b.shown(t), t)
        spans[h] = [{"type": "SECRET", "start": 7, "end": 71}]
        self.assertTrue(self.feed(spans))
        self.assertNotIn(DIGEST, b.shown(h))
        self.assertRegex(b.shown(h), r"^Digest \[SECRET-[0-9a-f]{6}\] ok$")

    def test_overlapping_spans_merge_and_the_longest_type_wins(self):
        t = "abcdefghij klmnopqrst"
        self.assertTrue(self.feed({t: [{"type": "AAA", "start": 0, "end": 10}, {"type": "BBB", "start": 5, "end": 20}]}))
        self.assertRegex(b.shown(t), r"^\[BBB-[0-9a-f]{6}\]t$")

    def test_broken_engine_output_falls_back_silently(self):
        t = "Call me about jo at the office"
        bad = [mock.Mock(returncode=1, stdout=""), mock.Mock(returncode=0, stdout="not json"),
               mock.Mock(returncode=0, stdout=json.dumps({"spans": []})),
               mock.Mock(returncode=0, stdout=json.dumps({"spans": [[{"type": "EMAIL", "start": 3, "end": 999}]]})),
               mock.Mock(returncode=0, stdout=json.dumps({"spans": [[{"type": "EMAIL", "start": 5, "end": 2}]]})),
               mock.Mock(returncode=0, stdout=json.dumps({"spans": [[{"type": "EMAIL", "start": "1", "end": 2}]]})),
               mock.Mock(returncode=0, stdout=json.dumps({"spans": [[{"start": 1, "end": 2}]]})),
               mock.Mock(returncode=0, stdout=json.dumps({"nope": 1})),
               mock.Mock(returncode=0, stdout=json.dumps({"spans": [{}]})),
               mock.Mock(returncode=0, stdout=json.dumps({"spans": [""]})),
               mock.Mock(returncode=0, stdout=json.dumps({"spans": [[1]]})),
               mock.Mock(returncode=0, stdout=json.dumps({"spans": [["x"]]})),
               subprocess.TimeoutExpired("node", 10), OSError("gone")]
        for res in bad:
            with mock.patch.object(b.subprocess, "run", side_effect=[res] if isinstance(res, BaseException) else None,
                                   return_value=None if isinstance(res, BaseException) else res), \
                    mock.patch.object(b, "_stage_engine", side_effect=lambda e: tempfile.mkdtemp()):
                self.assertFalse(b.prime_engine({"a": [t]}, node="node", engine="engine"), res)
            self.assertEqual(b._MASKED, {})
            self.assertEqual(b.shown(t), t)


@unittest.skipUnless(HAVE, WHY)
class WithTheEngine(Clean):
    def prime(self, texts):
        self.assertTrue(b.prime_engine({"a": texts}, node=NODE, engine=ENGINE))

    def test_value_is_replaced_and_the_rest_of_the_sentence_stays(self):
        self.prime([SENTENCE])
        out = b.shown(SENTENCE)
        self.assertRegex(out, r"^Please email \[EMAIL-[0-9a-f]{6}\] or call \[PHONE_NUMBER-[0-9a-f]{6}\] before the hearing\.$")
        self.assertNotIn("example.com", out)
        self.assertNotIn("8123", out)
        self.assertEqual(b.para(SENTENCE), f"<p>{out}</p>")

    def test_same_value_same_token_within_a_build_and_not_across_builds(self):
        other = "Second note: write to " + MAIL + " again, not to " + "x.y" + "@example.com"
        self.prime([SENTENCE, other])
        tok = lambda s: __import__("re").findall(r"\[EMAIL-[0-9a-f]{6}\]", s)
        a, o = tok(b.shown(SENTENCE)), tok(b.shown(other))
        self.assertEqual(a[0], o[0])
        self.assertNotEqual(o[0], o[1])
        first = a[0]
        self.prime([SENTENCE])
        self.assertNotEqual(tok(b.shown(SENTENCE))[0], first)

    def test_joined_list_text_is_looked_up_too(self):
        rec = {"who": ["Ann", MAIL]}
        self.assertTrue(b.prime_engine(rec, node=NODE, engine=ENGINE))
        self.assertNotIn("example.com", b.esc(rec["who"]))

    def test_known_cases_on_the_engine_path(self):
        cases = {"case no after a phone": "Call 555 010/2026", "impossible date": "Filed on 31/02/2026 as noted",
                 "nonbreaking hyphens": "Phone 0555\u2011010\u20112026 now", "quoted address": f"Write to {QUOTED} today"}
        self.prime(list(cases.values()))
        # The engine masks the quoted address, so the page no longer prints it (the 0.1.6 screen alone printed it).
        self.assertNotIn("example.com", b.shown(cases["quoted address"]))
        self.assertRegex(b.shown(cases["quoted address"]), r"^Write to \[EMAIL-[0-9a-f]{6}\] today$")
        # The engine finds nothing in the other three and the built-in second net does not withhold them either:
        # these three limits stay open. When either side learns them, this test should change on purpose.
        for k in ("case no after a phone", "impossible date", "nonbreaking hyphens"):
            self.assertEqual(b.shown(cases[k]), cases[k], k)

    def test_dates_case_numbers_and_digests_print_as_before(self):
        texts = ["Hearing on 2033-04-14 and 12/03/2033.", "List 45/2033 and no. 123/2026", f"Digest {DIGEST} filed"]
        self.prime(texts)
        for t in texts:
            self.assertEqual(b.shown(t), t)

    def test_second_net_still_withholds_what_the_engine_leaves(self):
        t = "Ring 555 010 " + "9876 about it"
        self.prime([t])
        self.assertTrue(b.shown(t).startswith("(withheld: holds a phone number"))

    def test_end_to_end_page(self):
        import test_page_hearing_ledger_rules as t
        d = t.base()
        d["summary"] = [SENTENCE, "Call 555 010 " + "9876 later"]
        with tempfile.TemporaryDirectory() as home:
            case = Path(home) / "case"
            case.mkdir()
            (case / "order.txt").write_text("fictional order", encoding="utf-8")
            (case / "docket.json").write_text(json.dumps(d), encoding="utf-8")
            env = dict(os.environ, DOCKET_DISCLOSURE_ENGINE=ENGINE, PYTHONDONTWRITEBYTECODE="1")
            r = subprocess.run([sys.executable, "-B", str(MD / "build_docket.py"), str(case / "docket.json"),
                                str(Path(home) / "out.html"), "--today", "2033-05-04", "--no-images"],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            page = (Path(home) / "out.html").read_text(encoding="utf-8")
        self.assertNotIn("example.com", page)
        self.assertNotIn("8123", page)
        self.assertNotIn("9876", page)
        self.assertRegex(page, r"Please email \[EMAIL-[0-9a-f]{6}\] or call \[PHONE_NUMBER-[0-9a-f]{6}\] before the hearing\.")
        self.assertIn("(withheld: holds a phone number", page)


if __name__ == "__main__":
    unittest.main()
