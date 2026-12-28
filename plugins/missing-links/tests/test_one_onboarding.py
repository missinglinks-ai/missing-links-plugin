#!/usr/bin/env python3
"""Checks for the onboarding inside the Missing Links plugin. Run: python3 plugins/missing-links/tests/test_one_onboarding.py"""
import hashlib
import json
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((PLUGIN / 'tests' / 'bundled.json').read_text())
SOURCES = MANIFEST['sources']
SKILL = PLUGIN / 'skills' / 'one-onboarding'
DECLARED = 'skills/missing-links-reconcile/references/declared.json'
MARKER = b'Changed by Missing Links'

# The onboarding's files we write ourselves; every other file in its folders must be a pinned bundled copy. The plugin's
# manifest, connector list, licence and README are shared with the method, whose files tools/check-release.py fingerprints.
OWN = {
    'NOTICES.md',
    'commands/onboarding.md',
    'skills/one-onboarding/SKILL.md',
    'skills/one-onboarding/references/question-map.md',
    'skills/one-onboarding/references/hand-off.md',
    'skills/one-onboarding/references/seed.md',
    'skills/one-onboarding/references/seed-brand.md',
    'skills/fix-a-gap/SKILL.md',
    'tests/bundled.json', 'tests/test_one_onboarding.py', 'tests/test_fix_a_gap.py', 'tests/test_seed.py',
    'tests/test_seed_brand.py',
    'skills/one-onboarding/references/seed-lattice.md', 'tests/test_seed_lattice.py',
}
# The method's material stays out of the onboarding's files. NOTICES may name sources freely, and this file has to name
# the patterns.
BANNED = [r'\bexa\b', r'exa decisions', r'decision card', r'bayes', r'recommend\.py']
BANNED_SKIP = {'NOTICES.md', 'tests/test_one_onboarding.py'}
QUESTIONS = {
    10: 'May I look through your recent chats for tasks you repeat?',
    11: 'May I count which installed skills and connectors you have never used',
    12: 'Do you build software or keep a code project Claude works in?',
}
HAND_OFF = ['Small Business', 'Claude Code Setup', 'Claude Skills Analyzer', 'Find Skills',
            'Unused Skills Report']
# The method's own connectors (declared.json); the onboarding adds Small Business's set beside them.
METHOD_SERVERS = {'missing-links', 'exa-decisions', 'notion', 'asana', 'hubspot'}


def files():
    return {p.relative_to(PLUGIN).as_posix() for p in PLUGIN.rglob('*')
            if p.is_file() and '__pycache__' not in p.parts}


def pinned():
    return {rel for s in SOURCES for rel in s.get('files', {})}


def onboarding_folders():
    """The folders that hold only the onboarding: its skills' folders, shared/ and small-business/."""
    return {'/'.join(rel.split('/')[:2 if rel.startswith('skills/') else 1]) + '/'
            for rel in OWN | pinned() if rel.startswith(('skills/', 'shared/', 'small-business/'))}


def source(name):
    return next(s for s in SOURCES if s['name'] == name)


def called_incomplete(step0):
    """The parts step 0 names before "the installation is incomplete" that are not in this folder. A part the plugin
    does not carry, or that loads only in some places, would greet every new person with a fault that is not one."""
    before = step0.partition('the installation is incomplete')[0]
    named = re.findall(r'`([a-z0-9-]+)`', before) + [n for n in ('Unused Skills Report',) if n in before]
    return [n for n in named if not (PLUGIN / 'skills' / n / 'SKILL.md').is_file()]


