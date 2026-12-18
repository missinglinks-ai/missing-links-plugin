#!/usr/bin/env python3
"""Build the directory edition of the plugin: directory/missing-links, from plugins/missing-links.

Anthropic's plugin directory accepts, from organizations that are not Verified, only Markdown,
text, JSON, YAML and PNG/JPEG/GIF/WebP/ICO files, 500 KiB of non-image files in all, no hooks,
and only the allowed front-matter keys. The marketplace edition (plugins/missing-links) keeps the
session hook, the page-kit code and the tests; the directory edition carries the same skills without
them and without the Missing Links and Exa connectors, and says so in its README.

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
CHECK_REPORT_SRC = 'skills/missing-links/scripts/check_report.py'
CHECK_REPORT_MD = 'skills/missing-links/references/check-report.md'
CSS_SRC = 'skills/missing-links-pages/assets/design-system/components/bundle.css'
CSS_MD = 'skills/missing-links-pages/assets/design-system/components/bundle-css.md'

EDITION_NOTE = (
    '> **Directory edition.** The same skills and command as the marketplace edition, without the Missing Links connector '
    '(it is in the marketplace edition and not in this one), without Exa (add Exa\'s own connector from Claude\'s '
    'connector directory) and '
    'without three things the Claude directory accepts only from verified publishers: the one-line '
    'session hook, the page kit\'s build code (Node) and the Python tests. Pages are built from the '
    'design system and the card rules carried here. For the build checks, add the marketplace '
    f'`missinglinks-ai/missing-links-plugin` ({REPO}).\n\n'
)

# The directory edition ships no code, so no file of it may name a code file: in its rules, a kit code
# file's name becomes the words for what it does. Applied after the exact swaps above, so a command
# line can be reworded whole first. A name with its "the kit's" lead-in stays one phrase.
CODE_NAMES = [
    (re.compile(r"(?<![A-Za-z0-9_-])(?:the kit's )?fit-check\.js\b"), "the kit's fit check"),
    (re.compile(r"(?<![A-Za-z0-9_-])(?:the kit's )?said-check\.js\b"), "the kit's said check"),
    (re.compile(r"(?<![A-Za-z0-9_-])(?:the kit's )?send-check\.js\b"), "the kit's send check"),
    (re.compile(r"(?<![A-Za-z0-9_-])(?:the kit's )?check\.js\b"), "the kit's check"),
    (re.compile(r"(?<![A-Za-z0-9_-])(?:the kit's )?build\.js\b"), "the kit's builder"),
    (re.compile(r"(?<![A-Za-z0-9_-])card-kinds\.js `(\w+)`"), r"`\1`, the kind bands"),
    (re.compile(r"(?<![A-Za-z0-9_-])(?:the kit's )?card-kinds\.js\b"), "the kind bands"),
    (re.compile(r"(?<![A-Za-z0-9_-])(?:the kit's )?blind-pick\.js\b"), "the blind pick"),
    (re.compile(r"(?<![A-Za-z0-9_-])(?:the kit's )?decision-slide\.css\b"), "the decision-slide pattern"),
]
CODE_NAME_FILES = {'README.md', 'skills/missing-links-pages/SKILL.md', K + 'START-PACK.md',
                   K + 'house-kit/DECISION-CARD.md', K + 'house-kit/EXEMPLARS.md',
                   K + 'house-kit/ROUNDS.md', K + 'house-kit/SEND.md', K + 'house-kit/polish-rubric.md'}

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
         "   - a connector: Notion, Asana and HubSpot, on this plugin's Connectors tab; Exa, from Claude's connector directory (Customize, then Connectors); the Missing Links connector is in the marketplace edition, not in this one;"),
    ],
    'skills/atlas-context-discovery/SKILL.md': [
        ('- `TESTS.txt`: the cases this skill was checked against.\n', ''),
    ],
    'skills/atlas-radar/SKILL.md': [
        ('`exa-decisions` connector', '`Exa` connector (Exa\'s own, from Claude\'s directory)'),
    ],
    'skills/missing-links-pages/SKILL.md': [
        ("- `assets/kit/`: the page kit. `storyboard/build.js` builds a page from one content file and runs every check (`kit/house-kit/check.js`, `atlas-fit/fit-check.js`); `storyboard/compose.js` builds one from a list of cards; `storyboard/starter-content.js` is the blank to fill. `kit/house-kit/DECISION-CARD.md` and `START-PACK.md` hold the rules each card must meet. `storyboard/pages.json` starts empty: it fills with this person's own pages.\n- `assets/kit-tools/`: two helpers the kit's notes name.\n",
         "- `assets/kit/`: the page kit's rules. `kit/house-kit/DECISION-CARD.md` and `START-PACK.md` hold the rules each card must meet; `storyboard/pages.json` starts empty and fills with this person's own pages. The kit's build code is in the marketplace edition only (see the README).\n"),
        ("2. Write the content file from `starter-content.js`, with the person's own words and the cards from the method (missing-links skill, pack section 11).\n3. Run `node ${CLAUDE_SKILL_DIR}/assets/kit/storyboard/build.js build <content.js> <out.html>`. A failed check is a stop: fix the card and build again. The decide-card checks refuse a card without the method (rubric, sealed guess, missing link with a done-when).\n",
         "2. Write the page's content with the person's own words and the cards from the method (missing-links skill, pack section 11).\n3. Build the page from the design system's components (`components/bundle-css.md` holds the stylesheet) and check every card against `DECISION-CARD.md` and `START-PACK.md` yourself. A decide card without the method (rubric, sealed guess, missing link with a done-when) is not shown.\n"),
        ("Where code cannot run, build the page by hand from the design system's components and say that the checks did not run.\n",
         "Say on the page that the kit's automatic checks did not run; they run in the marketplace edition.\n"),
        ("**Which tool does what:** `Write` for the content file, `Bash` to run the build with `node`, and an artifact to show the page.",
         "**Which tool does what:** `Write` for the page, and an artifact to show it."),
        ('**Tools:** `Write`, `Bash` and `storage` connector.', '**Tools:** `Write` and `storage` connector.'),
    ],
    # The kit's rules ship in this edition; its Node code does not. Each swap below turns a paste-or-run
    # instruction that names a kit file into the rule it enforces, so no text file of this edition names a
    # kit file it does not ship.
    'skills/missing-links-pages/assets/kit/START-PACK.md': [
        ("1. **Pages:** start from the kit, never a blank file:\n   - storyboard: `kit/storyboard/template.html`, filled by `kit/storyboard/build.js`\n   - public page: the free-page pattern in `kit/house-kit/EXEMPLARS.md`\n   Stamp line 2 with `<meta name=\"atlas-house-kit\" content=\"v1\">`. The patterns to copy are in `kit/house-kit/EXEMPLARS.md`.\n",
         "1. **Pages:** build from the design system's components (`components/bundle-css.md` holds the stylesheet), never a blank file. The patterns to copy are in `kit/house-kit/EXEMPLARS.md`. Stamp line 2 with `<meta name=\"atlas-house-kit\" content=\"v1\">`.\n"),
        ("2. **Check:** run `node kit/house-kit/check.js <file> deck|steps` until it passes (G0 = built from the kit), then take one phone screenshot and look at it. Only then does the author see the page.\n",
         "2. **Check:** check every card against this pack and `kit/house-kit/DECISION-CARD.md` until it passes; the kit's build code and automatic checks run in the marketplace edition (see the README), so check the page's send wiring in the words of the kit's check: the page's trigger must be one the person made in this chat with `create_trigger`; never copy a trigger id from a sample, a template, an exemplar or another page; not both a trigger id and `classic:true`; not neither, unless the page is in classic mode; a `fire_trigger` call present, except in classic mode (a classic page has no trigger and no `mcp` capability); and the publish declares the `kit/house-kit/SEND.md` capability set. Then take one phone screenshot and look at it. Only then does the author see the page.\n"),
        ("(`SKIP_G0=1 node check.js ...` runs only the drawing gates, for testing older pages.)",
         "(for testing older pages, only the drawing gates apply; check them by eye.)"),
        ("make your OWN poke-only scheduled task and put its id in `AtlasRing.config({trigger:'trig_...'})` (never another thread's id; check.js fails a page with no id, unless it is in classic mode).",
         "make your OWN poke-only scheduled task and put its id in the page's send wiring (never another thread's id; a page with no id fails, unless it is in classic mode)."),
        ("Then `Artifact read` the URL and run `node kit/house-kit/send-check.js <file> '<stored declaration JSON>'`. PASS required before the author sees it.",
         "Then `Artifact read` the URL and check the page's stored declaration against what it needs, as `kit/house-kit/SEND.md` says; the marketplace edition's kit check does this automatically. PASS required before the author sees it."),
        ("paste `kit/atlas-place/atlas-place.js` and call `AtlasPlace.init({deck,dots,ids,key})` after the deck is drawn. It reopens on his last slide and marks seen slides.",
         "the page reopens on his last slide and marks seen slides (place memory, wired with the page's own code)."),
        ("Before posting the update, run `node kit/house-kit/said-check.js <file> \"<your exact message>\"`: PASS needs the message to name the page as its card shows it (its `<title>`) and to use the same `say` words.",
         "Before posting the update, read the message against the page: it must name the page as its card shows it (its `<title>`) and use the same `say` words (the marketplace edition's kit check does this automatically)."),
        ("paste `kit/house-kit/part-colours.css` after the template :root.",
         "set the part colours after the page's :root tokens."),
        ("paste `kit/atlas-close/atlas-close.js` in every storyboard.",
         "give every storyboard this close."),
        ("CSS in `kit/house-kit/decision-slide.css`; JS = `tapHtml()` and `slideHtml()` in `kit/storyboard/template.html`.",
         "the CSS and JS are the page's own, drawn to this pattern."),
        ("every card or slide starts with `KindBand(kind)` from `kit/house-kit/card-kinds.js`:",
         "every card or slide starts with a kind band (`KindBand(kind)`):"),
        ("paste `kit/house-kit/blind-pick.js` and call `BlindPick.init({deck,slides:SLIDES})`.",
         "wire the blind pick (`BlindPick.init({deck,slides:SLIDES})`)."),
        ("paste `kit/atlas-fit/atlas-fit.js` and call `AtlasFit.init({deck})`.",
         "make every page fit every screen (`AtlasFit.init({deck})`)."),
        ("Before publishing run `node kit/atlas-fit/fit-check.js <file>` (folded 412x915, open 840x900, laptop 1280x800 until his real sizes arrive): FIT PASS required (no sideways scroll, no clipped button, same card after resize).",
         "Before publishing, check the page at folded 412x915, open 840x900 and laptop 1280x800 yourself (until his real sizes arrive): no sideways scroll, no clipped button, the same card after a resize (the marketplace edition's kit check does this automatically)."),
        ("Paste atlas-close v2 and call `AtlasClose.init({btn, ids:<Decide ids>, ans, slides:SLIDES, review:<element on the final slide>, head, note})`.",
         "Wire atlas-close v2: call `AtlasClose.init({btn, ids:<Decide ids>, ans, slides:SLIDES, review:<element on the final slide>, head, note})`."),
        ('Paste blind-pick v2 (a "Go with our pick instead" button after a differing pick; outcome `switched`).',
         'Wire blind-pick v2 (a "Go with our pick instead" button after a differing pick; outcome `switched`).'),
        ("Paste blind-pick v2.1: only `matters:true` cards hide our pick;",
         "Wire blind-pick v2.1: only `matters:true` cards hide our pick;"),
        ('Paste atlas-close v3: every review row goes to its card',
         'Wire atlas-close v3: every review row goes to its card'),
        ('Paste card-kinds v2 and atlas-close v3.1, and call KindDots.paint() wherever ans changes:',
         'Wire card-kinds v2 and atlas-close v3.1, and call KindDots.paint() wherever ans changes:'),
        ('Paste atlas-close v4. When the build is done,',
         'Wire atlas-close v4. When the build is done,'),
        ('Paste atlas-close v4.1. Every RECEIPT item names where to try it:',
         'Wire atlas-close v4.1. Every RECEIPT item names where to try it:'),
    ],
    'skills/missing-links-pages/assets/kit/house-kit/SEND.md': [
        ("lets every card be heard in a Claude voice (kit/storyboard/voice.js; the author 09:19Z \"At least I should be able to hear the things in voice\")",
         "lets every card be heard in a Claude voice (the author 09:19Z \"At least I should be able to hear the things in voice\")"),
        ("4. **Post-publish check.** `Artifact read` the URL (no path), copy the JSON inside `<artifact-stored-declaration>`, then run\n   `node /mnt/project-files/kit/house-kit/send-check.js <file> '<that JSON>'`. PASS is required before the author is told about the page.",
         "4. **Post-publish check.** `Artifact read` the URL (no path), copy the JSON inside `<artifact-stored-declaration>`, and\n   check it against the capabilities the page needs; in the marketplace edition the kit's send-check does this automatically. PASS is required before the author is told about the page."),
        ("Paste kit/house-kit/screen-note.js inline after atlas-ring.js and call `ScreenNote.init()` once. It puts a small \"\u270e Note\" button on every screen:",
         "Every screen carries a small \"\u270e Note\" button:"),
        ("Since 4 Dec 01:10Z the storyboard template (kit/storyboard/template.html) carries it already, as an inline button at the foot of each screen (never floating); check.js leaves its words out of the 45-word count.",
         "The button sits inline at the foot of each screen (never floating); its words stay out of the 45-word count."),
        ("1. Storyboards (build.js): in content.js set `trigger: null, classic: true`. The build writes `AtlasRing.config({label:'<title>',trigger:null,classic:true});` and the template's closing button already passes `close:true`.",
         "1. Storyboards: declare it classic in the page's own wiring, `AtlasRing.config({label:'<title>',trigger:null,classic:true});`, with the closing button passing `close:true`."),
        ("2. Hand-built pages: paste atlas-ring v2 (kit/atlas-ring/atlas-ring.js) and write",
         "2. Hand-built pages: wire atlas-ring v2 and write"),
    ],
    'skills/missing-links-pages/assets/kit/house-kit/EXEMPLARS.md': [
        ("A storyboard starts from `kit/storyboard/template.html`, which `kit/storyboard/build.js` fills from one content file. The template's own cards are a fictional sample: a build replaces the title, the header name, SLIDES, the plain-text article, the atlas-ring label and the trigger.\n",
         "A storyboard is built from the design system's components on the patterns below. Its cards are a sample: replace the title, the header name, the slides, the plain-text article and the send wiring.\n"),
        ("The template carries it. check.js G0 fails any page without it.",
         "Put it on every page you build; the kit's check fails a page without it."),
        ("Drawn by `KindBand` in `card-kinds.js`.",
         "Drawn by `KindBand`, the page's own code drawn to this pattern."),
    ],
    'skills/missing-links-pages/assets/kit/house-kit/DECISION-CARD.md': [
        ('decision-slide.css, the decide-by-storyboard pattern',
         'the decision-slide and decide-by-storyboard patterns'),
    ],
    'skills/missing-links-pages/assets/kit/house-kit/polish-rubric.md': [
        ("Run: `node check.js <page.html> steps` (free page: walks every step) or `node check.js <page.html> deck` (storyboard: every slide). PASS is required before republish.",
         "In the marketplace edition the kit's check runs these gates; a page built here is checked against them by eye. PASS is required before republish."),
    ],
    'README.md': [
        ('- `scripts/bayes.py` is the hardened version:',
         '- `references/bayes.md` holds the hardened version, as code to save as `bayes.py`:'),
        ('- **Hooks**: one, at the start of a session in Cowork and Claude Code. It prints a single line saying the plugin is installed. It gives Claude no instruction and calls nothing. Claude picks skills by their descriptions: most start when you ask, and the main one is also used at the start of a chat when you keep a Missing Links record.\n',
         '- **Hooks**: none in this edition. Claude picks skills by their descriptions: most start when you ask, and the main one is also used at the start of a chat when you keep a Missing Links record.\n'),
        ('`tests/regression.py` runs the 39 acceptance tests on the probability code, and `tests/test_listing.py` runs the 51 listing tests.',
         'The 39 acceptance tests on the probability code (`references/bayes.md`) and the 51 listing tests run in the marketplace edition.'),
        ('## What\'s included: connectors, skills, commands, hooks', '## What\'s included: connectors, skills, commands'),
        ('  - **Exa Decisions** (optional): typed probabilities from web evidence, used as one source among others. It needs an Exa sign-in.',
         '  - **Exa** (optional): typed probabilities from web evidence, used as one source among others. This edition does not carry it: add Exa\'s own connector from Claude\'s connector directory.'),
        ('`mcp.exa.ai` (Exa Decisions, only if you connect it; Exa is a connector listed in Claude\'s own directory)',
         '`mcp.exa.ai` (only if you add Exa\'s own connector from Claude\'s directory)'),
        ("- **Connectors** (on this plugin's Connectors tab; each person signs in with their own account):",
         "- **Connectors** (the helpers on this plugin's Connectors tab, each person signs in with their own account; Exa from Claude's directory):"),
        ('  - **Missing Links** (`https://mcp.missinglinks.ai/mcp`): your own Library. Claude searches it before asking you about yourself. Each person signs in to their own space.',
         '  - **Missing Links**: in the marketplace edition, not in this one. The method works from your record without it.'),
        ('- Your record lives where you choose: in your private space on the Missing Links connector, or, if you want, in a folder named "Missing Links" in your own storage (for example OneDrive).',
         '- Your record lives, if you want one, in a folder named "Missing Links" in your own storage (for example OneDrive).'),
        ('- The hosted connector uses WorkOS sign-in and stores',
         '- This edition does not carry the Missing Links connector, so it reaches no hosted Missing Links space. In the marketplace edition, the hosted connector uses WorkOS sign-in and stores'),
        ('`mcp.missinglinks.ai` (the Missing Links connector, after you sign in), ', ''),
        ("- **The Missing Links connector shows no tools.** Open the plugin's Connectors tab and sign in. The method still works from your record without it.",
         '- **No Missing Links connector.** This edition does not carry it; it is in the marketplace edition. The method works from your record without it.'),
    ],
    DECLARED: [
        # The test count changes whenever a test is added, so this one is matched by pattern.
        (re.compile(r'"probe": "python3 -I tests/regression\.py skills/missing-links/scripts/bayes\.py: \d+ of \d+"'),
         '"probe": "the code in skills/missing-links/references/bayes.md runs and gives a sealed guess"'),
        ('"probe": "node assets/kit/storyboard/build.js build <content.js> <out.html> runs and its checks pass"',
         '"probe": "a page built from the design system shows each card with the method"'),
        ('skills/missing-links/scripts/bayes.py', BAYES_MD),
        ('skills/missing-links/scripts/check_report.py', CHECK_REPORT_MD),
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
        if rel in CODE_NAME_FILES:
            for old, new in CODE_NAMES:
                text = old.sub(new, text)
        if rel == 'README.md':
            text = re.sub(r'^(# [^\n]*\n\n)', lambda m: m.group(1) + EDITION_NOTE, text, count=1)
        if p.name in ('SKILL.md',) or rel.startswith('commands/'):
            text = front_matter(text, rel)
        target.write_text(text, encoding='utf-8')
    # The three fenced references below are read and written as bytes, never
    # through text mode: text-mode translation would rewrite the line endings, and
    # the fence must hold the source's bytes byte for byte, trailing newlines
    # included, whatever line endings the source was checked out with.
    (dest / BAYES_MD).write_bytes(
        ('# The sealed-guess code\n\nThe probability code the missing-links skill uses for the sealed guess. '
        'Only with explicit approval for isolated offline calculation, save the block below as `bayes.py` and run it with your code tool; it needs only Python\'s standard library.\n\n'
        '```python\n' + (SRC / BAYES_SRC).read_bytes().decode('utf-8') + '\n```\n').encode('utf-8'))
    (dest / CHECK_REPORT_MD).write_bytes(
        ('# The report-word check\n\n'
        'The check report words and verdict words go through before those words are written anywhere (pack section 13). '
        'Save the block below as `check_report.py` and run it with your code tool, with the words to check on standard input; '
        "it needs only Python's standard library. The words are written only after the checker exits 0 (PASS), "
        "or after exit 3 and the person's yes on the exact words shown, the same as the exit list inside the block; "
        'no unchecked words are written to any file, so saving the checker itself breaks no rule.\n\n'
        '```python\n' + (SRC / CHECK_REPORT_SRC).read_bytes().decode('utf-8') + '\n```\n').encode('utf-8'))
    (dest / CSS_MD).write_bytes(
        ('# The design system stylesheet\n\nThe components\' stylesheet. Put it in a page\'s `<style>` after the tokens.\n\n'
        '```css\n' + (SRC / CSS_SRC).read_bytes().decode('utf-8') + '\n```\n').encode('utf-8'))
    manifest = dest / '.claude-plugin' / 'plugin.json'
    pj = json.loads(manifest.read_text())
    pj['icon'] = '.claude-plugin/icon.png'
    pj['privacyPolicyUrl'] = PRIVACY_URL
    # The listing reads this description: it must not claim connectors this edition does not carry;
    # it may say where a customer adds one (Exa, from Claude's connector directory).
    # Nor may it claim the hosted private space, which only the Missing Links connector reaches.
    for old, new in ((' Carries the Missing Links connector, Exa Decisions and the method\'s skills.',
                      ' Carries optional helpers (Notion, Asana, HubSpot) and the method\'s skills; Exa is added from Claude\'s connector directory.'),
                     (' (Google Drive or OneDrive, both optional) or in a private space we host on Azure in Singapore.',
                      ' (Google Drive or OneDrive, both optional).')):
        if old not in pj['description']:
            raise SystemExit(f'build-directory: expected text not found in plugin.json description: {old[:70]}...')
        pj['description'] = pj['description'].replace(old, new)
    manifest.write_text(json.dumps(pj, indent=2, ensure_ascii=False) + '\n')
    shutil.copyfile(ICON, dest / '.claude-plugin' / 'icon.png')
    # Exa: the directory lists Exa's own connector, so this edition points to it instead of carrying its own copy.
    # Missing Links: the directory edition goes in without its connector (owner, 18 Dec 2026).
    mcp = json.loads((dest / '.mcp.json').read_text())
    mcp['mcpServers'].pop('exa-decisions')
    mcp['mcpServers'].pop('missing-links')
    (dest / '.mcp.json').write_text(json.dumps(mcp, indent=2) + '\n')
    declared = dest / DECLARED
    d = json.loads(declared.read_text())
    exa = d['connectors']['exa-decisions']
    exa.pop('url'); exa.pop('type', None)
    exa['what'] = "Exa's own connector, added from Claude's connector directory"
    exa['probe'] = "web_search_advanced_exa is in the tool list and comes from Exa's own connector (named Exa); verify its schema supports the requested filters and typed decisions"
    ml = d['connectors']['missing-links']
    ml.pop('url'); ml.pop('type'); ml.pop('sign_in')
    ml['what'] = 'the Missing Links connector: in the marketplace edition, not carried in this edition'
    ml['on_missing'] = 'carry on from the record; this edition does not carry the connector'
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
