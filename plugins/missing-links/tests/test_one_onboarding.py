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
            'Unused Skills Report', 'IndieStack']
# The method's own connectors (declared.json); the onboarding adds Small Business's set and IndieStack beside them.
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


class Bundle(unittest.TestCase):
    def test_six_sources_pinned(self):
        # The six hand-off sources come first; the pending route parts after them are checked by test_fix_a_gap.py.
        self.assertEqual([s['name'] for s in SOURCES[:len(HAND_OFF)]], HAND_OFF)
        for s in SOURCES:
            self.assertTrue(s['repo'] and s['commit'] and s['licence'], s['name'])
            self.assertIn(s['status'], {'bundled', 'pending', 'entry', 'not-bundled'}, s['name'])
            if s['status'] == 'bundled':
                self.assertTrue(s['files'], f"{s['name']}: bundled with no files")
            elif s['status'] == 'entry':
                self.assertEqual(s['files'], {}, f"{s['name']}: entry but lists files")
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

    def test_mcp_is_the_methods_set_plus_small_business_set_plus_one_indiestack(self):
        servers = json.loads((PLUGIN / '.mcp.json').read_text())['mcpServers']
        small_business = source('Small Business')
        connectors = [rel for rel, pin in small_business['files'].items() if pin['from'] == 'small-business/.mcp.json']
        self.assertEqual(len(connectors), 1, 'Small Business connector manifest not bundled')
        expected = json.loads((PLUGIN / connectors[0]).read_text())['mcpServers']
        indiestack = source('IndieStack')
        self.assertNotIn(indiestack['server'], expected)
        expected = {**expected, indiestack['server']: indiestack['entry']}
        self.assertEqual({name: server for name, server in servers.items() if name in expected}, expected)
        self.assertEqual(set(servers) - set(expected), METHOD_SERVERS - set(expected))
        self.assertEqual([n for n in servers if 'indiestack' in n.lower()], [indiestack['server']])


if __name__ == '__main__':
    unittest.main()
