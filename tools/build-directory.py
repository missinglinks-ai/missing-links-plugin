#!/usr/bin/env python3
"""Build the Directory edition of the plugin: directory/missing-links, from directory-src/missing-links.

The Directory edition is a small plugin that stands by itself. It reads only what the person types or pastes in the
chat, stores nothing and sends nothing anywhere. Its files are hand-written in directory-src/missing-links; the build
copies them and adds the icon (directory/icon.png), then checks the result. Claude's plugin directory takes, from organizations that are not Verified, only Markdown, text, JSON,
YAML and images, 500 KiB of non-image files in all, no hooks, and front matter of name and description only. This
edition holds itself to less: Markdown, JSON and the icon, no .mcp.json, commands, hooks or code.

It also carries no code block. The directory does not accept by itself a new version that changes the text of a
plugin with code blocks (its finding "Text changed in a plugin with commands", read on 2 Jan 2027: every version
from 0.3.10 to 0.3.17 was refused for the four files that had one). A card's shape is written as a quoted block.

And it names no web address that the version the directory serves does not have (its finding "Names a new web
address", read on 2 Jan 2027 for 0.3.18). A file name written without its folder reads as one, because .md is a
country ending: 0.3.18 had two such names new. KNOWN_ADDRESSES is what the served 0.3.9 holds; a name goes into
it only after the directory serves a version that carries it.

The edition has its own version, written by hand in directory-src/missing-links/.claude-plugin/plugin.json. Raise
it only when the edition's own text changes. The directory takes each changed version of the folder as a new
submission, so while the build stamped the full plugin's number into it, every release of the full plugin was
one: eight refused versions between 31 Dec 2026 and 2 Jan 2027 for one and the same difference.

POLICY holds the rest of what that first finding lists. --profile reports all of it for any plugin folder.

An optional save can be built in by level, from directory-src/optional/save. The default build carries none of it.
  1  a card, saved on the person's ask as a file in a folder they name
  2  level 1, and a checklist of which plugins they have set up, with no business content
Level 3, the Library seed, is in the full edition only: its placeholder in directory-src/optional/save is never built.

  python3 tools/build-directory.py                  rebuild directory/missing-links
  python3 tools/build-directory.py --save-level N   rebuild it with the optional save up to level N (0, 1 or 2)
  python3 tools/build-directory.py --check          exit 1 if the committed edition is stale or breaks a rule;
                                                    with --save-level N, stale against the build at level N
  python3 tools/build-directory.py --profile DIR    report what would make the directory refuse a change of
                                                    text in the plugin folder DIR; exit 1 if anything is found
  python3 tools/build-directory.py --claude-check   run Claude Code's own check of the edition, strictly
                                                    (claude plugin validate --profile directory --strict);
                                                    exit 2 if Claude Code is not on this machine

Run from the repository root.
"""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'directory-src' / 'missing-links'
SAVE_SRC = ROOT / 'directory-src' / 'optional' / 'save'
OUT = ROOT / 'directory' / 'missing-links'
ICON = ROOT / 'directory' / 'icon.png'
ICON_REL = '.claude-plugin/icon.png'
MANIFEST = '.claude-plugin/plugin.json'
README = 'README.md'
SKILL = 'skills/missing-links/SKILL.md'
CHECK = 'skills/missing-links/references/check.md'

TEXT = {'.md', '.json'}
# Claude's plugin directory: 500 KiB of non-image files for an organization that is not Verified (AGENTS.md).
LIMIT = 500 * 1024
# The directory's pre-submission checklist: no single file over 256 KiB (tools/test_submission_requirements.py).
FILE_LIMIT = 256 * 1024

# The sentences each save level rewrites. Each must be in its file, so a change in the source fails the build loudly.
KEEP_DESCRIPTION = 'keeps nothing and connects to nothing.'
KEEP_README = '- It keeps nothing. A card is text in the chat: copy it if you want it later.'
SENDS_README = '- It connects to nothing and sends nothing anywhere.'
KEEP_SKILL = '- Nothing from this chat is kept or sent anywhere.'
KEEP_CHECK = 'This skill keeps nothing of the check after the chat.'
SAVED_SENDS_README = ('- It connects to nothing of its own, and sends nothing anywhere except a file you said yes to, '
                      'to the folder you named.')
SAVED_CHECK = ('This skill keeps nothing of the check after the chat, unless the person asks to save the card: then '
               'follow `references/save-card.md`.')

