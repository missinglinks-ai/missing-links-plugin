#!/usr/bin/env python3
"""What a chat says is waiting, what the radar watches, and what setup says when a connector gives no tools.

  python3 plugins/missing-links/tests/test_waiting_and_setup.py
"""
import json
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
SKILLS = PLUGIN / "skills"
ADDRESS = "https://mcp.missinglinks.ai/mcp"


def read(rel):
    return (PLUGIN / rel).read_text(encoding="utf-8")


def section(text, heading):
    return text.split("\n## " + heading, 1)[1].split("\n## ", 1)[0]


def declared():
    return json.loads(read("skills/missing-links-reconcile/references/declared.json"))


class Waiting(unittest.TestCase):
    def test_the_start_of_a_chat_reads_the_connectors_own_list(self):
        start = section(read("skills/missing-links/SKILL.md"), "At the start of a chat")
        for words in ("`calls_due`", "overdue or comes next, with its date", "true list",
                      "only for a person who keeps the record in their own storage", "scheduled check"):
            self.assertIn(words, start)

    def test_the_scheduled_checks_read_the_same_list(self):
        texts = {s["name"]: s["instructions"] for s in declared()["schedules"]}
        for name in ("Missing Links morning check", "Missing Links look-back"):
            self.assertIn("calls_due", texts[name], name)
        for tool in ("calls_due", "calls_record"):
            self.assertIn(tool, declared()["connectors"]["missing-links"]["tools"])

    def test_the_scheduled_checks_look_further_than_the_connectors_default_week(self):
        texts = {s["name"]: s["instructions"] for s in declared()["schedules"]}
        for name in ("Missing Links morning check", "Missing Links look-back"):
            self.assertIn("calls_due with within_days 90", texts[name], name)
        for text in (texts["Missing Links morning check"],
                     section(read("skills/missing-links/SKILL.md"), "At the start of a chat")):
            self.assertIn("more than 90 days", text)

    def test_a_register_row_is_searched_for_before_it_is_offered_again(self):
        start = section(read("skills/missing-links/SKILL.md"), "At the start of a chat")
        for words in ("`ml_search`", "open or closed", "Only if it is not there", "a past check date needs a new one"):
            self.assertIn(words, start)
        self.assertLess(start.index("`ml_search`"), start.index("offer to keep it"))
        self.assertIn("calls_get", declared()["connectors"]["missing-links"]["tools"])

    def test_setup_and_reconcile_offer_to_turn_off_a_second_copy(self):
        for rel in ("skills/missing-links/references/setup.md", "skills/missing-links-reconcile/SKILL.md"):
            text = read(rel)
            for words in ("turn off the second copy", "its own yes", "another project"):
                self.assertIn(words, text, rel)


class Radar(unittest.TestCase):
    def test_keeping_a_call_offers_a_search_in_its_exact_words(self):
        call = section(read("skills/missing-links/SKILL.md"), "For a call")
        for words in ("`calls_record`", "exact search words", "radar/links.json"):
            self.assertIn(words, call)

    def test_a_link_without_a_search_is_not_watched(self):
        radar = read("skills/atlas-radar/SKILL.md")
        self.assertIn("not watched", radar)
        self.assertIn("never count it as quiet", radar)
        self.assertNotIn("Skip links with no query", radar)

    def test_a_quiet_day_is_one_message_and_no_page(self):
        radar = read("skills/atlas-radar/SKILL.md")
        self.assertIn("one short message", radar)
        self.assertIn("no page", radar)

    def test_no_skill_sends_the_person_to_a_skill_that_is_not_here(self):
        for path in SKILLS.glob("*/SKILL.md"):
            self.assertNotIn("atlas-decide", path.read_text(encoding="utf-8"), path.parent.name)


class Setup(unittest.TestCase):
    def test_setup_names_the_one_step_when_the_connector_gives_no_tools(self):
        setup = read("skills/missing-links/references/setup.md")
        for words in ("tool list", ADDRESS, "Add custom connector", "carry on in chat without it"):
            self.assertIn(words, setup)

    def test_the_sample_rule_does_not_silence_the_one_step(self):
        setup = read("skills/missing-links/references/setup.md")
        bullet = next(line for line in setup.splitlines() if line.startswith("- **Without the tool.**"))
        self.assertNotIn("sign in for it", bullet)
        for words in ("sign in for the sample", "Which connector tools are really here"):
            self.assertIn(words, bullet)

    def test_the_place_to_add_a_connector_is_not_the_phone_app(self):
        for rel in ("skills/missing-links/references/setup.md", "README.md"):
            self.assertIn("on claude.ai in a browser or on a computer, not in the phone app", read(rel), rel)

    def test_the_readme_gives_both_addresses_and_the_place(self):
        readme = read("README.md")
        exa = json.loads(read(".mcp.json"))["mcpServers"]["exa-decisions"]["url"]
        how = section(readme, "How to use it")
        for words in (ADDRESS, exa, "Add custom connector"):
            self.assertIn(words, how)

    def test_the_readme_does_not_say_report_sending_is_off(self):
        self.assertNotIn("switched off on the server today", read("README.md"))

    def test_a_skipped_goal_round_still_gives_a_first_link(self):
        onboarding = read("skills/missing-links/references/onboarding.md")
        for words in ("No goal after the rounds", "one question", "one first link and one useful answer"):
            self.assertIn(words, onboarding)
        self.assertIn("No goal after the rounds", read("skills/missing-links/references/setup.md"))

    def test_a_saved_search_is_one_the_radar_runs(self):
        """A link saved without cadence or since_days was never searched and never named as not watched."""
        main = read("skills/missing-links/SKILL.md")
        radar = read("skills/atlas-radar/SKILL.md")
        self.assertIn('read the file first and keep what is in it, fill every field `atlas-radar` names, cadence weekly and `since_days` 30', main)
        self.assertIn('A missing cadence counts as weekly and a missing `since_days` as 30', radar)


class LaterJobs(unittest.TestCase):
    def test_a_run_that_did_not_search_does_not_say_nothing_cleared(self):
        radar = read("skills/atlas-radar/SKILL.md")
        self.assertIn('stopped before searching says that no search ran, never "Nothing cleared the bar today"', radar)

    def test_a_missing_field_leaves_the_other_one_alone(self):
        self.assertIn("neither default changes the other field", read("skills/atlas-radar/SKILL.md"))

    def test_a_call_later_than_90_days_is_not_lost(self):
        look_back = {s["name"]: s["instructions"] for s in declared()["schedules"]}["Missing Links look-back"]
        self.assertIn("never that no calls are left", look_back)
        self.assertIn("more open calls than it lists", read("skills/atlas-radar/SKILL.md"))

    def test_a_second_copy_is_judged_by_what_it_does(self):
        for rel in ("skills/missing-links/references/setup.md", "skills/missing-links-reconcile/SKILL.md"):
            self.assertIn("compare what each task does", read(rel), rel)

    def test_a_bare_yes_to_two_offers_counts_for_neither(self):
        call = section(read("skills/missing-links/SKILL.md"), "For a call")
        self.assertIn("A bare yes to both offers counts for neither", call)


if __name__ == "__main__":
    unittest.main()
