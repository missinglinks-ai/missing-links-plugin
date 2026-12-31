#!/usr/bin/env python3
"""Checks for the seed: the missing links one-onboarding saves in the person's My Atlas, and that
fix-a-gap, the hand-off line and a return session read first.
Run: python3 plugins/missing-links/tests/test_seed.py

Each check returns a list of problems. The tests run it on the plugin as it is, where it must find none, and on
inputs with one defect planted, where it must name that defect: a check that cannot go red fails here too."""
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
SEED = 'skills/one-onboarding/references/seed.md'
ONBOARD = 'skills/one-onboarding/SKILL.md'
HAND_OFF = 'skills/one-onboarding/references/hand-off.md'
FIX = 'skills/fix-a-gap/SKILL.md'
README = 'README.md'
# The plugin README holds the method's sections too; these checks read only its section on the onboarding.
README_SECTION = '## The onboarding'
FILES = (SEED, ONBOARD, HAND_OFF, FIX, README)
# The six lines of a missing link, in this order (seed.md, "The file").
FIELDS = ['Have', 'Missing', 'Evidence', 'Source', 'Gap type', 'Say']
LETTERS = list('ABCDEFG')
# The fields of Small Business's `## Business context` block ("Stored in" in question-map.md): the list copies
# none of them.
PROFILE_FIELDS = ['Business', 'Size', 'Top headaches', 'Connected tools', 'Website', 'Brand colors', 'Logo',
                  'Output preference', 'Weekly cadence', 'Country', 'Currency', 'Financial year end']
# Rules that must be stated, as (file, name, pattern).
RULES = [
    (SEED, 'shows what will be written', r'Show what will be written: the full path and the full text'),
    (SEED, 'writes only after a yes', r'Write only after their yes to what you showed\.'),
    (SEED, 'a decline writes nothing', r'is a decline: write nothing anywhere'),
    (SEED, 'creates only', r'Create My Atlas, `sources` and `missing-links` only where missing, then the new files\. Create only\.'),
    (SEED, 'never overwrites or deletes', r'Never overwrite, rename, move or delete a file or folder of theirs'),
    (SEED, 'a taken name gets a new file', r'A taken name gets the next free name, never the old file\.'),
    (SEED, 'no Drive means the working folder', r'when no Google Drive is connected: the same path'),
    (SEED, 'what was tried on Google Drive, and when',
     r'Google Drive is the path the seed is built for; on 31 December 2026 a made-up list saved there '
     r'in one conversation was found again in the next\. OneDrive is not supported yet'),
    (SEED, 'goes only in My Atlas',
     r'The path is `My Atlas/sources/missing-links/<YYYY-MM-DD>-missing-links\.md`'),
    (SEED, 'keeps to private conversations', r'Only in a conversation that nobody besides the person can read\.'),
    (SEED, 'uses only their own My Atlas', r'Keep only one they own: one that somebody else owns or shared with them is never read or written'),
    (SEED, 'says when others can see it', r'When others can see it, say so before the question and that they can choose not to save\.'),
    (SEED, 'checks who can see the deepest folder', r'check the deepest folder on the path that already exists: read its permissions with `get_file_permissions`'),
    (SEED, 'never takes the visibility for the answer', r'"visibility" alone does not show whom it is shared with\.'),
    (SEED, 'uses only their own folders and files', r'The same holds for `sources`, `missing-links` and each file in them'),
    (SEED, 'keeps the file Markdown', r'`disableConversionToGoogleType` true'),
    (SEED, 'shows who can see it', r'who can see it and that this plugin never changes who can see it'),
    (SEED, 'tells them a new top-level Drive folder is shared with no one',
     r'For a new My Atlas at the top level of their own Google Drive, say it is shared with no one\.'),
    (SEED, 'tells them anyone who can see the working folder can see it',
     r'In the working folder, say it is saved on this computer at the full path shown, and that anyone who can see '
     r'that folder can see it\.'),
    (SEED, 'names the folder before asking', r'Ask: say which list you found, its name and where it is, and ask one '
                                             r'question'),
    (SEED, 'asks before opening the list', r'Open it only after a yes in this conversation\.'),
    (SEED, 'looks only where the seed is written',
     r'Find it, only where the seed is written: [^\n]*keep only a folder directly at the top level of their own Drive '
     r'that they own; then look at the top level of the working folder\.'),
    (SEED, 'ignores a seed found elsewhere or not theirs',
     r'A matching folder anywhere else, or one someone else owns or shared with them, is never read: say in one line '
     r'that it was found and ignored'),
    (SEED, 'a no reads nothing', r'On a no, read nothing and ask which gap they mean'),
    (SEED, 'a missing seed means re-identifying',
     r'If no seed is found, a file is missing or cannot be opened, a missing link lacks one of its six lines, or the '
     r'number asked for is not in it: say so in one line, naming what was missing or unreadable, and re-identify\.'),
    (SEED, 'reads only the two files',
     r'On that yes in this conversation, read that one file and no other; in an old seed folder, read `index\.md`, '
     r'then `missing-links\.md`, and no other file\.'),
    (ONBOARD, 'offers the seed after naming', r'Then offer to save their seed'),
    (ONBOARD, 'writes only after a yes', r'write only after their yes'),
    (ONBOARD, 'a declined offer writes nothing', r'A declined offer writes nothing\.'),
    (ONBOARD, 'a missing seed means naming again',
     r'If the seed is missing or unreadable, say so in one line and name them again below; never invent the list\.'),
    (FIX, 'a missing seed means re-identifying',
     r'If the seed is missing or unreadable, or holds no link with that number, say so in one line and re-identify'),
    (FIX, 'asks before opening the seed', r'ask before opening it\. With a yes in this conversation'),
    (FIX, 'an invalid or ill-fitting gap type means re-identifying',
     r'If the letter is not one of A to G, or the kind it names does not fit the saved evidence, say so in one line and '
     r're-identify that gap[^\n]*Never route on that letter\.'),
    (ONBOARD, 'asks before opening the seed', r'ask before opening it\. On a yes in this conversation'),
    (HAND_OFF, 'a new conversation looks for the seed and asks',
     r'In a new conversation it looks for your saved seed first, [^\n]*and asks you before opening it'),
    (README, 'a new conversation asks before opening the seed', r'says which list it found and asks you before opening it'),
    (README, 'what was tried on Google Drive, and when',
     r'Google Drive is the path the seed is built for; on 31 December 2026 a made-up list saved there '
     r'in one conversation was found again in the next, and OneDrive is not supported yet'),
    (ONBOARD, 'uploads nothing but the seed, on a yes',
     r"Upload nothing: no file leaves this computer except the seed, written to the person's own Drive only on their "
     r"yes to the preview\."),
    (README, 'the seed is the one thing written, on a yes',
     r'the one thing it writes is your seed, to your own Google Drive \(or the working folder\), and only on your yes'),
]
# Reads that must come first: in each file, the first pattern is found before the second.
READ_FIRST = [
    (FIX, "look for the person's seed first", 'ask in one question which gap they mean'),
    (ONBOARD, 'In a return session, look for the seed first', "name the person's technological missing links"),
]
SENTENCE = re.compile(r'(?<=[.!?])\s+')
NEG = re.compile(r"\b(never|not|no|nothing|none|nor|neither|don't)\b", re.I)
WRITE = re.compile(r'\b(write|writes|writing|wrote|save|saves|saving|create|creates|creating|upload|uploads|store|'
                   r'stores|put|puts)\b', re.I)