# Levels up to the one asked for are built in: each level's files, and the sentences of the highest level.
SAVE_LEVELS = {
    1: {
        'files': {'1-card.md': 'skills/missing-links/references/save-card.md'},
        'swaps': {
            'description': [(KEEP_DESCRIPTION,
                             'connects to nothing on its own, and keeps nothing unless you ask it to save a card: then '
                             'it shows you the exact card and saves it as a file in a folder you name, through a '
                             'storage connector you already have on.')],
            README: [(KEEP_README,
                      '- It keeps nothing unless you ask it to save a card. Then it shows you the exact card first, '
                      'and saves it as a file in the folder you name, through a storage connector you already have '
                      'on. Each save needs your yes.'),
                     (SENDS_README, SAVED_SENDS_README)],
            SKILL: [(KEEP_SKILL, '- Nothing from this chat is kept or sent anywhere, except a card the person asks to '
                                 'save: then follow `references/save-card.md`.')],
            CHECK: [(KEEP_CHECK, SAVED_CHECK)],
        },
    },
    2: {
        'files': {'2-tour.md': 'skills/missing-links/references/save-tour.md'},
        'swaps': {
            'description': [(KEEP_DESCRIPTION,
                             'connects to nothing on its own, and keeps nothing unless you ask it to save a card, or a '
                             'checklist of which plugins you have turned on: then it shows you the exact text and '
                             'saves it as a file in a folder you name, through a storage connector you already have '
                             'on.')],
            README: [(KEEP_README,
                      '- It keeps nothing unless you ask it to save a card, or a short checklist of which plugins you '
                      'have set up, with no business content. Then it shows you the exact text first, and saves it as '
                      'a file in the folder you name, through a storage connector you already have on. Each save '
                      'needs your yes.'),
                     (SENDS_README, SAVED_SENDS_README)],
            SKILL: [(KEEP_SKILL, '- Nothing from this chat is kept or sent anywhere, except what the person asks to '
                                 'save: a card (follow `references/save-card.md`) or their checklist of plugins '
                                 '(follow `references/save-tour.md`).')],
            CHECK: [(KEEP_CHECK, SAVED_CHECK)],
        },
    },
}


def swap(text, swaps, where):
    for old, new in swaps:
        if old not in text:
            raise SystemExit(f'build-directory: expected text not found in {where}: {old[:70]}...')
        text = text.replace(old, new)
    return text


def build(dest, save_level=0):
    if save_level not in (0, *SAVE_LEVELS):
        raise SystemExit(f'build-directory: --save-level takes 0, 1 or 2, got {save_level}')
    if dest.exists():
        shutil.rmtree(dest)
    files = {p.relative_to(SRC).as_posix(): p for p in sorted(SRC.rglob('*')) if p.is_file()}
    for level in range(1, save_level + 1):
        files.update({rel: SAVE_SRC / name for name, rel in SAVE_LEVELS[level]['files'].items()})
    swaps = SAVE_LEVELS[save_level]['swaps'] if save_level else {}
    for rel, path in files.items():
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if rel == MANIFEST:
            source = json.loads(path.read_text(encoding='utf-8'))
            # The edition's own version, written by hand in its source: a release of the full plugin does not move it.
            version = source.get('version')
            if not isinstance(version, str) or not VERSION.fullmatch(version):
                raise SystemExit(f'build-directory: {MANIFEST} in directory-src needs its own version, three '
                                 f'numbers with dots, got {version!r}')
            manifest = {'name': source['name'], 'displayName': source['displayName'], 'version': version,
                        **{k: v for k, v in source.items() if k not in ('name', 'displayName', 'version')}}
            manifest['description'] = swap(manifest['description'], swaps.get('description', []), 'the description')
            target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        elif rel in swaps:
            text = path.read_text(encoding='utf-8')
            if rel == README:
                # The README opens with the manifest description word for word, so it takes the same words.
                text = swap(text, swaps['description'], README)
            target.write_text(swap(text, swaps[rel], rel), encoding='utf-8')
        else:
            shutil.copyfile(path, target)
    shutil.copyfile(ICON, dest / ICON_REL)


ADDRESS = re.compile(r'(?<![\w./@-])(?:[A-Za-z][\w+.-]*://)?[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![\w-])')
KNOWN_ADDRESSES = {'SKILL.md', 'http://www.apache.org', 'https://github.com', 'https://missinglinks.ai',
                   'method.md', 'not-covered.md'}
# The optional save at level 2 tells the person the name of the file it writes for them. No listed version
# carries it: a build with that level would be held by the directory for this name until an appeal.
SAVE_ADDRESSES = {'plugins-checklist.md'}


def addresses(text):
    """What reads as a web address: a name with a dot and letters after it that no folder, dot or @ stands
    before, with its scheme when it has one. `references/check.md` is a path; `check.md` alone reads as a host."""
    return {m.group(0) for m in ADDRESS.finditer(text)}