class Bundle(unittest.TestCase):
    def test_five_sources_pinned(self):
        # The five hand-off sources come first; the pending route parts after them are checked by test_fix_a_gap.py.
        self.assertEqual([s['name'] for s in SOURCES[:len(HAND_OFF)]], HAND_OFF)
        for s in SOURCES:
            self.assertTrue(s['repo'] and s['commit'] and s['licence'], s['name'])
            self.assertIn(s['status'], {'bundled', 'pending', 'not-bundled'}, s['name'])
            if s['status'] == 'bundled':
                self.assertTrue(s['files'], f"{s['name']}: bundled with no files")
            else:
                self.assertNotIn('files', s, f"{s['name']}: {s['status']} but has a files map")
                reason = 'pending_reason' if s['status'] == 'pending' else 'reason'
                self.assertTrue(s.get(reason), f"{s['name']}: {s['status']} with no reason")

    def test_bundled_files_match_pinned_upstream(self):
        for s in SOURCES:
            for rel, pin in s.get('files', {}).items():
                path = PLUGIN / rel
                self.assertTrue(path.is_file(), f'{rel}: missing')
                data = path.read_bytes()
                if 'changed' in pin:
                    # Apache-2.0 section 4(b): a changed file says so; the manifest records what changed.
                    self.assertEqual(hashlib.sha256(data).hexdigest(), pin['changed']['sha256'], f'{rel}: differs from its recorded change')
                    self.assertIn(MARKER, data, f'{rel}: changed without the marker')
                    self.assertTrue(pin['changed']['removed'] or pin['changed']['edited'], rel)
                else:
                    self.assertEqual(hashlib.sha256(data).hexdigest(), pin['sha256'],
                                     f"{rel}: differs from {s['repo']}@{s['commit']}:{pin['from']}")
                    self.assertNotIn(MARKER, data, f'{rel}: marked as changed but matches upstream')

    def test_every_upstream_file_bundled_or_accounted_for(self):
        for s in SOURCES:
            if 'upstream_files' in s:
                omitted = s.get('omitted', [])
                self.assertEqual(len(s['files']) + len(omitted), s['upstream_files'], s['name'])
                for o in omitted:
                    self.assertTrue(o['sha256'] and o['why'], s['name'])

    def test_every_file_is_ours_or_pinned(self):
        inside = {rel for rel in files() if rel.startswith(tuple(onboarding_folders()))}
        self.assertEqual(inside - OWN - pinned(), set())
        self.assertEqual((OWN | pinned()) - files(), set())

    def test_notices_lists_every_source(self):
        notices = (PLUGIN / 'NOTICES.md').read_text()
        for s in SOURCES:
            for field in ('name', 'repo', 'commit'):
                self.assertIn(s[field], notices, f"NOTICES: {s['name']} {field}")
            self.assertIn(s['licence'], notices, f"NOTICES: {s['name']} licence")


