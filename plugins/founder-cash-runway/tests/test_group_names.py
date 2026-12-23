"""Regression: a payment from a group company is held as a possible internal move whatever the formatting.
All names, figures and dates here are FICTIONAL. Run: python -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True  # keep the package free of __pycache__ (test_hygiene)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_cashplan import Files, TODAY, cashplan, run, tiny_plan  # noqa: E402


def doc_with(counterparty, own=("Amber Co",)):
    doc = tiny_plan()
    doc["own_entities"] = list(own)
    doc["inflows"] = [{"id": "pay", "pot": "home", "amount": "400", "window": ["2027-02-01", "2027-02-28"],
                       "counterparty": counterparty, "grade": "inferred", "source": "fictional note"}]
    return doc


class GroupNames(unittest.TestCase):
    def setUp(self):
        self.f = Files()

    def tearDown(self):
        self.f.dir.cleanup()

    def held(self, counterparty, own=("Amber Co",)):
        doc = doc_with(counterparty, own)
        code, out = run(["check", "--plan", self.f.write("p.json", doc), "--today", TODAY])
        return "INTERNAL_AS_INFLOW" in {x["code"] for x in (out or {}).get("findings", [])}

    def test_exact_and_formatting_variants_are_held(self):
        for name in ("Amber Co", "AMBER CO", "amber co", "aMbEr Co", "Amber  Co", " Amber Co ", "Amber Co.",
                     "Amber, Co"):
            with self.subTest(name=name):
                self.assertTrue(self.held(name))

    def test_punctuation_is_deleted_not_turned_into_a_space(self):
        self.assertEqual(cashplan.norm_name("A.B.C."), cashplan.norm_name("ABC"))
        self.assertEqual(cashplan.norm_name("O'Neil-Co, Ltd."), cashplan.norm_name("ONeilCo Ltd"))
        self.assertTrue(self.held("A.B.C.", ("ABC",)))
        self.assertTrue(self.held("ABC", ("A.B.C.",)))
        self.assertFalse(self.held("AB C", ("ABC",)))

    def test_genuine_outside_payers_still_count(self):
        for name in ("Birch Supplies", "Cedar Studio", "Dune Partners", "Elm Household"):
            with self.subTest(name=name):
                self.assertFalse(self.held(name))

    def test_outside_company_sharing_a_word_still_counts(self):
        for name in ("Amber Trading", "Amber Co Services", "Amberly Co"):
            with self.subTest(name=name):
                self.assertFalse(self.held(name))

    def test_unlisted_alias_caught_only_once_listed(self):
        self.assertFalse(self.held("Amber Bakes"))
        listed = [{"name": "Amber Co", "aliases": ["Amber Bakes"]}]
        self.assertTrue(self.held("Amber Bakes", listed))
        self.assertTrue(self.held("AMBER  BAKES", listed))
        self.assertFalse(self.held("Birch Supplies", listed))

    def test_nothing_is_rewritten(self):
        doc = doc_with("AMBER CO")
        before = [dict(r) for r in doc["inflows"]]
        cashplan.check(cashplan.Plan(doc, cashplan.day(TODAY, "t")))
        self.assertEqual(doc["inflows"], before)


if __name__ == "__main__":
    unittest.main()