# What the directory's finding "Text changed in a plugin with commands" lists, read on 2 Jan 2027, beside code blocks
# and web addresses, which have their own rules above. A version whose text holds one of these makes the directory
# refuse every later change of text by itself. Like the directory's own check these match words, so they can flag
# harmless text: reword it, do not loosen the rule. Each is (what the directory calls it, what is looked for).
POLICY = (
    ('shell, install or download command',
     r'(?<![\w/.-])(?:curl|wget|sudo|chmod|npx|uvx|pipx|pip3?|brew|apt-get|apt install|yum|dnf|docker|bash|zsh'
     r'|powershell|git clone|claude plugin|/plugin install)(?![\w-])'),
    ('package manager name',
     r'(?i)(?<![\w/.-])(?:npm|pnpm|yarn|pypi|conda|nuget|homebrew|rubygems|crates\.io)(?![\w-])'),
    ('name of a settings or credentials file',
     r'(?i)(?<![\w-])(?:settings(?:\.local)?\.json|\.env\b|credentials\.json|\.aws/credentials|\.npmrc|\.netrc|id_rsa'
     r'|\.mcp\.json|\.claude\.json|config\.toml|secrets?\.(?:json|ya?ml|toml))'),
    ('variable such as $TOKEN', r'\$(?:[A-Z_][A-Z0-9_]{2,}\b|\{)'),
    ('hook name',
     r'\b(?:SessionStart|SessionEnd|PreToolUse|PostToolUse|PostToolUseFailure|UserPromptSubmit|SubagentStart'
     r'|SubagentStop|PreCompact|PostCompact)\b'),
    ('agent file name',
     r'(?<![\w-])(?:CLAUDE(?:\.local)?\.md|AGENTS(?:\.override)?\.md|GEMINI\.md|\.cursorrules'
     r'|copilot-instructions\.md)(?![\w-])'),
    ('command-line option', r'(?<![\w-])--[A-Za-z][\w-]+'),
    ('step that starts another AI agent',
     r'(?i)\bsub-?agents?\b|\b(?:spawn|launch|start|run)s? (?:a|an|another|a new|new) (?:AI )?(?:agent|claude|session)\b'
     r'|\bTask tool\b|\bclaude -p\b'),
    ('option such as ${user_config.name}', r'\$\{\s*user_config\b'),
    ('character code', r'&#[xX]?[0-9A-Fa-f]+;|&(?:amp|lt|gt|quot|apos|nbsp);'),
    ('code that looks like an address', r'\b(?:window|document|location|globalThis|navigator)\.[A-Za-z_]\w*'),
    ('link that is not plain [text](target)',
     r'\]\(\s*\)|\]\([^)\n]*\s[^)\n]*\)|\]\[[^\]\n]*\]|<https?://[^>\s]+>|<a\s+href'),
)
POLICY_RULES = tuple((name, re.compile(pattern)) for name, pattern in POLICY)
PROFILE_TEXT = {'.md', '.json', '.txt', '.yml', '.yaml'}
VERSION = re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)')


def policy(text):
    """(what the directory calls it, 1-based line, what was found) for each POLICY item in the text, in line order."""
    found = []
    for number, line in enumerate(text.split('\n'), 1):
        for name, rule in POLICY_RULES:
            hit = rule.search(line)
            if hit:
                found.append((name, number, hit.group(0)))
    return found


def profile(folder):
    """What would make the directory refuse a change of text in any plugin folder: counts by kind, and the places.
    A report for a folder this tool does not build; nothing is changed."""
    base = Path(folder)
    places = {}
    for q in sorted(base.rglob('*')):
        if not q.is_file() or '.git' in q.relative_to(base).parts:
            continue
        rel = q.relative_to(base).as_posix()
        if q.suffix.lower() not in PROFILE_TEXT:
            if q.suffix.lower() not in ('.png', '.jpg', '.jpeg', '.svg', '.gif', '.webp'):
                places.setdefault('file that is neither text nor an image', []).append(rel)
            continue
        text = q.read_text(encoding='utf-8', errors='replace')
        if q.suffix.lower() == '.md' and q.name not in ('LICENSE.md', 'LICENSE'):
            places.setdefault('code block', []).extend(f'{rel}:{number}' for number in code_blocks(text))
        places.setdefault('web address', []).extend(f'{rel}: {found}' for found in sorted(addresses(text)))
        for name, number, found in policy(text):
            places.setdefault(name, []).append(f'{rel}:{number}: {found}')
    return {name: rows for name, rows in places.items() if rows}


def code_blocks(text):
    """The 1-based line numbers where a code block starts in Markdown: a fence, or a line indented by four
    spaces or a tab after an empty line, outside a list."""
    found, blank, in_list = [], True, False
    for number, line in enumerate(text.split('\n'), 1):
        bare = line.lstrip(' >')
        if bare.startswith(('```', '~~~')):
            found.append(number)
        elif blank and not in_list and re.match(r'(?: {4}|\t)\S', line):
            found.append(number)
        if line.strip():
            in_list = bool(re.match(r'\s*(?:[-*+]|\d+[.)])\s', line)) or (in_list and line.startswith((' ', '\t')))
        blank = not line.strip()
    return found


