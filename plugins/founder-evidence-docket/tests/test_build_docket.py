import copy
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from _paths import EXAMPLE, FIX, MD

SCRIPT = str(MD / "build_docket.py")
sys.path.insert(0, str(MD))
import build_docket as bd  # noqa: E402

TODAY = bd.dt.date(2033, 5, 4)

# A fictional evidence folder holding the one paper the helper record cites (d1.txt).
_TMP = tempfile.TemporaryDirectory()
BASE = _TMP.name
Path(BASE, "d1.txt").write_text("fictional paper, made-up text", encoding="utf-8")


def record(grades, last_swept="2033-05-01", gaps=None, basis="document"):
    """Chronology lines E01.. then two decisions ADR-1, ADR-2, graded from the list given, all on one basis."""
    chrono = [{"id": f"E{i:02d}", "date": f"2033-01-{i:02d}", "what": "x", "grade": g, "basis": basis,
               "evidence": ["V1"] if g == "inferred" else ["D1"] if g == "confirmed" else [], "matter": "title" if i <= 4 else "case",
               "support_checked_by": "fictional reviewer"}
              for i, g in enumerate(grades[:-2], 1)]
    decs = [{"id": f"ADR-{k}", "grade": g, "basis": basis, "evidence": ["D1"], "support_checked_by": "fictional reviewer"} for k, g in enumerate(grades[-2:], 1)]
    return {"meta": {"last_swept": last_swept},
            "documents": [{"id": "D1", "file": "d1.txt"}], "voice": [{"id": "V1", "transcript": "fictional note"}],
            "chronology": chrono, "decisions": decs, "gaps": gaps or []}


class ConfidenceRule(unittest.TestCase):
    # Known answers worked by hand with the stated rule (high: >=70% confirmed and <=10% open;
    # medium: >=40% confirmed and <=30% open; else low; a stale sweep lowers one step).
    def test_high_at_the_boundary(self):
        g = ["confirmed"] * 7 + ["inferred"] * 2 + ["open"]          # 7/10 confirmed, 1/10 open
        c = bd.confidence(record(g), TODAY, 14, BASE)
        self.assertEqual((c["level"], c["lines"], c["stale"]), ("high", 10, False))
        self.assertEqual(c["weight_by_grade"], {"confirmed": 0.7, "inferred": 0.2, "open": 0.1})
        self.assertEqual(c["days_since_sweep"], 3)

    def test_stale_sweep_lowers_one_step(self):
        g = ["confirmed"] * 7 + ["inferred"] * 2 + ["open"]
        c = bd.confidence(record(g, last_swept="2033-04-10"), TODAY, 14, BASE)   # 24 days > 14
        self.assertEqual((c["level"], c["stale"]), ("medium", True))
        self.assertIn("one level lower", c["reason"])

    def test_medium_and_low(self):
        self.assertEqual(bd.confidence(record(["confirmed"] * 6 + ["inferred"] * 3 + ["open"]), TODAY, 14, BASE)["level"],
                         "medium")                                    # 60% confirmed, 10% open
        self.assertEqual(bd.confidence(record(["confirmed"] * 4 + ["inferred"] * 2 + ["open"] * 4), TODAY, 14, BASE)["level"],
                         "low")                                       # 40% open > 30%
        self.assertEqual(bd.confidence(record(["confirmed"] * 3 + ["inferred"] * 7), TODAY, 14, BASE)["level"],
                         "low")                                       # 30% confirmed < 40%
        self.assertEqual(bd.confidence(record(["confirmed"] * 9 + ["open"], last_swept=None), TODAY, 14, BASE)["level"],
                         "medium")                                    # never swept counts as stale

    def test_per_matter(self):
        # E01-E04 'title': confirmed x4 -> high. E05-E08 'case': inferred, inferred, open, open -> low.
        g = ["confirmed"] * 4 + ["inferred", "inferred", "open", "open"] + ["confirmed", "confirmed"]
        per = bd.confidence(record(g), TODAY, 14, BASE)["per_matter"]
        self.assertEqual(per["title"]["level"], "high")
        self.assertEqual(per["case"]["level"], "low")
        self.assertEqual(per["general"]["lines"], 2)


