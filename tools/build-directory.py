#!/usr/bin/env python3
"""Build the directory edition of the plugin: directory/missing-links, from plugins/missing-links.

Anthropic's plugin directory accepts, from organizations that are not Verified, only Markdown,
text, JSON, YAML and PNG/JPEG/GIF/WebP/ICO files, 500 KiB of non-image files in all, no hooks,
and only the allowed front-matter keys. The marketplace edition (plugins/missing-links) keeps the
session hook, the page-kit code and the tests; the directory edition carries the same skills and
connectors without them, and says so in its README.

  python3 tools/build-directory.py           rebuild directory/missing-links
  python3 tools/build-directory.py --check   exit 1 if the committed edition is stale or breaks a rule

Run from the repository root.
"""
import hashlib, json, re, shutil, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'plugins' / 'missing-links'
OUT = ROOT / 'directory' / 'missing-links'
ICON = ROOT / 'directory' / 'icon.png'
PRIVACY_URL = 'https://missinglinks.ai/privacy'
REPO = 'https://github.com/missinglinks-ai/missing-links-plugin'

IMAGES = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico'}
TEXT = {'.md', '.txt', '.json', '.yaml', '.yml'}
LIMIT = 500 * 1024
SKIP_DIRS = ('hooks/', 'tests/', 'skills/missing-links-pages/assets/kit-tools/')
# Notes on running the kit's build code, which this edition does not carry.
K = 'skills/missing-links-pages/assets/kit/'
SKIP_FILES = {'skills/atlas-context-discovery/TESTS.txt', K + 'storyboard/README.md', K + 'house-kit/README.md', K + 'atlas-close/README.md',
              K + 'atlas-fit/README.md', K + 'atlas-place/README.md', K + 'atlas-ring/README.md'}
DECLARED = 'skills/missing-links-reconcile/references/declared.json'

BAYES_SRC = 'skills/missing-links/scripts/bayes.py'
BAYES_MD = 'skills/missing-links/references/bayes.md'
CSS_SRC = 'skills/missing-links-pages/assets/design-system/components/bundle.css'
CSS_MD = 'skills/missing-links-pages/assets/design-system/components/bundle-css.md'

EDITION_NOTE = (
    '> **Directory edition.** The same skills, command and Missing Links connector as the marketplace edition, without Exa '
    '(add Exa\'s own connector from Claude\'s connector directory) and '
    'without three things the Claude directory accepts only from verified publishers: the one-line '
    'session hook, the page kit\'s build code (Node) and the Python tests. Pages are built from the '
    'design system and the card rules carried here. For the build checks, add the marketplace '
    f'`missinglinks-ai/missing-links-plugin` ({REPO}).\n\n'
)