def rules(dest):
    fails = []
    total = 0
    known = KNOWN_ADDRESSES | (SAVE_ADDRESSES if any(dest.rglob('save-tour.md')) else set())
    for q in sorted(dest.rglob('*')):
        if not q.is_file():
            continue
        rel = q.relative_to(dest).as_posix()
        data = q.read_bytes()
        if len(data) > FILE_LIMIT:
            fails.append(f'{rel}: {len(data)} bytes, over {FILE_LIMIT}')
        if rel == ICON_REL:
            continue
        if q.suffix.lower() not in TEXT:
            fails.append(f'file type not accepted, only Markdown, JSON and {ICON_REL}: {rel}')
        if q.name == '.mcp.json' or rel.startswith(('commands/', 'hooks/', 'agents/')):
            fails.append(f'part this edition does not carry: {rel}')
        total += len(data)
        if data.startswith(b'#!') or b'\x00' in data:
            fails.append(f'starts with #! or holds a NUL byte: {rel}')
        if q.suffix.lower() == '.md' and rel != 'LICENSE.md':
            for number in code_blocks(data.decode('utf-8', 'replace')):
                fails.append(f'code block, which makes the directory refuse every later text change: {rel}:{number}')
        for found in sorted(addresses(data.decode('utf-8', 'replace')) - known):
            fails.append(f'new web address, which makes the directory refuse the version: {rel}: {found}')
        for name, number, found in policy(data.decode('utf-8', 'replace')):
            fails.append(f'{name}, on the directory finding list: {rel}:{number}: {found}')
    if total > LIMIT:
        fails.append(f'non-image files total {total // 1024} KiB, over {LIMIT // 1024} KiB')
    for s in dest.rglob('SKILL.md'):
        head = s.read_text(encoding='utf-8').split('\n---', 1)[0]
        keys = re.findall(r'^([A-Za-z_-]+):', head, re.M)
        if keys != ['name', 'description']:
            fails.append(f'front matter keys other than name and description: {s.relative_to(dest)}')
    return fails, total


def parse(argv):
    """(check, save level, folder to profile, run Claude Code's check) from the arguments, or exit 2 naming the
    one it cannot read."""
    check, level, folder, claude, rest = False, 0, None, False, list(argv)
    while rest:
        arg = rest.pop(0)
        if arg == '--check':
            check = True
        elif arg == '--save-level' and rest and rest[0] in ('0', '1', '2'):
            level = int(rest.pop(0))
        elif arg == '--profile' and rest:
            folder = rest.pop(0)
        elif arg == '--claude-check':
            claude = True
        else:
            got = f'--save-level {rest[0]!r}' if arg == '--save-level' and rest else repr(arg)
            print(f'build-directory: cannot read {got}; --save-level takes 0, 1 or 2\n{__doc__}', file=sys.stderr)
            sys.exit(2)
    return check, level, folder, claude


def main(argv=None):
    check, level, folder, claude = parse(sys.argv[1:] if argv is None else argv)
    if folder is not None:
        if not Path(folder).is_dir():
            print(f'build-directory: --profile needs a folder, got {folder!r}', file=sys.stderr)
            return 2
        found = profile(folder)
        print(f'directory profile of {folder}: {sum(map(len, found.values()))} place(s) in {len(found)} kind(s)')
        for name, rows in found.items():
            print(f'{len(rows):5d}  {name}: ' + '; '.join(rows[:3]) + (' ...' if len(rows) > 3 else ''))
        return 1 if found else 0
    if claude:
        tool = shutil.which('claude') or os.path.expanduser('~/.local/bin/claude')
        if not os.path.isfile(tool):
            print('build-directory: Claude Code is not on this machine, its check was not run', file=sys.stderr)
            return 2
        return subprocess.run([tool, 'plugin', 'validate', str(OUT), '--profile', 'directory', '--strict']).returncode
    if check:
        with tempfile.TemporaryDirectory() as t:
            fresh = Path(t) / 'missing-links'
            build(fresh, level)
            a = {q.relative_to(fresh).as_posix(): q.read_bytes() for q in fresh.rglob('*') if q.is_file()}
            b = {q.relative_to(OUT).as_posix(): q.read_bytes() for q in OUT.rglob('*') if q.is_file()} if OUT.exists() else {}
            stale = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        fails, total = rules(OUT) if OUT.exists() else (['directory/missing-links is missing'], 0)
        fails += [f'stale, run tools/build-directory.py: {k}' for k in stale[:10]]
    else:
        build(OUT, level)
        fails, total = rules(OUT)
    print(f'directory edition (save level {level}): {total // 1024} KiB of non-image files')
    for f in fails:
        print('FAIL', f)
    print('PASS' if not fails else f'{len(fails)} failure(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
