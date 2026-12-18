#!/usr/bin/env python3
"""The report-word check script.

  python3 plugins/missing-links/tests/test_check_report.py
Run from the repository root. The words to check go to the script on standard
input, so no unchecked words sit in a file. The fixtures hold placeholder names,
example.net addresses and a made-up password; the secret-shaped strings are built
at run time, so no such string sits in this file.
Every case is one row of CASES or RAW_CASES: the words, the flags, the exit the
checker owes (0 pass, with the record check run; 1 refused, with the kind that
matched; 2 no report, an unreadable input or a usage fault; 3 needs a look, the
words may be written only after the person has read them in full and said yes) and
the finding line it must print. A row's last field holds what the output must never
echo back. The variant rows are built from tables: every known-refused case through
one spelling of the same trick, and every character that draws nothing alone and
repeated, so the class each fix closes is proved for every spelling at once. No
test may print a path or a file name from a script, so each
read-failure case also asserts the path is absent.
"""
import collections, contextlib, importlib.util, io, os, shutil, subprocess, sys, \
    tempfile, time, unicodedata, unittest, unittest.mock
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
ROOT = PLUGIN.parent.parent
SCRIPT = PLUGIN / "skills" / "missing-links" / "scripts" / "check_report.py"
DIR_CODE_MD = ROOT / "directory/missing-links/skills/missing-links/references/check-report.md"

CLEAN = "It still breaks when I tap Send after the morning check. Missing Links and Claude Code both show it."
PASSWORD = "hun" + "ter2"  # a made-up password, built at run time
LABELLED = "It still fails. My password is " + PASSWORD + " for that account."
GHP = "ghp_" + "1" * 12  # a made-up key-shaped run, built at run time
KEY_BLOCK = "-" * 5 + "BEGIN PRIVATE KEY" + "-" * 5
PUNCT = "!" + "@#$"  # a made-up password of only punctuation, built at run time
PUNCT_LABELLED = "My password is " + PUNCT + " for that account."
MIXED = "p." + "ss"  # a made-up password of letters and punctuation, built at run time
MIXED_LABELLED = "My password is " + MIXED + " for that account."
BANGS = "!" * 4  # a made-up punctuation value on the line below a label
NEXT_LINE = "hunter" + "22"  # a made-up password on the line below a label
PLAIN_KEY = "gate" + "keeper2"  # a made-up value below the plain "Key" label
MARKER = "zqx" + "-planted-" + "value"  # a planted marker, built at run time
HEX_RUN = "f" * 32
NAMED = "I asked John Smith at the shop and he said to retry."
THREE_WORD_NAMED = "I asked Mary Ann Lee at the shop and she said to retry."
ACCENTED = "I asked José Álvarez at the shop and he said to retry."
NFD_NAME = unicodedata.normalize("NFD", ACCENTED)
EMAIL = "Write to help@example.net about it, they fixed it for us."
RECORD = "the quote limit rule is set to ten thousand for the owner account"
RECORD_WORDS = "Still broken: " + RECORD + ", nothing changed."
# A domain whose acute stays decomposed after NFC: the mark comes off before the
# address check runs, so the token is an address.
MARK_DOMAIN = "á@b\u0301.c"
# Letters of scripts without letter case: a name the checker cannot read.
UNREADABLE = "田中さんが言った"
USAGE_LINE = "usage: python3 check_report.py"

Row = collections.namedtuple("Row", "words flags code finding hidden", defaults=((),))

# The variant table. The known-refused cases the gate has worked on, each through
# one spelling of the same trick, still exit 1 with the same kind: the class each
# fix closes, not the one spelling the gate tried. The transformations name their
# class: a space of another kind, or a line separator (one space and one line break
# after NFKC), decomposed accents (marks off after NFKD), an invisible joiner inside
# a word (format characters off), fullwidth letters (NFKC), and a lowercase part
# after a hyphen (the first letter alone decides).
REFUSED = (
    ("Jane Doe called.", "names of other people: line 1", ()),
    ("Anne-Marie O'Neil", "names of other people: line 1", ()),
    ("Password: " + PASSWORD, "passwords or keys: line 1", (PASSWORD,)),
    ("Password:\n" + PASSWORD, "passwords or keys: line 1", (PASSWORD,)),
    ("help@example.net", "names of other people: line 1", ()),
)


