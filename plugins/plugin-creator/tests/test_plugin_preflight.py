"""Tests for plugin_preflight.py: a clean package passes and each planted defect turns its check red."""
import io
import json
import os
import subprocess
import sys
import tempfile
import time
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
        make(self.root, **{".claude-plugin/plugin.json": '{"name": "demo", "version": "0.2.0", "description": NaN}'})  # Python reads it, and JSON has no such word
        self.assertEqual(states(self.root)["layout-manifest"], ("FAIL", "plugin.json does not parse: the field 'description' holds NaN, which is no value in JSON"))
        make(self.root, **{".claude-plugin/plugin.json": "[NaN]"})
        self.assertEqual(states(self.root)["layout-manifest"][1], "plugin.json does not parse: NaN is no value in JSON")

    def test_a_field_that_stands_twice_is_refused(self):
        """The last of two versions counted, and the first one passed without a word."""
        def state(more):
            make(self.root, **{".claude-plugin/plugin.json": '{"name": "demo", "version": "0.2.0", "description": "d", %s}' % more})
            return states(self.root)["layout-manifest"]
        for more, name in (('"version": "0.3.0"', "version"), ('"vers\\u0069on": "0.3.0"', "version"), ('"author": {"name": "a", "name": "b"}', "name")):
            self.assertEqual(state(more), ("FAIL", f"plugin.json does not parse: the field {name!r} stands twice"))
        self.assertEqual(state('"author": {"name": "a"}, "Version": "0.3.0"')[0], "PASS")      # not in one object, or another field
        for more, what in (('"Ann": 1, "Ann": 1', "stands twice"), ('"author": [{"Ann": [NaN]}]', "holds NaN, which is no value in JSON")):     # a name of the file's own is not shown
            self.assertEqual(state(more), ("FAIL", "plugin.json does not parse: a field " + what))
        rules, said = self.root / "rules.json", io.StringIO()
        rules.write_text('{"allowed_top": ["skills"], "allowed_top": ["skills", "tests"]}', encoding="utf-8")
        with redirect_stderr(said):
            self.assertEqual(pf.main([str(self.root), "--rules", str(rules)]), 2)
        self.assertEqual(said.getvalue(), "input: rules unreadable: the field 'allowed_top' stands twice\n")
        make(self.root, **{".claude-plugin/plugin.json": "[" * 200000})
        self.assertEqual(states(self.root)["layout-manifest"], ("FAIL", "plugin.json does not parse: its lists and maps are nested too deeply to read"))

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

    def test_description_is_measured_as_claude_reads_it(self):
        """1,021 characters with 22 escaped quotes were counted as 1,043 and refused."""
        def skill(line):
            return GOOD_SKILL.replace("description: Does a demo job. Use for demo asks.", line)
        self.assertNotEqual(skill("x"), GOOD_SKILL)
        def quoted(n):                                           # n characters, 22 of them quotes
            return 'description: "' + '\\"' * 22 + "x" * (n - 22) + '"'
        folded = lambda n: "description: >-\n  " + "x" * 500 + "\n  " + "y" * (n - 501)
        for line, size in ((quoted(1021), 1021), (quoted(1024), 1024), (folded(1024), 1024),
                           ("description: 'it''s here'", 9), ('description: Use for "make a plugin"', 23),
                           ("description:\n  on the next line", 16), ("description: >2-  # why\n  one\n  two", 7),
                           ('description: >-\n  "one" and "two"', 15)):
            self.assertEqual(len(pf.frontmatter(skill(line))["description"]), size, line[:40])
            make(self.root, **{"skills/demo/SKILL.md": skill(line)})
            self.assertEqual(states(self.root)["skills-frontmatter"][0], "PASS", line[:40])
        for line in (quoted(1025), folded(1025),                 # a long folded text once passed as ">-"
                     "description:\n  - one\n  - two", "description:\n  one: two"):
            make(self.root, **{"skills/demo/SKILL.md": skill(line)})
            self.red("skills-frontmatter")

    def test_a_description_over_several_lines_is_counted_to_the_character(self):
        """Blank lines, line ends and deeper indents in a block were dropped, so a description of more than 1,024
        characters could pass. Each text below is what a full YAML reader gives."""
        def skill(value):
            return GOOD_SKILL.replace("description: Does a demo job. Use for demo asks.", "description: " + value)
        for value, text in ((">-\n  one\n  two\n\n\n  three", "one two\n\nthree"), (">\n  one\n    two\n  three\n", "one\n  two\nthree\n"),
                            ("|\n\n  one\n\n    two\n  three", "\none\n\n  two\nthree\n"), ("|2-\n    one\n  two", "  one\ntwo"),
                            ("|+\n  one\n\n", "one\n\n\n"), (">+  # 9 notes\n  one\n  two\n", "one two\n\n"),
                            ("one\n    two\n\n  three", "one two\nthree"), ('"one\n\n  \\"two\\""  # a note', 'one\n"two"'),
                            ("'it''s'  # a note", "it's"), ("C# in C  # a note", "C# in C"), ("# a note\n  # one more\n  one", "one"),
                            ("|\n one", "one\n"), (">-\n  one\n   two\n  three", "one\n two\nthree"), ("# a note\n  |-\n  one", "one"),
                            ("Use when: one  \n  # a note", "Use when: one")):
            self.assertEqual(pf.frontmatter(skill(value).replace("\n---\n#", "\nmodel: x\n---\n#"))["description"], text, value)
        for n, state in ((1022, "PASS"), (1023, "FAIL")):        # the last key: its blank last line, which "|+" keeps, was lost
            line = "|+\n  " + "x" * n + "\n"
            self.assertEqual(len(pf.frontmatter(skill(line))["description"]), n + 2)
            make(self.root, **{"skills/demo/SKILL.md": skill(line)})
            self.assertEqual(states(self.root)["skills-frontmatter"][0], state, n)
        def paragraphs(n):                                       # n of 14 characters, a blank line between two
            return "|\n" + "\n\n".join(["  " + "x" * 14] * n)
        for n, size, state in ((64, 1023, "PASS"), (65, 1039, "FAIL")):
            self.assertEqual(len(pf.frontmatter(skill(paragraphs(n)))["description"]), size)
            make(self.root, **{"skills/demo/SKILL.md": skill(paragraphs(n))})
            self.assertEqual(states(self.root)["skills-frontmatter"][0], state, size)

    def test_an_alias_or_an_escape_does_not_hide_the_length(self):
        """An alias to 1,025 characters was counted as the 5 of its name, and "\\x41", which is one letter, as three."""
        def skill(value):
            return GOOD_SKILL.replace("description: Does a demo job. Use for demo asks.", "copied: &copy " + "x" * 1025 + "\ndescription: " + value)
        for value, text in (('"\\x41\\u00e9\\U0001F600\\t\\"\\\\\\/"', 'A\u00e9\U0001F600\t"\\/'), ('"one\\\n  two \\\n  \\ three"', "onetwo  three"),
                            ('"' + "x" * 1022 + '\\x41\\x42"', "x" * 1022 + "AB"), ("|\n    one\n  # a note", "one\n"), ('"\\ud7ff\\ue000"', "\ud7ff\ue000")):
            self.assertEqual(pf.frontmatter(skill(value))["description"], text, value[-40:])
            make(self.root, **{"skills/demo/SKILL.md": skill(value)})
            self.assertEqual(states(self.root)["skills-frontmatter"][0], "PASS", value[-40:])
        for value in ("*copy", "&here one", "!!str one", "[one, two]", "{one: two}", '"one', '"one" two', "'one' two", '"\\q"', '"\\x4"',
                      '"\\ud800"', '"\\U0000dfff"', '"\\ud83d\\ude00"'):  # half of a character, alone or in a pair: libyaml refuses it
            make(self.root, **{"skills/demo/SKILL.md": skill(value)})
            state, why = states(self.root)["skills-frontmatter"][:2]
            self.assertEqual(state, "FAIL", value)
            self.assertIn("must be text to YAML", why, value)
        make(self.root, **{"skills/demo/SKILL.md": skill("one").replace("name: demo", "name: *copy")})
        self.red("skills-frontmatter")

    def test_a_character_that_yaml_refuses_fails_wherever_it_stands_in_the_header(self):
        """A description with U+0001 in it passed as text, and no YAML reader takes such a header."""
        md = self.root / "skills/demo/SKILL.md"
        def state(value, more=""):
            make(self.root, **{"skills/demo/SKILL.md": GOOD_SKILL})
            md.write_bytes(GOOD_SKILL.replace("description: Does a demo job. Use for demo asks.", "description: " + value + more).encode("utf-8", "surrogateescape"))
            return states(self.root)["skills-frontmatter"][:2]
        for code in (0x01, 0x08, 0x0B, 0x0C, 0x1B, 0x7F, 0x85, 0x9F, 0x2028, 0x2029, 0xFFFE):
            c = chr(code)
            for value, more, line in (("one" + c + "two", "", 3), ('"one' + c + '"', "", 3), ("|\n  one\n  " + c, "", 5), ("one  # a " + c, "", 3), ("one", "\nmodel: x" + c + "y", 4)):
                got, why = state(value, more)
                self.assertEqual(got, "FAIL", ascii(value))
                self.assertIn(f"line {line} of the header holds the character U+{code:04X}", why, ascii(value))
        self.assertIn("line 3 of the header holds a byte that is not UTF-8", state("caf\udce9")[1])
        # written as an escape it is text, and so are a tab, a no-break space, a letter of any script and an emoji as they stand; below the header all may stand
        for value in ('"one \\x01 \\x85 \\u2028"', "one\u00a0two", '"one\ttwo"', "caf\u00e9 \u0664 \U0001f600"):
            self.assertEqual(state(value)[0], "PASS", ascii(value))
        for body in (b"# Demo\n\x01 \xe9\n", b"\xe2\x80\xa8\n# Demo\n", b"\n \x0c\n# Demo\n"):      # the second and the third begin with blank lines
            md.write_bytes(GOOD_SKILL.replace("# Demo\n", "").encode() + body)
            self.assertEqual(states(self.root)["skills-frontmatter"][0], "PASS", body)

    def test_a_file_may_end_with_its_header(self):
        """A file whose last line is the closing --- had "no frontmatter", and passed with one line end more."""
        md = self.root / "skills/demo/SKILL.md"
        make(self.root, **{"skills/demo/SKILL.md": GOOD_SKILL})
        for end, state in (("", "PASS"), ("\n", "PASS"), (" \t", "PASS"), (" \r\n", "PASS"), ("\n# Demo", "PASS"), (" x", "FAIL"), ("-", "FAIL")):
            md.write_bytes(("---\nname: demo\ndescription: Does a demo job.\n---" + end).encode())
            self.assertEqual(states(self.root)["skills-frontmatter"][0], state, ascii(end))

    def test_a_header_may_hold_no_line(self):
        """With the closing --- right under the opening one, the next --- of the body was taken for the end of the header."""
        for text, found in (("---\n---\n# Demo \x01\n---\n", {}), ("--- \n---", {}), ("---\n\n---\nname: demo\n---\n", {}), ("---\nname: demo\n---\n---\n", {"name": "demo"})):
            self.assertEqual(pf.frontmatter(text), found, text)
            make(self.root, **{"skills/demo/SKILL.md": text})
            self.assertNotIn("of the header", states(self.root)["skills-frontmatter"][1], text)

    def test_a_character_that_the_screen_cannot_show_stops_none_of_the_scripts(self):
        """On a Windows screen that knows Latin letters only, a name in Japanese ended each of them in an error of Python's own."""
        make(self.root, **{".claude-plugin/plugin.json": '{"name": "\\ud800\u65e5", "version": "0.2.0", "description": "d"}'})
        row = {"outcome": "O1", "segment": "\u65e5", "participant": "a", "importance": 5, "satisfaction": 2, "source": "customer"}
        ratings, log, out = self.root / "ratings.jsonl", self.root / "log.jsonl", self.root / "\u65e5"
        ratings.write_text(json.dumps(row), encoding="utf-8")
        log.write_text(json.dumps({"type": "user", "uuid": "u0", "message": {"content": "Sort them"}}), encoding="utf-8")
        for script, args, code, words in (("plugin_preflight.py", [self.root, "--no-validate"], 0, "layout-manifest: \\ud800\\u65e5 0.2.0"),
                                          ("odi_eval.py", ["score", ratings], 0, "'\\u65e5'"), ("mine_run.py", ["mine", log, "--out", out], 0, "\\u65e5")):
            run = subprocess.run([sys.executable, "-B", str(Path(pf.__file__).with_name(script)), *map(str, args)], capture_output=True, text=True,
                                 env={**os.environ, "PYTHONIOENCODING": "ascii"})
            self.assertEqual((run.returncode, run.stderr), (code, ""), script)
            self.assertIn(words, run.stdout, script)

    def test_a_key_may_stand_in_quotes(self):
        """With "description": in quotes, which YAML reads as the same key, the description was reported as missing."""
        for name, key in (('"name"', '"description"'), ("'name'", "'description' "), ("name", '"descr\\x69ption"')):
            make(self.root, **{"skills/demo/SKILL.md": f'---\n{name}: demo\n"a: b": one\n{key}: Does a demo job\n---\n# Demo\n'})
            self.assertEqual(states(self.root)["skills-frontmatter"][0], "PASS", key)
        for key in ('"description" # one', "description #", '"description"s', '"desc\\ription"'):       # no key, or another one
            make(self.root, **{"skills/demo/SKILL.md": f"---\nname: demo\n{key}: Does a demo job\n---\n# Demo\n"})
            self.red("skills-frontmatter")

    def test_a_key_that_stands_twice_fails(self):
        """The second description took the place of the first without a word. Readers that want each key once refuse the header, and others keep the last."""
        def state(header):
            make(self.root, **{"skills/demo/SKILL.md": f"---\nname: demo\n{header}\n---\n# Demo\n"})
            return states(self.root)["skills-frontmatter"][:2]
        for header, line in (("description: One\ndescription: Two", 4), ("description: One\n'description': Two", 4), ('description: One\n"descr\\x69ption" : Two', 4),
                             ("description: One\nname: demo", 4), ("license: MIT\ndescription: |\n  One\nlicense: MIT", 6), ("Ann: 1\n# a note\n\nAnn: 2\nAnn: 3", 6)):
            got, why = state(header)
            self.assertEqual(got, "FAIL", header)
            self.assertIn(f"line {line} of the header holds a key that stands above it already", why)
            self.assertNotIn("Ann", why)
        # a key inside another one, in a text or in a comment is none of the header's own, and nothing below the header is
        for header in ("metadata:\n  name: x\n  description: y\ndescription: One", "description: |\n  name: x\n  name: y", "# description: Two\ndescription: One",
                       "description: One\n---\ndescription: Two", "Description: Two\ndescription: One", "description: One\nhooks:\n- name: a\n- name: b"):
            self.assertEqual(state(header)[0], "PASS", header)

    def test_a_key_is_text_to_yaml(self):
        """1 and 01 are one number to YAML, and 1 and "1" are two keys: told apart as they are typed, the first two passed and the others did not."""
        def state(more):
            make(self.root, **{"skills/demo/SKILL.md": f"---\nname: demo\ndescription: One\n{more}\n---\n# Demo\n"})
            return states(self.root)["skills-frontmatter"][:2]
        for more in ("1: a\n01: b", "1: a\n\"1\": b", "0x1F: a", "1.5: a", "true: a", "Yes: a", "~: a", "2033-03-30: a", "<<: a"):
            with self.subTest(header=more):
                self.assertIn("line 4 of the header is neither a key that is text to YAML", state(more)[1])
        # YAML looks for the colon of a key within 1,024 characters, quotes and spaces before it counted. A sign alone, its colon right behind it, is text
        long = "k" * 1024
        for more in (long + "k: a", long + " : a", f'"{long[1:]}": a', "- : a", "? : a", "--- : a", "... : a"):
            with self.subTest(header=more):
                self.assertEqual(state(more)[0], "FAIL")
        for more in ("\"1\": a\n\"01\": b\n'true': c", "1a: a\n1-2: b\ntrue x: c", long + ": a", f'"{long[2:]}": a', long[1:] + " : a", "-: a\n?: b\n:: c\n---: d\ne:: f"):
            with self.subTest(header=more):
                self.assertEqual(state(more)[0], "PASS", state(more)[1])

    def test_a_line_of_the_header_that_is_no_key_fails(self):
        """With a sign of YAML's own in front, such as an anchor, a second description was taken for another key and hid behind the first."""
        def state(header):
            make(self.root, **{"skills/demo/SKILL.md": f"---\n{header}\n---\n# Demo\n"})
            return states(self.root)["skills-frontmatter"][:2]
        good = "name: demo\ndescription: One\n"
        for more in ("&a description: Two", "!!str description: Two", '? "description"\n: Two', "x: &a description\n*a : Two", "{description: Two}", "stray", "...",
                     "description #: Two", '"descr\\qiption": Two', '"description"s: Two', 'x: "one\ntwo"', "@x: one", "- x", "[x]: one"):
            got, why = state(more + "\n" + good if more == "- x" else good + more)
            self.assertEqual(got, "FAIL", more)
            line = 2 if more == "- x" else 5 if more[0] == "x" else 4
            self.assertIn(f"line {line} of the header is neither a key", why, more)
        self.assertIn("line 2 of the header is neither a key", state("  x: one\n" + good)[1])
        for header in (good + "tools:\n- Read\n-\n  Write\n\n# a note\n  # one more", "\n# a note\n  # one more\n" + good, good + "-x: one\n?y: two\n:z: three\na-b c#d: four",
                       good + '"": one\n"&a b": two\n\'- c\' : three\nx:\n  one: two\n  "three\n  four"'):
            self.assertEqual(state(header)[0], "PASS", header)

    def test_a_list_item_belongs_to_a_key_with_nothing_else(self):
        """A model and a stray item under it passed, and no YAML reader takes such a header."""
        def state(more):
            make(self.root, **{"skills/demo/SKILL.md": f"---\nname: demo\ndescription: One\n{more}\n---\n# Demo\n"})
            return states(self.root)["skills-frontmatter"][:2]
        for more, line in (("x: one\n- two", 5), ("x: 'one'\n# a note\n- two", 6), ("x: |\n- two", 5), ("x: [one]\n- two", 5), ("x: *a\n- two", 5), ("x: &a one\n- two", 5), ("x: one &a\n- two", 5),
                           ("x: - one\n- two", 5), ("x:\n  - one\n- two", 6), ("x:\n\n  one\n- two", 7), ("x:\n- one\nz: three\n- two", 7), ("x:\n- one\n-two", 6),
                           ("x:\n  &a one\n- two", 6), ("x:\n  &a\n  - one\n- two", 7), ("x:\n  *a\n- two", 6), ("x: one\n  &a\n- two", 6), ("x:\n&a\n- two", 5)):
            got, why = state(more)
            self.assertEqual(got, "FAIL", more)
            self.assertIn(f"line {line} of the header is neither a key", why, more)
        for more in ("x:\n- one\n- two", "x: # a note\n- one\n  # one more\n\n- two\n  three", "x: &a\n- one", "x: !!seq &a # a note\n\n- one", "x:\n# a note\n- one: 1\n  two: 2\n-\n- three",
                     "x:\n  &a\n- one", "x: !!seq\n\n  &a # a note\n- one\n- two"):  # an anchor or a tag on a line of its own
            self.assertEqual(state(more)[0], "PASS", more)

    def test_a_tab_in_front_of_a_line_fails(self):
        """A tab and a word under a model passed for an indented line, and a line with nothing but a tab under a block was left out. PyYAML and libyaml refuse both."""
        def state(header):
            make(self.root, **{"skills/demo/SKILL.md": f"---\n{header}\n---\n# Demo\n"})
            return states(self.root)["skills-frontmatter"][:2]
        name, both = "name: demo\n", "name: demo\ndescription: One\n"
        for header, line in ((both + "model: fast\n\tstray", 5), (both + "model: fast\n\t\nlicense: MIT", 5), (both + "\t# a note", 4), (both + "tools:\n\t- Read", 5), (both + 'model: "one\n\ttwo"', 5),
                             ("\t\n" + both, 2), (name + "description: |\n  One\n\t", 5), (name + "description:\n\tOne", 4), (name + 'description: "One\n\ttwo"', 4), (name + "description: One\n\t two", 4)):
            got, why = state(header)
            self.assertEqual(got, "FAIL", header)
            self.assertIn(f"line {line} of the header begins with a tab", why, header)
        for value in ("\n \tOne", " # a note\n  \t\n  One", " One\n \ttwo", " One\n  \t", " One\n  \t# a note", ' "One"\n  \t', " 'One\n  two'\n  \t# a note", "\n \t|\n  One", " |\n  \tOne", " >\n\n  \t\n  One",
                      " |\n  One\n \t", " |\n  One\n # a note\n \t# one more", " |2\n \tOne"):
            got, why = state(name + "description:" + value)
            self.assertEqual(got, "FAIL", value)
            self.assertIn("or tab in front of a line", why, value)
        # beside the key, in a line, between quotes, and in the text of a block a tab may stand
        for value in ("\tOne", " \t One \t ", " One\ttwo\t# a\tnote", ' "One\n \t\n  \ttwo"\n  # a note', " 'One\n \ttwo'", '\n  "One\n \ttwo"', " |2\n  \tOne", " |\n  One\n  \ttwo\n  \t\n   \t", " >-\n\n One\n \t"):
            self.assertEqual(state(name + "description:" + value)[0], "PASS", value)
        self.assertIn("line 2 of the header is neither a key", state(" \t# a note\n" + both)[1])
        for item, got in (("-\tRead", "FAIL"), ("- \tRead", "FAIL"), ("-\t", "FAIL"), ("- Read\t", "PASS"), ("-  Read", "PASS"), ("- ", "PASS"), ("- # a note", "PASS")):
            self.assertEqual(state(both + "tools:\n" + item)[0], got, item)

    def test_each_form_that_yaml_reads_as_something_else_is_no_text(self):
        """What at least one release of PyYAML 6, yaml 2 or js-yaml from 3.13 on takes for a word of its own, a number or a time, and the neighbours that
        each of them takes for text. Older ones of js-yaml read 1_000e5 as a hundred million, and yaml before 2.4.3 a sign before .nan."""
        def text(value):
            return pf.frontmatter(f"---\ndescription: {value}\n---\n")["description"]
        for value in ("~ null Null NULL true True TRUE false False FALSE y Y yes Yes YES n N no No NO on On ON off Off OFF << = .nan .NaN .NAN .inf -.Inf +.INF "
                      "7 -7. +7.5 7e3 .5E3 0o17 0x1F 0b1_0 0_17 -0x1_F 1_000 1:30 1_0.5_0 1_0.5e+3 1:30.5 .5_0 .5_0e-3 "
                      "1_000e5 1_.e-5 1_e5 0_9 +08_1 09_. -0o17 0o1_7 .5_ ._5 ._5e3 .__e5 1__ 0_ -.5e3 -.nan +.NaN "
                      "2026-12-24 2026-1-5T1:02:03 2026-1-5t1:02:03.5Z").split() + ["2026-1-5 1:02:03 +5", "2026-1-5 1:02:03-05:30"]:
            self.assertIsNone(text(value), value)
        for value in "nULL tRUE yES oN -nan .Nan .iNF 0o18 0o7_ 0xG 0b2 1:60 1:3_0 -y +~ 09_ _9 -._5 ._ 1e5_ 1_e_5 e5 .e5 1.2.3 00:30 1:30e2".split():
            self.assertEqual(text(value), value)

    def test_a_long_run_of_blanks_is_read_once(self):
        """The time for a header grew with the square of its longest run of blanks: 40,000 of them took up to twenty seconds. Each place
        where such a run can stand has a line here, and each kind of run."""
        for blank in (" ", "\t", " \n", "\n\n "):
            for line in ("description: a{}b", 'description: "a{}b"', "description: 'a{}b'", "description: 1{}x", "description: 2026-12-24 {}z", 'description: "a"{}b',
                         "description: a{}#b", 'description: "a\\ {}b"', "description: >\n  a{}b", "a{}b: c", "a{}b", '"a"{}b'):
                text, began = "---\n" + line.format(blank * (40_000 // len(blank))) + "\n---\n", time.process_time()  # what this process works, however busy the computer is
                pf.frontmatter(text)
                self.assertLess(time.process_time() - began, 1, (line, blank))
        self.assertEqual(pf.frontmatter('---\ndescription: "a \\  \n  b  c"\n---\n'), {"description": "a   b  c"})  # a blank as an escape, a line end behind it
        self.assertEqual(pf.header_keys("---\na  b \t: x\na #b: c\n---\n"), ([("a  b", [" x", "a #b: c"], 2)], 3))

    def test_what_yaml_does_not_read_as_text_is_no_description(self):
        """A map under the key whose own key was two words, and a plain true, passed as texts of 25 and 4 characters. A
        no-break space at the end, which YAML keeps, was cut off, so that 1,025 characters passed as 1,024."""
        def state(value, name="demo"):
            make(self.root, **{"skills/demo/SKILL.md": GOOD_SKILL.replace(
                "description: Does a demo job. Use for demo asks.", "description:" + value).replace("name: demo", "name: " + name)})
            return states(self.root)["skills-frontmatter"][:2]
        for value in ("\n  target audience: founders", "\n  target audience: founders  # a note", '\n  "two words": one', " one\n  two: three",
                      " Use when: one\n  two", " one two:", " true", " True # a note", "\n  false", " no", " null", " ~", " 42", " 4.5", " 1e3", " 0x1F",
                      " 12:30", " 12:30.5", " 2026-12-24", " 2026-12-24 10:00:00", " 2026-1-5 1:02:03", " y", " 017", " 0o17", " 0b1", " 1_000", " one  # a note\n  two", " one\n  # a note\n  two", ' "one"  # a note\n  two',
                      " 2026-12-24\n  10:00:00", "\n  2026-12-24 10:00:00 \n    +05:00", " |\n  one\n two", "\n- one", " -", " @one",
                      " task:\tone", " task:\tone # note: two", " task:\t#: two",  # a colon with a tab behind it, also where a comment holds a colon and a space
                      ' "\\x\u0664\u0661"'):  # the digits of another script are none of an escape's
            got, why = state(value)
            self.assertEqual(got, "FAIL", value)
            self.assertIn("must be text to YAML", why, value)
        for value in ("\n  one\n  true", ' "true"', " '42'", " true story", " 42 jobs", " 2026-12-24 to 2026-12-31", " 2026-12-24\n  to 2026-12-31", " 2026-12-24\n\n  10:00:00", " 12:30e2", " 1.2.3", " 2026-1-5", " Use when: one asks", " Use when: one # two\n  # a note",
                      " \u0661\u0662\u0663", " 1\u0662", " \u0967.\u0968",  # digits, and no number to YAML
                      " task: # a note", " task:\tone, note: two", " a:b", " one\u00a0# two", " \t one \t ", "\n  # a note\n  |\n    one: two", " one  # a note\n  # one more\n# and one"):
            self.assertEqual(state(value)[0], "PASS", value)
        self.assertEqual(pf.frontmatter("---\ndescription: Use when: one # two\nname: \u00a0one\u00a0\nx: [\n---\n"), {"description": "Use when: one # two", "name": "\u00a0one\u00a0"})
        for value in (" " + "x" * 1023, "\n  " + "x" * 1023, ' "' + "x" * 1023, " |-\n  " + "x" * 1023):
            end = '"' if '"' in value else ""
            self.assertEqual(state(value + "\u00a0" + end)[0], "PASS", value[:8])
            self.assertEqual(state(value + "x\u00a0" + end)[0], "FAIL", value[:8])
        for value in ("", "# a note", '""', '"  "', '"\u00a0"', "|\n\n"):
            self.assertIn("not blank", state(" " + value)[1], value)
        for name in ("true", "42"):
            self.assertIn("name must be text to YAML", state(" one", name)[1])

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

