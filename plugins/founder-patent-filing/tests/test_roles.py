"""Structure checks for the role prompts and the patent-draft skill, and the lessons learned from
real filing runs."""
import json
import re
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
DRAFT = PKG / "skills" / "patent-draft"
ROLES = DRAFT / "references" / "roles"

EXPECTED = [
    "invention-disclosure-analyzer", "prior-art-searcher", "patentability-assessor",
    "claim-strategy-planner", "background-drafter", "summary-drafter",
    "detailed-description-drafter", "claims-drafter", "abstract-drafter", "drawing-specifier",
    "claims-validator", "enablement-checker", "enablement-part-a", "enablement-part-b",
    "clarity-reviewer", "uspto-compliance-checker", "document-assembler", "filing-preparer",
    "prior-art-critic", "uk-ep-compliance-checker", "formalities-checker",
    "second-family-reviewer", "research-analyst", "domain-expert", "corpus-validator",
]
CHECKPOINTS = ["Disclosure review", "Prior-art review", "Go / no-go", "Claim scope approval",
               "Draft review", "Validation review", "Final approval"]
BANNED = [r"\bpush\b", r"git commit", r"git add", r"claude-", r"\b(sonnet|opus|haiku|gpt|codex|fable)\b"]


class RoleTests(unittest.TestCase):
    def test_role_files_exist(self):
        for name in EXPECTED:
            self.assertTrue((ROLES / f"{name}.md").is_file(), name)

    def test_no_unlisted_role_files(self):
        found = {p.stem for p in ROLES.glob("*.md")} - {"README"}
        self.assertEqual(found, set(EXPECTED))

    def test_roles_are_referenced(self):
        text = (DRAFT / "SKILL.md").read_text(encoding="utf8") + (ROLES / "README.md").read_text(encoding="utf8")
        for name in EXPECTED:
            self.assertIn(f"{name}.md", text, name)

    def test_every_file_a_note_points_to_is_here(self):
        """Three rows of the UK and EP checker sent the reader to a rules file that never shipped."""
        pointers = 0
        for note in sorted((PKG / "skills").rglob("*.md")):
            skill = PKG / "skills" / note.relative_to(PKG / "skills").parts[0]
            for ref in re.findall(r"(?:[\w-]+/)*(?:\.\./|\b(?:references|assets|scripts|roles)/)[\w./-]+\.\w+", note.read_text(encoding="utf8")):
                pointers += 1
                self.assertTrue(any((base / ref).is_file() for base in (note.parent, note.parent.parent, skill, skill.parent, PKG)),
                                f"{note.relative_to(PKG)} points to {ref}")
        self.assertGreater(pointers, 40)

    def test_no_model_pin_or_push(self):
        for p in ROLES.glob("*.md"):
            body = p.read_text(encoding="utf8")
            for pat in BANNED:
                self.assertIsNone(re.search(pat, body, re.I), f"{p.name}: {pat}")

    def test_seven_checkpoints(self):
        text = (DRAFT / "SKILL.md").read_text(encoding="utf8")
        rows = re.findall(r"^\| (\d) \| ([^|]+?) \|", text, re.M)
        self.assertEqual([int(n) for n, _ in rows], list(range(1, 8)))
        self.assertEqual([t.strip() for _, t in rows], CHECKPOINTS)

    def test_follow_on_and_review_choice(self):
        text = (DRAFT / "SKILL.md").read_text(encoding="utf8")
        for needle in ["Follow-on mode", "not reviewed by an attorney", "stall rule",
                       "no draft from this workflow has yet been shown"]:
            self.assertIn(needle.lower(), text.lower(), needle)
        self.assertNotIn("securing a date only", text.lower())

    def test_rule_grade_has_24_rows(self):
        rows = re.findall(r"^\| ((?:CL|SU|LA|FI|RO)\d) \|", (DRAFT / "assets" / "rule-grade.md").read_text(encoding="utf8"), re.M)
        self.assertEqual(len(rows), 24)
        self.assertEqual(len(set(rows)), 24)

    def test_version(self):
        meta = json.loads((PKG / ".claude-plugin" / "plugin.json").read_text(encoding="utf8"))
        self.assertEqual(meta["version"], "0.2.11")


SK = PKG / "skills"


def _t(rel):
    return " ".join((SK / rel).read_text(encoding="utf8").lower().split())


