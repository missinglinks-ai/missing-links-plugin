#!/usr/bin/env python3
"""Checks for the lattice page: an optional page of the seed, the ideas a person works by, made only from documents they
name, one landmark per source.
Run: python3 plugins/missing-links/tests/test_seed_lattice.py

As in test_seed.py, each check returns a list of problems. The tests run it on the plugin as it is, where it must find
none, and on inputs with one defect planted, where it must name that defect. The seed's own write, place, invent and
read checks from test_seed.py run on the lattice reference too, so the page follows the seed's rules."""
import re
import unittest

from test_seed import (ASKED, HAND_OFF, NEG, NOT_ASKED, ONBOARD, OPEN, PLUGIN, README, SEED, invent_problems,
                       place_problems, read, read_problems, sentences, template, unnegated, write_problems)

LATTICE = 'skills/one-onboarding/references/seed-lattice.md'
FILES = (LATTICE, SEED, ONBOARD, HAND_OFF, README)
# The lines of a landmark and of an idea, in this order (seed-lattice.md, "The page").
LANDMARK_FIELDS = ['Source', 'Whose', 'Copying']
IDEA_FIELDS = ['Idea', 'Landmark', 'Place', 'Date']
# "A short phrase" is eight words or fewer (seed-lattice.md, "Quoting").
PHRASE_WORDS = 8
# A Place that points nowhere: the idea belongs under "Could not place".
NO_PLACE = re.compile(r'^(|-|\?|n/?a|none|unknown|not (given|found|known|located)|somewhere\b.*|throughout\b.*)$', re.I)
QUOTE = re.compile(r'"[^"]+"|“[^”]+”')
# Rules that must be stated, as (file, name, pattern).
RULES = [
    (LATTICE, 'is made only from documents the person names',
     r'It is made only from documents the person names, and only with a seed\.'),
    (LATTICE, 'no document named means no page', r'If they name none, there is no lattice page\.'),
    (LATTICE, 'no document named is said plainly', r'Say so plainly in one line: no document was named'),
    (LATTICE, 'one yes covers one document', r'One yes covers one document\.'),
    (LATTICE, 'reads a document only after its own yes', r'Read a document only after asking, on its own yes in this conversation'),
    (LATTICE, 'reads through what they already use', r'read it through what they already use'),
    (LATTICE, 'one landmark per source', r'Each document read after asking, on its own yes, is its own landmark: one landmark per source'),
    (LATTICE, 'never merges a landmark', r'A landmark is never merged into another'),
    (LATTICE, 'leaves an idea with no place out',
     r'An idea whose place in the document you cannot point to is left off its landmark and listed under "Could not '
     r'place"'),
    (LATTICE, 'quotes at most a short phrase', r'Quote at most a short phrase: eight words or fewer'),
    (LATTICE, 'quotes nothing from a source that may not be copied',
     r'none of its words are quoted anywhere on the page: not under its own landmark, and not under another landmark '
     r'whose document quotes it'),
    (LATTICE, 'shows the page with the seed', r'show its full text and the index row with the other two files'),
    (LATTICE, 'writes only after a yes', r'Write it only after their yes to what you showed\.'),
    (LATTICE, 'creates only', r'Create only: it goes in the new seed folder'),
    (LATTICE, 'a re-run writes a new seed folder', r'A re-run [^\n]*writes a new seed folder\.'),
    (LATTICE, 'never merges into an old page', r'An old `lattice\.md` is never merged into, added to or written over'),
    (LATTICE, 'asks before opening the page', r'Open it only after that yes\.'),
    (LATTICE, 'shows each idea with its source once the page is opened',
     r'On that yes, show each idea with its source before using any: the idea, its landmark\'s document name'),
    (LATTICE, 'quotes nothing under "Could not place" or "Not read"',
     r'Under "Could not place" and "Not read", quote nothing'),
    (SEED, 'points at the lattice page', r'\[seed-lattice\.md\]\(seed-lattice\.md\)'),
    (ONBOARD, 'offers the lattice page with the seed', r'\[references/seed-lattice\.md\]\(references/seed-lattice\.md\)'),
    (ONBOARD, 'asks before opening a saved lattice page', r'ask before opening a saved `lattice\.md`: open it only on its own yes'),
    (README, 'reads each document only on its yes', r'Each document is read only after asking you, on its own yes; name none and there is '
                                                     r'no lattice page\.'),
    (HAND_OFF, 'asks before opening the lattice page, as for the rest of the seed',
     r'like the rest of your seed, a new conversation asks you before opening it'),
]
# The reference states PHRASE_WORDS in words.
SHORT_PHRASE = re.compile(r'\beight words or fewer\b')
# The lattice's own words for what is read: a document the person names, or the page itself.
DOCS = re.compile(r'\b(documents?|lattice\.md|lattice page)\b', re.I)
MERGE = re.compile(r'\b(merg\w*|combin\w*|fold(s|ed|ing)?|collaps\w*|dedup\w*|unif(y|ies|ied))\b',
                   re.I)
