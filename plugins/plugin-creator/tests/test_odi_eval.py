"""Tests for odi_eval.py: a good job card passes, each planted defect is red, and the opportunity formula holds."""
import copy
import io
import json
import re
import sys
import tempfile
import unittest
import warnings
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "create-plugin" / "scripts"))
import odi_eval as oe  # noqa: E402

CARD = {
    "plugin": "example-cash",
    "job": "Know how many months of cash the company has left",
    "situation": "A founder asks for runway with bank exports from several group companies",
    "outcomes": [
        {"id": "O1", "statement": "Minimize the likelihood of counting a payment between group companies as new cash"},
        {"id": "O2", "statement": "Minimize the time it takes to see the cash position across all accounts"},
    ],
    "hire": {"hire_when": "a runway, burn or cash-position question with account data",
             "skip_when": "a tax question or a single invoice lookup"},
    "exceptions": [
        {"id": "E1", "consequence": "runway overstated by the size of the transfer",
         "test": "tests/test_group_names.py::TestNames::test_case_and_spacing_variants"},
    ],
    "measurement": {"hiring": "selection on 20 requests incl. 5 near misses",
                    "job": "verified completion on held-out businesses",
                    "outcome": "customer importance and satisfaction, asked before any solution is shown"},
    "evaluator": "a judge other than the plugin's author, blind to arm",
    "decision_rule": "keep only if it achieves a verified result the stronger alternative could not, or cuts errors or effort on new work",
}

def states(card, package=None):
    return {name: state for name, state, _ in oe.check_card(card, package)}

