"""Release check: the package shape, and no private details in any shipped file.

This file holds shape patterns only (an email address, a drive path, a private host name or
address, a long run of digits such as an account number). Names are never written here: the
publisher keeps them in one or more files outside the package and names those files in the
environment variable HYGIENE_EXTRA (separated by the system path separator), one regular
expression per line, matched without case unless it says (?-i:...). Without it, the name check is skipped and says so.
"""
import hashlib
import os
import re
import sys
import unittest

sys.dont_write_bytecode = True
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_TOP = {".claude-plugin", "LICENSE", "README.md", "NOTICES.md", "commands", "skills", "tests"}
TEXT = {".md", ".json", ".csv", ".py", ".txt", ".html", ""}
SHAPES = {
    "email address": r"[\w.+-]+@[\w-]+\.[a-z]{2,}",
    "drive path": r"(?<![\w/])[A-Za-z]:[\\/]",
    "home folder": r"(/home/|/Users/)[\w.-]+",
    "private host": r"\b[\w-]+\.(local|lan|internal|ts\.net)\b",
    "network address": r"\b(10|127|172|192)\.\d{1,3}\.\d{1,3}\.\d{1,3}\b",
    "long digit run": r"(?<![\d.])\d{9,}(?![\d.])",
}


def files():
    for path in ROOT.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix.lower() in TEXT \
                and path.name != "test_hygiene.py":
            yield path, path.read_text(encoding="utf-8", errors="replace")


NOTICE_SHA256 = (
    "3276194b84ecfcf2f5cd0160e7c35640"
    + "9a540a8d81bc5cff1b1aa37143085baf"
)


def name_text(path, text, digest=None):
    """The text the name check reads. The licence file is copied whole from the main public
    plugin, so its one copyright notice line (public there already, identified by its SHA-256 digest) is left out; every other
    line of it, and every other file, is still read."""
    if path == ROOT / "LICENSE":
        digest = digest or NOTICE_SHA256
        text = "".join(
            line for line in text.splitlines(keepends=True)
            if hashlib.sha256(line.strip().encode()).hexdigest() != digest
        )
    return re.sub(r"real estate", "", text, flags=re.I)


def extra_patterns():
    pats = []
    for name in filter(None, os.environ.get("HYGIENE_EXTRA", "").split(os.pathsep)):
        for line in Path(name).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                pats.append(re.compile(line, re.I))  # a line may opt out with (?-i:...)
    return pats


class Hygiene(unittest.TestCase):
    def test_top_level_shape(self):
        extra = {p.name for p in ROOT.iterdir() if p.name not in ALLOWED_TOP}
        self.assertEqual(extra, set())

    def test_no_pycache(self):
        self.assertEqual([str(p) for p in ROOT.rglob("__pycache__")], [])

    def test_no_private_shapes(self):
        hits = []
        for path, text in files():
            for what, pat in SHAPES.items():
                for m in re.finditer(pat, text):
                    hits.append(f"{path.relative_to(ROOT)}: {what} {m.group(0)!r}")
        self.assertEqual(hits, [])

    def test_no_listed_names(self):
        pats = extra_patterns()
        if not pats:
            self.skipTest("HYGIENE_EXTRA is not set: the name list lives outside the package")
        hits = []
        for path, text in files():
            text = name_text(path, text)
            for pat in pats:
                hits += [f"{path.relative_to(ROOT)}: {m.group(0)!r}" for m in pat.finditer(text)]
        self.assertEqual(hits, [])

    def test_only_the_approved_notice_line_is_left_out(self):
        made_up = "Copyright 2026 Some Holder"
        text = made_up + "\nSome Holder wrote this\n" + made_up + " and more\n"
        # a made-up notice, or the notice with text appended, is still scanned
        self.assertEqual(name_text(ROOT / "LICENSE", text), text)
        # a line whose digest equals the given digest is left out, nothing else
        digest = hashlib.sha256(made_up.encode()).hexdigest()
        kept = name_text(ROOT / "LICENSE", text, digest).splitlines()
        self.assertNotIn(made_up, kept)
        self.assertIn("Some Holder wrote this", kept)
        self.assertIn(made_up + " and more", kept)
        # other files are untouched
        self.assertEqual(name_text(ROOT / "README.md", text, digest), text)

    def test_real_licence_has_exactly_one_approved_notice(self):
        lines = (ROOT / "LICENSE").read_text(encoding="utf-8").splitlines()
        found = [l for l in lines if hashlib.sha256(l.strip().encode()).hexdigest() == NOTICE_SHA256]
        self.assertEqual(len(found), 1)