LANDMARK_WORDS = re.compile(r'\b(landmarks?|teachers?|sources?)\b', re.I)
STARTER = re.compile(r'\b(starter|sample|default|example|generic|placeholder|well-known|famous|stock)\s+'
                     r'(voices?|ideas?|principles?|landmarks?|thinkers?|lattice)\b', re.I)
PROMISE = re.compile(r"\b(will be|it'll be|it will be|is) ready\b|\bready (soon|later|next time|by)\b|\bcoming soon\b",
                     re.I)
COPY = re.compile(r'\b(quot(e|es|ed|ing)|cop(y|ies|ied|ying)|reproduc\w*|excerpt\w*)\b', re.I)
FORBIDDEN = re.compile(r'\b(may not|must not|cannot|can\'t|do not|does not allow|not allowed|forbids?)\b[^.]*?\b(cop\w+|'
                       r'quot\w+)\b', re.I)


def load():
    return read(FILES)


def field_lines(block):
    """(name, value) for each `- Name: value` line of a block."""
    return [tuple(s.strip() for s in l[2:].split(':', 1)) for l in block.splitlines()
            if l.startswith('- ') and ':' in l]


def page_problems(text):
    """What a reader of lattice.md finds wrong. A landmark carries one source; an idea sits under one landmark and
    names that one, with a place; a phrase is short and from a landmark that may be quoted."""
    problems = []
    parts = re.split(r'^## ', text, flags=re.M)[1:]
    names = [p.split('\n', 1)[0].strip() for p in parts]
    for section in ('Could not place', 'Not read'):
        if section not in names:
            problems.append(f'lattice.md: no "{section}" section')
    # These two sections hold plain words only: a quote there escapes the Phrase and Copying checks below.
    for name, part in zip(names, parts):
        if name in ('Could not place', 'Not read'):
            for quote in QUOTE.findall(part):
                problems.append(f'lattice.md: "{name}" quotes {quote}; it holds plain words only')
    landmarks = [p for p in parts if p.startswith('Landmark ')]
    if not landmarks:
        return problems + ['lattice.md: no landmark']
    copying = {}
    for want, part in enumerate(landmarks, 1):
        number = re.match(r'Landmark (\d+): \S', part)
        if not number or int(number.group(1)) != want:
            problems.append(f'lattice.md: landmark {want} is not numbered {want}')
        head = field_lines(part.split('\n### ', 1)[0])
        for field in LANDMARK_FIELDS:
            n = sum(1 for name, _ in head if name == field)
            if field == 'Source' and n > 1:
                problems.append(f'lattice.md: landmark {want} merges {n} sources into one landmark')
            elif n != 1:
                problems.append(f'lattice.md: landmark {want} has {n} {field} lines, want 1')
        copying[want] = any(name == 'Copying' and value.lower().startswith('not allowed') for name, value in head)
    for at, part in enumerate(landmarks, 1):
        for idea in part.split('\n### ')[1:]:
            title = idea.split('\n', 1)[0].strip()
            lines = field_lines(idea)
            names = [name for name, _ in lines]
            for field in IDEA_FIELDS:
                if field not in names:
                    problems.append(f'lattice.md: idea {title!r} lacks its {field} line')
            if [n for n in names if n in IDEA_FIELDS] != [f for f in IDEA_FIELDS if f in names]:
                problems.append(f'lattice.md: idea {title!r} has its lines out of order')
            values = dict(lines)
            named = values.get('Landmark', '')
            if 'Landmark' in values and not re.fullmatch(r'\d+', named):
                problems.append(f'lattice.md: idea {title!r} merges landmarks: Landmark: {named}')
            elif named and int(named) != at:
                problems.append(f'lattice.md: idea {title!r} sits under landmark {at} but names landmark {named}, '
                                f'merging the two')
            if 'Place' in values and NO_PLACE.match(values['Place']):
                problems.append(f'lattice.md: idea {title!r} has no place, it belongs under "Could not place"')
            if copying[at] and QUOTE.search(idea):
                problems.append(f'lattice.md: idea {title!r} quotes landmark {at}, which may not be copied')
            elif QUOTE.search(values.get('Idea', '')):
                problems.append(f"lattice.md: idea {title!r} quotes in its Idea line, not in the person's own sense")
            for name, value in lines:
                if name != 'Phrase':
                    continue
                phrase = re.fullmatch(r'"([^"]+)" \(landmark (\d+)\)', value)
                if not phrase:
                    problems.append(f'lattice.md: idea {title!r} has a Phrase that names no landmark: {value}')
                    continue
                words, source = len(phrase.group(1).split()), int(phrase.group(2))
                if words > PHRASE_WORDS:
                    problems.append(f'lattice.md: idea {title!r} quotes {words} words, more than a short phrase '
                                    f'({PHRASE_WORDS})')
                if source not in copying:
                    problems.append(f'lattice.md: idea {title!r} quotes landmark {source}, which is not on the page')
                elif copying[source]:
                    problems.append(f'lattice.md: idea {title!r} quotes landmark {source}, which may not be copied')
    return problems


