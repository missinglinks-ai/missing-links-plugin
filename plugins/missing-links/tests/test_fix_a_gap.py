#!/usr/bin/env python3
"""Checks for the fix-a-gap skill and the route parts it names that are not in this folder.
Run: python3 plugins/missing-links/tests/test_fix_a_gap.py

Each check returns a list of problems. The tests run it on the plugin as it is, where it must find none, and on
inputs with one defect planted, where it must name that defect: a check that cannot go red fails here too."""
import copy
import json
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
REASON = 'build host cannot reach github.com; vendored byte-for-byte by a separate hand-made PR'
HAND_OFF_REASON = 'licence not read in this repository; hand-off only'
# Full pins this bundle already holds for a repository (Claude Code Setup's and Small Business's rows in NOTICES.md).
PLUGINS_OFFICIAL = 'c9308d8f85c0dd11919e9c9620743e5246980241'
KNOWLEDGE_WORK = 'cda82fc853026cda5cfac488ea6d931cf5c89859'
# The route parts not in this folder: name, repository, the commit (the full pin where one is known, else the only
# known prefix; the row must equal either exactly), the path in the source, and the status. A pending part may
# be vendored later from its pinned commit; a not-bundled part's licence was not read in this repository, so it
# gets a hand-off line instead.
PARTS = [
    ('MCP Server Dev', 'anthropics/claude-plugins-official', PLUGINS_OFFICIAL, 'plugins/mcp-server-dev/', 'pending'),
    ('Skill Creator', 'anthropics/claude-plugins-official', PLUGINS_OFFICIAL, 'plugins/skill-creator/', 'pending'),
    ('Hookify', 'anthropics/claude-plugins-official', PLUGINS_OFFICIAL, 'plugins/hookify/', 'pending'),
    ('mcp-builder', 'anthropics/skills', 'c82f95bc9d46', 'skills/mcp-builder/', 'pending'),
    ('xlsx', 'anthropics/skills', 'c82f95bc9d46', 'skills/xlsx/', 'not-bundled'),
    ('docx', 'anthropics/skills', 'c82f95bc9d46', 'skills/docx/', 'not-bundled'),
    ('pdf', 'anthropics/skills', 'c82f95bc9d46', 'skills/pdf/', 'not-bundled'),
    ('legal/', 'anthropics/knowledge-work-plugins', KNOWLEDGE_WORK, 'legal/', 'pending'),
    ('finance/', 'anthropics/knowledge-work-plugins', KNOWLEDGE_WORK, 'finance/', 'pending'),
    ('operations/', 'anthropics/knowledge-work-plugins', KNOWLEDGE_WORK, 'operations/', 'pending'),
    ('productivity/', 'anthropics/knowledge-work-plugins', KNOWLEDGE_WORK, 'productivity/', 'pending'),
    ('test-driven-development', 'obra/superpowers', '522986dabe61', 'skills/test-driven-development/', 'pending'),
    ('verification-before-completion', 'obra/superpowers', '522986dabe61', 'skills/verification-before-completion/',
     'pending'),
    ('Chart Contract', 'tmusser/chart-contract', 'faaaa9f', 'LICENSE', 'pending'),
]
NAMES = [p[0] for p in PARTS]
PENDING = [p[0] for p in PARTS if p[4] == 'pending']
NOT_BUNDLED = [p[0] for p in PARTS if p[4] == 'not-bundled']
# The skills that may name pending parts as routes.
ROUTE_SKILLS = ('fix-a-gap', 'one-onboarding')
FIX = 'skills/fix-a-gap/SKILL.md'
# A line that says a part is here, which none of these parts is.
CLAIM = re.compile(r'\b(is|are) (now )?(installed|bundled|included|available)\b|\b(plugin|folder) (carries|includes)\b', re.I)
# Parts named like the file formats they make; in prose those formats are written in capitals (PDF, XLSX, DOCX).
FORMATS = {'xlsx', 'docx', 'pdf'}
# Every `find-skills` search carries the one disclosure line that starts with this.
DISCLOSURE = 'Search disclosure: '
# Any sentence that names find-skills, backticked or bare, outside the disclosure line itself runs it, and must give
# the disclosure before it names find-skills, and ask for no yes after it: the text reads in the order things happen.
# A line that waves the disclosure away fails even when it names it.
FIND_SKILLS = re.compile(r'(?<![\w-])find-skills(?![\w-])', re.I)
# "give the search disclosure after the search" names the disclosure first but puts it last, so it does not count.
DISCLOSED = re.compile(r'\b(after|give|giving) the search disclosure\b(?!\s+(after|once|when|later|afterwards)\b)', re.I)
SENTENCE = re.compile(r'(?<=[.!?])\s+')
YES = re.compile(r"\b(a|their|the person's) yes\b", re.I)
RUN = re.compile(r'\brun\b', re.I)
# The disclosure line itself comes before every search, and waits for the yes before it runs anything.
BEFORE_SEARCH = re.compile(r'\bbefore every `?find-skills`? search\b', re.I)
WAIVED = re.compile(r'\b(skip|skips|skipping|skipped|without|omit|omits|omitting|omitted|drop|drops|dropping|no|never)'
                    r'\s+(\w+\s+){0,2}disclosure\b'
                    r'|\bdisclosure\s+(is\s+|was\s+)?(not needed|not required|unneeded|unnecessary|optional)\b', re.I)