# Exact text swaps, per file. Each old text must be present, so a change upstream fails loudly.
SWAPS = {
    'skills/missing-links/SKILL.md': [
        ('- **The sealed guess.** Use `scripts/bayes.py`:',
         '- **The sealed guess.** Use the code in `references/bayes.md` (save it as `bayes.py` and run it with your code tool):'),
        ('`exa-decisions` connector', '`Exa` connector (Exa\'s own, from Claude\'s directory)'),
        ("If the Exa Decisions connector is connected (this plugin's Connectors tab)",
         "If Exa's own connector is connected (added from Claude's connector directory)"),
        ("the Exa Decisions connector's `web_search_advanced_exa` tool for outside evidence, only when it is connected; and code execution (`Bash` in Claude Code) to run `scripts/bayes.py`.",
         "Exa's own connector's `web_search_advanced_exa` tool for outside evidence, only when it is connected; and code execution (`Bash` in Claude Code) to run `bayes.py`, saved from `references/bayes.md`."),
        ("that connecting it is one tap on the plugin's Connectors tab.",
         "that they can add Exa's own connector from Claude's connector directory."),
    ],
    'skills/missing-links-reconcile/SKILL.md': [
        ("   - a connector: they connect it on this plugin's Connectors tab;",
         "   - a connector: Missing Links, on this plugin's Connectors tab; Exa, from Claude's connector directory (Customize, then Connectors);"),
    ],
    'skills/atlas-context-discovery/SKILL.md': [
        ('- `TESTS.txt`: the cases this skill was checked against.\n', ''),
    ],
    'skills/atlas-radar/SKILL.md': [
        ('`exa-decisions` connector', '`Exa` connector (Exa\'s own, from Claude\'s directory)'),
    ],
    'skills/missing-links-pages/SKILL.md': [
        ("- `assets/kit/`: the page kit. `storyboard/build.js` builds a page from one content file and runs every check (`house-kit/check.js`, `atlas-fit/fit-check.js`); `storyboard/compose.js` builds one from a list of cards; `storyboard/starter-content.js` is the blank to fill. `house-kit/DECISION-CARD.md` and `START-PACK.md` hold the rules each card must meet. `storyboard/pages.json` starts empty: it fills with this person's own pages.\n- `assets/kit-tools/`: two helpers the kit's notes name.\n",
         "- `assets/kit/`: the page kit's rules. `house-kit/DECISION-CARD.md` and `START-PACK.md` hold the rules each card must meet; `storyboard/pages.json` starts empty and fills with this person's own pages. The kit's build code is in the marketplace edition only (see the README).\n"),
        ("2. Write the content file from `starter-content.js`, with the person's own words and the cards from the method (missing-links skill, pack section 11).\n3. Run `node ${CLAUDE_SKILL_DIR}/assets/kit/storyboard/build.js build <content.js> <out.html>`. A failed check is a stop: fix the card and build again. The decide-card checks refuse a card without the method (rubric, sealed guess, missing link with a done-when).\n",
         "2. Write the page's content with the person's own words and the cards from the method (missing-links skill, pack section 11).\n3. Build the page from the design system's components (`components/bundle-css.md` holds the stylesheet) and check every card against `DECISION-CARD.md` and `START-PACK.md` yourself. A decide card without the method (rubric, sealed guess, missing link with a done-when) is not shown.\n"),
        ("Where code cannot run, build the page by hand from the design system's components and say that the checks did not run.\n",
         "Say on the page that the kit's automatic checks did not run; they run in the marketplace edition.\n"),
        ("**Which tool does what:** `Write` for the content file, `Bash` to run the build with `node`, and an artifact to show the page.",
         "**Which tool does what:** `Write` for the page, and an artifact to show it."),
        ('**Tools:** `Write`, `Bash` and `storage` connector.', '**Tools:** `Write` and `storage` connector.'),
    ],
    'README.md': [
        ('- `scripts/bayes.py` is the hardened version:',
         '- `references/bayes.md` holds the hardened version, as code to save as `bayes.py`:'),
        ('- **Hooks**: one, at the start of a session in Cowork and Claude Code. It prints a single line saying the plugin is installed. It gives Claude no instruction and calls nothing. Claude picks skills by their descriptions: most start when you ask, and the main one is also used at the start of a chat when you keep a Missing Links record.\n',
         '- **Hooks**: none in this edition. Claude picks skills by their descriptions: most start when you ask, and the main one is also used at the start of a chat when you keep a Missing Links record.\n'),
        ('`tests/regression.py` runs the 18 acceptance tests on the probability code.',
         'The 18 acceptance tests on the probability code (`references/bayes.md`) run in the marketplace edition.'),
        ('## What\'s included: connectors, skills, commands, hooks', '## What\'s included: connectors, skills, commands'),
        ('  - **Exa Decisions** (optional): typed probabilities from web evidence, used as one source among others. It needs an Exa sign-in.',
         '  - **Exa** (optional): typed probabilities from web evidence, used as one source among others. This edition does not carry it: add Exa\'s own connector from Claude\'s connector directory.'),
        ('`mcp.exa.ai` (Exa Decisions, only if you connect it; Exa is a connector listed in Claude\'s own directory)',
         '`mcp.exa.ai` (only if you add Exa\'s own connector from Claude\'s directory)'),
        ("- **Connectors** (on this plugin's Connectors tab; each person signs in with their own account):",
         "- **Connectors** (Missing Links on this plugin's Connectors tab, each person signs in with their own account; Exa from Claude's directory):"),
        ('  - **Missing Links** (`https://mcp.missinglinks.ai/mcp`): your own Library.',
         '  - **Missing Links** (`https://mcp.missinglinks.ai/mcp`, carried here; each person signs in with their own account): your own private space.'),
    ],
    DECLARED: [
        # The test count changes whenever a test is added, so this one is matched by pattern.
        (re.compile(r'"probe": "python3 -I tests/regression\.py skills/missing-links/scripts/bayes\.py: \d+ of \d+"'),
         '"probe": "the code in skills/missing-links/references/bayes.md runs and gives a sealed guess"'),
        ('"probe": "node assets/kit/storyboard/build.js build <content.js> <out.html> runs and its checks pass"',
         '"probe": "a page built from the design system shows each card with the method"'),
        ('skills/missing-links/scripts/bayes.py', BAYES_MD),
    ],
}


