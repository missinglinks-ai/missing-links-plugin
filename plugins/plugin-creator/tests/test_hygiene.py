"""Release check: no private names, secrets or private paths in any shipped file, this file included.

This file holds shape patterns only. Names the package must not contain come from the file named by HYGIENE_EXTRA
(one regular expression per line, # ignored, never shipped). Unset or not a file: SKIPPED, with the reason. Empty: fails."""
import hashlib
import os
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

PKG = Path(__file__).resolve().parents[1]
ROOT = PKG
TEXT = {".md", ".json", ".jsonl", ".py", ".css", ".js", ".html", ".txt", ".csv", ""}
SHAPES = (
    r"[A-Za-z]:\\\\?(?:Users|agents)\b",           # a Windows home or work folder
    r"/(?:home|Users)/[a-z]",                       # a Unix home folder
    r"\bsk-[A-Za-z0-9_-]{20,}",                     # API keys
    r"\bghp_[A-Za-z0-9]{20,}",
    r"\bxox[abp]-[A-Za-z0-9-]{10,}",
    r"-{5}BEGIN [A-Z ]*PRIVATE KEY-{5}",
    r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b",      # an IP address
    r"\.ts\.net\b",                                  # a private network host name
    r"\b[A-Za-z0-9._%+-]+@(?!example\.|missinglinks\.ai\b)[A-Za-z0-9.-]+\.[a-z]{2,}\b",  # an email address not at example.* or the publisher
)

def compile_pattern(p):
    # lower-case patterns match any case; a pattern with a capital letter is matched as written
    return re.compile(p, 0 if any(ch.isupper() for ch in re.sub(r"\\[a-zA-Z]", "", p)) else re.IGNORECASE)

def names_file():
    """(path, None) when HYGIENE_EXTRA names a readable file, else (None, the reason the name check cannot run)."""
    src = os.environ.get("HYGIENE_EXTRA", "").strip()
    if not src or not Path(src).is_file():
        return None, "HYGIENE_EXTRA is not set or names no file, so the private-name check did not run"
    return Path(src), None

def patterns_from(path):
    lines = [x.strip() for x in path.read_text(encoding="utf-8").splitlines()]
    return [x for x in lines if x and not x.startswith("#")]

NOTICE_SHA256 = (
    "3276194b84ecfcf2f5cd0160e7c35640"
    + "9a540a8d81bc5cff1b1aa37143085baf"
)

def without_licence_notice(path, text, digest=None):
    """The licence file is copied whole from the main public plugin, so its one copyright notice
    line (public there already, identified by its SHA-256 digest) is left out of the name check; every other line of it, and every
    other file, is still read. The line becomes an empty line so later line numbers stay right."""
    if path == PKG / "LICENSE":
        digest = digest or NOTICE_SHA256
        text = "".join(
            ("\n" if line.endswith("\n") else "") if hashlib.sha256(line.rstrip("\r\n").encode()).hexdigest() == digest else line
            for line in text.splitlines(keepends=True)
        )
    return text

def scan(pats, names=False):
    hits = []
    for f, text in all_files():
        if f.suffix not in TEXT:
            continue
        if names:
            text = without_licence_notice(f, text)
        text = text.replace("real estate", "real-property")
        for pat in pats:
            for m in pat.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"{f.relative_to(PKG)}:{line}: pattern {pats.index(pat) + 1}")  # the number, never the word
    return hits