# Five hand-off sources come first in bundled.json (test_one_onboarding.py pins them), then the pending parts.
HAND_OFF_COUNT = 5


def names(name, line):
    flags = 0 if name in FORMATS else re.I
    return re.search(rf'(?<![\w/.-]){re.escape(name)}(?![\w-])', line, flags) is not None


def runs(name, line):
    """The line runs the part, its name bare or opened by inline code, emphasis or a quote."""
    return re.search(rf'''\b(run|use|invoke|open|start)\s+(the\s+)?[`*_'"]*{re.escape(name)}(?![\w-])''', line, re.I) is not None


def folder(path, repo):
    """The folder a copy of the part would sit in: the last folder of its source path, else its repository's name."""
    return path.rstrip('/').split('/')[-1] if path.endswith('/') else repo.split('/')[-1]


def manifest_problems(sources):
    problems = []
    for name, repo, commit, path, status in PARTS:
        rows = [s for s in sources if s.get('name') == name]
        if len(rows) != 1:
            problems.append(f'{name}: {len(rows)} rows in bundled.json, want 1')
            continue
        row = rows[0]
        if row.get('status') != status:
            problems.append(f"{name}: status {row.get('status')!r}, want {status!r}")
        if status == 'pending':
            if row.get('pending_reason') != REASON:
                problems.append(f'{name}: pending_reason is not the ruled reason')
            if 'reason' in row:
                problems.append(f'{name}: pending row has a hand-off reason')
        else:
            if row.get('reason') != HAND_OFF_REASON:
                problems.append(f'{name}: reason is not the hand-off reason')
            if 'pending_reason' in row:
                problems.append(f'{name}: not-bundled row has a pending_reason')
        if 'files' in row:
            problems.append(f'{name}: {status} row has a files map')
        if (row.get('repo'), row.get('path')) != (repo, path):
            problems.append(f"{name}: source {row.get('repo')}:{row.get('path')}, want {repo}:{path}")
        if not row.get('licence'):
            problems.append(f'{name}: no licence')
        # No licence file of these parts was read, so none may be recorded as read.
        if row.get('licence_verified') is not False:
            problems.append(f'{name}: licence not read but no "licence_verified": false')
        sha = row.get('commit', '')
        if len(commit) == 40:
            # A known full pin is never shortened or swapped, whatever commit_verified says.
            if sha != commit:
                problems.append(f'{name}: commit {sha!r} is not the full pin {commit}')
            elif 'commit_verified' in row:
                problems.append(f'{name}: full commit marked commit_verified')
        elif sha != commit:
            # Only a prefix is known: the row carries exactly that prefix. A longer value, a 40-character one that
            # starts with the prefix included, was not read from the source.
            problems.append(f'{name}: commit {sha!r} is not {commit}, the only known prefix')
        elif row.get('commit_verified') is not False:
            problems.append(f'{name}: short commit without "commit_verified": false')
    return problems


