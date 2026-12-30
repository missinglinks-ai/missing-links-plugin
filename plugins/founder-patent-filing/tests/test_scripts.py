"""Known-answer tests for every script. Each expected value is worked out by hand in the comment."""
import contextlib
import importlib.util
import io
import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRAFT = ROOT / "skills" / "patent-draft" / "scripts"
FILING = ROOT / "skills" / "patent-filing" / "scripts"


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(mod, argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = mod.main(argv)
    out = buf.getvalue()
    try:
        return code, json.loads(out)
    except ValueError:
        return code, out


join_parts = load(DRAFT / "join_parts.py")
assemble = load(DRAFT / "assemble.py")
build_docx = load(DRAFT / "build_docx.py")
freeze = load(DRAFT / "freeze.py")
check_wording = load(DRAFT / "check_wording.py")
render_drawings = load(DRAFT / "render_drawings.py")
pack_confidence = load(FILING / "pack_confidence.py")


class JoinParts(unittest.TestCase):
    def test_numbering_runs_across_parts(self):
        # Part 1 has two [P] lines -> D0001, D0002; part 2 has one -> D0003. One plain line in
        # part 2 is counted as unmarked. Words: 2 + 3 + 1 marked + 2 unmarked = 8.
        text, stats = join_parts.join([(1, "[P] one two\n[P] three four five"), (2, "[P] six\nplain line")])
        self.assertIn("[D0001] one two", text)
        self.assertIn("[D0003] six", text)
        self.assertEqual(stats["paragraphs"], 3)
        self.assertEqual(stats["lines_without_marker"], 1)
        self.assertEqual(stats["words"], 8)

    def test_gap_in_part_numbers_is_refused(self):
        # Parts 01 and 03 with no 02 -> exit 3.
        with tempfile.TemporaryDirectory() as d:
            Path(d, "01-a.md").write_text("[P] a\n", encoding="utf-8")
            Path(d, "03-c.md").write_text("[P] c\n", encoding="utf-8")
            code, _ = run(join_parts, [d, str(Path(d, "out.md"))])
            self.assertEqual(code, 3)


def write_work(d, abstract_words=5):
    Path(d, "09-abstract.md").write_text("Title: A widget\n" + " ".join(["w"] * abstract_words) + "\n", encoding="utf-8")
    Path(d, "05-background.md").write_text("Background para one.\nBackground para two.\n", encoding="utf-8")
    Path(d, "06-summary.md").write_text("Summary para.\n", encoding="utf-8")
    Path(d, "07-detailed-description.md").write_text("[D0001] Detail one.\n[D0002] Detail two.\n", encoding="utf-8")
    Path(d, "08-claims.md").write_text("1. A widget comprising a part.\n2. The widget of claim 1, wherein the part is red.\n", encoding="utf-8")


class Assemble(unittest.TestCase):
    def test_counts(self):
        # 2 background + 1 summary + 2 detail lines = 5 numbered paragraphs, [0001]..[0005];
        # the old [D0001] markers are stripped. Two lines start "1. " and "2. " -> 2 claims.
        with tempfile.TemporaryDirectory() as d:
            write_work(d)
            out = Path(d, "15")
            code, res = run(assemble, [d, str(out)])
            self.assertEqual(code, 0)
            self.assertEqual(res["paragraphs"], 5)
            self.assertEqual(res["claims"], 2)
            self.assertEqual(res["confidence"]["level"], "high")
            desc = (out / "description.md").read_text(encoding="utf-8")
            self.assertIn("[0005] Detail two.", desc)
            self.assertNotIn("[D0001]", desc)

    def test_long_abstract_refused(self):
        # 151 words against the default limit of 150 -> exit 3.
        with tempfile.TemporaryDirectory() as d:
            write_work(d, abstract_words=151)
            code, _ = run(assemble, [d, str(Path(d, "15"))])
            self.assertEqual(code, 3)


    def test_the_map_gives_the_line_in_the_source_file(self):
        # The heading "# Summary" is line 1 and a blank is line 2, so the paragraph is on line 3. The map
        # once counted after taking the heading out and said line 2. No heading: the line is the line.
        with tempfile.TemporaryDirectory() as d:
            write_work(d)
            Path(d, "06-summary.md").write_text("# Summary\n\nSummary para.\n", encoding="utf-8")
            code, _ = run(assemble, [d, str(Path(d, "15"))])
            self.assertEqual(code, 0)
            rows = [r.split("\t") for r in Path(d, "15", "paragraph-map.tsv").read_text(encoding="utf-8").splitlines()]
            for _, source, line in rows[1:]:
                self.assertRegex(Path(d, source).read_text(encoding="utf-8").splitlines()[int(line) - 1], "para|Detail")
            self.assertIn(["0003", "06-summary.md", "3"], rows)


def first_page(folder, name):
    with zipfile.ZipFile(Path(folder, name)) as z:
        return int(re.search(r'<w:pgNumType w:start="(\d+)"/>', z.read("word/document.xml").decode("utf-8")).group(1))


class BuildDocx(unittest.TestCase):
    def test_page_numbers_run_on_into_the_second_file(self):
        # UK Schedule 2 para 4: description and claims in a single series. IPOS PD 1/2025: description, claims
        # and abstract numbered consecutively. Every file once started at 1.
        with tempfile.TemporaryDirectory() as d:
            write_work(d)
            Path(d, "07-detailed-description.md").write_text(("y" * 176 + "\n") * 68, encoding="utf-8")   # 4 pages alone
            run(assemble, [d, str(Path(d, "15"))])
            for office, one, two in (("uk", "description.docx", "claims.docx"),
                                     ("sg", "description-and-claims.docx", "abstract.docx")):
                out = str(Path(d, office))
                code, res = run(build_docx, [str(Path(d, "15")), out, "--office", office])
                self.assertEqual(code, 0)
                pages = res["files"][0]["pages_estimate"]
                self.assertGreaterEqual(pages, 5)
                self.assertEqual((first_page(out, one), first_page(out, two)), (1, pages + 1))
                self.assertEqual((res["page_numbers"]["starts_at"], res["page_numbers"]["grade"]), (pages + 1, "inferred"))
                self.assertIn("--first-file-pages", res["page_numbers"]["check"])
                # The word processor shows 9 pages: build again with that count.
                code, res = run(build_docx, [str(Path(d, "15")), out, "--office", office, "--first-file-pages", "9"])
                self.assertEqual((code, first_page(out, one), first_page(out, two)), (0, 1, 10))
                self.assertEqual(res["page_numbers"]["grade"], "confirmed")

    def test_page_estimate_known_answer(self):
        # 68 paragraphs x 176 chars = 2 lines each at 88 chars per line = 136 lines;
        # 136 / 34 lines per page (3.3 cm bottom margin) = 4 pages exactly.
        self.assertEqual(build_docx.estimate_pages([("p", "x" * 176)] * 68), 4)
        # One more line spills onto a fifth page.
        self.assertEqual(build_docx.estimate_pages([("p", "x" * 176)] * 68 + [("p", "y")]), 5)

    def test_page_number_sits_in_text_area(self):
        # IPOS PD 1/2025 s.5(10), s.6(20) and UK Schedule 2 para 6: no page number in the margin.
        # 1 cm = 567 twips. Bottom margin 3.3 cm = 1871; footer 2.1 cm from the edge = 1191.
        # The number therefore sits beyond the 2.0 cm minimum blank margin, below the body text.
        with tempfile.TemporaryDirectory() as d:
            write_work(d)
            run(assemble, [d, str(Path(d, "15"))])
            code, _ = run(build_docx, [str(Path(d, "15")), str(Path(d, "a")), "--office", "sg"])
            self.assertEqual(code, 0)
            with zipfile.ZipFile(Path(d, "a", "description-and-claims.docx")) as z:
                xml = z.read("word/document.xml").decode("utf-8")
        bottom = int(re.search(r'w:bottom="(\d+)"', xml).group(1))
        footer = int(re.search(r'w:footer="(\d+)"', xml).group(1))
        self.assertEqual(bottom, 1871)
        self.assertGreaterEqual(footer, 1191)
        self.assertLess(footer, bottom)

    def test_docx_is_valid_and_deterministic(self):
        # Building twice from the same input gives byte-identical files (fixed zip times).
        with tempfile.TemporaryDirectory() as d:
            write_work(d)
            run(assemble, [d, str(Path(d, "15"))])
            code1, res1 = run(build_docx, [str(Path(d, "15")), str(Path(d, "a")), "--office", "sg"])
            code2, _ = run(build_docx, [str(Path(d, "15")), str(Path(d, "b")), "--office", "sg"])
            self.assertEqual((code1, code2), (0, 0))
            a = Path(d, "a", "description-and-claims.docx").read_bytes()
            self.assertEqual(a, Path(d, "b", "description-and-claims.docx").read_bytes())
            with zipfile.ZipFile(Path(d, "a", "description-and-claims.docx")) as z:
                self.assertIn("word/document.xml", z.namelist())
                xml = z.read("word/document.xml").decode("utf-8")
            self.assertIn("Title of the Invention: A widget", xml)
            self.assertEqual(res1["confidence"]["level"], "medium")
            self.assertEqual(res1["what_would_make_this_real"][0]["id"], "page-count")


class Freeze(unittest.TestCase):
    def test_mismatch_is_refused(self):
        # Baseline of two files, then one edited -> verify exits 3, changed lists it, low confidence.
        with tempfile.TemporaryDirectory() as d:
            pack = Path(d, "pack")
            pack.mkdir()
            (pack / "a.txt").write_text("alpha", encoding="utf-8")
            (pack / "b.txt").write_text("beta", encoding="utf-8")
            base = pack / "baseline.sha256"
            self.assertEqual(run(freeze, ["baseline", str(pack), str(base)])[0], 0)
            code, res = run(freeze, ["verify", str(pack), str(base)])
            self.assertEqual((code, res["match"], res["confidence"]["level"]), (0, True, "high"))
            (pack / "b.txt").write_text("BETA", encoding="utf-8")
            code, res = run(freeze, ["verify", str(pack), str(base)])
            self.assertEqual((code, res["changed"], res["confidence"]["level"]), (3, ["b.txt"], "low"))

    def test_known_hash(self):
        # sha256("alpha") = 8ed3f6ad685b959ead7022518e1af76cd816f8e8ec7ccdda1ed4018e8f2223f8
        with tempfile.TemporaryDirectory() as d:
            Path(d, "a.txt").write_text("alpha", encoding="utf-8")
            rows = freeze.hash_tree(Path(d))
            self.assertEqual(rows["a.txt"], "8ed3f6ad685b959ead7022518e1af76cd816f8e8ec7ccdda1ed4018e8f2223f8")


class CheckWording(unittest.TestCase):
    def test_counts(self):
        # Line 1: "The present invention" and "preferably" -> LA1 = 2.
        # Line 2: "must" and "ALWAYS" -> LA2 = 2; capitals of 4+ letters: ALWAYS, TODO -> 2;
        # "TODO" -> LA4 = 1. "[0001]" is a paragraph marker, not a placeholder.
        res = check_wording.scan("The present invention is preferably simple.\n[0001] It must ALWAYS work. TODO\n", "t.md")
        self.assertEqual(res["LA1"]["n"], 2)
        self.assertEqual(res["LA2"]["n"], 2)
        self.assertEqual(res["LA2caps"]["n"], 2)
        self.assertEqual(res["LA4"]["n"], 1)
        self.assertEqual(res["LA4"]["where"], ["t.md:2 (0001)"])

    def test_strict_refuses(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "x.md")
            p.write_text("A device [insert value here].\n", encoding="utf-8")
            self.assertEqual(run(check_wording, [str(p), "--strict"])[0], 3)


class OwnUseWording(unittest.TestCase):
    def test_own_use_is_counted(self):
        res = check_wording.scan("[0001] The system has been deployed since 2025 for our users.\n", "t.md")
        self.assertEqual(res["OWN"]["n"], 3)
        self.assertEqual(res["OWN"]["where"], ["t.md:1 (0001)"])

    def test_embodiment_wording_is_clean(self):
        res = check_wording.scan("[0002] In one embodiment, the system may be deployed on a server.\n", "t.md")
        self.assertEqual(res["OWN"]["n"], 0)


class RenderDrawings(unittest.TestCase):
    def test_print_page_has_margins_and_sheet_numbers(self):
        # Margins 25/20/20/25 mm leave 210-25-20 = 165 mm by 297-25-20 = 252 mm; the image gets
        # 252 - 8 = 244 mm under an 8 mm sheet-number line. Three figures number 1/3, 2/3, 3/3.
        html = render_drawings.print_html(["fig-01.svg", "fig-02.svg", "fig-03.svg"])
        self.assertIn("@page{size:210mm 297mm;margin:25mm 20mm 20mm 25mm}", html)
        self.assertIn(".p{width:165mm;height:252mm", html)
        self.assertIn("img{width:165mm;height:244mm", html)
        self.assertEqual(re.findall(r"<div class='n'>(\d+/\d+)</div>", html), ["1/3", "2/3", "3/3"])

    def test_no_browser_is_clear_failure(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "fig-01.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8")
            code, res = run(render_drawings, [d, str(Path(d, "out.pdf")), "--browser", str(Path(d, "no-such-browser"))])
            self.assertEqual(code, 2)
            self.assertIn("export one PDF", res["error"])

    def test_pdf_facts(self):
        # Two "/Type /Page" objects (the "/Type /Pages" tree node is not a page); A4 box 595 x 842.
        data = b"<< /Type /Pages >> << /Type /Page /MediaBox [0 0 595 842] >> << /Type/Page >>"
        self.assertEqual(render_drawings.pdf_facts(data), (2, [0.0, 0.0, 595.0, 842.0]))


def reg(items):
    return {"items": items}


class PackConfidence(unittest.TestCase):
    ITEMS = [
        {"id": "A", "kind": "pack", "grade": "confirmed", "basis": "document", "checked": "2027-01-01", "impact": 3},
        # Checked 2026-12-20, limit 90 days, judged on 2027-04-01: 11 + 31 + 28 + 31 + 1 = 102
        # days old > 90 -> stale -> open.
        {"id": "B", "kind": "office_fact", "grade": "confirmed", "basis": "official-page",
         "source": "https://example.org/fees",
         "checked": "2026-12-20", "limit_days": 90, "impact": 2},
        {"id": "C", "kind": "pack", "grade": "inferred", "impact": 2},
        {"id": "D", "kind": "pack", "grade": "open", "impact": 3},
        {"id": "E", "kind": "pack", "grade": "open", "impact": 3, "required": False},
    ]

    def test_level_and_ranking(self):
        # Required: A confirmed, B open (stale), C inferred, D open -> any open -> low.
        # Weight = (1 + 0 + 0.5 + 0) / 4 = 0.375.
        # Ranking: required first; D (impact 3) before B and C (impact 2); B (open) before C
        # (inferred); E (optional) last.
        import datetime
        conf, ranked = pack_confidence.assess(self.ITEMS, datetime.date(2027, 4, 1))
        self.assertEqual(conf["level"], "low")
        self.assertEqual(conf["weight_by_grade"], 0.375)
        self.assertEqual(conf["oldest_reading_days"], 102)
        self.assertEqual([g["id"] for g in ranked], ["D", "B", "C", "E"])
        self.assertEqual(conf["moves_most"], "D")
        self.assertIn("stale", ranked[1]["why"])

    def test_fresh_and_unsourced(self):
        import datetime
        # Same office fact judged on 2027-01-19 (30 days old, within 90) -> confirmed.
        fresh = [dict(self.ITEMS[1]), {"id": "C", "kind": "pack", "grade": "inferred"}]
        conf, _ = pack_confidence.assess(fresh, datetime.date(2027, 1, 19))
        self.assertEqual(conf["level"], "medium")
        # An office fact with no source is open by rule even if graded confirmed.
        conf, ranked = pack_confidence.assess([{"id": "F", "kind": "office_fact", "grade": "confirmed"}],
                                              datetime.date(2027, 1, 19))
        self.assertEqual((conf["level"], ranked[0]["id"]), ("low", "F"))
        # All confirmed and fresh -> high, nothing to ask for.
        conf, ranked = pack_confidence.assess([{"id": "A", "kind": "pack", "grade": "confirmed",
                                                 "basis": "document", "checked": "2027-01-01"}],
                                              datetime.date(2027, 1, 19))
        self.assertEqual((conf["level"], ranked), ("high", []))

    def test_cli_min_level_and_before(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "register.json")
            p.write_text(json.dumps(reg(self.ITEMS)), encoding="utf-8")
            code, first = run(pack_confidence, [str(p), "--as-of", "2027-04-01", "--min-level", "high"])
            self.assertEqual(code, 3)
            Path(d, "before.json").write_text(json.dumps(first), encoding="utf-8")
            # A paper arrives: D becomes confirmed. Gaps closed = [D]; level stays low (B stale).
            items = [dict(i) for i in self.ITEMS]
            items[3].update(grade="confirmed", basis="document", checked="2027-01-01")
            p.write_text(json.dumps(reg(items)), encoding="utf-8")
            code, after = run(pack_confidence, [str(p), "--as-of", "2027-04-01", "--before", str(Path(d, "before.json"))])
            self.assertEqual(code, 0)
            self.assertEqual(after["moved"]["gaps_closed"], ["D"])
            self.assertEqual(after["moved"]["level_after"], "low")

    def test_bad_grade(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "register.json")
            p.write_text(json.dumps(reg([{"id": "X", "grade": "maybe"}])), encoding="utf-8")
            self.assertEqual(run(pack_confidence, [str(p), "--as-of", "2027-01-01"])[0], 2)

    def test_future_checked_date_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "register.json")
            p.write_text(json.dumps(reg([{"id": "X", "kind": "office_fact", "grade": "confirmed",
                                          "source": "https://example.org", "checked": "2027-01-02"}])),
                         encoding="utf-8")
            self.assertEqual(run(pack_confidence, [str(p), "--as-of", "2027-01-01"])[0], 2)

    def test_user_stated_is_inferred(self):
        # Sources in order of trust: what the user states is inferred until a document shows it.
        import datetime
        day = datetime.date(2027, 1, 1)
        # A dated document item sits beside it, so the no-evidence cap does not apply.
        paper = {"id": "Z", "kind": "pack", "grade": "confirmed", "basis": "document", "checked": "2027-01-01"}
        stated = [paper, {"id": "R", "kind": "pack", "grade": "confirmed", "basis": "user-stated"}]
        conf, ranked = pack_confidence.assess(stated, day)
        self.assertEqual((conf["level"], ranked[0]["grade"]), ("medium", "inferred"))
        self.assertIn("user-stated", ranked[0]["why"])
        shown = [paper, {"id": "R", "kind": "pack", "grade": "confirmed", "basis": "document"}]
        self.assertEqual(pack_confidence.assess(shown, day)[0]["level"], "high")

    def test_priority_document_only_when_claimed(self):
        # A first filing (no priority claimed) can reach high; a follow-on cannot without it.
        import datetime
        day = datetime.date(2027, 1, 1)
        items = [{"id": "A", "kind": "pack", "grade": "confirmed", "basis": "document", "checked": "2027-01-01"},
                 {"id": "P", "kind": "pack", "grade": "open", "required_when": "priority_claimed"}]
        self.assertEqual(pack_confidence.assess(items, day, {"priority_claimed": False})[0]["level"], "high")
        self.assertEqual(pack_confidence.assess(items, day, {"priority_claimed": True})[0]["level"], "low")
        # A missing condition counts as required.
        self.assertEqual(pack_confidence.assess(items, day, {})[0]["level"], "low")

    def test_unclaimed_receipt_is_not_a_gap(self):
        # A dated paper plus an open required receipt for an office that is not claimed: the receipt is
        # neither scored nor asked for, so the level is high and the list empty (HEAD: low and empty).
        import datetime
        day = datetime.date(2027, 1, 1)
        paper = {"id": "A", "kind": "pack", "grade": "confirmed", "basis": "document", "checked": "2027-01-01"}
        rcpt = {"id": "uk-filing-receipt", "kind": "filing_receipt", "office": "uk", "grade": "open"}
        conf, ranked = pack_confidence.assess([paper, rcpt], day)
        self.assertEqual((conf["level"], ranked), ("high", []))
        # Claimed: low, and the receipt is the first ask.
        conf, ranked = pack_confidence.assess([paper, rcpt], day, None, ["filed:uk"])
        self.assertEqual((conf["level"], ranked[0]["id"]), ("low", "uk-filing-receipt"))
        # The other office's receipt stays out when only uk is claimed.
        other = dict(rcpt, id="sg-filing-receipt", office="sg")
        conf, ranked = pack_confidence.assess([paper, other], day, None, ["filed:uk"])
        self.assertEqual([g["id"] for g in ranked], ["uk-filing-receipt"])

    def test_help_text_promises_no_rise_from_one_ask(self):
        # Two open required items: settling the first leaves the level at low, so the help text
        # must not say that the first ask would raise it.
        import datetime
        day = datetime.date(2027, 1, 1)
        paper = {"id": "A", "kind": "pack", "grade": "confirmed", "basis": "document", "checked": "2027-01-01"}
        items = [paper, {"id": "B", "kind": "pack", "grade": "open"}, {"id": "C", "kind": "pack", "grade": "open"}]
        self.assertEqual(pack_confidence.assess(items, day)[0]["level"], "low")
        items[1] = dict(paper, id="B")
        self.assertEqual(pack_confidence.assess(items, day)[0]["level"], "low")
        self.assertNotIn("would raise it", " ".join(pack_confidence.__doc__.split()))

    def test_level_and_asks_agree(self):
        # Invariant over several fixtures: below the top level the list is non-empty and its first ask
        # is never a sign-in check; an empty list means the top level.
        import datetime
        day = datetime.date(2027, 1, 1)
        paper = {"id": "A", "kind": "pack", "grade": "confirmed", "basis": "document", "checked": "2027-01-01"}
        step = {"id": "S", "kind": "user_step", "grade": "confirmed", "basis": "live"}
        rcpt = {"id": "uk-r", "kind": "filing_receipt", "office": "uk", "grade": "open"}
        fixtures = [
            ([], None, []), ([paper], None, []), ([paper, rcpt], None, []), ([paper, rcpt], None, ["filed:uk"]),
            ([step], None, []), ([dict(step, checked="2027-01-01")], None, []),
            ([paper, {"id": "I", "kind": "pack", "grade": "inferred"}], None, []),
            ([paper, {"id": "P", "kind": "pack", "grade": "open", "required_when": "x"}], {"x": False}, []),
            ([{"id": "U", "kind": "pack", "grade": "open"}, step], None, []),
            ([dict(step, grade="open"), {"id": "B", "kind": "pack", "grade": "confirmed"}], None, []),
        ]
        for items, cond, claims in fixtures:
            conf, ranked = pack_confidence.assess(items, day, cond, claims)
            if conf["level"] != "high":
                self.assertTrue(ranked, (items, claims))
                self.assertNotEqual(ranked[0]["id"], "S", (items, claims))
            if not ranked:
                self.assertEqual(conf["level"], "high", (items, claims))
            # every open or inferred item ranks before every confirmed item that only lacks a basis
            real = [g for g in ranked if g["id"] != "first-dated-evidence"]
            seen_confirmed = False
            for g in real:
                self.assertFalse(seen_confirmed and g["grade"] != "confirmed", (items, claims))
                seen_confirmed = seen_confirmed or g["grade"] == "confirmed"
        # With dated evidence the open sign-in check also ranks before the confirmed item lacking a basis.
        conf, ranked = pack_confidence.assess([{"id": "B", "kind": "pack", "grade": "confirmed"},
                                               dict(step, grade="open"), paper], day)
        self.assertEqual([g["id"] for g in ranked], ["S", "B"])
        # A dated confirmed receipt of an office that is not claimed is not evidence: low, and the
        # first ask is a dated evidence item (HEAD: high and empty).
        done = {"id": "uk-d", "kind": "filing_receipt", "office": "uk", "grade": "confirmed",
                "basis": "document", "checked": "2027-01-01", "source": "x"}
        conf, ranked = pack_confidence.assess([done], day)
        self.assertEqual(conf["level"], "low")
        self.assertEqual(ranked[0]["id"], "first-dated-evidence")
        self.assertIn("in scope", conf["reason"])
        conf, ranked = pack_confidence.assess([], day)
        self.assertNotIn("in scope", conf["reason"])

    def test_signin_only_register_asks_for_evidence_first(self):
        # Only a confirmed sign-in check, live, no date: the first ask is a dated evidence item; the
        # sign-in date follows, worded as for the record only (HEAD asked only for the sign-in date).
        import datetime
        step = {"id": "S", "kind": "user_step", "grade": "confirmed", "basis": "live"}
        conf, ranked = pack_confidence.assess([step], datetime.date(2027, 1, 1))
        self.assertEqual(conf["level"], "low")
        self.assertEqual(ranked[0]["id"], "first-dated-evidence")
        self.assertEqual(ranked[1]["id"], "S")
        self.assertIn("for the record only", ranked[1]["why"])
        self.assertIn("will not lift the cap", ranked[1]["why"])
        # An open sign-in step does not outrank a gap that can supply evidence.
        items = [dict(step, grade="open"), {"id": "U", "kind": "pack", "grade": "open", "impact": 1}]
        conf, ranked = pack_confidence.assess(items, datetime.date(2027, 1, 1))
        self.assertEqual(ranked[0]["id"], "U")

    def test_help_defines_evidence_without_signin(self):
        doc = pack_confidence.__doc__
        self.assertIn("user_step", doc.split("a. No dated evidence")[1].split("b. A filing claim")[0])

    def test_shipped_register_template_parses(self):
        tmpl = ROOT / "skills" / "patent-filing" / "assets" / "register.json"
        code, res = run(pack_confidence, [str(tmpl), "--as-of", "2026-12-30"])
        self.assertEqual(code, 0)
        self.assertEqual(res["confidence"]["level"], "low")


if __name__ == "__main__":
    unittest.main()