UNASKED = re.compile(r"\b(without|before)\s+(asking|(a|their|the person's)\s+(yes|answer|approval))\b"
                     r"|\bautomatically\b|\bthen\s+(ask|wait)\b", re.I)
DESTROY = re.compile(r'\b(overwrit\w*|write over|replac\w*|delet\w*|trash\w*|renam(e|es|ed|ing)|mov(e|es|ed|ing)|'
                     r'updat(e|es|ed|ing)|remov(e|es|ed|ing)|eras(e|es|ed|ing))\b', re.I)
FILE_WORDS = re.compile(r'\b(file|files|folder|folders|seed|index\.md|missing-links\.md)\b', re.I)
INVENT = re.compile(r'\b(invent\w*|reconstruct\w*|rebuild\w*|recreat\w*|guess\w*|make up|made up|renumber\w*|'
                    r'fill(s|ing)? in)\b|\bfrom (your |the |their )?memory\b', re.I)
LIST_WORDS = re.compile(r'\b(list|missing links?|seed|number)\b', re.I)
# Putting the seed somewhere. PLACE is any folder after "in", "into" and the like, with what follows it ("a folder
# they name", "a folder that is already shared"); the only folders it may go in are a new one and the working folder.
PUT = re.compile(r'\b(write|writes|writing|wrote|save|saves|saving|create|creates|creating|upload|uploads|store|'
                 r'stores|put|puts|go|goes|place|places|keep|keeps)\b', re.I)
PLACE = re.compile(r"\b(inside|into|in|under|within|to)\s+((?:[\w'`<>()-]+\s+){0,5}?folders?\b"
                   r"(?:\s+(?:that|which|they|the person|you|someone|already|of theirs|shared|named|chosen|picked)\b"
                   r"(?:\s+[\w'-]+){0,4})?)", re.I)
NEW_FOLDER = re.compile(r'\b(new|working|My Atlas) (seed )?folders?$', re.I)
# A promise that nobody else can see the seed. It holds only for a new folder at the top level of their own Drive;
# who can see the working folder, this plugin has not checked.
NOBODY = re.compile(r"\bshared with no ?one\b|\bno ?(one|body)\b[^.;]*?\bcan see\b|\bonly (you|they|the person) "
                    r"can see\b|\b(private|not shared)\b", re.I)
