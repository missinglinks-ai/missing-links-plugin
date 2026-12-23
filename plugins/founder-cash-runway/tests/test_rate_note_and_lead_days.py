"""Rate-note wording and the sign of a lead time. Made-up figures only; nothing pays, signs in, cancels or sends."""
import sys
import unittest

sys.dont_write_bytecode = True  # keep the package free of __pycache__ (test_hygiene)
from test_cashplan import TODAY, tiny_plan  # noqa: E402
import test_scenario_edge_cases as _edge  # noqa: E402  (the module, so unittest does not find SlowCut again)
from test_learnings import Base, run  # noqa: E402


class RateNoteWords(Base):
    def findings(self, note):
        p = tiny_plan()
        p["accounts"].append({"id": "euro", "pot": "home", "kind": "cash", "tier": "day", "balance": "1000",
                              "as_of": TODAY, "grade": "confirmed", "source": "made-up export",
                              "currency": "EUR", "fx_to_plan": "1.1", "fx_as_of": note})
        _, doc = run(["check", "--plan", self.write("p.json", p), "--today", TODAY])
        return {f["code"] for f in doc["findings"]}

    def test_punctuation_does_not_join_placeholder_words(self):
        for note in ("2027-01-15 (source:unknown)", "2027-01-15 (source-unknown)", "2027-01-15 (tbd/none)"):
            self.assertIn("FX_RATE_UNDATED", self.findings(note), note)

    def test_a_short_real_source_is_accepted(self):
        for note in ("2027-01-15 (ECB)", "2027-01-15 ECB reference"):
            self.assertNotIn("FX_RATE_UNDATED", self.findings(note), note)

    def test_empty_and_placeholder_notes_stay_refused(self):
        for note in ("2027-01-15", "2027-01-15 ()", "2027-01-15 (n/a)", "2027-01-15 (x)"):
            self.assertIn("FX_RATE_UNDATED", self.findings(note), note)


class LeadDaysSign(Base):
    lever = _edge.SlowCut.lever

    def test_a_small_negative_fraction_is_refused(self):
        code, _ = self.lever(-0.5)
        self.assertEqual(code, 2)

    def test_a_fraction_is_refused(self):
        code, _ = self.lever(2.5)
        self.assertEqual(code, 2)

    def test_a_whole_lead_still_works(self):
        code, _ = self.lever(30)
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