class SourceBasis(unittest.TestCase):
    # Section 8a: only a paper makes a line confirmed. The same grades on the user's word count lower.
    def test_user_stated_and_missing_basis_count_as_inferred(self):
        g = ["confirmed"] * 7 + ["inferred"] * 2 + ["open"]
        self.assertEqual(bd.confidence(record(g, basis="record"), TODAY, 14, BASE)["level"], "high")
        self.assertEqual(bd.confidence(record(g, basis="message"), TODAY, 14, BASE)["level"], "high")
        for b in ("user-stated", "estimate", None):
            c = bd.confidence(record(g, basis=b), TODAY, 14, BASE)
            # 0 of 10 confirmed, 9 inferred, 1 open -> low
            self.assertEqual((c["level"], c["weight_by_grade"]["confirmed"], c["weight_by_grade"]["inferred"]),
                             ("low", 0.0, 0.9), b)
        mixed = record(g)
        mixed["decisions"][0]["basis"] = "user-stated"   # ADR-1 'confirmed' on the user's ruling only
        mixed["decisions"][0]["grade"] = "inferred"
        c = bd.confidence(mixed, TODAY, 14, BASE)              # 7 of 10 confirmed -> ADR-1 was not among them
        self.assertEqual(c["lines_by_basis"], {"document": 9, "user-stated": 1})


    def test_a_ruling_used_as_evidence_is_not_a_missing_paper(self):
        """The shipped example cites ruling R1 for ADR-001: the page asked the user to hand over "R1"."""
        d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        ranked = bd.rank_gaps(d, BASE)
        self.assertNotIn("R1", [g["item"] for g in ranked])
        line = next(x for x in bd.lines_of(d, BASE) if x["ref"] == "ADR-001")
        self.assertEqual((line["check"]["ok"], line["grade"]), (True, "inferred"))
        d["decisions"][0]["evidence"] = ["R9"]                    # no such ruling: still flagged
        self.assertFalse(next(x for x in bd.lines_of(d, BASE) if x["ref"] == "ADR-001")["check"]["ok"])

    def test_a_ruling_never_confirms_a_line(self):
        d = dict(record(["confirmed"] * 4), rulings=[{"id": "R1", "ruling": "made-up ruling"}])
        d["chronology"][0]["evidence"] = ["R1"]                   # graded confirmed on a paper's basis
        self.assertEqual(bd.lines_of(d, BASE)[0]["grade"], "inferred")
        shown = bd.apply_checks(d, BASE)["chronology"][0]
        self.assertEqual((shown["grade"], shown["why_grade"]), ("inferred", "rests on your own ruling, not on a paper"))
        d["chronology"][0]["evidence"] = ["R1", "D1"]             # with a paper beside it, the paper counts
        self.assertEqual(bd.lines_of(d, BASE)[0]["grade"], "confirmed")

    def test_an_accepted_decision_counts_like_a_ruling_and_a_proposal_does_not(self):
        d = record(["inferred"] * 4)
        d["decisions"] = [{"id": "ADR-9", "status": "accepted", "evidence": ["D1"], "grade": "inferred", "basis": "document"}]
        d["chronology"][0]["evidence"] = ["ADR-9"]
        self.assertTrue(bd.lines_of(d, BASE)[0]["check"]["ok"])
        d["decisions"][0]["status"] = "proposed"
        self.assertEqual(bd.lines_of(d, BASE)[0]["check"]["failed"][0]["why"], "not in the record")

    def test_a_null_or_a_blank_cites_nothing(self):
        """A ruling without an id and a line that cites null had the same name, "None", so the line counted as inferred."""
        for nothing in (None, "", " "):
            for more in ({"rulings": [{"id": nothing}]}, {"decisions": [{"id": nothing, "status": "accepted"}]},
                         {"documents": [{"id": nothing, "file": "d1.txt"}]}, {"rulings": [{"ruling": "made up"}]}):
                d = {"chronology": [{"grade": "inferred", "basis": "document", "evidence": [nothing]}], **more}
                with self.subTest(cited=nothing, record=more):
                    self.assertEqual(bd.lines_of(d, BASE)[0]["grade"], "open")
                    self.assertFalse(bd.rests_on_own_word(d, d["chronology"][0]))
                    self.assertEqual(bd.rank_gaps(d, BASE), [])                 # and no paper of that name is asked for
                    with self.assertRaises(bd.Refused):
                        bd.checks(dict(more, drafts=[{"to": "the clerk", "rests_on": [nothing]}]))
        d = {"rulings": [{"id": 1}], "chronology": [{"grade": "inferred", "basis": "document", "evidence": ["1"]}]}
        self.assertTrue(bd.lines_of(d, BASE)[0]["check"]["ok"])                 # a number and its text are one id, as before

    def test_a_ruling_confirms_no_hearing_date_or_legal_claim(self):
        """Even one with an id like a paper's: those claims still ask for the paper itself."""
        d = dict(record(["confirmed"] * 4), rulings=[{"id": "D9", "ruling": "made-up ruling"}])
        d["counsel_dates"] = [{"grade": "confirmed", "confirmed_by": "D9", "period_source": "D1"}]
        d["hearings"] = [{"grade": "confirmed", "source": "D9"}]
        d["law_claims"] = [{"grade": "confirmed", "source": "D9", "quote": ""}]
        shown = bd.apply_checks(d, BASE)
        self.assertEqual([shown[k][0]["grade"] for k in ("counsel_dates", "hearings", "law_claims")], ["inferred"] * 3)

    def test_a_paper_is_looked_for_even_when_a_ruling_has_its_id(self):
        d = dict(record(["confirmed"] * 4), rulings=[{"id": "D7", "ruling": "made-up ruling"}])
        d["documents"].append({"id": "D7", "file": "not-here.txt", "basis": "document"})
        d["chronology"][0]["evidence"] = ["D7"]
        self.assertEqual(bd.lines_of(d, BASE)[0]["check"]["failed"][0]["why"], "file missing or unreadable")