# ---------------------------------------------------------------------------------------------
# Release-gate classes learned from a public clean-up review of an earlier plugin. Every file in
# the package is read (this one included), not just the lines a change added. Each pattern is
# written so this file does not match itself ([.] and [_] classes); the planted cases below are
# joined from parts for the same reason.
PRIVATE_REFS = {
    "link to a private page or a Claude session, chat or share":
        r"\bclaude[.]ai/(?:artifacts?|public/artifacts|chat|share|project|code)s?/|/code/session[_]|\bsession[_][0-9A-Za-z]{10,}",
    "fixed scheduled-task id": r"\btrig[_][0-9A-Za-z]{6,}",
    "instruction to message a fixed chat or person":
        r"\b(?:a2a[_]send|whatsapp[_]send\w*|teams[_]send\w*|outlook[_]send\w*|send[_]email|send[_]message)\b"
        r"|\b(?:send|message|text|ping|post|forward|notify|tell)\b[^.\n]{0,30}\b(?:to|in|on)\s+"
        r"(?:his|her|the owner'?s?|the boss'?s?)\s+(?:chat|phone|number|inbox|whatsapp|teams|channel|thread)\b",
    "record of an approval":
        r"\b(?:version[ _-]id|approval[ _-](?:id|record|card)|approved[ ]by|signed[ ]off[ ]by)\b"
        r"|\b(?:approved|tapped|ruled|ruling|signed off|go-ahead)\b[^\n]{0,40}?"
        r"(?:\b\d{1,2}:\d{2}\b|\b(?:19|20)\d{2}-\d{2}-\d{2}\b|\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b)"
        r"|\b(?:he|she|the owner|the founder|the user)\s+(?:said|wrote|typed|replied|tapped)\s*[:,]?\s*[\"\u201c'](?:yes|go|ok|approved|do it|ship it|send it)\b",
}
# Sample content that quotes a person with a date or time: a chat-export line, or a quotation next
# to a time or date. It may ship only in a file or folder labelled as made up.
DATED_QUOTE = (r"^\[?\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4},? \d{1,2}:\d{2}"
               r"|\b\d{1,2}:\d{2}\b[^\n]{0,40}[\"\u201c]\w|[\"\u201d]\s*[(,-]?\s*(?:on\s+)?\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)")
MADE_UP = r"made[ -]up|fictional|invented|not a real|imaginary"
# What the plugin can do that a README must say: (where it shows up in the package, what the README must say).
# Only plain, positive sentences count on either side: "never sends anything" neither needs nor gives a disclosure.
CAPABILITIES = {
    "network or web access": (r"\b(?:urllib[.]request|urlopen|requests[.](?:get|post)|http[.]client|socket[.]socket|WebFetch|"
                              r"WebSearch|web search|search the web|searches the web|re-?reads? the (?:office |source )?page|"
                              r"fetch(?:es)? the (?:page|url|source))\b",
                              r"\b(?:web|internet|network|online)\b"),
    "connector use": (r"\bconnectors?\b|\bmcp__", r"\bconnect"),
    "a schedule": (r"\bscheduled? (?:a |the )?(?:tasks?|re-?runs?|checks?|jobs?)\b|\bcron\b|\brecurring (?:task|run|check)"
                   r"|\bre-?run (?:it |the \w+ )?(?:weekly|monthly|daily|every|each)\b",
                   r"\bschedul\w+|\brecurring\b"),
    "a send": (r"\b(?:smtplib|send[_]email|send[_]message)\b|\bClaude (?:sends|will send|can send)\b", r"\bsend"),
    "helper agents": (r"\b(?:sub-?agents?|helper agents?|Agent tool|Task tool)\b", r"\b(?:helper agents?|sub-?agents?)\b"),
}
NEGATED = r"\b(?:no|not|never|nothing|none|without|neither|nor)\b"