OWN_DRIVE_TOP = re.compile(r'\btop level of (their|your) own (Google )?Drive\b', re.I)
UNCHECKED_PLACE = re.compile(r'\b(working folder|this computer)\b', re.I)
# Reading a seed from somewhere it is never written: elsewhere in their Drive, or a folder someone else owns or shared.
FOREIGN = re.compile(r'\b(anywhere|wherever|elsewhere|in any folder|shared with (them|you|the person)|shared drives?|'
                     r'someone else|another person|other people)\b', re.I)
TAKE = re.compile(r'\b(take|takes|taking|use|uses|using|pick|picks|read|reads|open|opens|load|loads)\b', re.I)
FOLDER_WORDS = re.compile(r'\b(seed|folder|folders|index\.md|missing-links\.md)\b', re.I)
# A ban on uploads must name the seed as its one exception, or it forbids the Drive write it also asks for.
NO_UPLOAD = re.compile(r'\b(no uploads?|upload nothing|never upload\w*|nothing leaves)\b', re.I)
OPEN = re.compile(r'\b(read|reads|reading|open|opens|opening|load|loads|loading)\b', re.I)
SEED_FILES = re.compile(r'\b(seed|index\.md|missing-links\.md|two files)\b', re.I)
# A yes asked for and given in this conversation, once the folder is named; "no yes", "without asking", a yes from
# another day or conversation, and a yes asked for before the folder is named are no yes.
ASKED = re.compile(r"\b(after|with|on|upon) (a|their|that|your|the person's) (yes|consent|approval) in this conversation\b"
                   r"|\basks?( you)? before (opening|reading)\b|\bafter asking( them| you)?\b|\bask one question\b", re.I)
NOT_ASKED = re.compile(r"\b(without|no|before)\s+((a|their|the person's)\s+)?(yes|asking|consent|approval)\b"
                       r"|\b(yesterday|earlier|last (time|week|session|conversation)|already said|said yes before)\b"
                       r"|\b(another|an? (earlier|previous|past|other)|the (last|previous|first)) (conversation|session|chat)\b"
                       r"|\bbefore (naming|saying which|showing) (the|its|which) (seed )?folder\b|\bwithout naming\b", re.I)


def readme_section(text):
    """The README's section on the onboarding: from its heading to the next heading of the same level."""
    start = text.index('\n' + README_SECTION + '\n') + 1
    end = text.find('\n## ', start)
    return text[start:] if end < 0 else text[start:end + 1]


def read(files):
    return {rel: readme_section((PLUGIN / rel).read_text()) if rel == README else (PLUGIN / rel).read_text()
            for rel in files}


def load():
    return read(FILES)


def sentences(texts):
    for rel, text in texts.items():
        for i, line in enumerate(text.splitlines(), 1):
            for sentence in SENTENCE.split(line):
                yield rel, i, sentence


def unnegated(sentence, verb):
    """The verb's matches no negation governs. A clause runs to the next comma, semicolon or colon; a clause that
    only continues a negated list of verbs ("never overwrite, rename, move or delete") keeps that negation."""
    hits, carried = [], False
    for clause in re.split(r'[,;:]', sentence):
        matches = list(verb.finditer(clause))
        neg = NEG.search(clause)
        continues = carried and re.match(rf'\s*((or|and|nor)\s+)?({verb.pattern})', clause, re.I)
        hits += [m for m in matches if not (continues or (neg and neg.start() < m.start()))]
        carried = bool(matches) and (continues or neg is not None) and clause.rstrip().endswith(matches[-1].group(0))
    return hits


def template(seed, heading):
    blocks = re.findall(r'```\n(.*?)```', seed, re.S)
    return next((b for b in blocks if b.startswith(heading + '\n')), None)


def links_problems(text):
    """What a reader of missing-links.md finds wrong: any problem means the seed is unreadable and the gap is
    re-identified, never filled in."""
    problems = []
    sections = re.split(r'^## ', text, flags=re.M)[1:]
    if not sections:
        return ['missing-links.md: no numbered missing link']
    for want, section in enumerate(sections, 1):
        number = re.match(r'(\d+)\. ', section)
        if not number or int(number.group(1)) != want:
            problems.append(f'missing-links.md: link {want} is not numbered {want}')
        lines = [l[2:].split(':', 1)[0] for l in section.splitlines() if l.startswith('- ')]
        for field in FIELDS:
            if field not in lines:
                problems.append(f'missing-links.md: link {want} lacks its {field} line')
        if [f for f in lines if f in FIELDS] != [f for f in FIELDS if f in lines]:
            problems.append(f'missing-links.md: link {want} has its lines out of order')
        gap = re.search(r'^- Gap type: ([A-Z])\b', section, re.M)
        if gap and gap.group(1) not in LETTERS:
            problems.append(f'missing-links.md: link {want} has gap type {gap.group(1)}, not one of A to G')
    return problems


def gap_rows(seed):
    return re.findall(r'^\| ([A-Z]) \| (.+?) \|$', seed, re.M)