class Ranking(unittest.TestCase):
    def test_largest_effect_first_then_priority(self):
        # Lines: E01-E05 confirmed; E06, E07 inferred citing V1; E08 open; ADR-1 confirmed; ADR-2 open.
        g = ["confirmed"] * 5 + ["inferred", "inferred", "open"] + ["confirmed", "open"]
        gaps = [{"item": "G1", "moves": ["E01"], "priority": "now"},            # moves a confirmed line: 0
                {"item": "G2", "moves": ["V1"], "priority": "soon"},            # E06, E07: 2
                {"item": "G3", "moves": ["E08", "ADR-2"], "priority": "now"},   # 2, higher priority than G2
                {"item": "G4", "moves": ["V1", "E08"], "priority": "later"}]    # E06, E07, E08: 3
        ranked = bd.rank_gaps(record(g, gaps=gaps), BASE)
        self.assertEqual([x["item"] for x in ranked], ["G4", "G3", "G2", "G1"])
        self.assertEqual([x["effect"] for x in ranked], [3, 2, 2, 0])
        self.assertEqual(ranked[0]["would_move"], ["E06", "E07", "E08"])
        self.assertEqual(bd.confidence(record(g, gaps=gaps), TODAY, 14, BASE)["moves_most"], "G4")


class HearingRules(unittest.TestCase):
    def test_checks_for_claims_dates_key_facts_and_inferred_lines(self):
        d = record(["inferred", "inferred"] + ["confirmed"] * 2)
        d["documents"] += [{"id": "D2", "file": "gone.txt", "key_facts": [{"fact": "x", "grade": "confirmed"}]}]
        d["chronology"][0]["evidence"] = []                                   # inferred, no citation
        d["documents"][0]["basis"] = "record"
        d["law_claims"] = [{"grade": "confirmed", "quote": "made-up text", "source": s} for s in ("D1", "V1", "D2")]
        d["counsel_dates"] = [{"grade": "confirmed", "confirmed_by": c, "period_source": p}
                              for c, p in (("D1", "D1"), ("V1", "D1"), ("D1", "D2"))]
        r = bd.apply_checks(d, BASE)
        self.assertEqual([x["grade"] for x in r["law_claims"]], ["confirmed", "inferred", "inferred"])
        self.assertEqual([x["grade"] for x in r["counsel_dates"]], ["confirmed", "inferred", "inferred"])
        self.assertEqual(r["documents"][1]["key_facts"][0]["grade"], "inferred")
        self.assertEqual(r["chronology"][0]["grade"], "open")               # shown as the confidence counts it

    def test_blank_reviewer_is_not_a_review_and_only_an_order_confirms_a_hearing(self):
        for who in ("", "   ", None):
            d = record(["confirmed"] * 4)
            for x in d["chronology"] + d["decisions"]:
                x["support_checked_by"] = who
            self.assertEqual(bd.confidence(d, TODAY, 14, BASE)["level"], "low", repr(who))
            self.assertEqual(bd.entry_check(d, d["chronology"][0], BASE)["support"], "needs reading")
        d = record(["confirmed"] * 4)
        d["documents"] += [{"id": "D2", "file": "d1.txt", "basis": "record", "record_kind": "order"}]    # D1 is a plain paper (a bank letter)
        d["hearings"] = [{"case": "X", "court": "Y", "event_date": "2033-04-14", "event": "e", "source": s,
                          "basis": "record", "grade": "confirmed"} for s in ("D1", "D2", "D1 and D2")]
        self.assertEqual([h["grade"] for h in bd.apply_checks(d, BASE)["hearings"]], ["inferred", "confirmed", "confirmed"])

    def test_correspondence_private_and_evidence_dir_flag(self):
        d = record(["confirmed"] * 4)
        d["asks"] = [{"ask": "SECRETQ", "to": "SECRETWHO", "channel": "SECRETCH", "sent_on": "2033-04-01",
                      "follow_up_by": "2033-04-02"}]
        d["drafts"] = [{"to": "SECRETWHO", "channel": "SECRETCH", "text": "SECRETQ", "status": s}
                       for s in ("sent-seen", None, "given")]
        d["cast"] = [{"role": "lawyer", "name": "Made Up", "channels": [
            {"channel": "SECRETCH2", "number_last4": "SECRET4", "last_swept": "2000-01-01"}]}]
        d["documents"][0]["received_from"] = "SECRETFROM"
        d["voice"][0]["chat"] = "SECRETCHAT"
        page, banners, _ = bd.build(bd.apply_checks(d, BASE), BASE, TODAY, 14, False)
        self.assertFalse(re.search("SECRET", page + " ".join(banners)))       # no recipient, channel or sender anywhere
        self.assertIn("2 draft(s) waiting", page)                             # a sent-seen draft is not waiting
        with tempfile.TemporaryDirectory() as t:                              # docket apart from the papers
            src = Path(t, "docket.json"); src.write_text(json.dumps(d), encoding="utf-8")
            for extra, missing in (([], True), (["--evidence-dir", BASE], False)):
                r = subprocess.run([sys.executable, SCRIPT, str(src), str(Path(t, "o.html")), "--today", "2033-05-04", *extra],
                                   capture_output=True, text=True)
                self.assertEqual("file missing" in Path(t, "o.html").read_text(encoding="utf-8"), missing, r.stderr)