def front_matter(text, rel):
    """Keep only name and description, the description as one double-quoted string."""
    if not text.startswith('---\n'):
        return text
    head, body = text[4:].split('\n---', 1)
    keys = {}
    current = None
    for line in head.split('\n'):
        m = re.match(r'^([A-Za-z_-]+):\s?(.*)$', line)
        if m:
            current = m.group(1)
            keys[current] = m.group(2)
        elif current and line.startswith((' ', '\t')):
            keys[current] += ' ' + line.strip()
    out = []
    for k in ('name', 'description'):
        if k in keys:
            v = keys[k].strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in '\'"':
                v = v[1:-1].replace("''", "'") if v[0] == "'" else json.loads(v)
            out.append(f'{k}: {json.dumps(v, ensure_ascii=False)}' if k == 'description' else f'{k}: {v}')
    return '---\n' + '\n'.join(out) + '\n---' + body


def build(dest):
    if dest.exists():
        shutil.rmtree(dest)
    files = sorted(p for p in SRC.rglob('*') if p.is_file() and not p.is_symlink() and '__pycache__' not in p.parts)
    for p in files:
        rel = p.relative_to(SRC).as_posix()
        if rel.startswith(SKIP_DIRS) or rel in SKIP_FILES:
            continue
        ext = p.suffix.lower()
        if not (ext in TEXT or ext in IMAGES or rel == 'LICENSE'):
            continue
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if ext in IMAGES:
            shutil.copyfile(p, target)
            continue
        text = p.read_text(encoding='utf-8')
        for old, new in SWAPS.get(rel, []):
            if isinstance(old, re.Pattern):
                text, found = old.subn(lambda _m, new=new: new, text)
                if not found:
                    raise SystemExit(f'build-directory: expected pattern not found in {rel}: {old.pattern[:70]}...')
                continue
            if old not in text:
                raise SystemExit(f'build-directory: expected text not found in {rel}: {old[:70]}...')
            text = text.replace(old, new)
        if rel == 'README.md':
            text = re.sub(r'^(# [^\n]*\n\n)', lambda m: m.group(1) + EDITION_NOTE, text, count=1)
        if p.name in ('SKILL.md',) or rel.startswith('commands/'):
            text = front_matter(text, rel)
        target.write_text(text, encoding='utf-8')
    (dest / BAYES_MD).write_text(
        '# The sealed-guess code\n\nThe probability code the missing-links skill uses for the sealed guess. '
        'Only with explicit approval for isolated offline calculation, save the block below as `bayes.py` and run it with your code tool; it needs only Python\'s standard library.\n\n'
        '```python\n' + (SRC / BAYES_SRC).read_text(encoding='utf-8').rstrip('\n') + '\n```\n', encoding='utf-8')
    (dest / CSS_MD).write_text(
        '# The design system stylesheet\n\nThe components\' stylesheet. Put it in a page\'s `<style>` after the tokens.\n\n'
        '```css\n' + (SRC / CSS_SRC).read_text(encoding='utf-8').rstrip('\n') + '\n```\n', encoding='utf-8')
    manifest = dest / '.claude-plugin' / 'plugin.json'
    pj = json.loads(manifest.read_text())
    pj['icon'] = '.claude-plugin/icon.png'
    pj['privacyPolicyUrl'] = PRIVACY_URL
    # The listing reads this description: it must not claim connectors this edition does not carry;
    # it may say where a customer adds one (Exa, from Claude's connector directory).
    carried = ' Carries the Missing Links connector, Exa Decisions and the method\'s skills.'
    if carried not in pj['description']:
        raise SystemExit('build-directory: expected connector sentence not found in plugin.json description')
    pj['description'] = pj['description'].replace(carried, ' Carries the Missing Links connector, optional helpers (Notion, Asana, HubSpot) and the method\'s skills; Exa is added from Claude\'s connector directory.')
    manifest.write_text(json.dumps(pj, indent=2, ensure_ascii=False) + '\n')
    shutil.copyfile(ICON, dest / '.claude-plugin' / 'icon.png')
    # Exa: the directory lists Exa's own connector, so this edition points to it instead of carrying its own copy.
    # Missing Links: carried again since its sign-in opened to everyone (owner, 15 Dec 2026).
    mcp = json.loads((dest / '.mcp.json').read_text())
    mcp['mcpServers'].pop('exa-decisions')
    (dest / '.mcp.json').write_text(json.dumps(mcp, indent=2) + '\n')
    declared = dest / DECLARED
    d = json.loads(declared.read_text())
    exa = d['connectors']['exa-decisions']
    exa.pop('url'); exa.pop('type', None)
    exa['what'] = "Exa's own connector, added from Claude's connector directory"
    exa['probe'] = "web_search_advanced_exa is in the tool list and comes from Exa's own connector (named Exa); verify its schema supports the requested filters and typed decisions"
    d['files_sha256'] = {
        q.relative_to(dest).as_posix(): hashlib.sha256(q.read_bytes()).hexdigest()
        for q in sorted(dest.rglob('*')) if q.is_file() and q.relative_to(dest).as_posix() != DECLARED}
    declared.write_text(json.dumps(d, indent=1, ensure_ascii=False) + '\n')


