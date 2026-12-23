"""Shareable page withholds phones and saved contacts. Every name and figure here is made up (example.com, 555 numbers)."""
import json
import unittest

import test_page_hearing_ledger_rules as t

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
        self.assertIn("<td>0</td>", page)

if __name__ == "__main__":
    unittest.main()