class MinedLessons(unittest.TestCase):
    """Rules learned from corrections in real filing runs, written as general rules."""

    def test_gate_audits_earlier_filings_and_place_made(self):
        t = _t("foreign-filing-gate/SKILL.md")
        for n in ["earlier application", "where the invention was made",
                  "wipo.int/en/web/pct-system/texts/nat_sec", "6. earlier filings",
                  "a mail search that finds nothing, is `open`"]:
            self.assertIn(n, t)
        self.assertIn("country where the invention was made", _t("foreign-filing-gate/assets/gate-record.md"))

    def test_purpose_cost_and_retry_answer(self):
        t = _t("patent-filing/SKILL.md")
        for n in ["## purpose and cost first", "fixes the filing date for exactly the text filed",
                  "the fee is the small part", "grace periods differ by office",
                  "hold them until the filing date", "one-time code"]:
            self.assertIn(n, t)
        self.assertNotIn("securing a date only", t)

    def test_plain_account_go_and_small_fix_passes(self):
        t = _t("patent-draft/SKILL.md")
        for n in ["plain-account.md", "which products and later filings", "a go is an explicit go",
                  "small passes", "publication status", "wholly inside the priority text"]:
            self.assertIn(n, t)

    def test_no_figure_from_a_source_engagement(self):
        t = _t("patent-draft/SKILL.md")
        self.assertIsNone(re.search(r"\d+ days, about usd", t))
        self.assertNotIn("usd", t)

    def test_uk_account_applicant_upload_fallback_and_link_timing(self):
        t = _t("uk-ipo-filing/SKILL.md")
        for n in ["linked to the applicant", "greyscale", "number not found", "not proof",
                  "never use the account's defaults", "service-availability notice",
                  "office's own time zone", "never describe a screen claude has not seen",
                  "a draft started earlier", "about 10 working days"]:
            self.assertIn(n, t)
        self.assertNotIn("one address can serve several applications", t)

    def test_sg_qr_trap_and_deferred_payment_fact(self):
        t = _t("ipos-sg-filing/SKILL.md")
        for n in ["cannot be scanned on the phone that shows it", "service-availability notice",
                  "never use the account's defaults"]:
            self.assertIn(n, t)
        self.assertIn("defer payment", _t("ipos-sg-filing/references/office-facts.md"))

    def test_field_sheet_and_readme_shape(self):
        t = _t("patent-filing/assets/field-sheet.md")
        for n in ["tap list", "unverified", "never use the account's defaults"]:
            self.assertIn(n, t)
        self.assertIn("## what you are applying for", _t("patent-filing/assets/filing-pack-readme.md"))

    def test_publishing_after_filing_gives_a_verdict_per_item(self):
        t = _t("after-filing/SKILL.md")
        self.assertIn("publishing after filing", t)
        self.assertIn("verdict per item", t)

    def test_own_public_and_reviewer_rules(self):
        t = _t("patent-draft/references/roles/prior-art-searcher.md")
        self.assertIn("does not undo earlier publication", t)
        self.assertIn("`user-stated`", t)
        self.assertIn("publication status", _t("patent-draft/references/roles/prior-art-critic.md"))
        r = _t("patent-draft/references/roles/second-family-reviewer.md")
        self.assertIn("implementation", r)
        self.assertIn("odds:", r)

    def test_drawing_upload_fallback_in_the_script(self):
        t = _t("patent-draft/scripts/render_drawings.py")
        self.assertGreaterEqual(t.count("greyscale"), 2)

    def test_register_priority_row_points_at_the_uk_facts(self):
        reg = json.loads((SK / "patent-filing/assets/register.json").read_text(encoding="utf8"))
        rows = reg["items"]
        row = [r for r in rows if isinstance(r, dict) and r.get("id") == "uk-priority-documents"][0]
        self.assertIn("uk-ipo-filing/references/office-facts.md", row["settles_with"])

    def test_readme_names_what_runs(self):
        t = (PKG / "README.md").read_text(encoding="utf8").lower()
        for n in ["web pages", "web search", "local", "browser", "second model review", "helper agent"]:
            self.assertIn(n, t, n)


class LessonsRoundTwo(unittest.TestCase):
    def read(self, *parts):
        return (PKG / "skills" / Path(*parts)).read_text(encoding="utf8")

    def test_drafter_added_matter_is_listed_and_gated(self):
        self.assertIn("07-added-by-drafter.md", self.read("patent-draft", "SKILL.md"))
        self.assertIn("fails while any item in `07-added-by-drafter.md` is unmarked", self.read("patent-draft", "SKILL.md"))
        self.assertIn("07-added-by-drafter.md", self.read("patent-draft", "references", "roles", "detailed-description-drafter.md"))

    def test_assembled_output_is_rechecked(self):
        self.assertIn("check the assembled output itself", self.read("patent-draft", "SKILL.md"))

    def test_saved_prior_art_depth(self):
        self.assertIn("verification challenge", self.read("patent-draft", "references", "roles", "prior-art-searcher.md"))

    def test_rehearse_to_fee_page(self):
        self.assertIn("Rehearse to the fee page", self.read("uk-ipo-filing", "SKILL.md"))

    def test_cannot_be_undone_sentence(self):
        self.assertIn("what cannot be undone", self.read("patent-filing", "SKILL.md"))

    def test_unlisted_counts_as_public(self):
        self.assertIn("Unlisted posts", self.read("after-filing", "SKILL.md"))


if __name__ == "__main__":
    unittest.main()