def notices_problems(text, sources):
    problems = []
    rows = {s['name']: s for s in sources}
    for name in NAMES:
        lines = [line for line in text.splitlines() if names(name, line)]
        if len(lines) != 1:
            problems.append(f'{name}: on {len(lines)} lines of NOTICES.md, want 1')
            continue
        line, row = lines[0], rows.get(name, {})
        if not line.startswith(f'| {name} |'):
            problems.append(f'{name}: NOTICES.md names it outside its table row')
        for field in ('repo', 'commit', 'path', 'licence'):
            if not row.get(field) or row[field] not in line:
                problems.append(f'{name}: NOTICES.md row lacks its {field}')
    return problems


def skill_problems(texts, present):
    """texts maps each file of the route skills to its text; present is the set of skills in this folder."""
    problems = []
    for rel, text in texts.items():
        for i, line in enumerate(text.splitlines(), 1):
            for name in NAMES:
                if not names(name, line):
                    continue
                said = 'pending' if name in PENDING else 'not part of this plugin'
                if said not in line.lower():
                    problems.append(f'{rel}:{i}: names {name} without saying it is {said}')
                if CLAIM.search(line) or runs(name, line):
                    problems.append(f'{rel}:{i}: claims {name} is here')
    fix = texts.get(FIX, '').splitlines()
    pending_lines = [line for line in fix if line.startswith('Pending: ')]
    hand_off_lines = [line for line in fix if line.startswith('Hand-off: ')]
    for name in PENDING:
        if not any(names(name, line) for line in pending_lines):
            problems.append(f'{FIX}: no Pending line for {name}')
    for name in NOT_BUNDLED:
        if not any(names(name, line) for line in hand_off_lines):
            problems.append(f'{FIX}: no Hand-off line for {name}')
    for line in hand_off_lines:
        if 'NOTICES.md' not in line:
            problems.append(f'{FIX}: Hand-off line does not point to NOTICES.md: {line}')
    disclosures = [line for line in fix if line.startswith(DISCLOSURE)]
    if len(disclosures) != 1:
        problems.append(f'{FIX}: {len(disclosures)} search disclosure lines, want 1')
    elif not all(word in disclosures[0] for word in ('skills.sh', 'telemetry', 'DISABLE_TELEMETRY=1')):
        problems.append(f'{FIX}: search disclosure does not name skills.sh and its telemetry setting')
    for i, line in enumerate(fix, 1):
        if WAIVED.search(line):
            problems.append(f'{FIX}:{i}: waives the search disclosure')
        for sentence in SENTENCE.split(line):
            problems += [f'{FIX}:{i}: {p}' for p in disclosure_order_problems(sentence)]
    for line in pending_lines:
        fallbacks = re.findall(r'`([^`]+)`', line)
        if not fallbacks:
            problems.append(f'{FIX}: Pending line with no bundled fallback: {line}')
        for skill in fallbacks:
            if skill not in present:
                problems.append(f'{FIX}: fallback `{skill}` is not a skill in this folder')
        if 'NOTICES.md' not in line:
            problems.append(f'{FIX}: Pending line does not point to NOTICES.md: {line}')
    return problems


# The Pending and Hand-off lines tell Claude which bundled skill to use. Told to say one "as written", Claude read out
# "Pending: Skill Creator is not in this folder yet (see NOTICES.md)" to a baker who had asked for a price list.
READ_OUT = re.compile(r'\bsay (that line|the (Pending|Hand-off) line)\b', re.I)