class Card(unittest.TestCase):
    def test_good_card_passes(self):
        self.assertEqual({s for s in states(CARD).values()}, {"PASS", "UNRUN"})
        self.assertEqual(states(CARD)["card-exception-tests-exist"], "UNRUN")  # no --package: never a quiet pass

    def test_each_planted_defect_turns_its_check_red(self):
        def planted(check, edit):
            card = copy.deepcopy(CARD)
            edit(card)
            self.assertEqual(states(card)[check], "FAIL", check)
        planted("card-fields", lambda c: c.pop("evaluator"))
        planted("card-outcome-form", lambda c: c["outcomes"][1].update(statement="Fast cash dashboard"))
        planted("card-ratings-are-customers", lambda c: c["outcomes"][0].update(rating={"importance": 9, "source": "inferred"}))
        planted("card-ratings-are-customers", lambda c: c["outcomes"][0].update(rating={}))  # unlabelled
        planted("card-hire-and-skip", lambda c: c["hire"].pop("skip_when"))
        planted("card-three-relationships", lambda c: c["measurement"].pop("hiring"))
        planted("card-exceptions-tied", lambda c: c["exceptions"][0].pop("test"))

    def test_a_failed_card_shows_none_of_its_own_words(self):
        """The id of an outcome or an exception was printed, and one typed as a number ended in an error of Python's own."""
        card = copy.deepcopy(CARD)
        card["outcomes"] += [{"id": "Ann", "statement": "Ann's dashboard"}, {"id": 7, "statement": "", "rating": {"Ann": 5}}]
        card["exceptions"] += [{"id": "Ann", "test": "tests/ann.py"}, {"id": 7, "consequence": "Ann"}]
        with tempfile.TemporaryDirectory() as tmp:
            said = {name: detail for name, state, detail in oe.check_card(card, Path(tmp)) if state == "FAIL"}
        self.assertEqual(said, {"card-outcome-form": "not 'Minimize the ...' form: outcome 3, outcome 4",
                                "card-ratings-are-customers": "inferred or unlabelled value stored as a rating: outcome 4",
                                "card-exceptions-tied": "each exception needs a consequence and a test: exception 2, exception 3",
                                "card-exception-tests-exist": "not found: the test of exception 1, the test of exception 2"})

    def test_a_value_of_another_kind_is_named_by_its_place(self):
        """A statement that was null ended the check in an error of Python's own. Nothing filled in counts as left out, and any other kind is refused."""
        def said(value, *at):
            card = copy.deepcopy(CARD)
            card["outcomes"].append({"statement": "Minimize the time"})
            within = card
            for key in at[:-1]:
                within = within[key]
            if at:
                within[at[-1]] = value
            try:
                return {name: detail for name, state, detail in oe.check_card(card if at else value) if state == "FAIL"}
            except ValueError as exc:
                return str(exc)
        for at, place, needed in (((), "the card", dict), (("outcomes",), "the field 'outcomes'", list), (("exceptions",), "the field 'exceptions'", list), (("hire",), "the field 'hire'", dict),
                                  (("measurement",), "the field 'measurement'", dict), (("outcomes", 1), "outcome 2", dict), (("exceptions", 0), "exception 1", dict),
                                  (("outcomes", 2, "statement"), "the statement of outcome 3", str), (("exceptions", 0, "test"), "the test of exception 1", str)):
            must = {dict: "a map", list: "a list", str: "a text"}
            for value, what in (("Ann", "a text"), (["Ann"], "a list"), ({"Ann": 1}, "a map"), (7, "a number"), (0.5, "a number"), (True, "true or false")):
                if not isinstance(value, needed):
                    self.assertEqual(said(value, *at), f"{place} is {what}; it must be {must[needed]}")
            for value in (None, "", 0, False, [], {}):
                self.assertEqual(said(value, *at), said(needed(), *at), (at, value))
                self.assertIsInstance(said(value, *at), dict)
        self.assertEqual(said(None, "outcomes", 1, "statement"), {"card-outcome-form": "not 'Minimize the ...' form: outcome 2"})
        self.assertEqual(said(None, "outcomes", 1), said(None, "outcomes", 1, "statement"))

    def test_a_number_in_a_card_counts_as_it_was_typed(self):
        """1e-500 is 0 to Python, so a statement with it was told as one with nothing in it."""
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "card.json"
            for typed, code in (("1e-500", 2), ("-2.50e-99999999999999999999", 2), ("1e99999999999999999999", 2), ("9" * 5000, 2), ("0", 1), ("-0.0", 1), ("0e7", 1), ("0E-99999999999999999999", 1)):
                f.write_text(json.dumps({**CARD, "outcomes": [{"statement": "typed"}]}).replace('"typed"', typed), encoding="utf-8")
                with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(oe.main(["check-card", str(f)]), code, typed[:30])
                self.assertEqual(err.getvalue(), "input: the statement of outcome 1 is a number; it must be a text\n" if code == 2 else "")
                self.assertEqual("not 'Minimize the ...' form: outcome 1\n" in out.getvalue(), code == 1)

    def test_a_field_of_the_card_is_called_by_its_name(self):
        """A second `statement` in an outcome was "a field", as if the script did not know it."""
        example = Path(oe.__file__).resolve().parents[1] / "assets" / "job-card.example.json"
        names = set(re.findall(r'"(\w+)":', example.read_text(encoding="utf-8"))) - {"_note"} | {"rating", "source"}
        self.assertEqual({oe.called(name) for name in names}, {f"the field {name!r}" for name in names})

    def test_exception_test_must_be_a_compiling_test_inside_the_package(self):
        name = "test_case_and_spacing_variants"
        head = "import unittest\n\nclass TestNames(unittest.TestCase):\n"
        good = head + f"    def {name}(self):\n        pass\n"
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp) / "pkg"
            (pkg / "tests").mkdir(parents=True)
            (Path(tmp) / "outside.py").write_text(good, encoding="utf-8")

            def verdict(test, body=None):
                if body is not None:
                    (pkg / "tests" / "test_x.py").write_text(body, encoding="utf-8")
                card = copy.deepcopy(CARD)
                card["exceptions"][0]["test"] = test
                return states(card, pkg)["card-exception-tests-exist"]
            mine = "tests/test_x.py::TestNames::" + name
            self.assertEqual(verdict(mine), "FAIL")  # no such file
            for test, body in (("../outside.py::TestNames::" + name, None), (str(Path(tmp) / "outside.py"), None),  # outside the package
                               ("tests/test_x.py", "VALUE = 1\n"),  # a file with no test
                               ("tests/test_x.py", head + "    pass\n"),  # an empty class
                               (mine, head + "    def test_other(self):\n        pass\n"),  # a file, but not that test
                               (mine, head + f"    def {name}(self):\n    pass\n"), (mine, "    " + good),  # does not compile
                               (mine, "return\n" + good), (mine, good + "nonlocal x\n")):  # nor does this, which ast.parse alone lets pass
                self.assertEqual(verdict(test, body), "FAIL", (test, body))
            for body in (good, "\ufeff" + good):  # Python runs a file that begins with a byte order mark as well
                self.assertEqual(verdict(mine, body), "PASS")

    def test_a_name_that_no_file_can_have_is_not_found(self):
        """Such a name ended the check in an error of Python's own, which showed it."""
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("a" * 5000, "a" * 5000 + "/b.py::T::test_a", "tests/\0.py::T::test_a", "\ud800", "."):
                card = {**CARD, "exceptions": [{**CARD["exceptions"][0], "test": name}]}
                self.assertIn(("card-exception-tests-exist", "FAIL", "not found: the test of exception 1"), oe.check_card(card, Path(tmp)), name[:30])

    def test_links_in_a_ring_lead_to_no_test(self):
        """They ended the check in an error that showed the name, up to Python 3.12."""
        with tempfile.TemporaryDirectory() as tmp:
            try:
                for name, link in (("ring.py", "gnir.py"), ("gnir.py", "ring.py")):
                    (Path(tmp) / name).symlink_to(link)
            except (OSError, NotImplementedError):  # on Windows it takes a right that not every account has
                self.skipTest("no links can be made here")
            card = {**CARD, "exceptions": [{**CARD["exceptions"][0], "test": "ring.py::T::test_a"}]}
            for package in (Path(tmp), Path(tmp) / "ring.py"):
                self.assertEqual(states(card, package)["card-exception-tests-exist"], "FAIL")

    def test_what_python_says_of_a_test_file_is_not_shown(self):
        """A file that is nested too deeply ended the check in an error that showed the name. An escape such as \\d is a warning, which shows the file's name
        and the line."""
        with tempfile.TemporaryDirectory() as tmp, warnings.catch_warnings(record=True) as said:
            warnings.simplefilter("always")
            for name, body in (("minus.py", "-" * 100000 + "1"), ("sum.py", "1" + "+1" * 100000), ("warns.py", "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        '\\d'\n")):
                (Path(tmp) / name).write_text(body, encoding="utf-8")
            for name, state in (("minus.py", "FAIL"), ("sum.py", "FAIL"), ("warns.py", "PASS")):
                card = {**CARD, "exceptions": [{**CARD["exceptions"][0], "test": name + "::T::test_a"}]}
                self.assertEqual(states(card, Path(tmp))["card-exception-tests-exist"], state, name)
            (Path(tmp) / "warns.py").write_text("X = 1" + "+1" * 2000, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "^a test file is nested too deeply to look through$"):
                states(card, Path(tmp))
            self.assertEqual([str(w.message) for w in said], [])

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            good, bad = Path(tmp) / "good.json", Path(tmp) / "bad.json"
            good.write_text(json.dumps(CARD), encoding="utf-8")
            bad.write_text(json.dumps({"plugin": "x"}), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(oe.main(["check-card", str(good)]), 0)
                self.assertEqual(oe.main(["check-card", str(bad)]), 1)
            bad.write_text(json.dumps({**CARD, "note": float("inf")}), encoding="utf-8")     # a word that JSON does not have
            with redirect_stderr(io.StringIO()):
                self.assertEqual(oe.main(["check-card", str(bad)]), 2)
                self.assertEqual(oe.main(["check-card", str(Path(tmp) / "none.json")]), 2)

    def test_test_id_forms_are_resolved_as_unittest_discover_runs_them(self):
        body = ("import unittest\nfrom unittest import TestCase as TC\n\ndef test_top(): pass\n\ndef testimony(): pass\n\n"
                "def outer():\n    def test_nested(): pass\n\n"
                "class TestA(unittest.TestCase):\n    def test_m(self): pass\n    def helper(self): pass\n\n"
                "class TestPlain:\n    def test_p(self): pass\n\n"
                "class TestB(TC):\n    def test_b(self): pass\n")
        only_plain = "class TestPlain:\n    def test_p(self): pass\n\ndef test_top(): pass\n"
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "tests").mkdir()
            (pkg / "tests" / "test_x.py").write_text(body, encoding="utf-8")
            def state(t, text=None):
                if text is not None:
                    (pkg / "tests" / "test_x.py").write_text(text, encoding="utf-8")
                card = copy.deepcopy(CARD)
                card["exceptions"][0]["test"] = "tests/test_x.py" + t
                return states(card, pkg)["card-exception-tests-exist"]
            for ok in ("", "::TestA::test_m", "::TestB::test_b"):
                self.assertEqual(state(ok), "PASS", ok)
            for bad in ("::TestPlain::test_p", "::test_top", "::testimony", "::TestB::test_m", "::test_nested",
                        "::TestA::test_nested", "::TestA::helper", "::TestA::test_m::x", "::test_m"):
                self.assertEqual(state(bad), "FAIL", bad)
            # a file whose only tests are in a plain class or are top-level functions runs nothing under unittest
            self.assertEqual(state("", only_plain), "FAIL")

    def test_testcase_is_resolved_by_what_it_is_imported_as_not_by_its_spelling(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "tests").mkdir()
            def state(text, t="::T::test_m"):
                (pkg / "tests" / "test_x.py").write_text(text, encoding="utf-8")
                card = copy.deepcopy(CARD)
                card["exceptions"][0]["test"] = "tests/test_x.py" + t
                return states(card, pkg)["card-exception-tests-exist"]
            body = "    def test_m(self): pass\n"
            self.assertEqual(state("class TestCase: pass\nclass T(TestCase):\n" + body), "FAIL")  # unrelated, same spelling
            self.assertEqual(state("class T(TestCase):\n" + body), "FAIL")  # never imported
            self.assertEqual(state("from other import TestCase\nclass T(TestCase):\n" + body), "FAIL")
            self.assertEqual(state("from unittest import TestCase as TC\nclass T(TC):\n" + body), "PASS")
            self.assertEqual(state("import unittest as ut\nclass T(ut.TestCase):\n" + body), "PASS")
            self.assertEqual(state("import unittest\nclass Base(unittest.TestCase): pass\nclass T(Base):\n" + body), "PASS")
            self.assertEqual(state("def f():\n    from unittest import TestCase\nclass T(TestCase):\n" + body), "FAIL")
            self.assertEqual(state("from unittest import TestCase\nTestCase = object\nclass T(TestCase):\n" + body), "FAIL")
            self.assertEqual(state("from unittest import TestCase\nclass T(TestCase):\n" + body + "TestCase = object\n"), "PASS")
            tc = "from unittest import TestCase\nclass T(TestCase):\n" + body
            self.assertEqual(state(tc + "T = None\n"), "FAIL")  # the name no longer holds the test class
            self.assertEqual(state(tc + "class T:\n    pass\n"), "FAIL")  # redefined as a non-test class
            self.assertEqual(state(tc + "del T\n"), "FAIL")
            self.assertEqual(state(tc + "if X:\n    T = None\n"), "FAIL")  # a compound statement may rebind the name
            self.assertEqual(state(tc + "try:\n    import T\nexcept ImportError:\n    pass\n"), "FAIL")
            self.assertEqual(state(tc + "for T in []:\n    pass\n"), "FAIL")
            self.assertEqual(state("from unittest import TestCase\nif X:\n    class T(TestCase):\n" + "    " + body), "FAIL")
            self.assertEqual(state(tc + "if X:\n    def f():\n        T = 1\n"), "PASS")  # a nested body binds its own names
            self.assertEqual(state(tc + "if True:\n    items = [T for T in range(2)]\n"), "PASS")  # loop variables are local
            self.assertEqual(state(tc + "if True:\n    items = [(T := None) for _ in range(1)]\n"), "FAIL")  # a walrus binds here
            self.assertEqual(state(tc + "if True:\n    f = lambda: (T := 1)\n"), "PASS")  # a lambda body binds its own
            self.assertEqual(state(tc + "if True:\n    def helper(arg=(T := None)):\n        pass\n"), "FAIL")
            self.assertEqual(state(tc + "if True:\n    from os.path import *\n"), "FAIL")
            self.assertEqual(state(tc + "from os.path import *\n"), "FAIL")
            self.assertEqual(state("from unittest import *\nclass T(TestCase):\n" + body), "PASS")
            self.assertEqual(state(tc + "x = [T for T in range(2)]\n"), "PASS")
            self.assertEqual(state(tc + "(T := None)\n"), "FAIL")
            self.assertEqual(state(tc + "from unittest import *\n"), "PASS")  # earlier cases are kept
            self.assertEqual(state(tc + "def helper(arg=(T := None)):\n    pass\n"), "FAIL")
            self.assertEqual(state(tc + "class Other(T := object):\n    pass\n"), "FAIL")
            self.assertEqual(state(tc + "if True:\n    from unittest import *\n"), "PASS")  # T is not one of its names
            self.assertEqual(state("import unittest\nclass TestSuite(unittest.TestCase):\n" + body + "from unittest import *\n"), "FAIL")
            self.assertEqual(state("from unittest import TestCase\n@(TestCase := object)\nclass T(TestCase):\n" + body), "FAIL")
            self.assertEqual(state(tc + "if True:\n    T: int\n"), "PASS")  # a bare annotation binds nothing
            self.assertEqual(state(tc + "T: int\n"), "PASS")
            self.assertEqual(state("from unittest import TestCase\nclass T(((TestCase := object) and object), TestCase):\n" + body), "FAIL")  # earlier base rebinds
            self.assertEqual(state("from unittest import TestCase\nclass M: pass\nclass T(M, TestCase):\n" + body), "PASS")  # bases are judged left to right
            self.assertEqual(state(tc + "table = {}\ntable[(T := None)]: int\n"), "FAIL")  # the target of a bare annotation runs
            self.assertEqual(state(tc + "table = {}\ntable[0]: int\n"), "PASS")
            self.assertEqual(state(tc + "if X:\n    from unittest import *\n"), "PASS")  # either branch leaves T as it was
            self.assertEqual(state("import unittest\nclass TestSuite(unittest.TestCase):\n" + body + "if X:\n    from unittest import *\n"), "FAIL")
            self.assertEqual(state(tc + "pending = list((T := None) for _ in (0,))\n"), "FAIL")  # a generator may run at once
            self.assertEqual(state("from unittest import TestCase as TestSuite\nclass T(TestSuite):\n" + body + "if X:\n    from unittest import *\nclass U(TestSuite):\n" + body, "::U::test_m"), "FAIL")
            self.assertEqual(state("from unittest import TestCase\nclass T((Alias := TestCase)):\n" + body + "class U(Alias):\n" + body, "::U::test_m"), "PASS")
            self.assertEqual(state("from unittest import TestCase\nclass M: pass\nclass C((A := TestCase), (A := M)):\n" + body + "class U(A):\n" + body, "::U::test_m"), "FAIL")  # the later walrus wins
            self.assertEqual(state("from unittest import TestCase\nclass C((A := (B := TestCase))):\n" + body + "class U(B):\n" + body, "::U::test_m"), "PASS")
            self.assertEqual(state("from unittest import TestCase\nif X:\n    from unittest import *\nclass T(TestCase):\n" + body), "PASS")  # TestCase itself is kept
            self.assertEqual(state("from unittest import TestCase\nclass TestCase(TestCase):\n" + body, "::TestCase::test_m"), "PASS")

    def test_an_asyncio_case_is_a_test_case_too(self):
        """unittest discover runs an IsolatedAsyncioTestCase, and the card check said its test was not found."""
        body = "    async def test_m(self): pass\n"
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "tests").mkdir()

            def state(text):
                (pkg / "tests" / "test_x.py").write_text(text, encoding="utf-8")
                card = copy.deepcopy(CARD)
                card["exceptions"][0]["test"] = "tests/test_x.py::T::test_m"
                return states(card, pkg)["card-exception-tests-exist"]
            for ok in ("import unittest\nclass T(unittest.IsolatedAsyncioTestCase):\n",
                       "from unittest import IsolatedAsyncioTestCase as Base\nclass T(Base):\n",
                       "from unittest import *\nclass T(IsolatedAsyncioTestCase):\n",
                       "from unittest import IsolatedAsyncioTestCase\nif X:\n    from unittest import *\nclass T(IsolatedAsyncioTestCase):\n"):
                self.assertEqual(state(ok + body), "PASS", ok)
            for bad in ("class T(IsolatedAsyncioTestCase):\n", "from other import IsolatedAsyncioTestCase\nclass T(IsolatedAsyncioTestCase):\n"):
                self.assertEqual(state(bad + body), "FAIL", bad)

    def test_named_exception_must_itself_be_a_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp)
            (pkg / "tests").mkdir()
            (pkg / "tests" / "test_group_names.py").write_text(
                "import unittest\n\nclass T(unittest.TestCase):\n    def test_other(self):\n        pass\n\n    def helper(self):\n        pass\n", encoding="utf-8")
            card = copy.deepcopy(CARD)
            card["exceptions"][0]["test"] = "tests/test_group_names.py::T::helper"
            self.assertEqual(states(card, pkg)["card-exception-tests-exist"], "FAIL")
            card["exceptions"][0]["test"] = "tests/test_group_names.py::T::test_other"
            self.assertEqual(states(card, pkg)["card-exception-tests-exist"], "PASS")