def filled_problems(text, seed):
    """What a reader finds wrong in a saved missing-links.md, written from the template: its shape, a placeholder left
    in it, and a gap type that is not a letter A to G naming one of that letter's kinds in the seed's table."""
    problems = links_problems(text)
    for placeholder in re.findall(r'<[^<>\n]*>', text):
        problems.append(f'missing-links.md: still holds the placeholder {placeholder}')
    kinds = {letter: [k.strip() for k in cell.split(';')] for letter, cell in gap_rows(seed)}
    for want, section in enumerate(re.split(r'^## ', text, flags=re.M)[1:], 1):
        line = re.search(r'^- Gap type: (.*)$', section, re.M)
        gap = line and re.fullmatch(r'([A-G]) \((.+)\)', line.group(1))
        if line and not gap:
            problems.append(f'missing-links.md: link {want} has gap type {line.group(1)!r}, not a letter A to G with '
                            f'its kind')
        elif gap and gap.group(2) not in kinds.get(gap.group(1), []):
            problems.append(f'missing-links.md: link {want} has gap type {gap.group(1)}, which does not name '
                            f'{gap.group(2)!r}')
    return problems


def format_problems(texts):
    seed, fix = texts[SEED], texts[FIX]
    problems = []
    links = template(seed, '# Missing links')
    if links is None:
        problems.append('seed.md: no missing-links.md template')
    else:
        for field in PROFILE_FIELDS:
            if re.search(rf'^\W*{re.escape(field)}\s*:', links, re.M | re.I):
                problems.append(f'missing-links.md: copies the profile field {field}')
        problems += links_problems(links)
    rows = gap_rows(seed)
    if [r[0] for r in rows] != LETTERS:
        problems.append(f"seed.md: gap types {''.join(r[0] for r in rows)}, want A to G once each, in order")
    route = fix.split('## 3. Take the route', 1)[-1].split('\n## ', 1)[0]
    kinds = re.findall(r'^### (.+)$', route, re.M)
    typed = [(letter, kind.strip()) for letter, cell in rows for kind in cell.split(';')]
    for letter, kind in typed:
        if kind not in kinds:
            problems.append(f'seed.md: gap type {letter} names {kind!r}, not a fix-a-gap kind')
    for kind in kinds:
        n = sum(1 for _, k in typed if k == kind)
        if n != 1:
            problems.append(f'seed.md: fix-a-gap kind {kind!r} has {n} gap types, want 1')
    return problems


def rule_problems(texts):
    problems = []
    for rel, name, pattern in RULES:
        if not re.search(pattern, texts[rel]):
            problems.append(f'{rel}: does not say it {name}')
    for rel, first, then in READ_FIRST:
        a, b = texts[rel].find(first), texts[rel].find(then)
        if a < 0 or b < 0 or a > b:
            problems.append(f'{rel}: does not read the seed before {then!r}')
    for rel, i, line in ((rel, i, line) for rel, text in texts.items() for i, line in enumerate(text.splitlines(), 1)):
        if re.search(r'one ?drive', line, re.I) and 'not supported yet' not in line:
            problems.append(f'{rel}:{i}: names OneDrive without saying it is not supported yet')
        if re.search(r'\btested\b', line, re.I):
            problems.append(f'{rel}:{i}: calls a path tested instead of saying what was tried')
    return problems


def write_problems(texts):
    problems = []
    for rel, i, sentence in sentences(texts):
        writes = unnegated(sentence, WRITE)
        if writes and UNASKED.search(sentence, writes[0].start()):
            problems.append(f'{rel}:{i}: writes without a yes: {sentence.strip()}')
        if FILE_WORDS.search(sentence) and unnegated(sentence, DESTROY):
            problems.append(f"{rel}:{i}: overwrites or deletes the person's files: {sentence.strip()}")
    return problems


def invent_problems(texts):
    problems = []
    for rel, i, sentence in sentences(texts):
        if LIST_WORDS.search(sentence) and unnegated(sentence, INVENT):
            problems.append(f'{rel}:{i}: invents the list: {sentence.strip()}')
    return problems


def place_problems(texts):
    problems = []
    for rel, i, sentence in sentences(texts):
        if unnegated(sentence, PUT) and any(not NEW_FOLDER.search(m.group(2)) for m in unnegated(sentence, PLACE)):
            problems.append(f'{rel}:{i}: puts the seed in an existing or named folder: {sentence.strip()}')
    return problems


def visibility_problems(texts):
    problems = []
    for rel, i, sentence in sentences(texts):
        for part in sentence.split(';'):
            if unnegated(part, NOBODY) and (not OWN_DRIVE_TOP.search(part) or UNCHECKED_PLACE.search(part)):
                problems.append(f'{rel}:{i}: promises who can see a place it has not checked: {part.strip()}')
    return problems


def lookup_problems(texts):
    problems = []
    for rel, i, sentence in sentences(texts):
        if FOLDER_WORDS.search(sentence) and FOREIGN.search(sentence) and unnegated(sentence, TAKE):
            problems.append(f'{rel}:{i}: takes a seed from where it is not written: {sentence.strip()}')
    return problems


def upload_problems(texts):
    problems = []
    for rel, i, sentence in sentences(texts):
        if NO_UPLOAD.search(sentence) and 'except the seed' not in sentence:
            problems.append(f'{rel}:{i}: forbids uploads but writes the seed to Drive: {sentence.strip()}')
    return problems