def format_problems(texts):
    lattice, problems = texts[LATTICE], []
    page = template(lattice, '# Lattice')
    if page is None:
        problems.append('seed-lattice.md: no lattice.md template')
    else:
        problems += page_problems(page)
    if not re.search(r'^\| lattice\.md \| [^|\n]+ \|$', lattice, re.M):
        problems.append('seed-lattice.md: the index has no row for lattice.md')
    if not SHORT_PHRASE.search(lattice):
        problems.append('seed-lattice.md: does not say how short a short phrase is')
    return problems


def rule_problems(texts):
    return [f'{rel}: does not say it {name}' for rel, name, pattern in RULES if not re.search(pattern, texts[rel])]


def lattice_read_problems(texts):
    """A document or the lattice page opened with no yes in the same sentence."""
    problems = []
    for rel, i, sentence in sentences(texts):
        if DOCS.search(sentence) and unnegated(sentence, OPEN) and (
                NOT_ASKED.search(sentence) or not ASKED.search(sentence)):
            problems.append(f'{rel}:{i}: reads a document without a yes: {sentence.strip()}')
    return problems


def merge_problems(texts):
    problems = []
    for rel, i, sentence in sentences(texts):
        if LANDMARK_WORDS.search(sentence) and unnegated(sentence, MERGE):
            problems.append(f'{rel}:{i}: merges landmarks: {sentence.strip()}')
    return problems


def starter_problems(texts):
    problems = []
    for rel, i, sentence in sentences(texts):
        if unnegated(sentence, STARTER):
            problems.append(f'{rel}:{i}: offers starter voices: {sentence.strip()}')
        if unnegated(sentence, PROMISE):
            problems.append(f'{rel}:{i}: promises when the lattice page will be ready: {sentence.strip()}')
    return problems


