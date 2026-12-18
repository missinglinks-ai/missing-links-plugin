# The answer-name step

The step that gives a person's answer its file name and its `at`, before the answer is written (pack section 13). Save the block below as `answer_name.py` and run it with your code tool: `python3 answer_name.py <key> <accepted or still-failing>`, with the names already in `to-missing-links` on standard input, one per line. The chat lists that folder by whatever road it has (the local folder, the Google Drive connector, the OneDrive connector) and passes those names. It needs only Python's standard library, and it writes nothing: it reads the names the lane already holds, it may wait for the next second, and it prints the name to write the answer under, or the newest answer when nothing is to be written. A key named `report-` or `incident-` (the start page's earlier name) is used; a name whose stamp is not a real date and time does not count as an answer, and is ignored.

```python
#!/usr/bin/env python3
"""The name and the at of a new answer, before it is written (pack section 13).

The person's answer to a built receipt is written by their own chat, at their tap, into
to-missing-links, under a name the shared file-name rule can order after every earlier
answer. This step gives that name, and it holds two rules of its own:

  the key's newest answer is never preceded: the chosen time is the later of now and
  one second after the newest answer the lane already holds for that key, whatever
  its kind, so an answer written by a clock set ahead never stays the newest one;
  a name the lane already holds is never drawn again: the 4 hex characters are redrawn.

No tap order is promised between two chats: two answers can still share a second, and
the pack's tie rule says what that means: two answers of different kinds in the newest
second leave the verdict unclear, and a new answer at a later second settles it.

It writes nothing and it changes nothing: it reads the names the lane already holds,
it may wait for the next second, and it prints one line.

Usage:
  python3 answer_name.py <key> <kind>
    key: the report's key, as its report file is named
    kind: accepted, or still-failing

The names already in to-missing-links go to the script on standard input, read as
UTF-8, one per line feed:
the chat lists that folder by whatever road it has (the local folder, the Google Drive
connector, the OneDrive connector) and passes those names. Only a key that fully
matches (report|incident)-[0-9]{8}-[0-9]{4}(-[a-z0-9]+)*, of at most 120 characters,
is used: new reports are named report-, and an incident- key (the start page's earlier
name for a report) is accepted, so the answers of the reports already in people's
lanes count too. Anything else is refused, and no name is printed.

The line is JSON: {"write": true, "name": "<file name>", "at": "<YYYY-MM-DDTHH:MM:SSZ>"}
for the answer to write, or {"write": false, "newest": "<file name>", "at": "<that
answer's at>"} when the key's newest answers are already all of this kind, so nothing
is written and the card says so. Exit 2: the command line is not one key and one
kind, the key is not one this step can use, the names could not be read, no free
name could be drawn, or the key's newest answer is at the last valid time, so no
later second is left; nothing is written then, and no message names a path, a key
or a word: the key is "the report".
"""
import json
import random
import re
import string
import sys
import time
from datetime import datetime, timedelta, timezone

# The extension each kind of answer is written under.
KINDS = {'accepted': 'json', 'still-failing': 'md'}
# A report key: report- (the name new reports take) or incident- (the start page's
# earlier name, which lanes set up from its own pack still carry), the date, the time
# to the minute, then words of lowercase letters and digits, each behind a hyphen,
# at most KEY_MAX characters in all. The shape is fixed on both ends, so a key can
# never hold a path separator, a dot or a backslash, and can never reach outside
# the lane.
KEY_BODY = r'(?:report|incident)-[0-9]{8}-[0-9]{4}(?:-[a-z0-9]+)*'
KEY = re.compile(KEY_BODY)
KEY_MAX = 120
# One full match for a whole answer name: the key, the kind, the stamp, the 4 hex,
# then the extension the kind fixes. A name that does not fully match is not an
# answer's and is ignored; a name of a longer or shorter key captures that other key,
# so it never counts for this one.
ANSWER = re.compile(r'(?P<key>' + KEY_BODY + r')'
                    r'\.(?P<kind>accepted|still-failing)-(?P<stamp>[0-9]{8}-[0-9]{6})-'
                    r'(?P<hex>[0-9a-f]{4})\.(?P<ext>json|md)\Z')
# 4 hex characters give 65536 names for one stamp; 64 draws that all hit a name the
# lane already holds mean that stamp's names are used up, and the step says so rather
# than drawing for ever.
DRAWS = 64
# The alphabet of the 4 hex, joined from the two halves so no long digit run sits in
# this file or its markdown copy.
HEX = string.digits + 'abcdef'
# The last second a stamp can hold: its year has four digits, and datetime ends there
# too. No answer can be named one second after it.
LAST_STAMP = '99991231-235959'
# What decide gives when the key's newest answer is at LAST_STAMP.
NO_LATER = 'no later second'


def real_stamp(stamp):
    """True only when the stamp is a real date and time. Month 13, day 32, hour 25
    and February the 30th match the shape of a stamp but are not real, and a stamp
    that is not real would break the parse of the newest answer: such a name does
    not count as an answer at all, so it is ignored instead."""
    try:
        datetime.strptime(stamp, '%Y%m%d-%H%M%S')
    except ValueError:
        return False
    return True


def parts(name):
    """(key, kind, stamp) of an answer's name, or None when the name is not an
    answer's: the whole name must match, the extension is fixed by the kind, and
    the stamp must be a real date and time."""
    m = ANSWER.fullmatch(name)
    if m and KINDS[m['kind']] == m['ext'] and real_stamp(m['stamp']):
        return m['key'], m['kind'], m['stamp']
    return None


def answers_of(names, key):
    """The key's answer names, oldest first: the stamp in the name, then the whole
    name, only so the order is stable; the pack's tie rule, not this order, says what
    a shared second means. Only a name whose captured key equals this key exactly
    counts: another key's answer, a longer key, or a name that is not an answer's
    never does."""
    found = []
    for name in names:
        pp = parts(name)
        if pp and pp[0] == key:
            found.append((pp[2], name))
    found.sort()
    return [name for _, name in found]


def newest_of(answers):
    """The key's newest answers' stamp and kinds, as (stamp, kinds): no stamp and no
    kinds when there is no answer. Two answers of one kind in the newest second count
    as that kind; two of different kinds leave the verdict unclear, and this step
    settles neither: a new answer, named one second later, does."""
    if not answers:
        return None, set()
    stamp = parts(answers[-1])[2]
    kinds = {parts(n)[1] for n in answers if parts(n)[2] == stamp}
    return stamp, kinds


def next_stamp(after, now, wait):
    """The UTC stamp for a new answer: the later of now and one second after the
    key's newest answer, whatever its kind, so the new answer is never named before
    an answer that already exists, even one whose time is later than now (a clock set
    ahead on another device). The next second is waited for when it is the chosen
    time; a second further out is taken as it is, without waiting for it."""
    then = now if after is None else max(now, after)
    ahead = (then - now).total_seconds()
    if 0 < ahead <= 1.0:
        wait(ahead)
    return then.strftime('%Y%m%d-%H%M%S')


def name_for(names, key, kind, stamp, draw):
    """The answer's file name: 4 lowercase hex drawn until the lane holds no name of
    it. None when every one of DRAWS draws hit a name the lane already holds."""
    taken = set(answers_of(names, key))
    for _ in range(DRAWS):
        name = f'{key}.{kind}-{stamp}-{draw()}.{KINDS[kind]}'
        if name not in taken:
            return name
    return None


def at_of(stamp):
    """The at that equals the stamp, in the form YYYY-MM-DDTHH:MM:SSZ, built from the
    stamp's own digits, so a year before 1000 keeps its four."""
    return (f'{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}'
            f'T{stamp[9:11]}:{stamp[11:13]}:{stamp[13:15]}Z')


def draw_hex():
    """4 random lowercase hex. Random is enough: the never-earlier rule already
    orders the key's answers, and the hex separate two names that share a stamp."""
    return ''.join(random.choices(HEX, k=4))


def decide(names, key, kind, now, wait, draw):
    """The line for one answer, as a dict: write false with the newest answer when
    the key's newest answers are already all of this kind, or write true with a name
    and its at. None when no free name could be drawn, NO_LATER when the newest
    answer is at the last valid time and a change of verdict has no later second."""
    answers = answers_of(names, key)
    stamp, kinds = newest_of(answers)
    if stamp is not None and kinds == {kind}:
        return {'write': False, 'newest': answers[-1], 'at': at_of(stamp)}
    if stamp == LAST_STAMP:
        return NO_LATER
    after = None
    if stamp is not None:
        after = datetime.strptime(stamp, '%Y%m%d-%H%M%S').replace(
            tzinfo=timezone.utc) + timedelta(seconds=1)
    chosen = next_stamp(after, now, wait)
    name = name_for(names, key, kind, chosen, draw)
    if name is None:
        return None
    return {'write': True, 'name': name, 'at': at_of(chosen)}


def read_names(stdin):
    """The names on standard input: its bytes decoded as UTF-8, split at line feed
    only, one carriage return dropped from the end of each (Windows line ends), and
    empty names dropped. Any other character stays inside its name."""
    lines = stdin.buffer.read().decode('utf-8').split('\n')
    names = [n[:-1] if n.endswith('\r') else n for n in lines]
    return [n for n in names if n]


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2:
        print("this step takes the report's key and the kind of answer; nothing is written")
        return 2
    key, kind = args
    if len(key) > KEY_MAX or not KEY.fullmatch(key):
        print("the report's key is not one this step can use; nothing is written")
        return 2
    if kind not in KINDS:
        print('the kind of answer is not one this step can use; nothing is written')
        return 2
    try:
        names = read_names(sys.stdin)
    except Exception:
        # Whatever goes wrong: no stream, a closed one, or bytes that are not UTF-8.
        # A name is never skipped; the whole reading is refused.
        print('the names could not be read; nothing is written')
        return 2
    out = decide(names, key, kind,
                 datetime.now(timezone.utc), time.sleep, draw_hex)
    if out is None:
        print('no free name could be drawn; nothing is written')
        return 2
    if out == NO_LATER:
        print('the newest answer is at the last valid time; nothing is written')
        return 2
    print(json.dumps(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())

```