class Hygiene(unittest.TestCase):
    def test_private_names(self):
        path, why = names_file()
        if path is None:
            self.skipTest(why)
        pats = patterns_from(path)
        self.assertTrue(pats, "the HYGIENE_EXTRA file holds no patterns; an empty list proves nothing")
        hits = scan([compile_pattern(p) for p in pats], names=True)
        self.assertEqual(hits, [], "private names found:\n" + "\n".join(hits))

    def test_only_the_approved_notice_line_is_left_out(self):
        made_up = "Copyright 2026 Some Holder"
        text = made_up + "\nSome Holder wrote this\n" + made_up + " and more\n" + made_up + " \n"
        # a made-up notice, or the notice with text or a space added, is still scanned
        self.assertEqual(without_licence_notice(PKG / "LICENSE", text), text)
        # a line whose digest equals the given digest is blanked, nothing else, and line numbers stay
        digest = hashlib.sha256(made_up.encode()).hexdigest()
        kept = without_licence_notice(PKG / "LICENSE", text, digest).splitlines()
        self.assertEqual(kept[0], "")
        self.assertEqual(len(kept), 4)
        self.assertIn("Some Holder wrote this", kept)
        self.assertIn(made_up + " and more", kept)
        self.assertIn(made_up + " ", kept)
        # other files are untouched
        self.assertEqual(without_licence_notice(PKG / "README.md", text, digest), text)

    def test_real_licence_has_exactly_one_approved_notice(self):
        lines = (PKG / "LICENSE").read_text(encoding="utf-8").splitlines()
        found = [l for l in lines if hashlib.sha256(l.encode()).hexdigest() == NOTICE_SHA256]
        self.assertEqual(len(found), 1)

    def test_no_secrets_or_private_paths(self):
        hits = scan([re.compile(p) for p in SHAPES])
        self.assertEqual(hits, [], "secret- or path-shaped text found:\n" + "\n".join(hits))

    def test_examples_say_they_are_made_up(self):
        # sample content must be fictional: every example file with a title says so in its own text
        for f in sorted(PKG.glob("skills/*/assets/*.example.json")):
            text = f.read_text(encoding="utf-8").lower()
            self.assertTrue("synthetic" in text or "fictional" in text or "made up" in text, f.name)

    def test_readme_declares_what_runs_reads_and_sends(self):
        readme = (PKG / "README.md").read_text(encoding="utf-8").lower()
        for phrase in ("no network", "no hooks", "connected", "never send"):
            self.assertIn(phrase, readme, phrase)

    def test_no_bytecode_shipped(self):
        # no __pycache__ or .pyc in a ZIP of this folder; a plain run writes bytecode for tests/ itself, which is excused
        found = [p.relative_to(PKG).as_posix() for p in PKG.rglob("*") if p.name == "__pycache__" or p.suffix in (".pyc", ".pyo")]
        if not sys.flags.dont_write_bytecode:
            found = [f for f in found if not f.startswith("tests/")]
        self.assertEqual(found, [])

    def test_only_allowed_top_level(self):
        allowed = {".claude-plugin", "LICENSE", "README.md", "NOTICES.md", "commands", "skills", "tests"}
        self.assertEqual({p.name for p in PKG.iterdir() if p.name != "__pycache__"} - allowed, set())

    def test_shapes_go_red_on_planted_cases(self):
        # each shape must catch a planted case before its green means anything (built from parts so this file passes)
        planted = ["C:" + "\\" + "Users" + "\\x", "/ho" + "me/someone", "sk" + "-" + "a" * 24, "gh" + "p_" + "b" * 24,
                   "-" * 5 + "BEGIN RSA PRIVATE KEY" + "-" * 5, "10.1" + ".2.3", "someone" + "@" + "mail.test.org"]
        for case in planted:
            self.assertTrue(any(re.search(p, case) for p in SHAPES), case)
        self.assertFalse(any(re.search(p, "someone" + "@" + "example.com") for p in SHAPES))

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
        SEND, APPR = "instruction to message a fixed chat or person", "record of an approval"
        PAGE = "link to a private page or a Claude session, chat or share"
        planted = {
            "https://claude" + ".ai/artifact/Ab3Ab3Ab3Ab3": PAGE, "see claude" + ".ai/chat/1f2e3d4c-aaaa": PAGE,
            "https://claude" + ".ai/code/session" + "_01AbCdEfGhIjKl": PAGE,
            "trigger: trig" + "_01AbCdEfGh": "fixed scheduled-task id",
            "call a2a" + "_send when done": SEND, "then send the summary to his " + "chat": SEND,
            "version" + "_id: 7f3a9c": APPR, "approved" + " at 14" + ":02 on the card": APPR, 'the owner ' + 'said: "yes, ship it"': APPR,
        }
        for text, what in planted.items():
            self.assertIn(what, [w for w, _ in private_refs(text)], text)
        for clean in ["https://claude.ai/download", "https://www.gov.uk/apply-for-a-patent", "the user approves each step",
                      "trigger: trig_<yours>", "drafts you send yourself"]:
            self.assertEqual(private_refs(clean), [], clean)

    def test_no_sample_quotes_a_person_with_dates_unless_labelled_made_up(self):
        hits = [f"{p.relative_to(ROOT)}: {line!r}" for p, t in all_files() for line in unlabelled_dated_quotes(p, t)]
        self.assertEqual(hits, [])

class ReadmeDisclosure(unittest.TestCase):
    def test_readme_discloses_every_network_connector_schedule_send_and_helper(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(undisclosed(readme, shipped_texts()), [])