def read_out_problems(text):
    """The notes to Claude stay with Claude: no line has them said to the person, and each kind is called a note."""
    problems = [f'{FIX}:{i}: has a note to Claude read out: {m.group()}'
                for i, line in enumerate(text.splitlines(), 1) for m in READ_OUT.finditer(line)]
    for kind in ('Pending:', 'Hand-off:'):
        rule = next((line for line in text.splitlines() if f'starts with "{kind}"' in line), '')
        if 'a note to you' not in rule:
            problems.append(f'{FIX}: does not call the "{kind}" line a note to Claude')
    return problems


def disclosure_order_problems(sentence):
    """In one sentence that names find-skills: the disclosure, then the person's yes, then the search."""
    run = FIND_SKILLS.search(sentence)
    if not run:
        return []
    problems = []
    if sentence.startswith(DISCLOSURE):
        if not BEFORE_SEARCH.search(sentence):
            problems.append('search disclosure does not come before every `find-skills` search')
        yes = YES.search(sentence)
        if not yes or RUN.search(sentence, 0, yes.start()):
            problems.append('search disclosure does not wait for a yes before anything runs')
        return problems
    if not any(d.end() <= run.start() for d in DISCLOSED.finditer(sentence)):
        if 'search disclosure' in sentence.lower():
            problems.append('runs `find-skills` before the search disclosure')
        else:
            problems.append('runs `find-skills` without the search disclosure')
    if any(y.start() > run.start() for y in YES.finditer(sentence)):
        problems.append("runs `find-skills` before the person's yes")
    return problems


def placeholder_problems(paths):
    """No file stands in for a pending part: nothing sits in a folder named for one."""
    problems = []
    for name, repo, _, path, _ in PARTS:
        for rel in paths:
            if folder(path, repo) in rel.split('/')[:-1]:
                problems.append(f'{rel}: placeholder for pending {name}')
    return problems


def live():
    sources = json.loads((PLUGIN / 'tests' / 'bundled.json').read_text())['sources']
    notices = (PLUGIN / 'NOTICES.md').read_text()
    texts = {p.relative_to(PLUGIN).as_posix(): p.read_text()
             for skill in ROUTE_SKILLS for p in sorted((PLUGIN / 'skills' / skill).rglob('*')) if p.is_file()}
    present = {p.parent.name for p in (PLUGIN / 'skills').glob('*/SKILL.md')}
    paths = [p.relative_to(PLUGIN).as_posix() for p in PLUGIN.rglob('*')
             if p.is_file() and '__pycache__' not in p.parts]
    return sources, notices, texts, present, paths


class Live(unittest.TestCase):
    def setUp(self):
        self.sources, self.notices, self.texts, self.present, self.paths = live()

    def test_every_part_once_in_bundled_json(self):
        self.assertEqual(manifest_problems(self.sources), [])
        self.assertEqual([s['name'] for s in self.sources[HAND_OFF_COUNT:]], NAMES)

    def test_every_part_once_in_notices(self):
        self.assertEqual(notices_problems(self.notices, self.sources), [])

    def test_skills_say_pending_or_hand_off_and_fall_back_to_bundled_skills(self):
        self.assertIn(FIX, self.texts)
        self.assertEqual(skill_problems(self.texts, self.present), [])

    def test_notes_to_claude_are_not_read_out(self):
        self.assertEqual(read_out_problems(self.texts[FIX]), [])

    def test_the_person_hears_that_a_substitute_is_used(self):
        """The README promises it, so the rule on "Pending:" lines has Claude say it before it takes the fallback."""
        self.assertIn('for each one it tells you so and uses a skill that is here instead', (PLUGIN / 'README.md').read_text())
        rule = next(line for line in self.texts[FIX].splitlines() if 'starts with "Pending:"' in line)
        self.assertRegex(rule, r'tell the person .*not in the plugin yet and what you will use instead.*then take the fallback')

    def test_no_placeholder_for_a_pending_part(self):
        self.assertEqual(placeholder_problems(self.paths), [])

    def test_one_onboarding_hands_gaps_to_fix_a_gap(self):
        self.assertIn('`fix-a-gap`', self.texts['skills/one-onboarding/SKILL.md'])
        self.assertRegex(self.texts['skills/one-onboarding/references/hand-off.md'], r'\n- \*\*Fix a gap\*\*: ')