def rules(dest):
    fails = []
    total = 0
    for q in sorted(dest.rglob('*')):
        if not q.is_file():
            continue
        rel = q.relative_to(dest).as_posix()
        ext = q.suffix.lower()
        if ext in IMAGES:
            continue
        if not (ext in TEXT or rel == 'LICENSE'):
            fails.append(f'file type not accepted: {rel}')
        data = q.read_bytes()
        total += len(data)
        if data.startswith(b'#!') or b'\x00' in data:
            fails.append(f'starts with #! or holds a NUL byte: {rel}')
    if total > LIMIT:
        fails.append(f'non-image files total {total // 1024} KiB, over 500 KiB')
    if (dest / 'hooks').exists():
        fails.append('hooks folder present')
    for s in dest.rglob('SKILL.md'):
        head = s.read_text().split('\n---', 1)[0]
        keys = re.findall(r'^([A-Za-z_-]+):', head, re.M)
        if set(keys) - {'name', 'description'}:
            fails.append(f'front matter keys beyond name and description: {s.relative_to(dest)}')
    return fails, total


def main():
    if '--check' in sys.argv:
        with tempfile.TemporaryDirectory() as t:
            fresh = Path(t) / 'missing-links'
            build(fresh)
            a = {q.relative_to(fresh).as_posix(): q.read_bytes() for q in fresh.rglob('*') if q.is_file()}
            b = {q.relative_to(OUT).as_posix(): q.read_bytes() for q in OUT.rglob('*') if q.is_file()} if OUT.exists() else {}
            stale = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        fails, total = rules(OUT) if OUT.exists() else (['directory/missing-links is missing'], 0)
        fails += [f'stale, run tools/build-directory.py: {k}' for k in stale[:10]]
    else:
        build(OUT)
        fails, total = rules(OUT)
    print(f'directory edition: {total // 1024} KiB of non-image files')
    for f in fails:
        print('FAIL', f)
    print('PASS' if not fails else f'{len(fails)} failure(s)')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