def rows(pairs, outcome="O1", segment="founders", source="customer"):
    return [{"outcome": outcome, "segment": segment, "participant": f"P{i}", "importance": a, "satisfaction": b,
             "source": source} for i, (a, b) in enumerate(pairs)]


class Score(unittest.TestCase):
    def test_underserved(self):
        # 8 of 10 rate importance 4-5 (I=8), 2 of 10 satisfied (S=2): O = 8 + 6 = 14
        pairs = [(5, 1)] * 2 + [(4, 2)] * 6 + [(2, 5)] * 2
        (r,) = oe.score(rows(pairs))
        self.assertEqual((r["importance"], r["satisfaction"], r["opportunity"]), (8.0, 2.0, 14.0))
        (r,) = oe.score(rows([(5, 1)]), min_pairs=2)  # too few pairs: no score
        self.assertIsNone(r["opportunity"])

    def test_inferred_unmarked_and_duplicate_rows_refused(self):
        unmarked = rows([(5, 1)] * 3)
        del unmarked[1]["source"]
        dup = rows([(5, 1), (4, 2)])
        for bad, why in ((rows([(5, 1)] * 3, source="inferred"), "not a customer"), (unmarked, "no source marker"),
                         (dup + [dict(dup[0])], "duplicate")):
            with self.assertRaisesRegex(ValueError, why):
                oe.score(bad)

    def test_a_bad_row_is_named_with_what_is_wrong(self):
        """A row without a segment once printed only: input: 'segment'."""
        def spoil(*gone, **change):
            bad = rows([(5, 1), (4, 2), (3, 3)])
            bad[1] = {k: v for k, v in {**bad[1], **change}.items() if k not in gone}
            return bad
        for bad, why in ((spoil("segment"), "row 2: no segment; each row needs outcome, segment"), (spoil("satisfaction", "importance"), "row 2: no importance and no satisfaction;"),
                         (spoil("participant", "outcome", segment=None), "row 2: no outcome and no participant;"),
                         *((spoil(**{k: v}), f"row 2: {k} is {what}; it must be one name or number") for k in ("outcome", "segment", "participant")
                           for v, what in ((None, "null"), ("", "a blank text"), (" \t", "a blank text"))),
                         *((spoil(**{k: v}), f"row 2: {k} is not a whole number from 1 to 5 (it is {what})") for k in ("importance", "satisfaction")
                           for v, what in ((None, "null"), (" ", "a blank text"))),
                         (spoil(segment=["founders"]), "row 2: segment is a list; it must be one name or number"),
                         (spoil(participant={"id": 1}), "row 2: participant is a map;"),
                         (spoil(outcome=True), "row 2: outcome is true or false;"),
                         (spoil(importance="often"), "row 2: importance is not a whole number from 1 to 5 (it is a text)"),
                         (spoil(importance="5.0"), "(it is a text)"), (spoil(importance="0" * 4300 + "6"), "(it is a text)"),
                         (spoil(importance="\x1f5"), "(it is a text)"), (spoil(importance="5\x1f"), "(it is a text)"),
                         (spoil(satisfaction=4.5), "row 2: satisfaction is not a whole number from 1 to 5 (it is a number)"),       # once cut to 4 in silence
                         (spoil(importance=6), "(it is a number)"),
                         (spoil(importance=True), "(it is true or false)"), (spoil(importance={"id": 1}), "(it is a map)"),
                         (spoil(source=["customer"]), 'row 2: its source is not "customer" (it is a list), so it is not a customer rating'),
                         (rows([(5, 1)], source=None), 'row 1: its source is not "customer" (it is null)'), (spoil(source="Customer"), "(it is a text)"),
                         ([5], "row 1: not a JSON object (it is a number)"), ([None], "row 1: not a JSON object (it is null)")):
            with self.assertRaisesRegex(ValueError, re.escape(why)):
                oe.score(bad)
        (r,) = oe.score(rows([("05", 1.0), (4.0, " 2 "), ("0" * 4300 + "5", "+3")]))  # typed as text or as 4.0, a whole number counts
        self.assertEqual(r["importance"], 10.0)
        both = oe.score(rows([(5, 1), (4, 2)]) + rows([(5, 5)], segment=7) + rows([(3, 3)], segment="7", outcome="O2"))
        self.assertEqual([(r["outcome"], r["segment"]) for r in both], [("O1", "founders"), ("O1", 7), ("O2", "7")])

    def test_a_number_and_the_same_digits_as_text_are_two_participants(self):
        """They were two before the rows were checked by name, and an answer must not be refused as a duplicate for it."""
        first, second = rows([(5, 1), (4, 2)])
        first["participant"], second["participant"] = 7, "7"
        (r,) = oe.score([first, second])
        self.assertEqual(r["pairs"], 2)
        second["participant"] = 7
        with self.assertRaisesRegex(ValueError, "row 2: duplicate"):
            oe.score([first, second])

    def test_a_bad_line_is_named_by_its_place_in_the_file(self):
        """A line of spaces and tabs is skipped and still counted: line 3 is the third line of the file, whatever is wrong with it."""
        good, bad = rows([(5, 1), (4, 2)])
        bad["importance"] = "often"
        rated = lambda n: json.dumps({**bad, "importance": 0}).replace('"importance": 0', '"importance": ' + n)    # as typed in the file
        for third, why in (("not json", "line 3 is not JSON"), ("\x1f", "line 3 is not JSON"), (" \u00a0\u2003", "line 3 is not JSON"), (json.dumps(bad), "line 3: importance is not a whole number"),
                           (rated("4.0000000000000001"), "line 3: importance is not a whole number from 1 to 5 (it is a number)"),    # once rounded to 4
                           (rated("4.5"), "(it is a number)"), (rated("45e-1"), "(it is a number)"),
                           (rated("1e99999999999999999999"), "(it is a number)"),
                           (rated("-1e-99999999999999999999"), "(it is a number)"),
                           (rated("-0"), "(it is a number)"), (rated("9" * 5000), "(it is a number)"),
                           # Python reads these words, which JSON does not have, and keeps the last of two answers
                           (json.dumps({**good, "participant": float("nan")}), "line 3: the field 'participant' holds NaN, which is no value in JSON"),
                           (rated("NaN"), "line 3: the field 'importance' holds NaN,"), ("[1, NaN]", "line 3: NaN is no value in JSON"),
                           (json.dumps({**good, "note": {"x": [1, [float("inf")]]}}), "line 3: a field holds Infinity,"),
                           (json.dumps({**good, "participant": "p9", "note": [-float("inf")]}), "line 3: a field holds -Infinity,"),
                           (rated('2, "importance": 5'), "line 3: the field 'importance' stands twice"),
                           # a byte that is no UTF-8, lists nested too deeply, half of a character, and a number that Python cannot tell from others
                           (json.dumps({**good, "note": "caf"})[:-2] + '\udce9"}', "line 3: 'utf-8' codec can't decode byte 0xe9"),
                           ("[" * 200000, "line 3: its lists and maps are nested too deeply to read"),
                           (json.dumps({**bad, "importance": 4, "segment": "\ud800"}), "line 3: segment has half of a character in it"),
                           (json.dumps({**good, "participant": 0}).replace(": 0", ": 1e-99999999999999999999"),
                            "line 3: participant is a number whose exponent is too long to tell it from another one; put it in quotes"),
                           (json.dumps(good), "line 3: duplicate answer")):
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / "r.jsonl"
                f.write_bytes((json.dumps(good) + "\n \t\n" + third + "\n\n").encode("utf-8", "surrogateescape"))
                said = io.StringIO()
                with redirect_stderr(said):
                    self.assertEqual(oe.main(["score", str(f)]), 2)
                self.assertIn(why, said.getvalue())
        with tempfile.TemporaryDirectory() as tmp:                       # 4.0 and 5e0 are whole numbers, and a name is shown as it was typed
            f, said = Path(tmp) / "r.jsonl", io.StringIO()
            f.write_text("\n".join(json.dumps(r).replace('"founders"', "2.50").replace(": 5", ": 5e0").replace(": 4", ": 4.0")
                                   for r in rows([(5, 1), (4, 2)])), encoding="utf-8")
            with redirect_stdout(said):
                self.assertEqual(oe.main(["score", str(f)]), 0)
            self.assertRegex(said.getvalue(), r"'O1' +2\.50 +pairs +2  I 10\.0  S 0\.0  opportunity 20\.0")

    def test_a_message_shows_no_value_and_no_name_of_the_files_own(self):
        """A participant typed as {"name": ..., "mail": ...} was copied into the message whole."""
        (good,), ann = rows([(5, 1)]), {"Ann Example": "ann@example.com"}
        typed = json.dumps({**good, "note": 0})
        lines = [json.dumps({**good, k: v}) for k in good for v in (ann, [ann], "Ann \ud800")]
        lines += [typed.replace(' 0}', ' %s}' % x) for x in ('{"Ann": 1, "Ann": 2}', '{"Ann": NaN}', '[{"Ann": [Infinity]}]', '0, "Ann": 1, "Ann": 1', '"Ann')]
        with tempfile.TemporaryDirectory() as tmp:
            for cmd, text in [("score", x) for x in lines] + [("check-card", '{"job": "Ann", "job": 1}'), ("check-card", '{"Ann": 1, "Ann": 1}')]:
                f, said = Path(tmp) / "r.jsonl", io.StringIO()
                f.write_text(text, encoding="utf-8")
                with redirect_stderr(said):
                    self.assertEqual(oe.main([cmd, str(f)]), 2, text)
                self.assertRegex(said.getvalue(), r"\Ainput: (?![\s\S]*(?i:ann))")

    def test_a_long_number_is_a_name_and_any_number_a_note(self):
        """JSON allows every number. One that is kept exactly is a name, and a field that the score does not use may hold any."""
        first, second = (json.dumps(r).replace('"founders"', "1e999999999999999999") for r in rows([(5, 1), (4, 2)]))
        with tempfile.TemporaryDirectory() as tmp:
            f, said = Path(tmp) / "r.jsonl", io.StringIO()
            for end in ("\n", "\r\n", "\r"):                                 # whatever ends a line
                f.write_bytes((first + end + second[:-1] + ', "note": -1e99999999999999999999}' + end).encode("utf-8"))
                with redirect_stdout(said):
                    self.assertEqual(oe.main(["score", str(f)]), 0)
            self.assertEqual(len(re.findall(r"'O1' +1e999999999999999999 +pairs +2 ", said.getvalue())), 3)

    def test_two_names_never_look_alike_in_the_table(self):
        """The segments 7 and "7" have a score each, and both lines once began with O1 and 7. They stand in the order of their text as typed."""
        with tempfile.TemporaryDirectory() as tmp:
            f, said = Path(tmp) / "r.jsonl", io.StringIO()
            f.write_text("\n".join(json.dumps(r).replace('"1e1"', "1e1") for s in ("1e1", "1a", 7, "7", "7 ") for r in rows([(5, 1), (4, 2)], segment=s)), encoding="utf-8")
            with redirect_stdout(said):
                self.assertEqual(oe.main(["score", str(f)]), 0)
        self.assertEqual([re.split(r" +pairs", line)[0] for line in said.getvalue().splitlines()], ["'O1'     '1a'", "'O1'     1e1", "'O1'     7", "'O1'     '7'", "'O1'     '7 '"])

    def test_every_row_is_read_or_none(self):
        """Two rows and one place for them once gave a score of the first row alone, and an empty list passed for none given."""
        for places in (["line 1"], [], ["line 1", "line 2", "line 3"]):
            with self.assertRaises(ValueError):
                oe.score(rows([(5, 1), (4, 2)]), min_pairs=1, places=places)
        self.assertEqual(len(oe.score(rows([(5, 1), (4, 2)]), min_pairs=1, places=["line 1", "line 2"])), 1)

    def test_cli_refuses_inferred(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "r.jsonl"
            f.write_text("\n".join(json.dumps(r) for r in rows([(5, 1)] * 2, source="inferred")), encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(oe.main(["score", str(f)]), 2)