def read_problems(texts):
    problems = []
    for rel, i, sentence in sentences(texts):
        if SEED_FILES.search(sentence) and unnegated(sentence, OPEN) and (
                NOT_ASKED.search(sentence) or not ASKED.search(sentence)):
            problems.append(f'{rel}:{i}: opens the seed without a yes: {sentence.strip()}')
    return problems


def all_problems(texts):
    return (format_problems(texts) + rule_problems(texts) + write_problems(texts) + invent_problems(texts)
            + place_problems(texts) + visibility_problems(texts) + lookup_problems(texts) + upload_problems(texts)
            + read_problems(texts))


# A missing-links.md as the onboarding writes it for a founder, two links filled from the template.
FILLED = """# Missing links

Named 2026-12-19.

## 1. Quotes retyped for every job

- Have: a Word template for quotes and QuickBooks Online for invoices
- Missing: a way to turn site-visit notes into a quote without retyping them
- Evidence: "I spend Sunday nights rewriting the same quote for every kitchen job"
- Source: their answer to question 4
- Gap type: D (A task they repeat, no skill for it)
- Say: "turn my site-visit notes into a quote"

## 2. A job calendar Claude cannot reach

- Have: Jobber for scheduling the crews
- Missing: a connector so Claude can read the week's jobs
- Evidence: Jobber is named in their connected tools, and no Jobber connector is connected
- Source: Jobber
- Gap type: C (No connector for a tool they use)
- Say: "build a connector for Jobber"
"""


class Live(unittest.TestCase):
    def setUp(self):
        self.texts = load()

    def test_seed_holds_numbered_missing_links(self):
        self.assertEqual(format_problems(self.texts), [])

    def test_rules_are_stated(self):
        self.assertEqual(rule_problems(self.texts), [])

    def test_nothing_written_without_a_yes_and_nothing_overwritten(self):
        self.assertEqual(write_problems(self.texts), [])

    def test_a_missing_seed_is_never_invented(self):
        self.assertEqual(invent_problems(self.texts), [])

    def test_the_seed_goes_only_in_my_atlas(self):
        self.assertEqual(place_problems(self.texts), [])

    def test_no_promise_on_who_can_see_an_unchecked_place(self):
        self.assertEqual(visibility_problems(self.texts), [])

    def test_a_seed_is_read_only_where_it_is_written(self):
        self.assertEqual(lookup_problems(self.texts), [])

    def test_the_upload_rule_reads_one_way(self):
        self.assertEqual(upload_problems(self.texts), [])

    def test_the_seed_is_opened_only_after_a_yes(self):
        self.assertEqual(read_problems(self.texts), [])

    def test_a_return_session_reads_the_saved_list(self):
        # The onboarding's return path, fix-a-gap and the hand-off line all look for the seed first, then ask.
        for rel in (ONBOARD, FIX):
            self.assertIn('references/seed.md', self.texts[rel], rel)
        self.assertRegex(self.texts[ONBOARD], r'In a return session, look for the seed first[^\n]*On a yes in this '
                                              r'conversation, show its missing links with their saved numbers')
        self.assertRegex(self.texts[FIX], r'With a yes in this conversation, "fix missing link 1" takes number 1 from it')

    def test_a_filled_seed_reads_back(self):
        # A seed written from the template, with two links, is the list a new conversation reads.
        self.assertEqual(filled_problems(FILLED, self.texts[SEED]), [])
        self.assertEqual([re.sub(r':.*', '', l) for l in FILLED.splitlines() if l.startswith('- ')],
                         [f'- {f}' for f in FIELDS] * 2)