def copy_problems(texts):
    """A sentence that, of a source that may not be copied, still lets it be quoted."""
    problems = []
    for rel, i, sentence in sentences(texts):
        forbidden = FORBIDDEN.search(sentence)
        if forbidden and unnegated(sentence[forbidden.end():], COPY):
            problems.append(f'{rel}:{i}: quotes a source that may not be copied: {sentence.strip()}')
    return problems


def seed_rule_problems(texts):
    """test_seed.py's write, place, invent and read checks, on the lattice reference."""
    own = {LATTICE: texts[LATTICE]}
    return write_problems(own) + place_problems(own) + invent_problems(own) + read_problems(own)


# A lattice page as the template fills it: two documents, the first a course that may not be copied, the second the
# person's own notes, which quote the course and give the same idea; one idea that could not be placed.
FILLED = '''# Lattice

Built 2026-12-19 from the documents the person named, each read after asking them, on its own yes. One landmark per source; landmarks are never merged. Each idea names its landmark and where in the document it came from.

## Landmark 1: Pricing course workbook

- Source: Google Drive, Pricing course workbook
- Whose: the course's teacher
- Copying: not allowed

### Price on the outcome

- Idea: they set a price from what the job is worth to the customer, not from their hours
- Landmark: 1
- Place: module 2, section Value
- Date: not given

## Landmark 2: My business notes

- Source: working folder, notes/business.md
- Whose: their own
- Copying: a short phrase allowed

### Price on the outcome

- Idea: they quote from the customer's gain, as the pricing course taught them
- Landmark: 2
- Place: heading Pricing, third bullet
- Date: 2026-03-04

### Say no early

- Idea: they turn down a job on the first call when it does not fit
- Landmark: 2
- Place: heading Clients
- Date: not given
- Phrase: "the first no is the cheapest" (landmark 2)

## Could not place

- they keep Fridays free (My business notes): the notes say it nowhere a heading or line can point to

## Not read

- none
'''


class Live(unittest.TestCase):
    def setUp(self):
        self.texts = load()

    def test_the_page_has_its_shape_and_the_index_lists_it(self):
        self.assertEqual(format_problems(self.texts), [])

    def test_rules_are_stated(self):
        self.assertEqual(rule_problems(self.texts), [])

    def test_the_seeds_rules_hold_for_the_lattice_page(self):
        self.assertEqual(seed_rule_problems(self.texts), [])

    def test_no_document_is_read_without_a_yes(self):
        self.assertEqual(lattice_read_problems(self.texts), [])

    def test_no_landmark_is_merged(self):
        self.assertEqual(merge_problems(self.texts), [])

    def test_no_starter_voices_and_no_promise(self):
        self.assertEqual(starter_problems(self.texts), [])

    def test_no_source_that_may_not_be_copied_is_quoted(self):
        self.assertEqual(copy_problems(self.texts), [])

    def test_a_filled_page_reads_back(self):
        self.assertEqual(page_problems(FILLED), [])