class Contents(unittest.TestCase):
    def test_no_excluded_material(self):
        for rel in sorted((OWN | pinned()) - BANNED_SKIP):
            text = (PLUGIN / rel).read_text(errors='ignore')
            for pat in BANNED:
                self.assertIsNone(re.search(pat, text, re.I), f'{rel}: {pat}')

    def test_plugin_json(self):
        manifest = json.loads((PLUGIN / '.claude-plugin' / 'plugin.json').read_text())
        self.assertEqual(manifest['name'], 'missing-links')
        declared = json.loads((PLUGIN / 'skills' / 'missing-links-reconcile' / 'references' / 'declared.json').read_text())
        self.assertEqual(manifest['version'], declared['version'])
        self.assertIn('one-conversation onboarding', manifest['description'])
        self.assertEqual(manifest['license'], 'FSL-1.1-ALv2')

    def test_skill_names_questions_10_to_12_and_hand_off(self):
        skill = (SKILL / 'SKILL.md').read_text()
        self.assertIn('questions 10 to 12', skill)
        questions = (SKILL / 'references' / 'question-map.md').read_text()
        for n, text in QUESTIONS.items():
            self.assertRegex(questions, rf'\n\| {n} \|[^\n]*{re.escape(text)}', f'question {n}')
        hand_off = (SKILL / 'references' / 'hand-off.md').read_text()
        for name in HAND_OFF:
            self.assertRegex(hand_off, rf'\n- \*\*{re.escape(name)}\*\*: ', f'hand-off line for {name}')

    def test_only_a_part_this_folder_carries_can_make_the_installation_incomplete(self):
        step0 = re.search(r'\n## 0\. .*?(?=\n## 1\. )', (SKILL / 'SKILL.md').read_text(), re.S).group()
        self.assertIn('the installation is incomplete', step0)
        self.assertEqual(called_incomplete(step0), [])
        self.assertEqual(called_incomplete('`find-skills` (Find Skills), the Unused Skills Report skill, and the `catalogue` '
                                           'connector. For each part that is missing, say the installation is incomplete.'),
                         ['catalogue', 'Unused Skills Report'])
        hand_off = (SKILL / 'references' / 'hand-off.md').read_text()
        self.assertIn('"Unused Skills Report: not in this plugin yet, so I did not count what you have installed and never used"', hand_off)

    def test_every_place_skips_the_part_that_is_not_carried(self):
        """The README promises that the onboarding tells the person that the Unused Skills Report is not here yet, and
        skips that step. The five places that name it say the same, also for a person who has a copy of their own."""
        self.assertFalse((PLUGIN / 'skills' / 'unused-skills-report').exists())
        for path, words in ((PLUGIN / 'README.md', 'is not in this folder yet; until it is, the onboarding tells you so and skips that step.'),
                            (PLUGIN / 'NOTICES.md', 'Until then the onboarding says so and skips that step.'),
                            (SKILL / 'SKILL.md', 'Until it does, skip that step for everyone, leave out its question and its lens, and say so once, in its line at the close'),
                            (SKILL / 'references' / 'question-map.md', '| not until this plugin carries the Unused Skills Report; then only if'),
                            (SKILL / 'references' / 'hand-off.md', 'is not in this plugin yet: until it is, write "')):
            self.assertIn(words, path.read_text(), path.name)

    def test_the_helper_that_was_taken_out_is_offered_nowhere(self):
        """The IndieStack helper did not start, and the onboarding told people that a part was missing. No file outside
        the tests names it now but two: the README says that it was taken out, and `retired` tells a person who still
        has it."""
        for path in sorted(p for p in PLUGIN.rglob('*') if p.is_file() and '__pycache__' not in p.parts):
            rel = path.relative_to(PLUGIN).as_posix()
            lines = [line for line in path.read_text(errors='replace').splitlines() if 'indiestack' in line.lower()]
            if rel == 'README.md':
                self.assertTrue(lines)
                for line in lines:
                    self.assertRegex(line, r'\bIndieStack\b[^.]*\btaken out\b')
            elif rel != DECLARED and not rel.startswith('tests/'):
                self.assertEqual(lines, [], rel)
        declared = json.loads((PLUGIN / DECLARED).read_text())
        gone = next(item for item in declared['retired'] if item['name'] == 'IndieStack helper')
        # it never started, so no tool list names it, and the plugin's own list has not named it since it was taken out:
        # neither shows that a person's own entry is gone
        for words in ('GONE needs a list of every connector the person has set up themselves, those that failed to start included, without that name',
                      'a connector that does not start shows no tool', "neither is this plugin's own list", 'With no such list mark it UNKNOWN'):
            self.assertIn(words, gone['probe'])
        for rule in (declared['retired_note'], (PLUGIN / 'skills/missing-links-reconcile/SKILL.md').read_text()):
            self.assertIn('GONE or STILL THERE, or UNKNOWN where the probe says it cannot tell', rule)
        for part in ('abilities', 'connectors', 'companions', 'skills'):
            self.assertNotIn('indiestack', json.dumps(declared[part]).lower(), part)

    def test_mcp_is_the_methods_set_plus_small_business_set_and_nothing_starts_on_the_computer(self):
        servers = json.loads((PLUGIN / '.mcp.json').read_text())['mcpServers']
        small_business = source('Small Business')
        connectors = [rel for rel, pin in small_business['files'].items() if pin['from'] == 'small-business/.mcp.json']
        self.assertEqual(len(connectors), 1, 'Small Business connector manifest not bundled')
        expected = json.loads((PLUGIN / connectors[0]).read_text())['mcpServers']
        self.assertEqual({name: server for name, server in servers.items() if name in expected}, expected)
        self.assertEqual(set(servers) - set(expected), METHOD_SERVERS - set(expected))
        self.assertEqual([n for n, s in servers.items() if 'command' in s or not s['url'].startswith('https://')], [])

    def test_quickbooks_is_offered_with_its_end(self):
        """Intuit's older QuickBooks connector stops working in January 2027. While the plugin carries it, the README, the onboarding and
        the line that "check my setup" reads say so, and the onboarding says it before the person connects it or where they have it."""
        self.assertIn('intuit-quickbooks', json.loads((PLUGIN / '.mcp.json').read_text())['mcpServers'], 'when it goes, these sentences go too')
        self.assertIn("The QuickBooks connector in this list is Intuit's older one, and it stops working in January 2027.", (PLUGIN / 'README.md').read_text())
        self.assertIn("is Intuit's older one and stops working in January 2027. When the person names QuickBooks or has this connector connected, say so in one line "
                      "before anything is connected.", (SKILL / 'SKILL.md').read_text())
        self.assertIn('it stops working in January 2027', json.loads((PLUGIN / DECLARED).read_text())['connectors']['intuit-quickbooks']['what'])


if __name__ == '__main__':
    unittest.main()