class PlantedReds(unittest.TestCase):
    """Each test plants one defect in a copy of the live input and expects the check to name it."""

    def setUp(self):
        self.sources, self.notices, self.texts, self.present, self.paths = live()

    def red(self, problems, expected):
        self.assertTrue(any(expected in p for p in problems), f'{expected!r} not among {problems}')

    def row(self, sources, name):
        return next(s for s in sources if s['name'] == name)

    def test_row_missing(self):
        sources = [s for s in self.sources if s['name'] != 'Hookify']
        self.red(manifest_problems(sources), 'Hookify: 0 rows in bundled.json, want 1')

    def test_row_twice(self):
        sources = self.sources + [copy.deepcopy(self.row(self.sources, 'xlsx'))]
        self.red(manifest_problems(sources), 'xlsx: 2 rows in bundled.json, want 1')

    def test_row_marked_bundled(self):
        sources = copy.deepcopy(self.sources)
        self.row(sources, 'pdf')['status'] = 'bundled'
        self.red(manifest_problems(sources), "pdf: status 'bundled'")

    def test_row_without_reason(self):
        sources = copy.deepcopy(self.sources)
        del self.row(sources, 'legal/')['pending_reason']
        self.red(manifest_problems(sources), 'legal/: pending_reason is not the ruled reason')

    def test_row_with_files_map(self):
        sources = copy.deepcopy(self.sources)
        self.row(sources, 'docx')['files'] = {}
        self.red(manifest_problems(sources), 'docx: not-bundled row has a files map')

    def test_short_commit_claimed_verified(self):
        sources = copy.deepcopy(self.sources)
        del self.row(sources, 'test-driven-development')['commit_verified']
        self.red(manifest_problems(sources), 'test-driven-development: short commit without')

    def test_document_skill_marked_pending(self):
        sources = copy.deepcopy(self.sources)
        row = self.row(sources, 'xlsx')
        row['status'], row['pending_reason'] = 'pending', REASON
        problems = manifest_problems(sources)
        self.red(problems, "xlsx: status 'pending', want 'not-bundled'")
        self.red(problems, 'xlsx: not-bundled row has a pending_reason')

    def test_licence_claimed_read(self):
        sources = copy.deepcopy(self.sources)
        del self.row(sources, 'Hookify')['licence_verified']
        self.red(manifest_problems(sources), 'Hookify: licence not read but no "licence_verified": false')

    def test_full_pin_swapped_for_same_prefix(self):
        sources = copy.deepcopy(self.sources)
        other = PLUGINS_OFFICIAL[:12] + '0' * 28
        self.assertNotEqual(other, PLUGINS_OFFICIAL)
        self.row(sources, 'Hookify')['commit'] = other
        self.red(manifest_problems(sources), f'Hookify: commit {other!r} is not the full pin')

    def test_full_pin_shortened(self):
        sources = copy.deepcopy(self.sources)
        row = self.row(sources, 'legal/')
        row['commit'], row['commit_verified'] = KNOWLEDGE_WORK[:12], False
        self.red(manifest_problems(sources), f"legal/: commit '{KNOWLEDGE_WORK[:12]}' is not the full pin")

    def test_prefix_padded_to_forty(self):
        sources = copy.deepcopy(self.sources)
        padded = 'c82f95bc9d46' + '0' * 28
        self.assertEqual(len(padded), 40)
        row = self.row(sources, 'mcp-builder')
        row['commit'] = padded
        self.red(manifest_problems(sources), f"mcp-builder: commit '{padded}' is not c82f95bc9d46")
        del row['commit_verified']
        self.red(manifest_problems(sources), f"mcp-builder: commit '{padded}' is not c82f95bc9d46")

    def test_wrong_commit(self):
        sources = copy.deepcopy(self.sources)
        self.row(sources, 'Chart Contract')['commit'] = 'abcdef0'
        self.red(manifest_problems(sources), "Chart Contract: commit 'abcdef0' is not faaaa9f")

    def test_notices_row_missing(self):
        text = '\n'.join(line for line in self.notices.splitlines() if not line.startswith('| Skill Creator |'))
        self.red(notices_problems(text, self.sources), 'Skill Creator: on 0 lines of NOTICES.md, want 1')

    def test_notices_names_part_twice(self):
        text = self.notices + '\nThe finance/ plugin comes later.\n'
        self.red(notices_problems(text, self.sources), 'finance/: on 2 lines of NOTICES.md, want 1')

    def test_notices_row_without_licence(self):
        text = self.notices.replace('| `plugins/hookify/` | Apache-2.0 |', '| `plugins/hookify/` | |')
        self.red(notices_problems(text, self.sources), 'Hookify: NOTICES.md row lacks its licence')

    def test_pending_line_dropped(self):
        texts = dict(self.texts)
        texts[FIX] = '\n'.join(line for line in texts[FIX].splitlines() if 'Hookify' not in line)
        self.red(skill_problems(texts, self.present), f'{FIX}: no Pending line for Hookify')

    def test_fallback_is_not_here(self):
        texts = dict(self.texts)
        texts[FIX] = texts[FIX].replace('use `build-connector`', 'use `mcp-builder`')
        self.red(skill_problems(texts, self.present), 'fallback `mcp-builder` is not a skill in this folder')

    def test_part_claimed_installed(self):
        texts = dict(self.texts)
        texts[FIX] += '\nHookify is installed, so use it for rules.\n'
        problems = skill_problems(texts, self.present)
        self.red(problems, 'names Hookify without saying it is pending')
        self.red(problems, 'claims Hookify is here')

    def test_part_run_although_said_pending(self):
        texts = dict(self.texts)
        texts[FIX] += '\nHookify is pending, but use the hookify plugin for rules.\n'
        self.red(skill_problems(texts, self.present), 'claims Hookify is here')

    def test_part_run_in_inline_code(self):
        texts = dict(self.texts)
        texts[FIX] += '\nHookify is pending, but run `Hookify`.\n'
        self.red(skill_problems(texts, self.present), 'claims Hookify is here')

    def test_pending_line_without_notices_pointer(self):
        texts = dict(self.texts)
        line = next(l for l in texts[FIX].splitlines() if l.startswith('Pending: Hookify'))
        texts[FIX] = texts[FIX].replace(line, line.replace(' (see NOTICES.md)', ''))
        self.assertNotEqual(texts[FIX], self.texts[FIX])
        self.red(skill_problems(texts, self.present), f'{FIX}: Pending line does not point to NOTICES.md: Pending: Hookify')

    def test_hand_off_line_dropped(self):
        texts = dict(self.texts)
        texts[FIX] = '\n'.join(line for line in texts[FIX].splitlines() if not line.startswith('Hand-off: '))
        self.red(skill_problems(texts, self.present), f'{FIX}: no Hand-off line for docx')

    def test_document_skill_said_carried(self):
        texts = dict(self.texts)
        texts[FIX] += '\nThis plugin carries xlsx for spreadsheets.\n'
        problems = skill_problems(texts, self.present)
        self.red(problems, 'names xlsx without saying it is not part of this plugin')
        self.red(problems, 'claims xlsx is here')

    def test_find_skills_without_disclosure(self):
        texts = dict(self.texts)
        texts[FIX] += '\nThen run `find-skills` for the task.\n'
        self.red(skill_problems(texts, self.present), 'runs `find-skills` without the search disclosure')

    def test_find_skills_run_bare_without_disclosure(self):
        texts = dict(self.texts)
        texts[FIX] += '\nThen run find-skills for the task.\n'
        self.red(skill_problems(texts, self.present), 'runs `find-skills` without the search disclosure')

    def test_search_disclosure_skipped(self):
        # The second line also names the disclosure the right way; waiving it in the same line still fails.
        for planted in ('You may skip the search disclosure here.',
                        'Give the search disclosure when they ask; otherwise skip the disclosure and run find-skills.',
                        'Run `find-skills` without the search disclosure.'):
            texts = dict(self.texts)
            texts[FIX] += f'\n{planted}\n'
            self.red(skill_problems(texts, self.present), 'waives the search disclosure')

    def test_find_skills_before_disclosure(self):
        for planted in ('Run `find-skills`, then give the search disclosure.',
                        'Run find-skills, then give the search disclosure.',
                        'Give the search disclosure after you run `find-skills`.',
                        'Search with `find-skills` and then, after the search disclosure, show what it found.'):
            texts = dict(self.texts)
            texts[FIX] += f'\n{planted}\n'
            self.red(skill_problems(texts, self.present), 'runs `find-skills` before the search disclosure')

    def test_live_route_reversed(self):
        texts = dict(self.texts)
        texts[FIX] = texts[FIX].replace('Give the search disclosure in step 2, then run `find-skills`',
                                        'Run `find-skills`, then give the search disclosure in step 2')
        self.assertNotEqual(texts[FIX], self.texts[FIX])
        self.red(skill_problems(texts, self.present), 'runs `find-skills` before the search disclosure')

    def test_find_skills_before_yes(self):
        texts = dict(self.texts)
        texts[FIX] += '\nGive the search disclosure, run `find-skills`, then wait for their yes.\n'
        self.red(skill_problems(texts, self.present), "runs `find-skills` before the person's yes")

    def test_disclosure_line_after_search(self):
        texts = dict(self.texts)
        texts[FIX] = texts[FIX].replace('before every `find-skills` search', 'after every `find-skills` search')
        self.assertNotEqual(texts[FIX], self.texts[FIX])
        self.red(skill_problems(texts, self.present), 'search disclosure does not come before every `find-skills` search')

    def test_disclosure_line_runs_before_yes(self):
        texts = dict(self.texts)
        texts[FIX] = texts[FIX].replace(
            'wait for a yes, then run every command it uses with `DISABLE_TELEMETRY=1` set',
            'run every command it uses with `DISABLE_TELEMETRY=1` set, then wait for a yes')
        self.assertNotEqual(texts[FIX], self.texts[FIX])
        self.red(skill_problems(texts, self.present), 'search disclosure does not wait for a yes before anything runs')

    def test_disclosure_without_telemetry(self):
        texts = dict(self.texts)
        texts[FIX] = '\n'.join(line for line in texts[FIX].splitlines() if not line.startswith(DISCLOSURE))
        texts[FIX] += f'\n{DISCLOSURE}say the search words go to the skills.sh catalogue.\n'
        self.red(skill_problems(texts, self.present), 'search disclosure does not name skills.sh and its telemetry setting')

    def test_part_named_in_lower_case(self):
        texts = dict(self.texts)
        texts[FIX] += '\nFor charts, chart contract audits the chart.\n'
        self.red(skill_problems(texts, self.present), 'names Chart Contract without saying it is pending')

    def test_onboarding_names_part_as_route(self):
        texts = dict(self.texts)
        texts['skills/one-onboarding/SKILL.md'] += '\nFor a missing connector, run mcp-builder.\n'
        self.red(skill_problems(texts, self.present), 'names mcp-builder without saying it is pending')

    def test_note_read_out_as_written(self):
        text = self.texts[FIX].replace('That line is a note to you: tell', 'Say that line to the person as written, then tell')
        self.assertNotEqual(text, self.texts[FIX])
        self.red(read_out_problems(text), 'has a note to Claude read out: Say that line')
        self.red(read_out_problems(text), 'does not call the "Pending:" line a note to Claude')
        self.red(read_out_problems(self.texts[FIX] + '\nThen say the Hand-off line below.\n'), 'read out: say the Hand-off line')

    def test_placeholder_file(self):
        self.red(placeholder_problems(self.paths + ['skills/xlsx/SKILL.md']), 'skills/xlsx/SKILL.md: placeholder for pending xlsx')


if __name__ == '__main__':
    unittest.main()