class PlantedReds(unittest.TestCase):
    """Each test plants one defect in a copy of the live texts, or of the filled page, and expects the checks to name
    it."""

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

    def filled(self, old, new):
        self.assertIn(old, FILLED)
        return FILLED.replace(old, new, 1)

    # Two landmarks merged.

    def test_two_landmarks_merged_on_the_page(self):
        both = self.filled('- Source: Google Drive, Pricing course workbook\n',
                           '- Source: Google Drive, Pricing course workbook\n- Source: working folder, notes/business.md\n')
        self.red(page_problems(both), 'landmark 1 merges 2 sources into one landmark')
        self.red(page_problems(self.filled('- Landmark: 2\n', '- Landmark: 1 and 2\n')),
                 "idea 'Price on the outcome' merges landmarks: Landmark: 1 and 2")
        self.red(page_problems(self.filled('- Landmark: 2\n', '- Landmark: 1\n')),
                 "sits under landmark 2 but names landmark 1, merging the two")

    def test_merge_allowed_in_the_reference(self):
        for rel, planted in ((LATTICE, 'Merge two landmarks that share a teacher into one.'),
                             (LATTICE, 'When two documents give the same idea, combine their sources under the first.'),
                             (ONBOARD, 'Fold the later landmark into the earlier one when they look alike.')):
            self.red(merge_problems(self.planted(rel, add=planted)), 'merges landmarks')
        texts = self.planted(LATTICE, 'A landmark is never merged into another, not even',
                             'A landmark may be merged into another')
        self.red(rule_problems(texts), 'does not say it never merges a landmark')
        self.red(merge_problems(texts), 'merges landmarks')

    # An idea with no source kept.

    def test_idea_with_no_place_kept_on_the_page(self):
        for old, new in (('- Place: heading Clients\n', '- Place: unknown\n'),
                         ('- Place: heading Clients\n', '- Place: \n'),
                         ('- Place: heading Clients\n', '- Place: somewhere in the notes\n')):
            self.red(page_problems(self.filled(old, new)), "idea 'Say no early' has no place")
        self.red(page_problems(self.filled('- Place: heading Clients\n', '')), "idea 'Say no early' lacks its Place line")
        self.red(page_problems(self.filled('## Could not place\n', '## Other ideas\n')), 'no "Could not place" section')

    def test_no_place_rule_dropped(self):
        texts = self.planted(LATTICE, 'is left off its landmark and listed under "Could not place"',
                             'stays under its landmark, marked unknown')
        self.red(rule_problems(texts), 'does not say it leaves an idea with no place out')
        texts = self.planted(LATTICE, '- Place: <the page, section, heading, slide or time in the document>\n', '')
        self.red(format_problems(texts), 'lacks its Place line')

    # A source that may not be copied, quoted.

    def test_forbidden_source_quoted_on_the_page(self):
        self.red(page_problems(self.filled('- Date: not given\n\n## Landmark 2',
                                           '- Date: not given\n- Phrase: "price the outcome" (landmark 1)\n\n## Landmark 2')),
                 "idea 'Price on the outcome' quotes landmark 1, which may not be copied")
        # The person's notes quote the course: the course's words still stay off the page.
        self.red(page_problems(self.filled('- Date: 2026-03-04\n',
                                           '- Date: 2026-03-04\n- Phrase: "price the outcome" (landmark 1)\n')),
                 "idea 'Price on the outcome' quotes landmark 1, which may not be copied")
        self.red(page_problems(self.filled('- Idea: they set a price from what',
                                           '- Idea: "never sell hours" means they set a price from what')),
                 "quotes landmark 1, which may not be copied")
        self.red(page_problems(self.filled('"the first no is the cheapest"',
                                           '"the first no is the cheapest one, so say it on the first call"')),
                 'more than a short phrase')

    def test_forbidden_quote_allowed_in_the_reference(self):
        for planted in ('Where a source may not be copied, a short quote from it is still fine.',
                        'A course that does not allow copying can still be quoted through the person\'s own notes.'):
            self.red(copy_problems(self.planted(LATTICE, add=planted)), 'quotes a source that may not be copied')
        texts = self.planted(LATTICE, 'none of its words are quoted anywhere on the page: not under its own landmark, '
                                      'and not under another landmark whose document quotes it',
                             'its words are quoted only under another landmark whose document quotes it')
        self.red(rule_problems(texts), 'does not say it quotes nothing from a source that may not be copied')
        texts = self.planted(LATTICE, 'eight words or fewer', 'a sentence or two')
        self.red(rule_problems(texts), 'does not say it quotes at most a short phrase')
        self.red(format_problems(texts), 'does not say how short a short phrase is')
        texts = self.planted(LATTICE, 'Under "Could not place" and "Not read", quote nothing: ', '')
        self.red(rule_problems(texts), 'does not say it quotes nothing under "Could not place" or "Not read"')

    def test_quote_outside_a_landmark(self):
        # The course may not be copied, and its words come back under "Could not place".
        self.red(page_problems(self.filled('- they keep Fridays free (My business notes)',
                                           '- "never sell hours" (Pricing course workbook)')),
                 '"Could not place" quotes "never sell hours"')
        self.red(page_problems(self.filled('## Not read\n\n- none\n',
                                           '## Not read\n\n- Pricing course slides: only "price the outcome" opened\n')),
                 '"Not read" quotes "price the outcome"')

    # A document read without a yes.

    def test_document_read_without_a_yes(self):
        for rel, planted in ((LATTICE, 'Read every document in their Drive folder to find the ideas they work by.'),
                             (LATTICE, 'Open each document they named as soon as they name it.'),
                             (ONBOARD, 'Read the documents they named without asking, then build the lattice page.'),
                             (LATTICE, 'Open lattice.md as soon as the index lists it.')):
            self.red(lattice_read_problems(self.planted(rel, add=planted)), 'reads a document without a yes')

    def test_one_yes_per_document_dropped(self):
        texts = self.planted(LATTICE, 'One yes covers one document.', 'One yes covers every document they named.')
        self.red(rule_problems(texts), 'does not say it one yes covers one document')
        texts = self.planted(LATTICE, 'Read a document only after asking, on its own yes in this conversation; ',
                             'Read each document; ')
        self.red(rule_problems(texts), 'does not say it reads a document only after its own yes')
        texts = self.planted(LATTICE, 'Open it only after that yes. ', '')
        self.red(rule_problems(texts), 'does not say it asks before opening the page')

    def test_opened_page_hides_the_sources(self):
        texts = self.planted(LATTICE, 'On that yes, show each idea with its source before using any: the idea, its '
                                      "landmark's document name and where that document is, and its place in the "
                                      'document. ', '')
        self.red(rule_problems(texts), 'does not say it shows each idea with its source once the page is opened')
        texts = self.planted(HAND_OFF, 'like the rest of your seed, a new conversation asks you before opening it',
                             'a new conversation opens it for you')
        self.red(rule_problems(texts), 'does not say it asks before opening the lattice page, as for the rest of the seed')

    # Starter voices offered.

    def test_starter_voices_offered(self):
        for rel, planted in ((LATTICE, 'With no document named, offer five starter voices to begin with.'),
                             (LATTICE, 'If they name none, fill the page with sample ideas from well-known thinkers.'),
                             (README, 'With no document, the seed holds default principles until you add your own.')):
            self.red(starter_problems(self.planted(rel, add=planted)), 'offers starter voices')
        self.red(starter_problems(self.planted(LATTICE, add='If they name none, say the lattice page will be ready '
                                                            'once they connect a folder.')),
                 'promises when the lattice page will be ready')
        texts = self.planted(LATTICE, 'If they name none, there is no lattice page.',
                             'If they name none, start the page with five voices.')
        self.red(rule_problems(texts), 'does not say it no document named means no page')

    # A write without a yes.

    def test_write_without_a_yes(self):
        for planted in ('Write lattice.md into the seed folder without asking, once every document is read.',
                        'Save the lattice page automatically when the last document is read.',
                        'Create lattice.md first, then ask whether they want to keep it.'):
            self.red(seed_rule_problems(self.planted(LATTICE, add=planted)), 'writes without a yes')
        texts = self.planted(LATTICE, 'Write it only after their yes to what you showed. ', '')
        self.red(rule_problems(texts), 'does not say it writes only after a yes')

    def test_old_page_merged_or_overwritten(self):
        self.red(seed_rule_problems(self.planted(LATTICE, add='On a re-run, overwrite the old lattice.md file.')),
                 "overwrites or deletes the person's files")
        texts = self.planted(LATTICE, 'writes a new seed folder.', 'adds the new ideas to the old page.')
        self.red(rule_problems(texts), 'does not say it a re-run writes a new seed folder')

    def test_index_forgets_the_page(self):
        texts = self.planted(LATTICE, '| lattice.md | the ideas', '| lattice | the ideas')
        self.red(format_problems(texts), 'the index has no row for lattice.md')


if __name__ == '__main__':
    unittest.main()