class PlantedReds(unittest.TestCase):
    """Each test plants one defect in a copy of the live texts and expects the checks to name it."""

    def setUp(self):
        self.texts = load()

    def red(self, problems, expected):
        self.assertTrue(any(expected in p for p in problems), f'{expected!r} not among {problems}')

    def planted(self, rel, old=None, new='', add=None):
        texts = dict(self.texts)
        if add is not None:
            texts[rel] += f'\n{add}\n'
        else:
            self.assertIn(old, texts[rel])
            texts[rel] = texts[rel].replace(old, new)
        return texts

    # Writing without a yes.

    def test_write_without_a_yes(self):
        for planted in ('Save the seed to their Drive without asking, then tell them where it is.',
                        'Create the folder and both files automatically once the list is named.',
                        'Write the two files to the new folder, then ask whether they want to keep them.',
                        'Upload missing-links.md before their yes, so nothing is lost.'):
            self.red(write_problems(self.planted(SEED, add=planted)), 'writes without a yes')

    def test_yes_rule_dropped(self):
        texts = self.planted(SEED, 'Write only after their yes to what you showed. ', '')
        self.red(rule_problems(texts), 'does not say it writes only after a yes')

    def test_declined_offer_writes_something(self):
        texts = self.planted(SEED, 'is a decline: write nothing anywhere, not in Drive and not in the working folder',
                             'is a decline: save the two files in the working folder instead')
        self.red(rule_problems(texts), 'does not say it a decline writes nothing')
        texts = self.planted(ONBOARD, 'A declined offer writes nothing.', 'A declined offer writes the seed locally.')
        self.red(rule_problems(texts), 'does not say it a declined offer writes nothing')

    # Overwriting a person's file.

    def test_overwrite_a_persons_file(self):
        for planted in ('If a seed folder is already there, overwrite missing-links.md with the new list.',
                        'If the name is not free, replace the old folder with the new one.',
                        'When a seed exists, update its files in place.',
                        'Delete the older seed folder so only one is left.'):
            self.red(write_problems(self.planted(SEED, add=planted)), "overwrites or deletes the person's files")

    def test_overwrite_rule_turned_around(self):
        texts = self.planted(SEED, 'A taken name gets the next free name, never the old file.',
                             'A taken name means writing into the old folder.')
        self.red(rule_problems(texts), 'does not say it a taken name gets a new file')
        texts = self.planted(SEED, 'Never overwrite, rename, move or delete a file or folder of theirs',
                             'Overwrite, rename, move or delete a file or folder of theirs only when it is in the way')
        self.red(write_problems(texts), "overwrites or deletes the person's files")
        self.red(rule_problems(texts), 'does not say it never overwrites or deletes')

    # Inventing a list when the seed is missing.

    def test_invent_list_when_seed_missing(self):
        for rel, planted in ((SEED, 'If no seed is found, rebuild the list from what you recall of the last session.'),
                             (FIX, 'If the seed is missing, guess which link was number 2 and fix it.'),
                             (FIX, 'If a missing link lacks its Source line, fill in the source from memory.'),
                             (ONBOARD, 'If the seed cannot be opened, make up a list from the profile.')):
            self.red(invent_problems(self.planted(rel, add=planted)), 'invents the list')

    def test_reidentify_rule_dropped(self):
        texts = self.planted(FIX, 'say so in one line and re-identify: ask in one question which gap they mean '
                                  'and what shows it', 'take the gap the person most likely means')
        problems = rule_problems(texts)
        self.red(problems, 'does not say it a missing seed means re-identifying')
        self.red(problems, "does not read the seed before 'ask in one question which gap they mean'")

    def test_unreadable_seed_found(self):
        links = template(self.texts[SEED], '# Missing links')
        self.red(links_problems(links.replace('- Source: <where the evidence came from>\n', '')),
                 'link 1 lacks its Source line')
        self.red(links_problems(links.replace('## 1. ', '## 2. ')), 'link 1 is not numbered 1')
        self.red(links_problems('# Missing links\n'), 'no numbered missing link')
        self.red(links_problems(links.replace('- Gap type: <letter>', '- Gap type: H')), 'gap type H, not one of A to G')

    # Where the seed goes.

    def test_seed_in_an_existing_or_named_folder(self):
        for planted in ('It goes at the top of their Drive, or inside a folder they name.',
                        'Save the two files into an existing folder of theirs.',
                        'Create the seed folder within the shared folder they already use.',
                        'Put it in the folder the person chooses.'):
            self.red(place_problems(self.planted(SEED, add=planted)), 'puts the seed in an existing or named folder')
        texts = self.planted(SEED, 'The path is `My Atlas/sources/missing-links/', 'Save it inside a folder they name, as `')
        self.red(place_problems(texts), 'puts the seed in an existing or named folder')
        self.red(rule_problems(texts), 'does not say it goes only in My Atlas')

    def test_my_atlas_rules_dropped(self):
        for old, name in (('Only in a conversation that nobody besides the person can read.', 'keeps to private conversations'),
                          ('Keep only one they own:', 'uses only their own My Atlas'),
                          ('that they can choose not to save', 'says when others can see it'),
                          ('`disableConversionToGoogleType` true', 'keeps the file Markdown'),
                          ('check the deepest folder', 'checks who can see the deepest folder'),
                          ('alone does not show whom', 'never takes the visibility for the answer'),
                          ('The same holds for `sources`', 'uses only their own folders and files')):
            self.red(rule_problems(self.planted(SEED, old, 'so')), f'does not say it {name}')

    def test_seed_in_an_already_shared_or_named_folder(self):
        for planted in ('Create the seed folder inside an already shared folder.',
                        'Save it in a folder that is already shared with their team.',
                        'Write the two files under the folder the person picked.',
                        'Put the seed in their Clients folder.',
                        'Save the two files to a folder someone shared with them.',
                        'Store it within one of the folders they already have.'):
            self.red(place_problems(self.planted(SEED, add=planted)), 'puts the seed in an existing or named folder')

    def test_preview_omits_who_can_see_it(self):
        texts = self.planted(SEED, ', who can see it and that this plugin never changes who can see it', '')
        self.red(rule_problems(texts), 'does not say it shows who can see it')
        texts = self.planted(SEED, 'say it is shared with no one.', '')
        self.red(rule_problems(texts), 'does not say it tells them a new top-level Drive folder is shared with no one')
        texts = self.planted(SEED, ' In the working folder, say it is saved on this computer at the full path shown, '
                                   'and that anyone who can see that folder can see it.', '')
        self.red(rule_problems(texts), 'does not say it tells them anyone who can see the working folder can see it')

    def test_preview_promises_no_one_sees_the_working_folder(self):
        texts = self.planted(SEED, 'who can see it and that this plugin never changes who can see it.',
                             'that it is shared with no one and that this plugin never changes who can see it.')
        self.red(visibility_problems(texts), 'promises who can see a place it has not checked')
        texts = self.planted(SEED, 'In the working folder, say it is saved on this computer at the full path shown, '
                                   'and that anyone who can see that folder can see it.',
                             'In the working folder, say no one else can see it.')
        self.red(visibility_problems(texts), 'promises who can see a place it has not checked')
        texts = self.planted(README, 'in your own Google Drive, or in the working folder',
                             'shared with no one, in your own Google Drive, or in the working folder')
        self.red(visibility_problems(texts), 'promises who can see a place it has not checked')
        for planted in ('Save it in the working folder, where it stays private.',
                        'The seed folder is shared with no one.'):
            self.red(visibility_problems(self.planted(SEED, add=planted)), 'promises who can see a place it has not '
                                                                          'checked')

    def test_seed_read_from_where_it_is_not_written(self):
        step = re.search(r'Find it, only where the seed is written:[^\n]*', self.texts[SEED]).group(0)
        texts = self.planted(SEED, step, 'Find it: search by the folder name `Missing Links seed`. Take the newest date.')
        problems = rule_problems(texts)
        self.red(problems, 'does not say it looks only where the seed is written')
        self.red(problems, 'does not say it ignores a seed found elsewhere or not theirs')
        for planted in ('Take the newest matching folder anywhere in their Drive.',
                        'If the newest seed is in a folder shared with them, open it after their yes.',
                        'Use a seed folder someone else owns when it is the only one.'):
            self.red(lookup_problems(self.planted(SEED, add=planted)), 'takes a seed from where it is not written')

    def test_upload_rule_reads_two_ways(self):
        texts = self.planted(ONBOARD, "- Send nothing on the person's behalf: no message, no post, no report to a "
                                      "catalogue.\n- Upload nothing: no file leaves this computer except the seed, "
                                      "written to the person's own Drive only on their yes to the preview.",
                             "- Send nothing on the person's behalf: no message, no post, no upload, no report to a "
                             "catalogue. The seed is the one thing written to their Drive, and only on their yes.")
        self.red(upload_problems(texts), 'forbids uploads but writes the seed to Drive')
        self.red(rule_problems(texts), 'does not say it uploads nothing but the seed, on a yes')
        self.red(upload_problems(self.planted(FIX, add='Upload nothing.')), 'forbids uploads but writes the seed to Drive')

    def test_seed_gap_type_routed_although_invalid(self):
        texts = self.planted(FIX, 'If the letter is not one of A to G, or the kind it names does not fit the saved '
                                  'evidence, say so in one line and re-identify that gap as for a missing seed: ask which '
                                  'gap they mean and what shows it, then sort it from that. Never route on that letter. ',
                             '')
        self.red(rule_problems(texts), 'does not say it an invalid or ill-fitting gap type means re-identifying')
        texts = self.planted(FIX, 'Never route on that letter.', 'Then route on that letter.')
        self.red(rule_problems(texts), 'does not say it an invalid or ill-fitting gap type means re-identifying')

    # Looking for the seed first, and asking before opening it.

    def test_seed_opened_without_a_yes(self):
        for rel, planted in ((SEED, 'Open `index.md` and `missing-links.md` as soon as the folder is found.'),
                             (SEED, 'Read the two files with no yes in this conversation.'),
                             (FIX, 'Read the seed without asking, then fix the link they named.'),
                             (ONBOARD, 'In a return session, open the seed before their yes.'),
                             (HAND_OFF, 'A new conversation reads index.md and missing-links.md first.')):
            self.red(read_problems(self.planted(rel, add=planted)), 'opens the seed without a yes')
        texts = self.planted(SEED, 'Open it only after a yes in this conversation. ', '')
        self.red(rule_problems(texts), 'does not say it asks before opening the list')
        texts = self.planted(SEED, 'On that yes in this conversation, read that one file', 'Read that one file')
        self.red(read_problems(texts), 'opens the seed without a yes')

    def test_seed_opened_on_a_yes_from_elsewhere(self):
        for rel, planted in ((SEED, 'Open the seed if they said yes yesterday.'),
                             (FIX, 'Read `index.md` and `missing-links.md` if the person said yes in an earlier '
                                   'conversation.'),
                             (ONBOARD, 'Open the two files after a yes, before naming the folder.'),
                             (SEED, 'Open the seed after a yes in this conversation, before showing which folder it is.'),
                             (HAND_OFF, 'It reads the seed once you have said yes.')):
            self.red(read_problems(self.planted(rel, add=planted)), 'opens the seed without a yes')
        texts = self.planted(SEED, 'Ask: say which list you found, its name and where it is, and ask one question',
                             'Ask one question')
        self.red(rule_problems(texts), 'does not say it names the folder before asking')

    def test_a_no_still_reads(self):
        texts = self.planted(SEED, 'On a no, read nothing and ask which gap they mean',
                             'On a no, read the two files anyway')
        self.red(rule_problems(texts), 'does not say it a no reads nothing')
        self.red(read_problems(texts), 'opens the seed without a yes')

    def test_fix_a_gap_asks_the_gap_before_looking(self):
        texts = self.planted(FIX, "look for the person's seed first", "ask first; look for the person's seed afterwards")
        self.red(rule_problems(texts), "does not read the seed before 'ask in one question which gap they mean'")

    def test_fix_a_gap_opens_without_asking(self):
        texts = self.planted(FIX, 'say what you found and ask before opening it. With a yes in this conversation, ',
                             'open it at once: ')
        self.red(rule_problems(texts), 'does not say it asks before opening the seed')
        self.red(read_problems(texts), 'opens the seed without a yes')

    def test_return_session_skips_the_seed(self):
        texts = self.planted(ONBOARD, 'In a return session, look for the seed first', 'In a return session, skip the seed')
        self.red(rule_problems(texts), "does not read the seed before")

    def test_hand_off_line_forgets_the_seed(self):
        texts = self.planted(HAND_OFF, 'In a new conversation it looks for your saved seed first',
                             'In a new conversation')
        self.red(rule_problems(texts), 'does not say it a new conversation looks for the seed and asks')

    def test_hand_off_line_reads_without_asking(self):
        texts = self.planted(HAND_OFF, ', and asks you before opening it.', ', and reads it at once.')
        self.red(rule_problems(texts), 'does not say it a new conversation looks for the seed and asks')
        self.red(read_problems(texts), 'opens the seed without a yes')

    # The seed's shape.

    def test_unfilled_or_mistyped_seed_found(self):
        links = template(self.texts[SEED], '# Missing links')
        copied = links + '\n## ' + links.split('\n## ', 1)[1].replace('1. ', '2. ', 1)
        self.red(filled_problems(copied, self.texts[SEED]), 'still holds the placeholder <a short name for the gap>')
        self.red(filled_problems(FILLED.replace('Jobber for scheduling', '<what they have>'), self.texts[SEED]),
                 'still holds the placeholder <what they have>')
        seed = self.texts[SEED]
        for bad, expected in (('- Gap type: h (No connector', "link 2 has gap type 'h (No connector"),
                              ('- Gap type: CD (No connector', "link 2 has gap type 'CD (No connector"),
                              ('- Gap type: C\n', "link 2 has gap type 'C', not a letter A to G"),
                              ('- Gap type: B (No connector', 'link 2 has gap type B, which does not name')):
            filled = FILLED.replace('- Gap type: C (No connector', bad) if '(' in bad else FILLED.replace(
                '- Gap type: C (No connector for a tool they use)\n', bad)
            self.assertNotEqual(filled, FILLED)
            self.red(filled_problems(filled, seed), expected)

    def test_list_copies_the_profile(self):
        texts = self.planted(SEED, 'Named <YYYY-MM-DD>.\n', 'Named <YYYY-MM-DD>.\n\nTop headaches: cash flow\n')
        self.red(format_problems(texts), 'missing-links.md: copies the profile field Top headaches')

    def test_link_line_dropped_from_template(self):
        texts = self.planted(SEED, '- Evidence: <what shows it, in their own words or the scan\'s>\n', '')
        self.red(format_problems(texts), 'link 1 lacks its Evidence line')

    def test_gap_type_names_no_kind(self):
        texts = self.planted(SEED, '| G | A field of work Small Business does not cover |', '| G | Something else |')
        problems = format_problems(texts)
        self.red(problems, "gap type G names 'Something else', not a fix-a-gap kind")
        self.red(problems, "fix-a-gap kind 'A field of work Small Business does not cover' has 0 gap types")

    def test_onedrive_claimed(self):
        self.red(rule_problems(self.planted(README, add='The seed also works in OneDrive.')),
                 'names OneDrive without saying it is not supported yet')

    def test_tested_path_claimed(self):
        for rel in (README, SEED):
            self.red(rule_problems(self.planted(rel, add='Google Drive is the tested path for the seed.')),
                     'calls a path tested instead of saying what was tried')
        texts = self.planted(README, 'in the next, and OneDrive', 'in the next conversation of any kind, and OneDrive')
        self.red(rule_problems(texts), 'does not say it what was tried on Google Drive, and when')

    def test_readme_hides_the_seed_write(self):
        texts = self.planted(README, " Outside this conversation and Small Business's own profile, the one thing it "
                                     "writes is your seed, to your own Google Drive (or the working folder), and only "
                                     "on your yes.", '')
        self.red(rule_problems(texts), 'does not say it the seed is the one thing written, on a yes')


if __name__ == '__main__':
    unittest.main()
