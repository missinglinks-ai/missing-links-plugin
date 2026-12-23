#!/usr/bin/env python3
"""One plugin for customers: the marketplace lists only Missing Links, the onboarding's skill prefix is gone,
no two skills or commands share a name, and no shipped file names a skill the plugin does not ship.

  python3 plugins/missing-links/tests/test_one_plugin.py
"""
import json
import re
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
ROOT = PLUGIN.parents[1]
# Built from pieces, so this file does not hold the prefix it looks for.
OLD_PREFIX = 'missing-links-onboarding' + ':'
PREFIX = 'missing-links' + ':'


def old_prefix_files(*folders):
    """Every file under the folders whose text holds the old skill prefix."""
    found = []
    for folder in folders:
        for path in sorted(folder.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and OLD_PREFIX in path.read_text(errors='ignore'):
                found.append(path.relative_to(folder.parent).as_posix())
    return found


def skill_name(skill_md):
    """The name Claude loads a skill by: its front matter's name, else its folder's."""
    m = re.match(r'---\r?\n(.*?)\r?\n---', skill_md.read_text(encoding='utf-8'), re.S)
    name = re.search(r'^name:\s*(.+?)\s*$', m.group(1), re.M) if m else None
    return name.group(1).strip('\'"') if name else skill_md.parent.name


def shared_names(plugins, root=ROOT):
    """Each skill or command name given more than once across the plugins, with where each one is."""
    seen = {}
    for plugin in plugins:
        for skill in sorted(plugin.glob('skills/*/SKILL.md')):
            seen.setdefault(('skill', skill_name(skill)), []).append(skill.relative_to(root).as_posix())
        for command in sorted(plugin.glob('commands/*.md')):
            seen.setdefault(('command', command.stem), []).append(command.relative_to(root).as_posix())
    return {'%s %s' % key: where for key, where in seen.items() if len(where) > 1}


def listed_plugins():
    index = json.loads((ROOT / '.claude-plugin/marketplace.json').read_text(encoding='utf-8'))
    return [ROOT / entry['source'] for entry in index['plugins']]


# The bundle's record names each file it leaves out by its upstream path, so it alone may name a left-out skill.
RECORD = 'plugins/missing-links/tests/bundled.json'


def shipped_files(root=ROOT):
    """Every file the public mirror ships, from the repository root."""
    return (root / 'tools' / 'public-mirror-paths.txt').read_text(encoding='utf-8').split()


def shipped_names(plugin=PLUGIN):
    """The skills and commands the plugin ships, by the name Claude loads each one by."""
    return ({skill_name(s) for s in plugin.glob('skills/*/SKILL.md')}
            | {c.stem for c in plugin.glob('commands/*.md')})


def left_out_skills(manifest, shipped):
    """The skills of a bundled source that this plugin leaves out: the skill folders its omitted files came from."""
    names = {m.group(1) for s in manifest['sources'] for o in s.get('omitted', [])
             if (m := re.search(r'(?:^|/)skills/([^/]+)/', o.get('from', '')))}
    return names - shipped


def skill_mention(name):
    """A hyphenated name counts wherever it stands as a word. A one-word name is also an everyday word, so it counts
    only where it is written as a skill: in code quotes, as a slash command, after a plugin prefix or under skills/."""
    if '-' in name:
        return re.compile(r'(?<![\w-])%s(?![\w-])' % re.escape(name))
    return re.compile(r'(?:`/?|(?<![\w./-])/|\b[a-z-]+:|skills/)%s(?![\w-])' % re.escape(name))


def unshipped_skill_mentions(rels, left_out, shipped, root=ROOT):
    """'path: name' for every shipped file that names a left-out skill, or calls a skill or command with this plugin's
    prefix that the plugin does not ship."""
    found = []
    for rel in rels:
        if rel == RECORD or rel.endswith('.png'):
            continue
        text = (root / rel).read_text(encoding='utf-8')
        found += ['%s: %s' % (rel, name) for name in sorted(left_out) if skill_mention(name).search(text)]
        found += ['%s: missing-links:%s' % (rel, name) for name in sorted(set(re.findall(r'missing-links:([a-z0-9-]+)', text)))
                  if name not in shipped]
    return found


class OnePlugin(unittest.TestCase):
    def test_no_file_carries_the_old_skill_prefix(self):
        self.assertEqual(old_prefix_files(ROOT / 'plugins', ROOT / 'directory'), [])

    def test_no_two_skills_or_commands_share_a_name(self):
        self.assertEqual(shared_names(listed_plugins()), {})

    def test_no_shipped_file_names_a_skill_that_is_not_shipped(self):
        manifest = json.loads((PLUGIN / 'tests' / 'bundled.json').read_text(encoding='utf-8'))
        shipped = shipped_names()
        left_out = left_out_skills(manifest, shipped)
        self.assertTrue(left_out, 'tests/bundled.json records no left-out skill, so this test would read nothing')
        self.assertEqual(sorted(n for n in left_out if (PLUGIN / 'skills' / n).exists()), [])
        self.assertEqual(unshipped_skill_mentions(shipped_files(), left_out, shipped), [])

    def test_the_skill_name_scan_finds_a_planted_name(self):
        left_out = {'gone-skill', 'reorder'}
        cases = {
            'a.txt': ('Then run `gone-skill`.\n', ['a.txt: gone-skill']),
            'b.txt': ('Say "stock is low" and /reorder runs.\n', ['b.txt: reorder']),
            'c.txt': ('Reorder when stock is low; the reorder point is in the sheet.\n', []),
            # Built from pieces, so this file does not call a command the plugin lacks.
            'd.txt': ('Run /missing-links:onboarding or /' + PREFIX + 'gone-command.\n', ['d.txt: ' + PREFIX + 'gone-command']),
            'e.txt': ('Run `ungone-skill-two` and `missing-links:setup`.\n', []),
        }
        with tempfile.TemporaryDirectory() as t:
            for rel, (text, _) in cases.items():
                (Path(t) / rel).write_text(text, encoding='utf-8')
            for rel, (_, expected) in cases.items():
                self.assertEqual(unshipped_skill_mentions([rel], left_out, {'onboarding', 'setup'}, Path(t)), expected, rel)

    def test_the_prefix_scan_finds_a_planted_prefix(self):
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t) / 'plugins'
            (folder / 'p' / 'skills' / 's').mkdir(parents=True)
            (folder / 'p' / 'skills' / 's' / 'SKILL.md').write_text('Run /' + OLD_PREFIX + 'setup first.\n')
            (folder / 'p' / 'README.md').write_text('Run /missing-links:onboarding first.\n')
            self.assertEqual(old_prefix_files(folder), ['plugins/p/skills/s/SKILL.md'])

    def test_the_name_check_finds_a_skill_or_command_given_twice(self):
        with tempfile.TemporaryDirectory() as t:
            one, two = Path(t) / 'one', Path(t) / 'two'
            for plugin, folder, name in ((one, 'a', 'same'), (two, 'b', 'same'), (two, 'c', 'other')):
                (plugin / 'skills' / folder).mkdir(parents=True)
                (plugin / 'skills' / folder / 'SKILL.md').write_text('---\nname: %s\ndescription: d\n---\n' % name)
            for plugin in (one, two):
                (plugin / 'commands').mkdir()
                (plugin / 'commands' / 'setup.md').write_text('---\ndescription: d\n---\n')
            self.assertEqual(sorted(shared_names([one, two], Path(t))), ['command setup', 'skill same'])
            self.assertEqual(shared_names([two], Path(t)), {})


if __name__ == '__main__':
    unittest.main()
