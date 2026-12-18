# The report-word check

The check report words and verdict words go through before those words are written anywhere (pack section 13). Save the block below as `check_report.py` and run it with your code tool, with the words to check on standard input; it needs only Python's standard library. The words are written only after the checker exits 0 (PASS), or after exit 3 and the person's yes on the exact words shown, the same as the exit list inside the block; no unchecked words are written to any file, so saving the checker itself breaks no rule.

```python
#!/usr/bin/env python3
"""The check report words go through before those words are written (pack section 13).

A report's own words, and the person's words for a "Still broken" answer, pass through
this check before those words are written anywhere. Three kinds never go in, and a
refusal names only the kind that matched and its line number, never the words
themselves, so the caller writes nothing and asks for the words again in general terms:

  anything from the person's record or notes
  names of other people
  passwords or keys

Usage:
  python3 check_report.py [-] [--own "Jane Doe"] [--record <file> | --no-record] ...

The words to check go to the script on standard input: "-" as the words argument, or
no argument at all. No report or answer words are written to any file before the
checker exits 0, or exits 3 with the person's yes on the exact words shown, so they
are never persisted to make them checkable; saving this
checker itself breaks no rule. --own names the person themself, so their own name is
never read as another person's; it may be given more than once, and every word of it
clears that word, whatever the case. --record adds a file of their record or notes and
may also be given more than once: six or more words in a row copied from one are the
first kind. Six, because shorter runs match ordinary speech. --no-record skips the
record check and says so on the NEEDS A LOOK line; neither flag, or both, is a usage fault.
Exit 0: PASS, the words may be written — reachable only when the record check ran, with
--record, and nothing else ever exits 0: there is no help option. Exit 1: REFUSED, with
the kind that matched. Exit 2: a usage fault
(--help and -h, any unknown or extra argument, a words argument that is not "-",
no record choice or both at once), or the answer on standard input or a record file
that cannot be read, or an empty report (standard input holds nothing but
whitespace, invisible characters and characters that draw nothing: no report, no
approval); nothing is checked then, no message names a path or a file name (files
are named by position
only: "the answer", "record file 2"), and a usage fault prints one fixed usage line,
nothing the caller passed. Exit 3: NEEDS A LOOK: the word checks found nothing, but
something was not checked, so the words may be written only after the person has
read them in full and said yes — either the record check did not run (--no-record),
or the words hold letters of a script without letter case, which no rule here can
read for names.

What a script can see are shapes: a labelled secret, where a password, secret, token
or key name, with the whole identifier it is a part of (DBPassword, tokenId, secret_key-),
carries four or more letters or digits joined after the name, counted with what is glued to them, or any value of four or more non-space characters (punctuation
included): everything after the label and its optional separator to the end of
that line, spaces included, or the next non-empty line taken whole when the label
ends its line; or a key-shaped run (passwords or keys); an email address: any token
with an "@" between two runs that each hold a letter or digit, in any script and
with any marks; or a capitalised run of two or more words, whatever the script of
its letters — a word is capitalised when its first letter is uppercase, whatever
case its other letters hold and whatever follows a hyphen or an apostrophe inside
it, so McDonald, O'Neil, DuBois and Anne-marie are name words like Chen is —
holding a word that is neither of this system, nor of plain speech, nor a word
of the person's own name (names of other people); a run copied from a --record file
(the person's record or notes). The name and address checks read the text with
every combining mark (Mn, Mc, Me) taken off after NFKD, so an accent never splits
or ends a word, a precomposed accent and a decomposed one are one word, and a
domain whose marks stay decomposed is an address exactly as example.net is; the
report's own words are kept as they are for the record check, the word count and
anything said back to the person. The whole
report is brought to one form before any pattern runs: no zero-width or format
characters first, so a shape an invisible one splits in two, an address with one
after the "@" is still an address, and a combining accent one separates from its
letter lands on that letter; then every letter in one compatibility form (NFKC),
so combining accents and precomposed forms are one word and fullwidth spellings
come back to the plain letters the shapes are written in; then one space and one
line break: every space of any kind (every Unicode space, and the tab) one plain
space, every line separator of any kind (Zl, Zp, CR, LF, VT, FF and NEL) one
newline, a CR before an LF the one break it is, so a lone CR ends a line like
CRLF does, a label that ends its line in a space of any kind still ends it, and
lines are split and counted the same way, their numbers still naming the report's
own lines. A refusal errs on the safe
side: the person says it again in general words. What has no shape is still on the
caller: letters of a script without letter case (Unicode category Lo: Japanese,
Chinese, Thai, Arabic, Hebrew, Devanagari and the rest) are shapes no rule here can
read for names, so a report holding any of them needs a look (exit 3) unless another
rule refused it first; and the rules in section 13 hold either way.
"""
import argparse
import re
import sys
import unicodedata
from pathlib import Path

RECORD_KIND = "anything from the person's record or notes"
NAMES_KIND = 'names of other people'
SECRET_KIND = 'passwords or keys'

# A labelled secret: the label word, an optional is/was as a whole word (a word that
# opens with the verb, "password wasp", carries "wasp" as the value), an optional
# ":" or "=", then a value of four or more non-space characters. The value is the
# rest of the line after the label and its separator, spaces included: a password,
# secret, token or key can be assigned any string, a passphrase of several short
# words as well as four punctuation characters, so nothing is allow-listed here and
# the minimum counts the value's non-space characters alone, its spaces being part
# of it. The allow-list in this checker is for name candidates only. The separator
# is never part of the value: "Token:abc" carries a three-character value, so the
# group here is any length and the minimum is counted in code, where the separator
# has already been left behind. A label that ends its line carries its value on the
# next non-empty line instead, taken whole, spaces included there too; a label with
# no line after it has no value, nothing to leak.
# The label word is a part of an identifier: a part starts after anything but a
# letter or digit, where a lower-case letter meets an upper-case one (tokenId), or
# between two upper-case letters when the second is followed by a lower-case one
# (DBPassword). It owns its whole identifier, the tail: the parts joined after it by
# a change of case or by "_", "-" or "." between letters or digits, and a "-" or "_"
# that ends the line ("secret_key-"); a "." there ends a sentence. Four or more
# letters or digits in the tail are a value of their own ("password_" and a value).
# Every match runs to the end of its line, so one pass reads each line once.
PART = r'(?-i:(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z]))'
LABEL = (r'(?i)(?:(?<![^\W_])|' + PART + r')(?:password|passphrase|passcode|'
         r'passwd|pwd|credentials?|secret|token|api ?key|access ?key|private key|signing key|client secret|key)(?:(?![^\W_])|' + PART + r')'
         r'(?P<tail>[^\W_]*(?:[-._][^\W_]+)*(?:[-_](?=[ \t]*$))?)'
         r'(?:[ \t]+(?:is|was|are|were)\b)?[ \t]*[:=]?')
LABELLED = re.compile(LABEL + r'[ \t]*(?P<value>[^\n]*)')
# Key shapes that need no label: a key block, a known key prefix with a long tail, a
# long hex run (a hash or a key), a long opaque run with a digit in it, a long digit run.
# Lowercase prefixes need an immediate separator or a digit within their tail,
# so ordinary words that start with those letters are not key shapes.
KEY_SHAPES = (
    (re.compile(r"-{5}BEGIN [A-Z ]*KEY-{5}"), 'a key block'),
    (re.compile(r'\b(?:(?:sk|rk|ghp|gho|ghu|ghs|xox[baprs])'
                r'(?=[_-]|[A-Za-z0-9_-]*[0-9])|AKIA|AIza)[A-Za-z0-9_-]{10,}'),
     'a key-shaped run'),
    (re.compile(r'\b[0-9a-fA-F]{32,}\b'), 'a long hex run'),
    (re.compile(r'(?<![A-Za-z0-9+/_-])[A-Za-z0-9+/_-]{40,}(?![A-Za-z0-9+/_-])'), 'a long opaque run'),
    (re.compile(r'\b\d{16,}\b'), 'a long digit run'),
)
# A capitalised run: two or more name-shaped words in a row, whatever its length and
# whatever the script of its letters, because a person's full name may hold two words,
# three or more, and may be written with letters outside ASCII. It is left alone only
# when every one of its words is a word of this system, of plain speech or of the
# person's own name: one plain word in it ("Will" in "Will Chen") clears nothing,
# because a title-case sentence looks the same.
NOT_A_NAME = frozenset('''
missing links atlas claude code cowork onedrive microsoft google apple drive workos
exa decisions web search support report reports receipt receipts work order card cards
board start page tap send this answer it works still broken try now accept job done
ask question morning check radar look back release plugin pack section step manifest
register watch coming verdict accepted built received fixed follow requirement
requirements copy paste text folder storage lane lanes yes quote quotes limit rules
owner cost decision method record notes words date time file shared connector tool
nothing worked same problem fails failed tried again broke every after before then
when while also maybe thanks please sorry sent they them there today yesterday
tomorrow evening night week monday tuesday wednesday thursday friday saturday sunday
january february march april may june july august september october november december
new first last next more less very just only even both each all some any one two three
ten home chat phone desktop app link button screen account plan did does has have had
was were will would can could should must let get got give gave take took make made
keep see saw seen show shown told said says call come came goes went know knew think
thought feel felt want need use used open close fix type save stop restart update
install retry later soon always never often once twice away enough though however
instead rather quite really quotes limits pages dates times
'''.split())
RECORD_RUN = 6  # words copied in a row from a record file; five or fewer match speech

# What a report cannot be made of: characters that show nothing on their own, in the
# categories Cc, Cf, Cs, Co, Cn, Zs, Zl, Zp, Mn and Me. Every variation selector is
# Mn, or Cn where the data has not assigned it yet, so all of them are in here.
INVISIBLE = ('Cc', 'Cf', 'Cs', 'Co', 'Cn', 'Zs', 'Zl', 'Zp', 'Mn', 'Me')

# And the letters and symbols that draw nothing: a Braille blank, a Hangul filler,
# a musical null notehead, the tag characters and their kin. A report made only of
# these is no report either, so the empty check takes them off too. One named set
# holds them; every one is NFKC-stable or comes out as another of them (U+3164 and
# U+FFA0 both land on U+1160), so the one form keeps the set whole.
BLANK = frozenset(
    '\u2800\u3164\u115f\u1160\uffa0\u180e\u034f\u17b4\u17b5\ufeff\U0001d159'
    + ''.join(chr(c) for c in range(0x2060, 0x2070))
    + ''.join(chr(c) for c in range(0x1d173, 0x1d17b))
    + ''.join(chr(c) for c in range(0xe0000, 0xe0080)))

# One word of a name: letters only, with an apostrophe, a right single quote or a
# hyphen joining two parts ("Anne-Marie"), and a possessive ending ("Chen's") that is
# not part of the word. A modifier apostrophe (ʼ) joins parts too: Python's \w counts
# it a letter, so it already sits inside one letter run. The shape of a word is
# checked with Python's own Unicode case methods, not with ASCII classes, so a
# name written with letters outside ASCII (José, Álvarez, Zoë) is a name word
# like any other.
NAME_WORD = re.compile(r"[^\W\d_]+(?:['\u2019-][^\W\d_]+)*")


def _name_word(unit):
    """The word inside one unit, a possessive "'s", "’s" or "ʼs" ending taken off."""
    if unit.endswith(("'s", '\u2019s', '\u02bcs')):
        return unit[:-2]
    return unit


def _name_shaped(word):
    """A name-shaped word: it opens with a capital letter, whatever case the rest
of its letters hold and whatever follows a hyphen or an apostrophe inside it, so
"McDonald", "O'Neil", "Anne-Marie", "Anne-marie" and "DuBois" are name words and
a plain word ("helped") is not. The two-letter minimum holds for the whole word,
not for a piece of it: "O’Neil" and "A-Rod" are name words, a lone "O" is not."""
    return len(word) > 1 and word[0].isupper()


def _word_at(text, pos):
    """True where a word character stands: the glue a digit or an underscore puts on
    the word it touches ("Lee2"): a word with that glue ends the run, it is not a
    word of it."""
    return 0 <= pos < len(text) and re.match(r'\w', text[pos])


def _word_before(text, pos):
    """True where an underscore stands just before pos, gluing the word at pos into
    a longer word ("Status" in "item_Status"): like a digit on a word's end, it ends
    the run, and the words after it start a new run, judged on their own."""
    return pos > 0 and text[pos - 1] == '_'


def name_runs(text):
    """Capitalised runs of two or more name-shaped words in a row, separated by
    whitespace alone. Each run is the words it holds and where it starts. A word
    glued to a digit or an underscore ("Lee2" in "Mary Ann Lee2", "Status" in
    "item_Status") ends the run it sits in: the words before it are still judged
    as a name, the glued word joins no run and starts none, and the words after
    it start a new run, judged on their own."""
    runs, run = [], []
    for m in NAME_WORD.finditer(text):
        word = _name_word(m.group(0))
        if _word_at(text, m.end()) or _word_before(text, m.start()):
            # Glue on this word ("Lee2", "Status" in "item_Status"): the run ends
            # before it, and the words it already holds stand as the name they make.
            if len(run) > 1:
                runs.append(run)
            run = []
            continue
        if run and text[run[-1][2]:m.start()].isspace() and _name_shaped(word):
            run.append((word, m.start(), m.end()))
            continue
        if len(run) > 1:
            runs.append(run)
        run = [(word, m.start(), m.end())] if _name_shaped(word) else []
    if len(run) > 1:
        runs.append(run)
    return [([w for w, _, _ in r], r[0][1]) for r in runs]


def _line(text, pos):
    return text.count('\n', 0, pos) + 1


def _one_form(text):
    """The one form of the text every pattern reads, on the report, the --own names
    and the record files alike: no zero-width or format characters first (Unicode
    category Cf: U+200B, U+200C, U+200D, U+2060 and U+FEFF among them), so a shape
    an invisible one splits in two, an address with one after the "@", is still
    that shape, and a combining accent one separates from its letter lands on that
    letter; then every letter in one compatibility form (NFKC), so combining accents
    and precomposed forms are one word and fullwidth spellings come back to the plain
    letters the shapes are written in; then one space and one line break: every
    space of any kind (every Unicode space, category Zs, and the tab) one plain
    space, every line separator of any kind (categories Zl and Zp, plus CR, LF, VT,
    FF and NEL) one newline, a CR before an LF the one break it is, so a lone CR
    ends a line like CRLF does, a label that ends its line in a space of any kind
    still ends it, and lines are split and counted the same way whatever ending
    the words arrived in, so every line number still names the line it sat on."""
    text = ''.join(c for c in text if unicodedata.category(c) != 'Cf')
    text = unicodedata.normalize('NFKC', text)
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    return ''.join(
        ' ' if c == '\t' or unicodedata.category(c) == 'Zs'
        else '\n' if c in '\v\f\x85' or unicodedata.category(c) in ('Zl', 'Zp')
        else c for c in text)


def _no_marks(text):
    """The form of the text the name and address checks read: NFKD first, then every
    combining mark (categories Mn, Mc and Me) taken off, so a mark never splits or
    ends a word and a precomposed accent and a decomposed one are the same word. None
    of those characters is a line break, so the line numbers still name the report's
    own lines; the person's own words are kept as they are everywhere else."""
    decomposed = unicodedata.normalize('NFKD', text)
    return ''.join(c for c in decomposed
                   if unicodedata.category(c) not in ('Mn', 'Mc', 'Me'))


def _carried_values(lines):
    """The value a label that ends each line carries on the lines below it: the first
    later line that holds a non-space character, taken whole, because a passphrase can
    hold spaces. None when no such line follows: no value, and nothing to leak."""
    below, carried = None, []
    for line in reversed(lines):
        carried.append(below)
        if line.strip():
            below = line.strip()
    return carried[::-1]


def _labelled_secret(line, m, carried):
    """True when the label matched on this line carries a value of four or more
    non-space characters: in its tail with a value glued to it, after its separator,
    or on the line below."""
    # A value that begins where the tail ends, with no space, verb or separator
    # between them, is glued to it and counted with it; one sentence mark alone
    # ends the sentence ("secret_key.") and counts as nothing.
    glued = m.group('value') if m.end('tail') == m.start('value') else ''
    if glued in ('.', ',', ';', '!', '?'):
        glued = ''
    if sum(c.isalnum() for c in m.group('tail')) + sum(not c.isspace() for c in glued) >= 4:
        return True
    while m.group('value'):
        # The minimum is judged here, on the value alone: the separator sat before
        # it, and the value runs to the end of the line, so its non-space characters
        # are counted.
        if sum(not c.isspace() for c in m.group('value')) >= 4:
            return True
        # A short value can itself end in a label that ends the line ("password: key").
        m = LABELLED.search(line, m.start('value'))
        if not m:
            return False
    return carried is not None and sum(not c.isspace() for c in carried) >= 4


def secret_findings(text):
    out = []
    lines = text.split('\n')
    for n, (line, carried) in enumerate(zip(lines, _carried_values(lines)), 1):
        m = LABELLED.search(line)
        if m and _labelled_secret(line, m, carried):
            out.append(f'{SECRET_KIND}: line {n}')
    for pattern, name in KEY_SHAPES:
        for m in pattern.finditer(text):
            if name == 'a long opaque run' and not any(c.isdigit() for c in m.group(0)):
                continue
            out.append(f'{SECRET_KIND}: line {_line(text, m.start())}')
    return out


def _own_words(own):
    """Every word of every --own name, lower-cased and read in the markless form the
name runs are read in, so an accent spelled either way clears the word it clears."""
    return {w for o in own for w in _no_marks(_one_form(o)).lower().split()}


def _holds_a_letter_or_digit(run):
    """True when the run holds a letter or a digit in any script: a numeral counts
with the digits, so nothing that can name a person slips past as an address."""
    return any(c.isalnum() for c in run)


def email_findings(bare):
    """Every address in the markless text, as the second kind. An address is any
token with an "@" between two runs that each hold a letter or digit, in any
script: with the marks taken off, a domain whose marks stay decomposed is an
address exactly as example.net is (用户@example.net, help@exämple.net, both read
here without their marks)."""
    out = []
    for m in re.finditer(r'\S+', bare):
        parts = m.group(0).split('@')
        if any(_holds_a_letter_or_digit(parts[i]) and _holds_a_letter_or_digit(parts[i + 1])
               for i in range(len(parts) - 1)):
            out.append(f'{NAMES_KIND}: line {_line(bare, m.start())}')
    return out


def _unnameable_letters(text):
    """True when the words hold a letter the checker cannot read for names: a letter
of a script without letter case (Unicode category Lo: Japanese, Chinese, Thai,
Arabic, Hebrew, Devanagari and the rest) is neither upper nor lower, so no rule here
can say whether it is a name."""
    return any(unicodedata.category(c) == 'Lo' for c in text)


def name_findings(text, own):
    """The names of other people: every address, and every capitalised run holding a
word that is neither a plain or system word nor a word of the person's own name.
Both read the markless form of the text, so no mark splits a name run or an
address."""
    bare = _no_marks(text)
    out = email_findings(bare)
    own_words = _own_words(own)
    for words, start in name_runs(bare):
        # A name candidate passes only when every capitalised word of it is a plain or
        # system word, or a word of the person's own name: one allow-listed word
        # ("Will" in "Will Chen") clears nothing.
        if all(w.lower() in NOT_A_NAME or w.lower() in own_words
               for w in words):
            continue
        out.append(f'{NAMES_KIND}: line {_line(bare, start)}')
    return out


def _tokens(text):
    return [(m.group(0).lower(), m.start()) for m in re.finditer(r'\w+', text)]


def record_findings(text, record_texts):
    out = []
    words = _tokens(text)
    for rtext in record_texts:
        rwords = [w for w, _ in _tokens(rtext)]
        grams = {' '.join(rwords[i:i + RECORD_RUN])
                 for i in range(len(rwords) - RECORD_RUN + 1)}
        if not grams:
            continue
        covered = set()
        for i in range(len(words) - RECORD_RUN + 1):
            if ' '.join(w for w, _ in words[i:i + RECORD_RUN]) in grams:
                covered.update(range(i, i + RECORD_RUN))
        for start, _ in _spans(covered):
            out.append(f'{RECORD_KIND}: line {_line(text, words[start][1])}')
    return out


def _spans(indices):
    spans = []
    for i in sorted(indices):
        if spans and i == spans[-1][1]:
            spans[-1][1] = i + 1
        else:
            spans.append([i, i + 1])
    return [(a, b) for a, b in spans]


def _read(path, label):
    """Read one file as strict UTF-8: open, read and decode inside one handler, so no
    failure can print a path or a file name, or a traceback. The label names the file
    by position only."""
    try:
        return path.read_bytes().decode('utf-8'), None
    except (OSError, ValueError):  # a bad decode is a ValueError, as is a NUL in a path
        return None, f'{label} could not be read; nothing checked'


# One fixed line, the only thing a usage fault ever prints: no argument, no file name
# and no report text the caller passed is echoed back.
USAGE = ('usage: python3 check_report.py [-] [--own "Jane Doe"] [--record <file> | --no-record] ...; '
         'the words to check go to the script on standard input')


class _Parser(argparse.ArgumentParser):
    """A parser with no help option: --help and -h are usage faults, and every usage
    fault (an unknown or extra argument, an option without its value, a words argument
    that is not "-", no record choice or both at once) prints the fixed usage line and
    exits 2 before anything is read: exit 0 means a report was read and passed."""

    def error(self, message):
        print(USAGE, file=sys.stderr)
        sys.exit(2)


def main(argv=None):
    ap = _Parser(description='Check words before they are written as a report.',
                 add_help=False, allow_abbrev=False)
    ap.add_argument('words', nargs='?', default='-', metavar='WORDS',
                    help='the words to check, on standard input: "-" or nothing')
    ap.add_argument('--own', action='append', default=[], metavar='NAME',
                    help="the person's own name; never read as another person's")
    ap.add_argument('--record', action='append', default=[], metavar='FILE',
                    help='a file of the person\'s record or notes; words copied from it '
                         'are the first kind')
    ap.add_argument('--no-record', action='store_true',
                    help='skip the record check; the words then need a look, never a pass')
    args = ap.parse_args(argv)
    if args.words != '-':
        ap.error('the words go on standard input: pass "-" or no words argument')
    if (args.record and args.no_record) or not (args.record or args.no_record):
        ap.error('the record check runs or is skipped: --record or --no-record')
    try:
        text = sys.stdin.buffer.read().decode('utf-8')
    except (AttributeError, OSError, ValueError):
        # A read error, a bad decode, or no standard input at all (a process started
        # with file descriptor 0 closed leaves sys.stdin itself None).
        print('the answer could not be read; nothing checked')
        return 2
    text = _one_form(text)
    # No report at all, not even one made only of characters that show nothing: every
    # category in INVISIBLE (every control, format, surrogate, private-use and
    # unassigned character, every space and line break, every nonspacing and enclosing
    # mark, every variation selector among them) and every character in BLANK (the
    # letters and symbols that draw nothing) is taken off, and what is left is the
    # report. A spacing mark (Mc) shows, and a mark on a visible base shows with it.
    if not any(unicodedata.category(c) not in INVISIBLE and c not in BLANK
               for c in text):
        print('no report on standard input')
        return 2
    record_texts = []
    for i, r in enumerate(args.record, 1):
        rtext, err = _read(Path(r), f'record file {i}')
        if err:
            print(err)
            return 2
        record_texts.append(_one_form(rtext))
    findings = secret_findings(text) + name_findings(text, args.own) \
        + record_findings(text, record_texts)
    if findings:
        print('REPORT-CHECK REFUSED')
        for f in findings:
            print('  ' + f)
        print('Write nothing; ask for the words again in general terms.')
        return 1
    # Nothing matched, but the words may still not be written: something was not
    # checked, so the person has to read them in full and say yes first.
    looks = []
    if args.no_record:
        looks.append('the record check did not run')
    if _unnameable_letters(text):
        looks.append('the words hold letters the checker cannot read for names')
    if looks:
        print('REPORT-CHECK NEEDS A LOOK')
        for look in looks:
            print('  ' + look)
        print('The word checks found nothing, but something was not checked: the '
              'words may be written only after the person has read them in full '
              'and said yes.')
        return 3
    print(f'REPORT-CHECK PASS: none of the three kinds matched '
          f'({len(_tokens(text))} words)')
    return 0


if __name__ == '__main__':
    sys.exit(main())

```