def _spaced(text, space):
    """Every space in the report becomes a space of another kind."""
    return text.replace(" ", space)


def _nfd(text):
    """The report in NFD: the marks come off before the name check runs."""
    return unicodedata.normalize("NFD", text)


def _joined(text, joiner):
    """The joiner goes after the first letter of every word, so it sits inside it."""
    return "\n".join(" ".join(w and w[0] + joiner + w[1:] for w in line.split(" "))
                     for line in text.split("\n"))


def _fullwidth(text):
    """Every ASCII letter in its fullwidth form (U+FF21 and following)."""
    return "".join(chr(ord(c) + 0xFEE0) if c.isascii() and c.isalpha() else c
                   for c in text)


def _hyphen_lower(text):
    """The part after each hyphen lowercased: the first letter alone decides."""
    return "-".join(w and (w[0].lower() + w[1:] if i else w)
                    for i, w in enumerate(text.split("-")))


TRANSFORMS = (
    tuple(lambda t, sp=sp: _spaced(t, sp)
          for sp in ("\u00a0", "\u2007", "\u202f", "\u3000"))
    + (_nfd,)
    + tuple(lambda t, j=j: _joined(t, j)
            for j in ("\u200b", "\u2060", "\ufeff"))
    + (_fullwidth, _hyphen_lower))

# The characters that are letters or symbols yet draw nothing, the gate's list with
# each range held whole. Alone and repeated, a report made only of them is no report.
BLANKS = ("\u2800\u3164\u115f\u1160\uffa0\u180e\u034f\u17b4\u17b5\ufeff\U0001d159"
          + "".join(chr(c) for c in range(0x2060, 0x2070))
          + "".join(chr(c) for c in range(0x1d173, 0x1d17b))
          + "".join(chr(c) for c in range(0xe0000, 0xe0080)))