def all_files():
    """Every file in the package, this test file included; bytecode folders are their own failure."""
    for path in sorted(ROOT.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            yield path, path.read_text(encoding="utf-8", errors="replace")


def private_refs(text):
    return [(what, m.group(0)) for what, pat in PRIVATE_REFS.items() for m in re.finditer(pat, text, re.I)]


def labelled_made_up(path, text):
    if re.search(MADE_UP, text, re.I):
        return True
    for folder in path.parents:
        if folder == ROOT.parent:
            break
        for mark in ("MADE-UP.md", "README.md"):
            p = folder / mark
            if p.is_file() and p != path and re.search(MADE_UP, p.read_text(encoding="utf-8", errors="replace"), re.I):
                if folder != ROOT or mark == "MADE-UP.md":
                    return True
    return False


def unlabelled_dated_quotes(path, text):
    if labelled_made_up(path, text):
        return []
    return [line.strip()[:80] for line in text.splitlines() if re.search(DATED_QUOTE, line)]


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+|\n\s*[-*\d.]+\s+|\n\n", text) if s.strip()]


def positive(text, pat):
    return [s.strip()[:100] for s in sentences(text) if re.search(pat, s, re.I) and not re.search(NEGATED, s, re.I)]


def undisclosed(readme, package_texts):
    """Capabilities some shipped file states plainly that the README never states plainly."""
    gaps = []
    for what, (signal, needle) in CAPABILITIES.items():
        where = [rel for rel, text in package_texts if positive(text, signal)]
        if where and not positive(readme, needle):
            gaps.append(f"{what} (seen in {where[0]})")
    return gaps


def shipped_texts():
    """Text of the files a user receives that can make Claude act: skills and scripts, not the tests or README."""
    return [(p.relative_to(ROOT).as_posix(), t) for p, t in all_files()
            if p.parts[len(ROOT.parts)] not in ("tests",) and p.name != "README.md"]


class PrivateReferences(unittest.TestCase):
    def test_no_private_links_ids_sends_or_approvals_in_any_file(self):
        hits = [f"{p.relative_to(ROOT)}: {what}: {found!r}" for p, t in all_files() for what, found in private_refs(t)]
        self.assertEqual(hits, [])

    def test_private_reference_patterns_catch_planted_cases(self):
        planted = {
            "https://claude" + ".ai/artifact/Ab3Ab3Ab3Ab3": "link to a private page or a Claude session, chat or share",
            "see claude" + ".ai/chat/1f2e3d4c-aaaa": "link to a private page or a Claude session, chat or share",
            "claude" + ".ai/share/0a1b2c3d": "link to a private page or a Claude session, chat or share",
            "https://claude" + ".ai/code/session" + "_01AbCdEfGhIjKl": "link to a private page or a Claude session, chat or share",
            "trigger: trig" + "_01AbCdEfGh": "fixed scheduled-task id",
            "call a2a" + "_send when done": "instruction to message a fixed chat or person",
            "then send the summary to his " + "chat": "instruction to message a fixed chat or person",
            "version" + "_id: 7f3a9c": "record of an approval",
            "approved" + " at 14" + ":02 on the card": "record of an approval",
            'the owner ' + 'said: "yes, ship it"': "record of an approval",
        }
        for text, what in planted.items():
            self.assertIn(what, [w for w, _ in private_refs(text)], text)
        for clean in ["https://claude.ai/download", "https://www.gov.uk/apply-for-a-patent", "the user approves each step",
                      "trigger: trig_<yours>", "drafts you send yourself"]:
            self.assertEqual(private_refs(clean), [], clean)

    def test_no_sample_quotes_a_person_with_dates_unless_labelled_made_up(self):
        hits = [f"{p.relative_to(ROOT)}: {line!r}" for p, t in all_files() for line in unlabelled_dated_quotes(p, t)]
        self.assertEqual(hits, [])

    def test_dated_quote_check_catches_a_planted_sample(self):
        sample = ROOT / "skills" / "planted" / "assets" / "chat.example.txt"
        text = "[3/2/26, 10:15:02] " + 'Ana: "I paid the deposit"\n'
        self.assertNotEqual(unlabelled_dated_quotes(sample, text), [])
        self.assertEqual(unlabelled_dated_quotes(sample, "A made-up example.\n" + text), [])


class ReadmeDisclosure(unittest.TestCase):
    def test_readme_discloses_every_network_connector_schedule_send_and_helper(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(undisclosed(readme, shipped_texts()), [])

    def test_disclosure_check_catches_planted_gaps(self):
        pkg = [("skills/x/SKILL.md", "Offer to schedule a re-run every month. Use web search for the rule."),
               ("skills/x/scripts/x.py", "from urllib.request import urlopen")]
        gaps = undisclosed("Nothing here. No scheduled tasks and no network.", pkg)
        self.assertTrue(any(g.startswith("a schedule") for g in gaps), gaps)
        self.assertTrue(any(g.startswith("network") for g in gaps), gaps)
        ok = "It can schedule a monthly re-run if you ask. Claude may search the web for public rules."
        self.assertEqual(undisclosed(ok, pkg), [])


if __name__ == "__main__":
    unittest.main()
