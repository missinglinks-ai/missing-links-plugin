"""Tests for odi_eval.py: a good job card passes, each planted defect is red, and the opportunity formula holds."""
import copy
import io
import json
import sys
import tempfile
import unittest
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
                               (mine, head + f"    def {name}(self):\n    pass\n"), (mine, "    " + good)):  # does not compile
                self.assertEqual(verdict(test, body), "FAIL", (test, body))
            self.assertEqual(verdict(mine, good), "PASS")

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            good, bad = Path(tmp) / "good.json", Path(tmp) / "bad.json"
            good.write_text(json.dumps(CARD), encoding="utf-8")
            bad.write_text(json.dumps({"plugin": "x"}), encoding="utf-8")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(oe.main(["check-card", str(good)]), 0)
                self.assertEqual(oe.main(["check-card", str(bad)]), 1)
            with redirect_stderr(io.StringIO()):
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

    def test_cli_refuses_inferred(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "r.jsonl"
            f.write_text("\n".join(json.dumps(r) for r in rows([(5, 1)] * 2, source="inferred")), encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(oe.main(["score", str(f)]), 2)