# The words, the flags ("@rec" runs the record check on the fixture file; a row that
# names no record choice declines it), the exit owed and the finding line. A refusal
# (1) and a needs-a-look (3) print their finding as a line of its own, so the row's
# finding must be that whole line: a refusal holds the kind and the line number and
# nothing else, and nothing the caller passed is ever echoed back.
CASES = (
    # Passes (0): reachable only with the record check run.
    Row(CLEAN, ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("The keyboard shortcut works now.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("The turnkey setup page loads.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("My passport page is back.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("The monkey-patch on the board page works.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("g" * 19 + "1" + "g" * 19, ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("We went skateboarding after the fix.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("The skyscrapers-and-bridges page loads now.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("Our ghostwriters-in-residence page is back.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("I Sent It Twice Today. Nothing Worked. Same Problem, Still Broken.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("It broke on 2026-12-15 at 07:24 and again 20261215.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("I cannot sign in: the sign-in screen would not open today.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("Will asked for the new release yesterday and it still broke.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("Token:abc\nStill broken after the retry.", ("@rec",), 0, "REPORT-CHECK PASS"),  # a value of three characters
    Row("password was ok", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("password: ok", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("I can’t sign in: it broke again.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("Didn’t work after the sign-in screen.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("Still broken after the check.\nPassword:", ("@rec",), 0, "REPORT-CHECK PASS"),  # no line below the label
    Row("Ann Lee helped us.", ("--own", "ann lee", "@rec"), 0, "REPORT-CHECK PASS"),
    Row(NAMED, ("--own", "John Smith", "@rec"), 0, "REPORT-CHECK PASS"),
    Row(THREE_WORD_NAMED, ("--own", "Mary Ann Lee", "@rec"), 0, "REPORT-CHECK PASS"),
    Row("x @ y", ("@rec",), 0, "REPORT-CHECK PASS"),  # the spaces keep it three tokens, no address
    # Needs a look (3): the word checks found nothing, but something was not
    # checked, so the words may be written only after the person has read them in
    # full and said yes.
    Row(CLEAN, (), 3, "the record check did not run",
        ("none of the three kinds", "REPORT-CHECK PASS")),
    Row(RECORD_WORDS, (), 3, "the record check did not run"),
    Row(UNREADABLE, ("@rec",), 3, "the words hold letters the checker cannot read for names"),
    # No report (2): standard input holds nothing that shows, so PASS is never printed.
    Row("", (), 2, "no report on standard input", ("PASS",)),
    Row(" \n \n", (), 2, "no report on standard input", ("PASS",)),
    Row("\u200b\n", (), 2, "no report on standard input", ("PASS",)),
    Row("\uFE0F\n", (), 2, "no report on standard input", ("PASS",)),
    Row("\x00", (), 2, "no report on standard input", ("PASS",)),
    Row("\x00\u200b\uFE0F \t", (), 2, "no report on standard input", ("PASS",)),
    # Labelled secrets and key shapes (1). The value runs to the end of its line,
    # spaces included, or sits whole on the next non-empty line below the label.
    Row(LABELLED, (), 1, "passwords or keys: line 1", (PASSWORD,)),
    Row("api_key = " + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("access_token: " + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("client_secret: " + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("accessToken = " + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("passwd: " + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    *(Row(label + ending + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1") for label in ("pwd", "credential", "credentials", "clientSecret", "api-key", "access.token", "client secret") for ending in (" is ", " was=", ":\n")),
    *(Row(word + " page works.", ("@rec",), 0, "REPORT-CHECK PASS") for word in ("secretary", "tokenizer", "passwordless", "accessTokens", "apwd", "acredential")),
    # A part also starts between two capitals when the second opens a capitalised
    # part, and never inside an upper-case run or a longer lower-case word.
    Row("the page shows DBPassword: " + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows HTTPToken = " + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows SSHKey: " + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows MYSecret: " + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page for USBKeyboard works now.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("the page for HTTPTokens loads again.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("the board page in MONKEY mode works.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("the page about APIs is back.", ("@rec",), 0, "REPORT-CHECK PASS"),
    # A label word owns its whole identifier; the value comes after it.
    Row("the page shows tokenId:\n" + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows secret_key =\n" + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows tokenId: " + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows secret_key:" + "ab" + "cd", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows token_id=" + "ab" + "cd", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows secret_key:" + "ab" + "c", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("the page shows tokenId: " + "ab" + "c", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("i typed my password.\nthen the page failed to load.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("the password-reset page works now", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows password: key\n" + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),  # a short value that is a label ending its line
    # Four or more letters or digits joined after the label word are a value of
    # their own, even on the last line; a trailing "-" or "_" is the label's.
    Row("the page shows password_" + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows password." + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows password" + "Abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows secret_key-\n" + "abcd" + "efgh", ("@rec",), 1, "passwords or keys: line 1"),
    # A value glued to the tail, with no space or separator between them, counts
    # with it; one sentence mark alone ends the sentence.
    Row("the page shows password_" + "Ab1" + "!@#", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows pwd_" + "ab" + "!12", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows token-" + "ab" + "#1", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows secret." + "x" + "!yz", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows password_" + "ab" + "!!", ("@rec",), 1, "passwords or keys: line 1"),
    Row("the page shows password_" + "ab" + "!", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("we changed the secret_key.", ("@rec",), 0, "REPORT-CHECK PASS"),
    Row("g" * 19 + "1" + "g" * 19 + "/", ("@rec",), 1, "passwords or keys: line 1"),
    Row("g" * 19 + "1" + "g" * 19 + "/ and more", ("@rec",), 1, "passwords or keys: line 1"),
    Row("/" + "g" * 19 + "1" + "g" * 19, ("@rec",), 1, "passwords or keys: line 1"),
    Row("g" * 19 + "1" + "g" * 19 + "+", ("@rec",), 1, "passwords or keys: line 1"),
    Row("g" * 19 + "1" + "g" * 19 + "+ and more", ("@rec",), 1, "passwords or keys: line 1"),
    Row("+" + "g" * 19 + "1" + "g" * 19, ("@rec",), 1, "passwords or keys: line 1"),
    Row("g" * 19 + "1" + "g" * 19 + "-", ("@rec",), 1, "passwords or keys: line 1"),
    Row("g" * 19 + "1" + "g" * 19 + "- and more", ("@rec",), 1, "passwords or keys: line 1"),
    Row("-" + "g" * 19 + "1" + "g" * 19, ("@rec",), 1, "passwords or keys: line 1"),
    Row("sk-" + "g" * 20, ("@rec",), 1, "passwords or keys: line 1"),
    Row("ghp" + "g" * 10 + "1" + "g" * 6, ("@rec",), 1, "passwords or keys: line 1"),
    Row("it shows " + GHP + " in the log", (), 1, "passwords or keys: line 1", (GHP,)),
    # Family fixtures use the requested tail lengths; xoxb shares sk's mixed tail.
    *(Row("it shows " + key + " in the log", (), 1, "passwords or keys: line 1", (key,))
      for key in ("sk-" + "aB12" * 5, "sk_live_" + "aB12" * 6,
                  "rk_live_" + "aB12" * 6, "ghp_" + "aB12" * 9,
                  "xoxb-" + "aB12" * 5, "AKIA" + "AB12" * 4,
                  "AIza" + "aB123" * 7)),
    Row("the log holds " + KEY_BLOCK, (), 1, "passwords or keys: line 1", (KEY_BLOCK,)),
    Row("The password is missing.", (), 1, "passwords or keys: line 1"),  # any value counts, plain word or not
    Row("The token is expired.", (), 1, "passwords or keys: line 1"),
    Row("password wasp", (), 1, "passwords or keys: line 1", ("wasp",)),  # "was" in "wasp" is not the verb
    Row("password: my cat sleeps", (), 1, "passwords or keys: line 1", ("my cat sleeps",)),
    Row(PUNCT_LABELLED, (), 1, "passwords or keys: line 1", (PUNCT,)),
    Row(MIXED_LABELLED, (), 1, "passwords or keys: line 1", (MIXED,)),
    Row("Password:\n" + BANGS + "\n", (), 1, "passwords or keys: line 1", (BANGS,)),
    Row("Password:\n\n" + NEXT_LINE + "\n", (), 1, "passwords or keys: line 1", (NEXT_LINE,)),
    Row("It still fails.\nKey:\n" + PLAIN_KEY + "\n", (), 1, "passwords or keys: line 2", (PLAIN_KEY,)),
    Row("It still fails.\rPassword:\r" + PASSWORD + "\r", (), 1, "passwords or keys: line 2", (PASSWORD,)),  # a lone CR
    Row("Password:\n" + MARKER, (), 1, "passwords or keys: line 1"),
    Row("My password is " + MARKER + ".", (), 1, "passwords or keys: line 1", (MARKER, "after the word")),
    Row("the log holds " + HEX_RUN, (), 1, "passwords or keys: line 1"),
    Row(UNREADABLE + " password " + PASSWORD, ("@rec",), 1, "passwords or keys: line 1"),
    # Names of other people (1): a capitalised run of two or more words, a word of
    # which is neither of this system, nor of plain speech, nor of the person's own.
    Row(ACCENTED, (), 1, "names of other people: line 1", ("Álvarez",)),
    Row(NFD_NAME, (), 1, "names of other people: line 1", ("Álvarez",)),  # one form after NFC
    Row(NAMED, (), 1, "names of other people: line 1", ("John Smith",)),
    Row("Will Chen said to retry.", (), 1, "names of other people: line 1", ("Will Chen",)),  # "Will" clears nothing
    Row("Ann Lee helped us.", (), 1, "names of other people: line 1", ("Ann Lee",)),
    Row(THREE_WORD_NAMED, (), 1, "names of other people: line 1", ("Mary Ann Lee",)),
    Row("Annabel Lee helped us.", ("--own", "Ann Lee"), 1, "names of other people: line 1"),
    Row("Joanne Lee helped us.", ("--own", "Ann Lee"), 1, "names of other people: line 1"),
    Row("Ann Leeson helped us.", ("--own", "Ann Lee"), 1, "names of other people: line 1"),
    Row("Mary O’Neil helped us.", (), 1, "names of other people: line 1", ("O’Neil",)),
    Row("Mary O'Neil helped us.", (), 1, "names of other people: line 1"),
    Row("Mary OʼNeil helped us.", (), 1, "names of other people: line 1"),
    Row("Anne-Marie Dupont helped us.", (), 1, "names of other people: line 1"),
    Row("Mary A-Rod helped us.", (), 1, "names of other people: line 1"),  # the joined part, not its piece
    Row("I asked Mary Ann Lee2 at the shop and she said to retry.", (), 1, "names of other people: line 1", ("Mary Ann",)),
    Row("Room4 Jane Doe called today.", (), 1, "names of other people: line 1"),  # the glued word ends the run
    Row("Room4Jane Doe called today.", (), 1, "names of other people: line 1"),
    Row("item_Status Jane Doe called.", (), 1, "names of other people: line 1", ("Jane Doe",)),
    Row("Rene\u200b\u0301 Dupont called.", (), 1, "names of other people: line 1", ("Dupont",)),  # the accent lands
    # A capitalised word opens with an uppercase letter, whatever case its other
    # letters hold: McDonald, O'Neil, Anne-Marie, DuBois.
    Row("Jane McDonald called.", (), 1, "names of other people: line 1"),
    Row("Anne-Marie O'Neil", (), 1, "names of other people: line 1"),
    Row("I asked Marie DuBois at the shop.", (), 1, "names of other people: line 1"),
    # The allowed-words rule decides this one, not the capitalisation rule: "see"
    # and "notes" are plain words, "readme" is not, so the run is a name. Nothing
    # was added to the allow-list for it.
    Row("See README Notes", (), 1, "names of other people: line 1"),
    # Addresses (1): any token with an "@" between two runs that each hold a letter
    # or digit, whatever script and whatever marks its letters carry.
    Row(EMAIL, (), 1, "names of other people: line 1"),
    Row("用户@example.net is the account.", (), 1, "names of other people: line 1", ("用户@example.net",)),
    Row("josé@example.net is the account.", (), 1, "names of other people: line 1"),
    Row("help@exämple.net is the account.", (), 1, "names of other people: line 1"),
    Row("help@exämple.net", ("@rec",), 1, "names of other people: line 1"),
    Row(MARK_DOMAIN, ("@rec",), 1, "names of other people: line 1"),
    # An invisible character cannot split an address in two: U+200B, U+200C, U+200D,
    # U+2060 and U+FEFF each come out before the address check runs.
    *(Row("Write to help@" + m + "example.net about it.", (), 1, "names of other people: line 1")
      for m in ("\u200b", "\u200c", "\u200d", "\u2060", "\ufeff")),
    # A run of six or more words copied from a record file (1).
    Row(RECORD_WORDS, ("@rec",), 1, "anything from the person's record or notes: line 1",
        (RECORD, "register.md")),
    # The gate's findings, each as its own row: the lowercase part after the hyphen
    # (the first letter alone decides), the accent that stays decomposed and splits
    # the run (marks off after NFKD), and a space of another kind or a line
    # separator before the value on the next line (one space and one line break).
    Row("Anne-marie Dupont", (), 1, "names of other people: line 1"),
    Row("Margret\u0301 Duvall called.", (), 1, "names of other people: line 1"),
    Row("Password:\u00a0\n" + PASSWORD, (), 1, "passwords or keys: line 1", (PASSWORD,)),
    Row("Password:\u2028" + PASSWORD, (), 1, "passwords or keys: line 1", (PASSWORD,)),
    # The variant table: each known-refused case through every spelling of the same
    # trick still exits 1 with the same kind, and every character that draws
    # nothing, alone and repeated, is no report at all.
    *(Row(transform(words), (), 1, finding, hidden)
      for words, finding, hidden in REFUSED for transform in TRANSFORMS),
    *(Row(ch * n, (), 2, "no report on standard input", ("PASS",))
      for ch in BLANKS for n in (1, 2)),
)

# The command line and the standard input, for the cases that need their own argv:
# usage faults (which read nothing), the raw standard-input road and files that
# cannot be read. "@rec", "@bad", "@gone" and "@dir" stand for the fixture record
# files with their --record flag, "@words" for the fixture words file. Bare names
# in the forbidden tuples are derived from those fixture paths at run time.
RawRow = collections.namedtuple("RawRow", "argv stdin code finding hidden", defaults=((),))
RAW_CASES = (
    RawRow(["--help"], b"it broke again. \xff\n", 2, USAGE_LINE, ("REPORT-CHECK", "could not be read")),
    RawRow(["-h"], CLEAN, 2, USAGE_LINE, ("REPORT-CHECK",)),
    RawRow(["--no-such-option"], CLEAN, 2, USAGE_LINE, ("--no-such-option", "REPORT-CHECK")),
    RawRow(["-", "fixtures/zqx-planted-marker.md"], CLEAN, 2, USAGE_LINE,
           ("fixtures/zqx-planted-marker.md", Path("fixtures/zqx-planted-marker.md").name, "REPORT-CHECK")),
    RawRow(["@words"], CLEAN, 2, USAGE_LINE, ("fixtures/zqx-planted-words.md", Path("fixtures/zqx-planted-words.md").name, "REPORT-CHECK")),
    RawRow([], CLEAN, 2, USAGE_LINE, ("REPORT-CHECK",)),  # no record choice at all
    RawRow(["@rec", "--no-record"], CLEAN, 2, USAGE_LINE, ("REPORT-CHECK",)),  # both at once
    RawRow(["-", "--no-record"], CLEAN, 3, "the record check did not run"),
    RawRow(["--own", "Ann Lee", "--no-record"], "Ann Lee helped us.", 3, "the record check did not run"),
    RawRow(["-", "--no-record"], b"It broke again. \xff\n", 2, "the answer could not be read; nothing checked",
           ("REPORT-CHECK",)),
    RawRow(["-", "@rec", "@bad"], "Still broken: nothing changed.", 2,
           "record file 2 could not be read; nothing checked", ("fixtures/notes.md", Path("fixtures/notes.md").name, "REPORT-CHECK")),
    RawRow(["-", "@gone"], "Still broken: nothing changed.", 2,
           "record file 1 could not be read; nothing checked", ("fixtures/absent.md", Path("fixtures/absent.md").name, "REPORT-CHECK")),
    RawRow(["-", "@dir"], "Still broken: nothing changed.", 2,
           "record file 1 could not be read; nothing checked", ("lane", "Traceback")),
)


def run(words, *extra):
    """The standard-input road: the words to check arrive as standard input, with
    whatever flags the row named."""
    r = subprocess.run([sys.executable, "-B", str(SCRIPT), "-", *extra],
                       input=words, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def run_raw(argv, stdin):
    """The raw road: the row's own command line, and its standard input as bytes."""
    data = stdin if isinstance(stdin, bytes) else stdin.encode("utf-8")
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *argv],
                          input=data, capture_output=True)


def load_module(path, name):
    """Load one of the scripts in-process, so its inputs can be faked in a test."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_script():
    """Load the checker in-process, so a broken standard input can be faked."""
    return load_module(SCRIPT, "check_report_under_test")


class TheCases(unittest.TestCase):
    """One loop for every row: the exit owed, the headline, the finding line as a
    line of its own where a refusal or a needs-a-look prints one, and nothing of
    what the caller passed ever echoed back."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        rec = root / "register.md"
        rec.write_text(RECORD + "\n", encoding="utf-8")
        # This test's own run-time files are named by their path, never by a bare
        # file name: a bare name in a shipped file must name a file the edition ships.
        (root / "fixtures").mkdir()
        bad = root / "fixtures/notes.md"  # bytes that are not UTF-8
        bad.write_bytes(b"notes \xff\n")
        gone = root / "fixtures/absent.md"  # never created
        lane = root / "lane"  # a directory, not a file
        lane.mkdir()
        words = root / "fixtures/zqx-planted-words.md"
        words.write_text(CLEAN, encoding="utf-8")
        cls.fixtures = {"@rec": ("--record", str(rec)), "@bad": ("--record", str(bad)),
                        "@gone": ("--record", str(gone)), "@dir": ("--record", str(lane)),
                        "@words": (str(words),)}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def expand(self, items):
        """The command line for one row: the fixed tokens stand for the fixture
        files, every other item is one argument as it is."""
        out = []
        for item in items:
            out += list(self.fixtures.get(item, (item,)))
        return out

    def _assert_row(self, code, finding, hidden, rc, out):
        self.assertEqual(rc, code, out)
        headline = {0: "REPORT-CHECK PASS", 1: "REPORT-CHECK REFUSED",
                    3: "REPORT-CHECK NEEDS A LOOK"}.get(code)
        if headline:
            self.assertIn(headline, out)
        if code in (1, 3):
            self.assertIn("  " + finding, out.splitlines())
        elif finding:
            self.assertIn(finding, out)
        for hidden_word in hidden:
            self.assertNotIn(hidden_word, out)

    def test_the_words(self):
        for row in CASES:
            with self.subTest(words=row.words):
                extra = self.expand(row.flags)
                if "--record" not in extra:
                    extra.append("--no-record")
                rc, out = run(row.words, *extra)
                self._assert_row(row.code, row.finding, row.hidden, rc, out)

    def test_the_command_lines(self):
        for row in RAW_CASES:
            with self.subTest(argv=row.argv):
                r = run_raw(self.expand(row.argv), row.stdin)
                out = (r.stdout + r.stderr).decode("utf-8", "replace")
                self._assert_row(row.code, row.finding, row.hidden, r.returncode, out)


class BrokenStandardInput(unittest.TestCase):
    """Standard input itself fails: the one handler catches it, the message names
    no path, and no traceback escapes."""

    def test_stdin_raising_oserror_is_exit_2_and_checks_nothing(self):
        # The whole standard-input read sits inside one handler: the failure leaves
        # with the promised message, and no traceback escapes.
        mod = load_script()

        class Gone:
            class buffer:
                @staticmethod
                def read():
                    raise OSError("standard input is gone")

        out = io.StringIO()
        with unittest.mock.patch("sys.stdin", Gone), contextlib.redirect_stdout(out):
            rc = mod.main(["-", "--no-record"])
        self.assertEqual(rc, 2)
        self.assertEqual(out.getvalue().strip(),
                         "the answer could not be read; nothing checked")

    @unittest.skipIf(os.name == "nt",
                     "closes file descriptor 0 through preexec_fn, which only POSIX has")
    def test_stdin_closed_at_start_is_exit_2_and_no_traceback(self):
        # A process started with file descriptor 0 closed has no standard input at
        # all: it is the same path-free message, never a traceback and exit 1.
        r = subprocess.run([sys.executable, "-B", str(SCRIPT), "-", "--no-record"],
                           preexec_fn=lambda: os.close(0), capture_output=True)
        out = (r.stdout + r.stderr).decode("utf-8", "replace")
        self.assertEqual(r.returncode, 2)
        self.assertIn("the answer could not be read; nothing checked", out)
        self.assertNotIn("Traceback", out)


class Speed(unittest.TestCase):
    """One line of 100,000 characters in each shape the label pattern could
    backtrack on is read in linear time: well under 2 seconds, where a quadratic
    pattern takes tens of seconds."""

    def test_a_long_line_is_read_in_linear_time(self):
        n = 100_000
        shapes = ("Token" * ((n - 2) // 5) + " x",
                  "token_" * ((n - 1) // 6) + "!",
                  "XYPassword" * ((n - 2) // 10) + " x",
                  "token".ljust(n - 1) + "x")
        for i, shape in enumerate(shapes, 1):
            words = shape.ljust(n, "!")
            with self.subTest(shape=i):
                self.assertEqual(len(words), n)
                start = time.monotonic()
                try:
                    r = subprocess.run([sys.executable, "-B", str(SCRIPT), "-", "--no-record"],
                                       input=words, capture_output=True, text=True, timeout=10)
                except subprocess.TimeoutExpired:
                    self.fail(f"shape {i}: no exit within 10 seconds")
                self.assertIn(r.returncode, (0, 1, 3), r.stdout + r.stderr)
                self.assertLess(time.monotonic() - start, 2.0)


class Mirror(unittest.TestCase):
    def test_the_directory_copy_holds_the_same_code(self):
        # The plugins edition carries the checker as the script only; the directory
        # edition carries it as the generated references/check-report.md.
        code = SCRIPT.read_bytes()
        text = DIR_CODE_MD.read_bytes()
        block = text.split(b"```python\n", 1)[1].rsplit(b"\n```", 1)[0]
        self.assertEqual(block, code)

    def test_the_opening_line_agrees_with_the_exit_list(self):
        # The opening instruction says what the exit list says: the words are written
        # only after exit 0, or after exit 3 and the person's yes on the exact words
        # shown — never after exit 3 alone.
        text = DIR_CODE_MD.read_text(encoding="utf-8")
        opening = text.split("\n\n", 2)[1]
        self.assertIn("only after the checker exits 0 (PASS), or after exit 3 and "
                      "the person's yes on the exact words shown", opening)
        self.assertNotIn("before the check passes", opening)

    def test_every_fenced_reference_holds_its_source_bytes(self):
        # bayes, the design-system CSS and the report checker: each directory
        # reference carries its source byte for byte, a trailing newline included.
        for rel, md, fence in (
                ("skills/missing-links/scripts/bayes.py",
                 "skills/missing-links/references/bayes.md", b"```python\n"),
                ("skills/missing-links-pages/assets/design-system/components/bundle.css",
                 "skills/missing-links-pages/assets/design-system/components/bundle-css.md",
                 b"```css\n"),
                ("skills/missing-links/scripts/check_report.py",
                 "skills/missing-links/references/check-report.md", b"```python\n")):
            with self.subTest(md=md):
                code = (PLUGIN / rel).read_bytes()
                self.assertTrue(code.endswith(b"\n"), rel)
                text = (ROOT / "directory/missing-links" / md).read_bytes()
                self.assertEqual(text.split(fence, 1)[1].rsplit(b"\n```", 1)[0],
                                 code)

    def test_the_fence_is_the_sources_bytes_even_with_crlf_endings(self):
        # The builder reads and writes the fenced source as bytes, so a script
        # checked out with CRLF line endings reaches the reference byte for byte.
        build = load_module(ROOT / "tools/build-directory.py", "bd_under_test")
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "missing-links"
            shutil.copytree(PLUGIN, src)
            script = src / "skills" / "missing-links" / "scripts" / "check_report.py"
            expected = script.read_bytes().replace(b"\n", b"\r\n")
            script.write_bytes(expected)
            build.SRC = src
            build.build(Path(t) / "directory")
            built = (Path(t) / "directory/skills/missing-links/"
                     "references/check-report.md").read_bytes()
        block = built.split(b"```python\n", 1)[1].rsplit(b"\n```", 1)[0]
        self.assertEqual(block, expected)


if __name__ == "__main__":
    unittest.main()
