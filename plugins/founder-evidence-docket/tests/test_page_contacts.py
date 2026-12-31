"""Shareable page withholds phones and saved contacts. Every name and figure here is made up (example.com, 555 numbers)."""
import json
import re
import sys
import unicodedata
import unittest

import test_page_hearing_ledger_rules as t
from _paths import DU

sys.path.insert(0, str(DU))
import hearing_log  # noqa: E402

PHONE = "555 010 " + "9876"
SLASH = "555/010/" + "9876"
MAIL = "example.keeper" + "@example.com"
BAD_PHONE = f"Example text {PHONE}"
BAD_MAIL = f"Example text {MAIL}"

class PageContacts(t.Page):
    def docket(self, bad):
        d = t.base()
        d["hearings"] = [self.hearing(case=bad, court=bad, event=bad, owed=bad)]
        d["counsel_dates"] = [{"what": bad, "event": bad, "event_date": "2033-04-01", "period": bad, "period_given_by": "lawyer",
                               "period_source": "D1 " + bad, "computed": bad,
                               "grade": "inferred", "confirmed_by": bad}]
        d["updates"] = [{"date": "2033-04-02", "what": bad, "evidence": bad}]
        d["chronology"] = [{"date": "2033-04-03", "who": bad, "what": bad, "basis": "estimate",
                            "grade": "inferred"}]
        d["goals"] = [bad]
        d["summary"] = [bad]
        d["meta"].update(prepared_for=bad, matter=bad, title=bad, as_of=bad)
        return d

    def check(self, d, gone):
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        for bad in gone:
            self.assertNotIn(bad, page)
        return page

    def test_phone_only_fields_are_withheld(self):
        page = self.check(self.docket(BAD_PHONE), ("555 010", "9876"))
        self.assertIn("withheld", page)

    def test_email_only_fields_are_withheld(self):
        page = self.check(self.docket(BAD_MAIL), ("example.com", "example.keeper"))
        self.assertIn("withheld", page)

    def test_summary_grade_explanation_and_as_of_are_screened(self):
        for bad, gone in ((BAD_PHONE, ("9876",)), (BAD_MAIL, ("example.com",))):
            d = t.base()
            d["summary"] = [bad]
            d["chronology"] = [{"date": "2033-04-03", "who": "A", "what": "w", "basis": "estimate",
                                "grade": "inferred"}]
            d["meta"]["as_of"] = bad
            page = self.check(d, gone)
            self.assertIn("downgraded", page)

    def test_owed_text_naming_another_chat_app_is_withheld_and_refused(self):
        for name in ("Slack", "Discord", "Skype", "LinkedIn", "Snapchat", "Threema", "Microsoft Teams", "MS Teams"):
            text = f"send the copy on {name}"
            d = t.base()
            d["hearings"] = [self.hearing(owed=text)]
            self.assertIn("names a channel", self.check(d, (text,)), name)
            self.assertTrue(hearing_log.CHANNEL.search(text), name)
        d = t.base()
        d["hearings"] = [self.hearing(owed="both teams to file their papers")]
        self.assertIn("both teams to file their papers", self.check(d, ()))

    def test_saved_confirmed_by_contact_is_withheld(self):
        for bad, gone in ((PHONE, ("9876",)), (MAIL, ("example.com",))):
            d = self.docket(BAD_PHONE)
            d["counsel_dates"][0]["confirmed_by"] = bad
            self.check(d, gone)

    def test_slash_separated_phone_is_withheld(self):
        d = t.base()
        d["summary"] = ["Call " + SLASH]
        self.check(d, ("9876", SLASH))

    def test_slash_dates_and_room_numbers_still_print(self):
        d = t.base()
        d["summary"] = ["Seen on 2026/12/22 and 12/22/2026"]
        d["hearings"] = [self.hearing(case="List no. 45 of 2033", court="Example Court, Room 12, 2nd floor",
                                      event="Mention at 10:30 on 2033-04-14, item 7")]
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        for ok in ("2026/12/22", "12/22/2026", "List no. 45 of 2033", "Room 12, 2nd floor",
                   "Mention at 10:30 on 2033-04-14, item 7"):
            self.assertIn(ok, page)

    def test_phone_wrapped_across_lines_withholds_whole_paragraph_text(self):
        d = t.base()
        d["documents"][0].update(original="Line one 555 010\n9876 line two", translation="Plain\nsecond line",
                                 meaning="m")
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        for bad in ("555 010", "9876", "Line one", "line two"):
            self.assertNotIn(bad, page)
        self.assertIn("<p>Plain</p><p>second line</p>", page)

    def test_sha_prints_only_when_whole_value_is_hex(self):
        good = "ab12cd34ef56" + "0" * 52
        d = t.base()
        d["documents"][0]["sha"] = good
        d["documents"][1]["sha"] = "not hex " + PHONE + MAIL
        d["documents"].append({"id": "D3", "file": "x.txt", "basis": "record", "sha": "555010" + "987601"})
        d["documents"].append({"id": "D4", "file": "y.txt", "basis": "record", "sha": "ab12cd34ef56"})
        d["voice"] = [{"id": "V1", "time": "2033-04-01", "sha": "zz" + MAIL, "summary": "s"}]
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("<code>ab12cd34ef56</code>", page)
        self.assertEqual(page.count("<code></code>"), 4)
        for bad in ("9876", "example.com", "not hex", "555010"):
            self.assertNotIn(bad, page)

    def test_grade_explanation_itself_withholds_contact(self):
        for bad, gone in ((BAD_PHONE, ("9876",)), (BAD_MAIL, ("example.com",))):
            d = t.base()
            d["chronology"] = [{"date": "2033-04-03", "who": "A", "what": "w", "basis": "record",
                                "grade": "confirmed", "evidence": [bad]}]
            page = self.check(d, gone)
            self.assertRegex(page, r'<span class="meta">\(withheld: [^<]*</span>')
            self.assertNotIn("downgraded: " + bad, page)

    def test_overdue_banner_keeps_warning_words_and_withholds_item_text(self):
        for bad, gone in ((BAD_PHONE, ("9876",)), (BAD_MAIL, ("example.com",))):
            d = t.base()
            d["counsel_dates"] = [{"what": bad, "event": "e", "event_date": "2033-04-01", "period": "p",
                                   "period_given_by": "lawyer", "period_source": "D1", "computed": "2033-04-02",
                                   "grade": "inferred"}]
            page = self.check(d, gone)
            self.assertIn("Ask your lawyer now.", page)
            self.assertIn("A date to check with counsel has passed: (withheld", page)

    def test_other_banners_keep_fixed_words_and_withhold_docket_text(self):
        d = t.base()
        d["meta"]["last_swept"] = "2033-05-01"
        d["cast"] = [{"role": BAD_PHONE, "name": "A", "channels": [{"last_swept": "2033-01-01"}]}]
        page = self.check(d, ("9876",))
        self.assertIn("Anything on these channels since then is missing from this page.", page)

    def test_slash_group_that_is_not_a_date_is_withheld(self):
        for bad in ("Call 55/55/" + "2026 now", "Call 99/99/" + "9999 now", "Call 2026/13/" + "45 now",
                    "Call 12/22/" + "1850 now"):
            d = t.base()
            d["summary"] = [bad]
            self.check(d, (bad.split()[1],))

    def paper(self, original, translation="A translation"):
        """A docket whose one paper has these words. In them, and nowhere else, a date like 30.03.2033 is no phone number."""
        d = t.base()
        d["documents"][0].update(original=original, translation=translation, meaning="m")
        return d

    def test_a_date_with_dots_or_dashes_does_not_hide_a_papers_own_words(self):
        """A paper dated 30.03.2033 lost its whole original text: the date was taken for a phone number."""
        lines = ["Testament vom 03.02.2019", "Seen 30.03.2033, 31-03-2033, 03-31-2033 and 2033.04.01",
                 "Saved as scan-2033-04-02.html and scan-30.03.2033-final.pdf", "Hearing 31.03.2033 14:30 in Room 2",
                 "At 09:15 01-04-2033 the list was called", "Away 02.04.2033-05.04.2033", "Filed (06.04.2033)",
                 "Seen 10.04.2033:14:30", "Seen 14:30:11.04.2033", "Seen 12.04.2033:14:30:15",      # a colon between the date and the time
                 "Seen 13.04.2033 \u0661\u0664:\u0663\u0660", "Seen \u0661\u0663.\u0660\u0664.\u0662\u0660\u0663\u0663 \u0661\u0664:\u0663\u0660",  # 14:30 in Arabic figures
                 "Deed 12, 07.04.2033: 2 pages; 08.04.2033", "09.04.2033\u060c 3"]      # the end of a row, in two scripts
        page = self.check(self.paper("\n".join(lines), "\n".join(lines)), ("holds a phone number",))
        for ok in lines:
            self.assertEqual(page.count(f"<p>{ok}</p>"), 2, ok)      # the original and its translation

    def test_everywhere_else_such_a_date_or_number_hides_the_text_as_before(self):
        """The owner was asked about a paper's own words, and for a court's number about the table of hearings too. The page's
        other texts are screened by the rule of 0.1.9."""
        for figures, in_the_table in (("30.03." + "2033", 0), ("CS-" + "2033-044", 1)):
            bad = "Seen " + figures
            r, page = self.build(self.docket(bad))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(page.count(figures), in_the_table)      # in the case of the hearing, not in its court or event
            self.assertEqual(page.count(f"><div>{bad}</div></td>"), in_the_table)
            self.assertGreater(page.count("holds a phone number"), 12)
            d = self.paper(bad, bad)
            d["documents"][0].update(title=bad, meaning=bad, note=bad, uncertain=[bad], key_facts=[{"fact": bad, "where": bad, "grade": "open"}],
                                     corrections=[{"field": bad, "was": bad, "now": bad, "why": bad, "by": bad, "status": "applied"}])
            d["voice"] = [{"id": "V1", "time": "t", "speaker": bad, "transcript": bad, "translation": bad, "summary": bad, "grade": "open"}]
            d["versions"] = [{"date": "2033-04-02", "file": "docket-2033-04-" + "02.html"}]
            r, page = self.build(d)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(page.count(figures), 2)
            self.assertEqual(page.count(f"<p>{bad}</p>"), 2)
            self.assertNotIn("docket-2033", page)

    def courts(self):
        """The codes of the list in build_docket.py."""
        sys.path.insert(0, str(t.MD))
        import build_docket as b
        return " ".join(b._COURTS.values()).split()

    def test_a_courts_own_number_does_not_hide_a_papers_own_words(self):
        """Every code of the list, the year first or last, with dashes or slashes. CS-2033-044 was taken for a phone number."""
        lines = [f"Order in {code}{sign}{number}" for code in self.courts() for sign in "-/" for number in (f"2033{sign}004417", f"4417{sign}2033")]
        lines += ["No.CS-2033-044.", "Suits CS-2033-044; CS-2033-045", "(CS-2033-044) and CS-2033/046", "CS-1900-441 and CS-441-2099, CS-441-1999",
                  "In CS-2033-044 of 30.03.2033, page 3", "CS-2033-044 (30.03.2033 14:30)", "Item 12 CS-2033-044", "CS-2033-044.pdf",
                  "Files cs-44-2033, TEL-44-2033 and UKSC 2033/12",        # no court's number to the page, and with six figures no phone number either
                  "CS-\u0662\u0660\u0663\u0663-\u0660\u0664\u0664"]       # 2033-044 in Arabic figures
        page = self.check(self.paper("\n".join(lines), "\n".join(lines)), ("holds a phone number",))
        for ok in lines:
            self.assertEqual(page.count(f"<p>{ok}</p>"), 2, ok)      # the original and its translation

    def test_what_only_looks_like_a_courts_number_is_withheld(self):
        """It has to be one code of the list, in capitals, with nothing else at it, and no other figure in the row."""
        number, phone = "2033-" + "0441", "555-010-" + "9876"
        for bad in (*(f"{word}-{number}" for word in ("TEL", "HP", "PH", "WA", "MOB", "FAX", "XX", "XCS", "cs", "Cs", "C.S.", "HC-MA", "CS-A", "+CS",
                                                      "\u00b2CS", "\uff0bCS")),      # a superscript and a wide plus sign at the code
                    f"CS {number}", f"CS - {number}", "UKSC 2033/" + "0441", f"CS.{number}",
                    f"CS-{number}999", f"CS-{number}-12", f"CS-{number}/1", f"CS-{number}A", f"CS-{number}-A", f"CS-{number}_2", f"CS-{number}+",
                    "CS-1833-" + "0441", "CS-2100-" + "0441", "CS-0441-" + "1833", "CS-33-" + "0441999",
                    f"CS-{number} 45", f"CS-{number} (2 pages)", f"CS-{number}\u00b245", f"CS-{number}:45", f"CS-{number} {phone}", f"CS-{number}, {phone}"):
            self.assertIn("holds a phone number", self.check(self.paper(f"Call {bad} now"), (number, phone, bad)), bad)
        self.check(self.paper(f"In CS-{number}\n{phone}"), (number, phone))      # a line break keeps the row going

    def test_any_other_writing_goes_by_the_rules_of_every_field(self):
        """The README said that a space keeps a court's number of seven figures withheld. UKSC 3941/2018 prints, as a number with its year does on the whole page."""
        readme = " ".join((t.MD.parents[2] / "README.md").read_text(encoding="utf-8").split())
        said = re.search(r"goes by the point above\. (.*?) hold seven figures or more and stay withheld\. (.*?) prints, as a number with its year, and so does (.*?), which holds six", readme)
        hidden, shown = re.split(", | and ", said[1]), said.group(2, 3)
        self.assertEqual(len(hidden), 4)
        for text in (*hidden, *shown):
            for d in (self.paper(f"In {text} now"), self.docket(text)):      # in a paper's own words, and as the case of a hearing and in every other field
                self.assertEqual(text in self.build(d)[1], text in shown, text)

    def test_the_list_of_codes_is_the_one_the_readme_counts_and_holds_no_word_for_a_phone(self):
        """A further code lets more of what looks like a phone number print. Ask the plugin's owner before you add one here."""
        codes = self.courts()
        self.assertEqual(" ".join(sorted(codes)), "ARB BL BR CA CFI CH CJ CL CM CMA CO CP CR CRP CS CV CWP EP FA FAO FD FS HC IA JCPC KB LPA "
                                                  "MA OA OS PIL PT QB RFA RSA SA SC SCT UKSC WP")
        readme = " ".join((t.MD.parents[2] / "README.md").read_text(encoding="utf-8").split())
        self.assertIn(f"one of {len(codes)} codes in capitals", readme)

    def test_a_group_that_is_not_a_date_is_withheld(self):
        """Not a day on the calendar, not one writing, a space in it, or a year nobody means."""
        for bad in ("555.010." + "9876", "555-010-" + "9876", "55.55." + "2033", "99-99-" + "9999", "30.03-" + "2033",
                    "31.02." + "2033", "30. 03. " + "2033", "31-04-" + "2033", "2033.02." + "30", "29.02." + "2033", "30.03." + "1833",
                    "30.03." + "2100"):
            self.assertIn("holds a phone number", self.check(self.paper(f"Call {bad} now"), (bad,)))
        for ok in ("Seen 29.02.2032 and 02-29-2032", "Seen 01.01.1900 and 31.12.2099"):
            self.assertIn(ok, self.build(self.paper(ok))[1])

    def test_a_date_with_dots_or_dashes_beside_another_figure_is_withheld(self):
        """45 30-03-2033 cannot be told from a phone number, so it stays withheld as before: with a figure before or
        after the date, in brackets, beside a list number or a count, or with a plus sign. Only a letter, a comma, a
        semicolon or a colon ends the row, and a colon with a figure or a plus sign on both sides does not."""
        day = "30-03-" + "2033"
        for bad in (f"Call 0045 {day} now", f"Call (45) {day} now", f"Call {day} 45 now", f"Call 0045 ({day}) now",
                    f"Call {day}-12 now", f"Item 1. {day} filed", f"Order of {day} (2 pages)", f"Photo IMG-{day}-0012.jpg",
                    f"Call +45 {day} now", f"Call +{day} now", f"At {day} 14.30", f"Call + {day} now", f"Call +({day}) now",
                    f"At {day} 14:30 555", f"Call 45:{day} now", f"Call 45\u2013{day} now", f"Call 45 * {day} now",
                    # a superscript, a fraction, a figure in a circle, and two plus signs of another shape
                    f"Call {day}\u00b245 now", f"Call {day}\u00bd now", f"Item \u2460 {day}", f"Call \uff0b {day} now",
                    f"Call \ufb29 {day} now",
                    # a colon between the date and one of these: the superscript was turned into a plus sign first, and the row ended there
                    f"Call {day}:\u00b2 now", f"Call \u00bd:{day} now", f"Call {day}:+45 now",
                    # and no clock time: four groups, one more figure over the colon, an hour or a minute nobody has
                    f"Call {day}:14:30:15:45 now", f"Call 45:14:30:{day} now", f"Call {day}:24:30 now", f"Call {day}:14:60 now",
                    f"Call \u0664\u0665 {day} now", f"At {day} \u0662\u0664:\u0663\u0660"):      # 45 and 24:30 in Arabic figures
            self.assertIn("holds a phone number", self.check(self.paper(bad), (day,)))

    def test_every_plus_sign_and_every_sign_with_a_figure_keeps_the_row_withheld(self):
        """All of Unicode is tried, not a list by hand: the Hebrew plus sign (U+FB29) was missing in one. The row is that of a
        date or of a court's number."""
        sys.path.insert(0, str(t.MD))
        import build_docket as b
        day, case, signs = "30-03-" + "2033", "CS-" + "2033-044", 0

        def hidden(text):
            return b._screen(*b.own_words(text)) != text

        for c in map(chr, range(0x110000)):
            plain = unicodedata.normalize("NFKC", c)
            if "+" in plain or "PLUS" in unicodedata.name(c, "") or any(x.isnumeric() for x in c + plain):
                signs += 1
                self.assertTrue(hidden(f"{c} {day}"), f"U+{ord(c):04X} before the date")
                self.assertTrue(hidden(f"{day}{c}"), f"U+{ord(c):04X} behind the date")
                self.assertTrue(hidden(f"{day}:{c}"), f"U+{ord(c):04X} behind a colon")
                for near in (f"{c}{case}", f"{case} {c}", f"{case}:{c}", f"{case}{c}")[:3 if c.isdecimal() else 4]:      # an ordinary figure at the end only makes the number longer
                    self.assertTrue(hidden(near), f"U+{ord(c):04X} at a court's number")
        self.assertGreater(signs, 1000)
        for ok in (day, case):
            self.assertFalse(hidden(f"\u00b7{ok}\u2713"))      # a sign with no figure in it changes nothing
            self.assertIn("(withheld", b.shown(ok))             # and in every other field both hide the text

    def test_the_case_of_a_hearing_shows_a_courts_number_and_the_rest_goes_through_the_same_screen(self):
        """CS-2033-044 never showed in the table of hearings, where the lawyer looks for it. Nothing else shows there that did not."""
        d = t.base()
        d["hearings"] = [self.hearing(case="Suit 44/2033", court="Court HC-118", event="Mention, 30/03/2033 14:30"), self.hearing(case=44),
                         self.hearing(case="CS-2033-044"), self.hearing(case="Writ WP/2403/2031 <A & B>, with CS-2033-045 at 14:30")]
        page = self.check(d, ("holds a phone number",))
        for ok in ("Suit 44/2033", "Court HC-118", "Mention, 30/03/2033 14:30", "44", "CS-2033-044",
                   "Writ WP/2403/2031 &lt;A &amp; B&gt;, with CS-2033-045 at 14:30"):
            self.assertIn(f"><div>{ok}</div></td>", page)
        for bad in ("Suit of 30.03." + "2033", "CS-2033-044 of 30.03." + "2033", "CS-2033-044 " + "555", "TEL-" + "2033-044", "HC-MA-512-" + "2031",
                    "Call " + PHONE, ["CS-2033-" + "044"]):
            d["hearings"] = [self.hearing(case=bad)]
            self.assertIn("holds a phone number", self.check(d, (bad if isinstance(bad, str) else bad[0],)))
        for field in ("court", "event"):
            d["hearings"] = [self.hearing(**{field: "Order in CS-" + "2033-044"})]
            self.assertIn("holds a phone number", self.check(d, ("2033-044",)))

    def test_what_printed_before_still_prints(self):
        """A date written 2031-07-19, 2031/07/19 or 17/08/2031 and a number/year case number are left out of the count
        wherever they stand: beside an item number, a list number or a remark in brackets."""
        d = t.base()
        d["summary"] = ["See item 12 2031-07-19 and item 13 (17/08/2031)", "1. 2031/09/21 order", "Entry 0045 2031-09-22",
                        "Due 2031-10-05 (14 April + 21 days)", "Order of 2031-11-14 (2 pages), list 45/2031"]
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        for ok in d["summary"]:
            self.assertIn(ok, page)

    def test_short_case_number_prints_but_slash_phone_does_not(self):
        d = t.base()
        d["summary"] = ["See case 123/2026 today", "Also 98765/1999."]
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("123/2026", page)
        self.assertIn("98765/1999", page)
        for bad in ("Call 555/010/" + "9876", "Call 555/010/" + "2026", "Call 5/123/2026/4567"):
            d["summary"] = [bad]
            self.check(d, (bad.split()[1],))

    def test_zero_page_count_prints_zero(self):
        d = t.base()
        d["documents"][0]["pages"] = 0
        r, page = self.build(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('data-k="Pages"><div>0</div></td>', page)

if __name__ == "__main__":
    unittest.main()