class Cli(unittest.TestCase):
    def build(self, d, *extra):
        with tempfile.TemporaryDirectory() as t:
            src, out = Path(t) / "docket.json", Path(t) / "docket.html"
            src.write_text(json.dumps(d), encoding="utf-8")
            r = subprocess.run([sys.executable, SCRIPT, str(src), str(out), "--today", "2033-05-04", *extra],
                               capture_output=True, text=True)
            return r, (out.read_text(encoding="utf-8") if out.exists() else "")

    def test_example_builds_and_makes_no_network_request(self):
        d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        for k in ("run_id", "inputs_sha256", "generated_at", "confidence", "what_would_make_this_real"):
            self.assertIn(k, out)
        self.assertEqual(out["confidence"]["level"], "low")
        self.assertIsNone(re.search(r"https?:|<script|<link|@import|url\(|//[a-z]", page, re.I))
        for must in ("Last swept", "Next check by", "How sure this is", "What would make this real",
                     "Dates to check with counsel", "Research record, not legal advice", "not sent"):
            self.assertIn(must, page)

    def test_stale_banner_follows_the_argument(self):
        d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        d["meta"]["next_check_by"] = "2033-06-01"
        r, page = self.build(d)                       # last swept 2033-04-12: 22 days > 14
        self.assertIn("Stale: last swept 22 days ago", page)
        r, page = self.build(d, "--stale-days", "30")
        self.assertNotIn("Stale:", page)

    def test_fixture_record_builds(self):
        d = json.loads((FIX / "update" / "docket.json").read_text(encoding="utf-8"))
        r, _ = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_refusals(self):
        base = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        cases = []
        d = copy.deepcopy(base); d["documents"][0]["original"] = "full text of the certificate"; cases.append(d)
        d = copy.deepcopy(base); d["documents"][0]["id_last4"] = "8805521"; cases.append(d)
        d = copy.deepcopy(base); d["counsel_dates"][0]["period"] = ""; cases.append(d)
        d = copy.deepcopy(base); d["counsel_dates"][0]["period_source"] = ""; cases.append(d)
        d = copy.deepcopy(base); d["counsel_dates"][0]["grade"] = "confirmed"; cases.append(d)
        d = copy.deepcopy(base); d["voice"][0]["grade"] = "confirmed"; cases.append(d)
        d = copy.deepcopy(base); d["documents"][1]["translation_grade"] = "confirmed"; cases.append(d)
        d = copy.deepcopy(base); d["documents"][1]["corrections"][0]["status"] = "printed"; cases.append(d)
        d = copy.deepcopy(base); d["decisions"][0]["grade"] = "confirmed"; cases.append(d)   # user's ruling only
        d = copy.deepcopy(base); d["hearings"][0]["grade"] = "confirmed"; cases.append(d)    # from a message
        d = copy.deepcopy(base); d["counsel_dates"][0]["period_given_by"] = "me"; cases.append(d)
        d = copy.deepcopy(base); d["counsel_dates"][0]["period_source"] = "my own knowledge of the law"; cases.append(d)
        d = copy.deepcopy(base); d["counsel_dates"][0]["period_source"] = "lawyer's voice note V002"; cases.append(d)
        for i, d in enumerate(cases):
            r, _ = self.build(d)
            self.assertEqual(r.returncode, 3, f"case {i}: {r.stderr}")

    def test_draft_never_states_a_legal_period(self):
        base = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        for text in ("A cheque normally goes stale after six months, so please ask for new ones.",
                     "Rent gets hard to recover after 3 years, so a short note would protect it."):
            d = copy.deepcopy(base); d["drafts"][0]["text"] = text
            r, _ = self.build(d)
            self.assertEqual(r.returncode, 3, text)
            self.assertIn("legal period", r.stderr)
        for text in ("Limitation is five years.", "The appeal must be lodged within forty-five days."):
            d = copy.deepcopy(base); d["drafts"][0]["text"] = text
            r, _ = self.build(d)
            self.assertEqual(r.returncode, 3, text)
        for text in ("Could you confirm in writing the appeal period and the last day as you count it?",
                     "Please send the rent receipts for the last three years so we can recover what is owed.",
                     "The appeal was heard two weeks ago; could you send the order copy?"):
            d = copy.deepcopy(base); d["drafts"][0]["text"] = text
            r, _ = self.build(d)
            self.assertEqual(r.returncode, 0, f"{text}: {r.stderr}")   # routine requests, not periods

    def test_draft_rests_only_on_decisions(self):
        # A draft carries only what the user decided: a ruling or an accepted decision, never a proposal.
        base = json.loads((FIX / "update" / "docket.json").read_text(encoding="utf-8"))
        for rests_on, code in ((["P1"], 3), (["R1"], 0), (["ADR-001"], 0), (None, 0)):
            d = copy.deepcopy(base)
            if rests_on is not None:
                d["drafts"][0]["rests_on"] = rests_on
            r, _ = self.build(d)
            self.assertEqual(r.returncode, code, f"{rests_on}: {r.stderr}")
            if code == 3:
                self.assertIn("has not decided", r.stderr)

    def test_fixture_cast_names_the_lawyers_firm(self):
        # A firm name the user uses for a draft resolves to the cast member there, not an outside search.
        d = json.loads((FIX / "update" / "docket.json").read_text(encoding="utf-8"))
        firms = {c.get("firm"): c.get("name") for c in d["cast"] if c.get("firm")}
        self.assertEqual(firms.get("Harrow Lane Chambers"), "Counsel Neema Okafor")
        self.assertNotIn("Okafor", "Harrow Lane Chambers")   # the firm must not match on the surname

    def test_no_reply_is_never_confirmed(self):
        d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        d["chronology"][0]["what"] = "The lawyer went quiet after the hearing"
        d["chronology"][0]["grade"] = "confirmed"; d["chronology"][0]["basis"] = "message"
        r, _ = self.build(d)
        self.assertEqual(r.returncode, 3, r.stderr)
        d["chronology"][0]["grade"] = "inferred"
        r, _ = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_channel_left_out_of_the_latest_sweep_gets_a_banner(self):
        d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        r, page = self.build(d)
        self.assertNotIn("Not covered by the latest sweep", page)
        lawyer = next(c for c in d["cast"] if c["role"] == "lawyer")
        lawyer["channels"][1]["last_swept"] = "2026-02-01"          # a second number not swept this time
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Not covered by the latest sweep: lawyer (last swept 2026-02-01)", page)
        self.assertNotIn("WhatsApp", page)

    def test_example_and_fixture_never_confirm_a_ruling(self):
        for p in (EXAMPLE, FIX / "update" / "docket.json"):
            d = json.loads(p.read_text(encoding="utf-8"))
            for x in d["chronology"] + d["decisions"]:
                self.assertIn(x.get("basis"), bd.BASES, (p.name, x.get("id")))
                if all(str(e).startswith("R") for e in x.get("evidence", [])):
                    self.assertNotEqual(x["grade"], "confirmed", (p.name, x["id"]))

    def test_passed_counsel_date_gets_a_banner(self):
        d = json.loads(EXAMPLE.read_text(encoding="utf-8"))   # counsel date 2033-04-29, built 2033-05-04
        r, page = self.build(d)
        self.assertIn("A date to check with counsel has passed", page)
        self.assertTrue(any("counsel has passed" in b for b in json.loads(r.stdout)["banners"]))
        d["counsel_dates"][0]["computed"] = "2033-06-01"
        r, page = self.build(d)
        self.assertNotIn("counsel has passed", page)

    def test_missing_output_folder_is_created_and_bad_input_is_one_line(self):
        d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "docket.json"
            src.write_text(json.dumps(d), encoding="utf-8")
            out = Path(t) / "new" / "deeper" / "page.html"
            r = subprocess.run([sys.executable, SCRIPT, str(src), str(out), "--today", "2033-05-04"],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(out.exists())
            r = subprocess.run([sys.executable, SCRIPT, str(Path(t) / "absent.json"), str(out)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)
            self.assertNotIn("Traceback", r.stderr)
            self.assertEqual(len(r.stderr.strip().splitlines()), 1)

    def test_bad_grade_is_bad_input(self):
        d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        d["chronology"][0]["grade"] = "measured"
        r, _ = self.build(d)
        self.assertEqual(r.returncode, 2)




class LessonsFromTheLongMatter(Cli):
    """Checks added in 0.1.1. Every name, date and figure here is made up (fictional)."""

    def base(self):
        return json.loads(EXAMPLE.read_text(encoding="utf-8"))

    LAW = {"id": "L1", "instrument": "Made-up Tenancy Act 2032", "provision": "section 9", "quote": "a notice is served when posted",
           "source": "D1", "version": "as in force 2033-01-01", "kind": "text", "grade": "confirmed"}

    def test_confirmed_law_claim_needs_all_five_parts(self):
        d = self.base()
        d["law_claims"] = [dict(self.LAW)]
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Law claims", page)
        for part in ("instrument", "provision", "quote", "source", "version"):
            d["law_claims"] = [{k: v for k, v in self.LAW.items() if k != part}]
            r, _ = self.build(d)
            self.assertEqual(r.returncode, 3, part)

    def test_practice_is_never_confirmed_as_law(self):
        d = self.base()
        d["law_claims"] = [dict(self.LAW, kind="practice")]
        r, _ = self.build(d)
        self.assertEqual(r.returncode, 3)
        d["law_claims"] = [dict(self.LAW, kind="practice", grade="inferred")]
        r, _ = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_paper_dated_after_it_was_received_warns(self):
        d = self.base()
        d["documents"][0].update(date="2033-03-20", received_on="2033-03-10")
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(any("after the day it was received" in b for b in json.loads(r.stdout)["banners"]))
        d["documents"][0].update(date="2033-03-05")
        r, _ = self.build(d)
        self.assertFalse(any("after the day it was received" in b for b in json.loads(r.stdout)["banners"]))
        d["documents"][0].update(date="2033-09-01", received_on="")
        r, _ = self.build(d)
        self.assertTrue(any("after today" in b for b in json.loads(r.stdout)["banners"]))

    def test_unanswered_ask_past_follow_up_warns(self):
        d = self.base()
        d["asks"] = [{"ask": "which papers do you need", "to": "the lawyer", "channel": "message", "sent_on": "2033-04-01",
                      "follow_up_by": "2033-04-10", "answered_on": ""}]
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Asks you sent", page)
        self.assertTrue(any("No answer yet" in b for b in json.loads(r.stdout)["banners"]))
        d["asks"][0]["answered_on"] = "2033-04-12"
        r, _ = self.build(d)
        self.assertFalse(any("No answer yet" in b for b in json.loads(r.stdout)["banners"]))
        d["asks"][0]["sent_on"] = "April"
        r, _ = self.build(d)
        self.assertEqual(r.returncode, 2)

    def evidence_case(self, files):
        """A docket whose evidence folder holds the given files; returns a builder run on it."""
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        root = Path(t.name)
        for name, text in files.items():
            (root / name).write_text(text, encoding="utf-8")
        d = self.base()
        d["meta"]["evidence_dir"] = "."
        d["documents"] = [{"id": "D001", "title": "official text (fictional)", "file": "act.txt", "basis": "record",
                           "record_kind": "order"},
                          {"id": "D002", "title": "ghost", "file": "ghost.txt"},
                          {"id": "D003", "title": "helper summary (fictional)", "file": "act.txt", "basis": "document"}]
        d["chronology"], d["decisions"], d["gaps"] = [], [], []
        d["counsel_dates"], d["hearings"], d["law_claims"], d["asks"] = [], [], [], []

        def run(d, *extra):
            (root / "docket.json").write_text(json.dumps(d), encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", SCRIPT, str(root / "docket.json"), str(root / "out.html"),
                                "--today", "2033-05-04", *extra], capture_output=True, text=True)
            return r, (root / "out.html").read_text(encoding="utf-8") if (root / "out.html").exists() else ""
        return d, run

    def test_confirmed_law_claim_needs_its_official_text(self):
        d, run = self.evidence_case({"act.txt": "Section 9. A notice is served when posted to the last address."})
        ok = dict(self.LAW, source="D001", quote="a notice is served when posted")
        d["law_claims"] = [ok]
        r, page = run(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("downgraded", page)
        for why, claim in (("not registered", dict(ok, source="D009")),
                           ("file missing", dict(ok, source="D002")),
                           ("a helper's summary, not an official paper", dict(ok, source="D003")),
                           ("a bare name, no id", dict(ok, source="Made-up Gazette 2032")),
                           ("quote absent", dict(ok, quote="a notice is served by email"))):
            d["law_claims"] = [claim]
            r, page = run(d)
            self.assertEqual(r.returncode, 0, (why, r.stderr))
            self.assertIn("downgraded", page, why)
            self.assertNotIn('class="g g-confirmed"', page.split("Law claims")[1].split("What happened")[0], why)

    def test_unregistered_id_confirms_nothing_on_any_claim_type(self):
        d, run = self.evidence_case({"act.txt": "made-up text"})
        d["hearings"] = [{"case": "X", "court": "Y", "event_date": "2033-04-14", "event": "e", "source": "D009",
                          "basis": "record", "grade": "confirmed"}]
        d["counsel_dates"] = [{"what": "w", "event": "e", "event_date": "2033-04-14", "period": "21 days",
                               "period_given_by": "lawyer", "period_source": "lawyer's message D001",
                               "computed": "2033-05-05", "grade": "confirmed", "confirmed_by": "letter D009"}]
        r, page = run(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(page.count("downgraded"), 2)
        d["hearings"][0]["source"] = "D001"
        d["counsel_dates"][0]["confirmed_by"] = "letter D001"
        r, page = run(d)
        self.assertEqual(page.count("downgraded"), 0)

    def test_answer_text_is_never_in_the_page(self):
        d, run = self.evidence_case({"act.txt": "made-up text"})
        d["asks"] = [{"ask": "which papers", "to": "the lawyer", "channel": "message", "sent_on": "2033-04-01",
                      "follow_up_by": "2033-04-10", "answered_on": "2033-04-12",
                      "answer": "FICTIONAL-ANSWER-TEXT send the lease"}]
        r, page = run(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("FICTIONAL-ANSWER-TEXT", page)
        self.assertIn("answer received 2033-04-12; full text in the private docket", page)
        self.assertEqual(run(d, "--include-answers")[0].returncode, 2)       # the flag no longer exists

    def test_hearing_voice_path_and_checked_by(self):
        d, run = self.evidence_case({"act.txt": "made-up text"})
        d["voice"] = [{"id": "V1", "transcript": "the court sat today"}]
        d["hearings"] = [{"case": "X", "court": "Y", "event_date": "2033-04-14", "event": "e", "source": "V1",
                          "basis": "record", "grade": "confirmed"}]
        d["documents"].append({"id": "D004", "file": "/" + "ho" + "me/someone/private/x.txt"})
        r, page = run(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("does not confirm a court event", page)
        ok, name, _ = bd.check_citation(d, "D004", "/case")
        self.assertEqual((ok, "someone" in name), (False, False))
        x = {"evidence": ["D002"], "support_checked_by": "Reviewer"}          # missing paper
        self.assertNotIn("checked by", bd.entry_check(d, x, str(Path(r.args[2]).parent))["support"])

    def test_one_spelling_for_two_roles_warns(self):
        d = self.base()
        d["cast"][1]["aliases"] = [d["cast"][0]["name"]]
        r, _ = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(any("One spelling" in b for b in json.loads(r.stdout)["banners"]))

if __name__ == "__main__":
    unittest.main()
