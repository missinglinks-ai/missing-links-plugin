#!/usr/bin/env python3
"""Checks for the onboarding inside the Missing Links plugin. Run: python3 plugins/missing-links/tests/test_one_onboarding.py"""
import datetime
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
STILL_CUT = {}  # a cut that is left in a changed copy on purpose stands here with its line: there is none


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


def half_sentences(text):
    """Lines that open a paragraph in the middle of a sentence: what is left when the line above them was taken out."""
    found, fence, last, blank = [], False, '', True
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            fence, last, blank = not fence, '```', False
            continue
        if not fence and blank and re.match(r'>?\s{0,3}[a-z]{2,}[ ,]', line) and ' · ' not in line and not last.endswith(('```', ':', ':**')):
            found.append(line)
        blank = not line.strip()
        last = last if blank else line.rstrip()
    return found


def hollow(text):
    """What is left when whole rows were taken out: a table with no row, two rules or two headings of one level with
    nothing between them, a numbered list with a step gone, its first one too."""
    lines, found, fence, seen, rule, numbers, above = text.splitlines(), [], False, False, False, {}, None
    for i, line in enumerate(lines):
        if line.lstrip().startswith('```'):
            fence, rule = not fence, False
        if fence or not line.strip():
            above = None if fence else above
            continue
        head = re.match(r'(#+) ', line)
        if above and (line == '---' or head and len(head[1]) <= len(above.split(' ')[0])):
            found.append(f'nothing under a heading: {above}')
        above = line if head else None
        # a table inside a numbered step stands a few spaces in
        if re.fullmatch(r'\s*\|[\s|:-]+\|\s*', line) and not (i + 1 < len(lines) and lines[i + 1].lstrip().startswith('|')):
            found.append(f'a table with no row: {lines[i - 1].strip()}')
        if line == '---':
            if rule and seen:
                found.append(f'nothing between two rules, line {i + 1}')
            seen = rule = True
            continue
        rule = False
        item = re.match(r'(\s*)(\d+)\. ', line)
        if item:                                                 # each depth counts by itself, and one item up starts it again
            depth, before, now = len(item[1]), numbers.get(len(item[1]), 0), int(item[2])
            if now not in (1, before + 1):                       # a list may go on after a paragraph, not after a heading
                found.append(f'the list jumps from {before} to {now}' if before else f'the list starts at {now}')
            numbers = {d: n for d, n in numbers.items() if d < depth} | {depth: now}
        elif head:
            numbers = {}
    if above:
        found.append(f'nothing under a heading: {above}')
    if rule and seen:
        found.append('nothing after the last rule')
    return found


def table(text, first):
    """The rows of the table whose header row starts with the given cell, as lists of cells."""
    lines = text.splitlines()
    at, rows = next(i for i, line in enumerate(lines) if line.startswith(first)), []
    for line in lines[at + 2:]:
        if not line.startswith('|'):
            return rows
        rows.append([cell.strip().strip('*') for cell in line.strip('|').split('|')])
    return rows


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

    def test_no_line_is_recorded_as_removed_and_as_edited(self):
        def numbers(text):
            spans = [part.partition('-') for part in text.split(', ') if part]
            return {n for a, _, b in spans for n in range(int(a), int(b or a) + 1)}
        for s in SOURCES:
            for rel, pin in s.get('files', {}).items():
                if 'changed' in pin:
                    self.assertEqual(numbers(pin['changed']['removed']) & numbers(pin['changed']['edited']), set(), rel)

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

    def test_no_changed_copy_keeps_half_a_sentence_or_a_hole(self):
        cut = {}
        for s in SOURCES:
            for rel, pin in s.get('files', {}).items():
                if 'changed' in pin and rel.endswith('.md'):
                    text = (PLUGIN / rel).read_text()
                    found = half_sentences(text) + hollow(text)
                    if found:
                        cut[rel] = found
        self.assertEqual(cut, STILL_CUT)
        self.assertEqual(half_sentences('A list.\n\nforms, and the accountant should confirm it.\n'), ['forms, and the accountant should confirm it.'])
        self.assertEqual(hollow('| Metric | Tool |\n|---|---|\n\nNext\n\n---\n\n\n---\n\n1. One\n2. Two\n4. Four\n'), ['a table with no row: | Metric | Tool |', 'nothing between two rules, line 9', 'the list jumps from 2 to 4'])
        self.assertEqual(hollow('1. One\n\n   | A | B |\n   |---|---|\n\n   | C | D |\n   |---|---|\n   | c | d |\n'), ['a table with no row: | A | B |'])
        self.assertEqual(hollow('# One\n\n## Two\n\n## Three\n\n### Four\n\nWords.\n\n### Five\n\n---\n\n## Six\n```\n# seven\n```\n## Eight\nWords.\n'),
                         ['nothing under a heading: ## Two', 'nothing under a heading: ### Five'])
        self.assertEqual(hollow('# One\n\nWords.\n\n## Last\n\n'), ['nothing under a heading: ## Last'])
        self.assertEqual(hollow('# One\n\nWords.\n\n---\n\n'), ['nothing after the last rule'])
        self.assertEqual(hollow('# One\n\n2. Two\n3. Three\n\n## Six\n\n1. One\n2. Two\n3. Three\n\nWords.\n\n2. Two\n'),
                         ['the list starts at 2', 'the list jumps from 3 to 2'])
        self.assertEqual(hollow('1. One\n\nWords.\n\n2. Two\n\nA second list.\n\n1. One\n2. Two\n'), [])
        self.assertEqual(hollow('1. One\n   1. A\n   3. C\n2. Two\n   1. A\n   2. B\n3. Three\n   2. B\n'), ['the list jumps from 1 to 3', 'the list starts at 2'])

    def test_the_router_map_has_a_row_for_every_bundled_skill(self):
        rows, skills = (PLUGIN / 'skills/smb-router/reference/connector-map.md').read_text(), {rel.split('/')[1] for rel in source('Small Business')['files'] if rel.startswith('skills/')}
        self.assertEqual([words for words in ('| `tax-season-organizer` | a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books); MYOB names no payee, so for the year-end 1099 list of a US business, where it is the only one, ask at once for a payment export or another source |', '| `/tax-prep` | a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books), and where MYOB is the only one, what the row of `tax-season-organizer` asks for; the tax math runs only for a US business |') if words not in rows] + [words for words in ('Without one, ask for a P&L export before starting. Only the 1099 list of a US business needs to know who was paid. So where the country (below) is the US and the mode (Step 0) is `1099` or `both`, ask before Step 1 for a payee-level payment export, or another source that names the payees, if no ledger is connected, or only MYOB, which names no payee.\n',) if words not in (PLUGIN / 'skills/tax-prep/SKILL.md').read_text()], [])  # all three opened on MYOB alone, which names no payee
        self.assertEqual([n for n in sorted(skills - {'smb-router'}) if f'| `{n}` |' not in rows and f'| `/{n}` |' not in rows], [])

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

    def test_the_router_opens_the_cash_forecast_for_a_shop_with_no_ledger(self):
        needs = re.search(r'Requires one or more of: (.*?)file upload', (PLUGIN / 'skills/cash-flow-snapshot/SKILL.md').read_text())[1]
        row = next(r for r in table((PLUGIN / 'skills/smb-router/reference/connector-map.md').read_text(), '| Skill | Required |') if r[0] == '`cash-flow-snapshot`')
        for tool in ('MYOB', 'NetSuite', 'QuickBooks', 'Xero', 'Zoho Books', 'Shopify'):
            self.assertIn(tool, needs)
        # any one of the three opens it: with "and" in place of a comma or of "or" this is another gate
        self.assertEqual(row[1], 'a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books), a payments connector, or Shopify on its own; ' 'the owner is asked for the bills and fixed costs that none of them holds, and about the sales still to come, where customers pay without an invoice or none is open and no file gives them')
        self.assertIn("Square MCP or another payment processor's MCP", needs)    # what the map calls a payments connector

    def test_the_cash_forecast_asks_for_the_bills_that_no_source_holds(self):
        """A processor or a shop alone opens the forecast, and shows only sales: a net of those reads as money to spend."""
        first = (PLUGIN / 'skills/cash-flow-snapshot/SKILL.md').read_text().partition('### Step 1')[2].partition('### Step 2')[0]
        # what came in today can be in today's balance, and stood in the inflows too; the payroll of today can have gone out or not; a bill paid since an older balance stood nowhere, and then in the first 30 days of a forecast that seemed to start on the day of that balance; and a payroll booked yesterday that is paid out tomorrow stood nowhere, nor did a check that nobody knew to be cashed or not, and a customer's that nobody knew to have cleared counted as cash, of which the owner heard nothing where it was older than ten days and stood in a ledger's own balance. An invoice or a sale paid by card stood in the balance and in the payout
        self.assertIn('**The forecast starts today, so bring an older balance up to today first:** add all that has come into the account since its day and take off all that has gone out, from the ledger, a bank export or the owner, but not what the balance has already, and show the older one and its day beside it. An invoice or a bill paid since then is open no longer, also where the ledger still lists it, and is among these once its money has reached the account or left it. An open one is in no balance, whatever its date. Of all else, such as a receipt or an expense in a file, a cash sale, a payout or the payroll, what is dated before today is in the balance of today already, and what is dated after today is not. But money can move later than its date, such as a payroll booked yesterday that is paid out tomorrow, a check that nobody has cashed, or a customer\'s check that has not cleared, and what falls on the very day of a balance can be in it or not. What customers have paid and a processor still holds comes with its payout (Step 2), and what the owner paid by credit card goes out with that card\'s own bill, which is one of the bills due. Ask the owner once about the rest: what is dated up to the day of the balance but went through the account only after it was taken, and what is dated up to today but has yet to go through. Count each on the day it moves. A ledger\'s own balance has all that is booked on the bank account up to and on its day, moved or not, so undo there first what it has of these. Where neither the owner nor the bank\'s own list can say, what a ledger\'s own balance has stays in it. All else counts as moved on its date, unless that is one of the ten days up to today or up to the day of the balance, or it is a check of the last six months: such money out goes out today, and such money in is not counted. Say so, with the sum of each, and of such money in that a ledger\'s own balance has. **Establish what goes out too.** A payment processor or a shop shows sales, not bills, rent, payroll or subscriptions.', first)
        self.assertIn('Where no connected source or file holds the bills due, or none holds the fixed costs, ask the owner for what is missing', first)
        self.assertIn("If the owner can't answer one of these questions, a net would be wrong by what is missing: Step 6 says what the forecast shows then.", first)
        # the table, the workbook and the page asked for a net all the same
        last = (PLUGIN / 'skills/cash-flow-snapshot/SKILL.md').read_text().partition('### Step 6')[2].partition('**XLSX workbook** (always)')[0]
        self.assertIn('**Where Step 1 gives no net**, the chat table, the workbook and the page show, for each window, the expected inflows with their Low ' 'and High (the band of Step 4 taken off them and added to them), and the outflows you know, each with its own total, and say what is missing. None of them holds a net, ' 'a running net or a net tile. '
                      # a payroll that the money at hand does not cover went without a word because the rent was not known
                      'A shortfall is flagged only where everything missing is money that goes out, such as the bills due or the fixed costs, and what you know falls short already on the Low inflows: name it first, as in Step 5, as a risk "on the low inflows" and with "at least" before the sum, for what is missing can only make it larger. '
                      'The other risks of Step 5 are named.', last)
        self.assertIn('total outflows, and net (neither that column nor the net where Step 1 gives no net).', (PLUGIN / 'skills/cash-flow-snapshot/SKILL.md').read_text())
        self.assertLess(last.index('**Where Step 1 gives no net**'), last.index('**Chat summary** (always). Use a markdown table'))
        # the heading for an unknown balance says "net change only", and here there is no net to change: with neither known, both headings were asked for
        self.assertIn('head the output "no opening balance \u2014 net change only", but not where there is no net (Step 6), and drop\ncash-on-hand', first)
        self.assertIn('then ask the owner for the bank balance, or take it from Ramp where the owner banks there (below). What a processor still holds is no bank balance but an inflow, on the day of its payout (Step 2 of `SKILL.md`). Heading the forecast "no opening balance — net change only" is the honest outcome when nobody can supply one, but not over a forecast that gives no net (Step 6 of `SKILL.md`).\n', (PLUGIN / 'skills/cash-flow-snapshot/reference/v2_sources.md').read_text())
        self.assertIn('Each is headed "not everything is known — no net", with or without an opening balance, and "net change only" stands nowhere. In the chat\'s shape below, each net row becomes two, '
                      'the window\'s inflows and its known outflows, and a balance nobody knows reads "none on file".\n\n**Chat summary**', last)

    def test_the_cash_forecast_says_which_receipts_are_the_inflow(self):
        """With a processor and nothing else, the skill measured how long a payout takes and never said what comes in."""
        skill = ' '.join((PLUGIN / 'skills/cash-flow-snapshot/SKILL.md').read_text().split())
        # one place says what comes off a charge, and the average week and an invoice paid by card point to it
        self.assertIn('What customers have paid and the processor has not paid out yet is an expected inflow: what will reach the bank of each charge, after fees, refunds, chargebacks and '
                      "amounts held back, on its expected payout date, and only once when the ledger or a shop's orders show it too. It is counted here and never in the opening balance, also where the ledger keeps what the processor holds in an account of its own, such as a clearing account. An amount held back comes in on the day of its "
                      'release. Where the processor gives none, it is in no total, and every output names it with its amount. '
                      # an order placed and never paid stood in the forecast as money on its way to the bank
                      'What a customer still owes on a shop order is no such inflow: it counts as an open invoice where there is one (Step 4). Else ask the owner, once for all such orders, on which days that money comes in. Without a day it is in no total either, and is named in the same way. An old order that was copied into the shop counts by the day it was placed, not by that of the copy ', skill)
        self.assertIn('Shopify — orders (`list-orders`) as the inflow, as far as they are paid, plus payout timing. Read the unpaid ones too: Step 2 asks when their money comes in.', skill)    # with only the paid ones read, nobody was asked about the others
        # chosen by its due date, an invoice due last week was in no window, although its money is expected in the first
        self.assertIn("| Expected inflows | Every open invoice whose expected day falls in the window. That is the day on which its money reaches the bank: its due date plus the customer's "
                      # an invoice paid by card on the last day of a window is in the bank in the next one, which can be the day after payroll
                      'mean payment lag (Step 3), and plus the settlement lag of the processor that collects it, where one does, by card for example. What that processor keeps comes off (Step 2). '
                      'One that was due last week, from a customer who pays 18 days late on average, is in the first. '
                      'Plus the payouts that arrive in the window: of what customers have paid '
                      'already (Step 2), and of the weekly sales the owner counts on. A sale of day 30 that is paid out on day 35 is in the second window, and one that no processor or shop pays out, such as a cash sale, counts on its own day. Plus what the owner says will come in, on the day given and with the ±30% of Step 3. '
                      # a transfer that the owner's own file dates in the window is neither an invoice nor a payout, and stood nowhere
                      'Plus each receipt that an uploaded file dates in the window, on that day and with no lag added, less what an invoice, a payout, the owner\'s answer or the opening balance (Step 1) counts of it already. Plus all else that has yet to come in (Step 1), on the day it does. ', skill)
        # a processor shows what was sold, so the weeks after the last payout would stand at zero and read as a shortfall. Eight calendar weeks that end
        # with last week reach back 62 days on the last day of this one, past what a shop shows. It goes by the sales and not by the source: a shop that keeps its cash sales in a ledger, with no invoice open, was not asked, nor one with a single open invoice
        self.assertIn("Processors, shops, files of past receipts and a ledger's cash sales (sales receipts) show the sales already made and none still to come. Unless an uploaded file gives those: where they hold sales without an invoice in the last 56 full days up to yesterday, or in fewer where a source covers fewer "
                      "(a Shopify connection may give no order older than 60 days), show the owner the average week of these, each sale once, as far as it has been paid, and by the day it was made, without test orders and less all that comes off a charge in Step 2, ask whether to count on it, and name it as the owner's assumption; "
                      "where they hold none and no invoice is open, ask what will come in, with amounts and dates. If the owner can't answer one of these questions, ", skill)

    def test_the_router_sends_totals_without_items_to_the_fallback(self):
        """Totals cannot rank products, so a processor that gives only totals must not open the content plan."""
        self.assertIn('Totals only cannot rank products', (PLUGIN / 'skills/content-strategy/SKILL.md').read_text())
        grow = (PLUGIN / 'skills/smb-router/reference/connector-map.md').read_text().partition('## Grow the business')[2]
        row = next(r for r in table(grow, '| Skill | Required |') if r[0] == '`content-strategy`')
        self.assertIn('whose transactions name the items sold; with totals only, offer the fallback at once', row[1])
        self.assertEqual(row[3], 'sales CSV with item names, or a pasted list')

    def test_nobody_is_reminded_before_the_owner_has_said_who_paid(self):
        """No source shows every payment, and each one has gaps of its own: another location, an older order, a pay link, a check. So the owner is asked every time."""
        skill = (PLUGIN / 'skills/invoice-chase/SKILL.md').read_text()
        step = skill.partition('2. **Cross-reference payment history.**')[2].partition('\n3. ')[0]
        self.assertIn('**Then ask the owner, before you draft anything.** No source shows every payment. Show the overdue invoices, with what the check found beside each, and ask '
                      # a customer who paid another bill yesterday, by a check that no source shows, got a reminder
                      'once for all of them: *"Which of these have been paid already, in full or in part, how much and when? And which of these customers paid you anything else in the last 14 days?"* '
                      'In the same message, name what the check could not settle:\n'
                      '   - a source, or a part of one, that could not be read for the whole 14 days, or, for a customer\'s shop orders and Airwallex\'s invoices, to the last page\n'
                      '   - a payment in those days that leads to no customer, or to more than one\n'
                      '   - an invoice that one system shows as paid, or with less open, and another as open\n'
                      "   - an Airwallex invoice of one of them, paid or unpaid, that matches none of the ledger's invoices, open or closed, or more than one\n"
                      # a shop says that an order is paid and not always since when: one of last month can have been paid yesterday, and one of years ago can have been copied into the shop today, which kept its customer out whatever the owner said. A credit sets the day of an Airwallex invoice too
                      '   - a payment whose day is not sure: an Airwallex invoice that reads `PAID` with a `paid_at` in those days or without one, or an unpaid one with an `amount_due` below its `total_amount`, or a shop order that can be from one of these customers, reads paid or refunded, in part or in full, and does not show when it was paid. Where the ledger shows the same payment and its day, that day counts and nothing is asked, unless a `paid_at` lies in those days\n\n'
                      # one of two invoices is paid, or a part of one; and a payment on record keeps a customer out, whatever the owner says, as does one of these days that only the owner knows of, or one that nobody can place: an invoice was closed yesterday, by cash or by a credit, or a payment came without a name
                      "   Draft only for what is still open by the owner's answer, with the amount that is left. The answer takes invoices and amounts out of the drafts and puts none in: a "
                      'customer flagged "possibly paid" stays out, whatever it says. So does one who, by the answer, paid anything in the last 14 days, or on a day that nobody knows, or a part of which nobody knows how much it was. '
                      'And so does each one about whom the check leaves a question that the owner has not settled: whose a payment was, or whether, when and how an invoice or an order was paid. A payment can be from each customer whose name or email it fits. One that leads to no customer, and a source that could not be read, can be about any of them: all stay out until the owner says who it was, or that it was none of them.\n', step)
        # the short form at the top asks before it drafts as well, and so does a run without connectors
        self.assertIn('\n→ Ask the owner which of these invoices have been paid already, in full or in part, how much and when, and which of these customers paid anything else in the last 14 days\n' '→ Score each customer', skill)
        self.assertIn('Ask for the AR aging report as a CSV upload. Show the overdue invoices on it, and ask the owner the question of step 2 before you draft anything. ' 'Score and draft from the report and the answer, and hand', skill)
        # a pay link keeps the sum that it was made for: after a part was paid by check it still asked for all of it
        self.assertIn('**Never include a customer who paid in the last 14 days.** Flag as "possibly paid — verify" instead.\n- **Never put in a pay link that asks for another amount than the '
                      'reminder does for that invoice,** as after a part of it was paid in another way. Leave the link out and tell the owner why.\n', skill)
        self.assertIn('It can miss a payment: Square lists one location unless it is asked for each, Shopify hides orders older than 60 days unless the connection was allowed to see them, ' 'and a payment through an Airwallex pay link stands on no invoice. So the owner is asked too, every time (step 2 of `SKILL.md`).\n', (PLUGIN / 'skills/invoice-chase/reference/v2_sources.md').read_text())
        self.assertRegex((PLUGIN / 'skills/invoice-chase/reference/v2_sources.md').read_text(), r'(?s)`hosted_url` pay page to put in the reminder, where the approval gates of `SKILL\.md` allow it\. .* The approval gates of `SKILL\.md` hold for a pay link from any of these sources\.\n')

    def test_the_paid_already_check_covers_14_days_in_every_source(self):
        """The first half of the check was cut out with two names. What was left gave a window of 7 days and a parameter, and both belonged to a service that is left out."""
        skill, notes, sources = (' '.join((PLUGIN / 'skills/invoice-chase' / rel).read_text().split()) for rel in ('SKILL.md', 'reference/gotchas.md', 'reference/v2_sources.md'))
        for text in (skill, notes, sources):
            self.assertNotIn('transaction_status', text)
            for sentence in re.split(r'(?<=[.*]) ', text):
                for days in re.findall(r'(\d+)[- ]day window|\blast (\d+) days', sentence):
                    self.assertIn(''.join(days), ('14', '3') if 'retry' in sentence else ('14',), sentence)
        # an unpaid order is no payment, and one that is paid in part, or was paid and then refunded, is one. A search by customer alone never showed the order of a guest, whom the owner has to place
        self.assertIn('For each overdue customer, look for a settled payment, not a pending or denied one, in the **last 14 days**, in every connected payment processor and storefront — Square '
                      'payments, Shopify orders (`list-orders`, every status that says paid or refunded, in part or in full, test orders aside: each counts by the day it was paid, not by the order\'s own date, for an old one can have been copied into the shop today), and any other — and in the ledger itself. Read all payments of those days and all shop orders placed or changed in them, whoever they are from: one can stand under no customer, '
                      "as a guest's order does. Read an overdue customer's shop orders by customer too, whenever they were placed. A payment that was refunded since, in part or in full, counts too. The sources and the dedupe rule are in `reference/v2_sources.md`. If a customer shows a payment "
                      'there, flag as "possibly paid — verify" and exclude from the draft queue.', skill)
        self.assertIn('a name-only match is uncertain: keep the customer in the draft queue and mark the row "name match only — verify" rather than treating it as paid or as unmatched. The owner\'s answer (below) settles it. ', skill)
        self.assertIn('Query a **14-day window** ending today, and no wider. This is the default in the workflow. A customer\'s shop orders and Airwallex\'s invoices are read without a window, to the last page, and so is a page of them that has to be asked for again', notes)
        self.assertIn('This check runs across every connected processor and storefront, not just one.', sources)
        # and no page says that a payment on its way keeps a reminder back, or is shown: the search is for settled ones, so it may not find it
        self.assertIn('If any of them shows a settled payment in the last 14 days, flag as "possibly paid — verify" rather than drafting. A pending or denied one keeps no reminder back; one that was refunded since does.', sources)
        self.assertEqual([text.count('pending') for text in (skill, notes, sources)], [1, 0, 1])
        self.assertIn('Window: 14 days for every source but two, and in it every payment, whoever it is from. Airwallex\'s invoices are all read, paid or not: the `paid_at` of a paid one says since when it reads `PAID`, and nothing on an unpaid one says when a part of it was paid. So are an overdue customer\'s shop orders: they are listed by the day they were placed, not by that of their payment. Of all other shop orders, a guest\'s too, read those placed or changed in the 14 days. Where the list cannot be asked for the changed ones, an older one that was paid in those days does not show: name that in the question to the owner. Say in the summary when a source was read for less.', sources)
        # a retry over three days leaves eleven unread, and the owner hears of them
        self.assertIn('retry once immediately with a **3-day window** instead, and name the days that stay unread in the question below. A customer\'s shop orders and Airwallex\'s invoices (below) have no '
                      'window, because an old one can have been paid yesterday: ask once more for the page that failed, and if it fails again, say in that question that not all of them were read. Do not silently drop the caveat.', skill)
        self.assertIn('Name the source and the days that stay unread in the question to the owner, and in the summary table', notes)
        # a check that is in the books already counts, and the notes said that none is ever verified
        self.assertIn('The cross-reference only catches payments that went through a connected processor or storefront, or that somebody has entered in the ledger.', notes)

    def test_a_paid_airwallex_invoice_is_looked_up(self):
        """The skill asked Airwallex for the unpaid invoices only, so a paid one never showed. And a list comes in pages of 20. One that was paid yesterday and is closed in the ledger too can be a payment of the last 14 days, or a credit: only the owner knows. And one paid in part still reads as unpaid."""
        skill, sources = (' '.join((PLUGIN / 'skills/invoice-chase' / rel).read_text().split()) for rel in ('SKILL.md', 'reference/v2_sources.md'))
        self.assertIn('list all its `FINALIZED` invoices, paid or not and due or not, to the last page, and match each as in step 1. One that reads `PAID` while the ledger still shows the balance open is "possibly paid — verify" too, whenever it was paid. '
                      'One with a `paid_at` in the last 14 days goes in the question below, whatever the ledger says of that invoice: a credit, or a mark made by hand, turns an invoice `PAID` as well, so that need not be the day of a payment. One paid in part still reads `UNPAID`, and does not say when: where its `amount_due` is below its `total_amount`, it goes in that question too, for a credit lowers it as well, unless the ledger shows that payment and its day.', skill)
        self.assertIn('one that turned paid in the last 14 days goes in that question, whatever the ledger says of it, because a credit or a mark made by hand turns an invoice paid as well. An unpaid one of which less is due than its total goes in it too: a part of it was paid or credited, and the invoice does not say when. Where the ledger shows that payment and its day, it does not.', (PLUGIN / 'NOTICES.md').read_text(encoding='utf-8'))
        self.assertIn('is "possibly paid — verify," whenever it was paid. Read that list to its last page: one with a `paid_at` in the last 14 days goes in the question to the owner, also where the ledger has closed that invoice, and so does an unpaid one with an `amount_due` below its `total_amount`, unless the ledger shows that payment and its day (step 2 of `SKILL.md`).', sources)
        self.assertNotRegex(skill + sources, r'(?i)\bone list call')
        # the unpaid list holds those due next week, and those that the books have as paid by transfer
        self.assertIn('also pull its unpaid invoices that are overdue: `list_billing_invoices`', skill)
        # with the overdue ones alone, each invoice paid last year matched none, and its customer got no reminder until the owner had looked up when it was paid
        self.assertIn('Match with all the invoices that the ledger has for that customer, closed ones too, however old: read those as well. One that matches none of them, or more than one, goes in the question of step 2: the books can have it under another number or with another due date.', skill)

    def test_two_ledger_numbers_are_two_invoices(self):
        """The bundled notes matched by number, and else by amount and due date alone, whoever the customer was. In doubt they sent one reminder, on a guess."""
        notes = (PLUGIN / 'skills/invoice-chase/reference/gotchas.md').read_text()
        self.assertIn("Match on the ledger's invoice number first; where one side carries none, match on customer + amount, in the same currency, + due date. When uncertain, ask the owner "
                      'which one is open (step 2 of `SKILL.md`), and draft for neither until then.\n', notes)
        self.assertNotIn('send only one reminder', notes)
        # and wherever a match goes by customer and amount, 500 euros and 500 dollars are two invoices
        for rel, times in (('SKILL.md', 1), ('reference/gotchas.md', 2), ('reference/v2_sources.md', 2)):
            self.assertEqual(re.findall(r'(?:plus|\+) amount(.*?) (?:plus|\+) due date', (PLUGIN / 'skills/invoice-chase' / rel).read_text()), [', in the same currency,'] * times, rel)
        # which is also how an invoice is matched whose metadata holds something, but not the ledger's number, and one that the ledger has without a number
        for rel, words in (('SKILL.md', 'where either side lacks that number, match on customer plus amount,'), ('reference/gotchas.md', 'When either side lacks it ('),
                           ('reference/v2_sources.md', 'match by the ledger invoice number in `metadata` where both sides have it, else by customer (')):
            text = (PLUGIN / 'skills/invoice-chase' / rel).read_text()
            self.assertIn(words, text, rel)
            self.assertNotRegex(text, r'(?i)(\bno|without|lacks) `metadata`,', rel)

    def test_the_pulse_has_a_trend_for_each_processor(self):
        """With two processors the pulse adds up the settlements and gives each one its own trend. The page had no place for it, and one for a trend of both."""
        notes = PLUGIN / 'skills/business-pulse/reference'
        self.assertIn('report the settlements combined and per source, and the sales trend per source only', (notes / 'data_sources.md').read_text())
        # the page has one percentage for each, beside its settlements, so that is the trend the notes speak of: a sale can settle a week later
        self.assertIn("| Sales trend | Each connected processor's 7-day settlement total | This 7 days vs. prior 7 days; compute delta |\n", (notes / 'data_sources.md').read_text())
        page, trend = (notes / 'output_template.md').read_text(), '({{▲|▼|▬}} {{PCT}}% vs. prior 7 days)'
        self.assertIn('- **7-day settlements**: {{CCY}} {{SETTLEMENTS}} ' + trend + ' {{omit the trend here if two or more processors are connected}}\n'
                      '- **{{processor}}**: {{CCY}} {{PROCESSOR_TOTAL}} ' + trend + ' {{one entry for each connected processor, Square included; omit if none}}\n', page)

    def test_a_workbook_is_opened_once_before_it_is_handed_over(self):
        """A workbook written by code holds formulas without results, and a phone preview shows it blank."""
        for rel in ('skills/cash-flow-snapshot/SKILL.md', 'skills/month-end-prep/SKILL.md'):
            text = (PLUGIN / rel).read_text()
            self.assertIn('open and save it once in a spreadsheet program', text, rel)
            self.assertIn('then check that every formula cell holds its result', text, rel)

    def test_a_workbook_that_is_there_already_is_left_as_it_is(self):
        """Each of the two skills saves under one name a day or a month, and a second run wrote over what the owner had put into the first workbook."""
        for rel, name in (('skills/cash-flow-snapshot/SKILL.md', "the new one's name, as in `cash-flow-snapshot-[YYYY-MM-DD]-2.xlsx`. A workbook written by code"),
                          ('skills/month-end-prep/SKILL.md', 'both new names, as in `close-packet-[YYYY-MM]-2.xlsx` and `close-packet-[YYYY-MM]-2-summary.pdf`. A workbook written by code')):
            self.assertRegex((PLUGIN / rel).read_text(), r'Where a file of (that|either) name is there already, leave it as it is, for the owner may have worked in it, and add the next free number to ' + re.escape(name))
        self.assertIn('A packet that is there already is not written over: the new one gets the next free number (Step 8 of `SKILL.md`).\n', (PLUGIN / 'skills/month-end-prep/reference/close-packet-format.md').read_text())

    def test_a_difference_in_the_books_counts_up_or_down(self):
        """Books that are 300 below what the processor paid out differ by -300, which is less than 0.50, and that went for a rounding."""
        close = PLUGIN / 'skills/month-end-prep'; said = []
        for path in sorted(close.rglob('*.md')):
            for line in path.read_text().splitlines():
                if re.search(r'(<|≥|above|of|at) (USD )?0\.50', line):
                    said.append(path.name); self.assertIn('up or down', line, path.name)
                    self.assertRegex(line, r'< (USD )?0\.50|≥ 0\.50|0\.50 or more')    # one of exactly 0.50 is flagged everywhere
        self.assertEqual(said, ['SKILL.md', 'SKILL.md', 'SKILL.md', 'close-packet-format.md', 'gotchas.md'])

    def test_the_payroll_check_adds_up_gross_pay(self):
        """QuickBooks' own help has gross wages and the employer's taxes as the expense, and so does the entry that Gusto makes. The check took net pay, so books that are right showed a difference as large as all that is held back from employees, every month."""
        close = PLUGIN / 'skills/month-end-prep'; said = []
        for path in sorted(close.rglob('*.md')):
            for pay, line in re.findall(r'(?im)^(?!<!--).*?\b(gross|net) pay (?:\+|plus) employer taxes(.*)$', path.read_text()):
                said.append(path.name); self.assertEqual(pay.lower(), 'gross', path.name + line)
        self.assertEqual(said, ['SKILL.md', 'close-packet-format.md', 'v2_sources.md'])
        step = (close / 'SKILL.md').read_text().partition('### Step 5a')[2].partition('**Totals only')[0]
        # the whole sum and the direction, so that no part of it goes missing
        self.assertIn("gross pay plus employer taxes plus contractor wages should\nappear as the month's payroll expense lines.", step)
        # contractors often stand in an account of their own, and then the check named all that they were paid
        self.assertIn('What contractors were paid through payroll often stands in an account of its own, such as contract labor: count those lines in.', step)
        self.assertIn("The employer's share of benefits is in none of the three, so where the ledger has it among those lines, take it out first.", step)
        self.assertIn('or wages booked at net pay.', step)
        rows = dict(re.findall(r'(?m)^\| ([^|]+) \| (.+) \|$', (close / 'reference/close-packet-format.md').read_text().partition('### Sheet 4')[2].partition('\n---')[0]))
        self.assertTrue(all('contractor row uses `total.wages`' in rows[column] for column in ('Gross pay', 'Net pay')), rows)
        self.assertEqual(rows['Ledger payroll expense'], "The month's payroll expense lines from the ledger, as Step 5a of `SKILL.md` counts them, matched by date")
        self.assertIn('all runs of one date in one row', rows['Run'])    # or each run would be held against the lines of both
        self.assertTrue(rows['Delta'].startswith('Ledger minus (gross pay + employer taxes), '), rows['Delta'])
        # and the example adds up
        example = (close / 'reference/v2_sources.md').read_text().partition('**The cross-check.**')[2].partition('**What never enters')[0]
        self.assertTrue(example.startswith(" Gross pay + employer taxes + contractor wages, compared to\nthe ledger's payroll expense lines for the month, as Step 5a of `SKILL.md` counts them:\n"), example[:200])
        gross, taxes, net, contractors, due, booked, delta, run, run_taxes = (int(n.replace(',', '')) for n in re.findall(r'GBP (-?[\d,]*\d)', example))
        self.assertEqual((gross + taxes + contractors, booked - due, run + run_taxes), (due, delta, -delta)); self.assertLess(net, gross)

    def test_a_changed_mailbox_is_confirmed_on_any_run(self):
        """The skill confirms that the mailbox is the owner's, and then said not to ask again: a mailbox that was changed later went unconfirmed."""
        setup = (PLUGIN / 'skills/invoice-chase/SKILL.md').read_text().partition('## Setup (first run only)')[2].partition('\n## ')[0]
        self.assertIn("confirm the mailbox is the owner's before queuing a draft in it", setup)
        self.assertIn('Do not ask this question again on subsequent runs. When the connected mailbox is not the one the owner confirmed, confirm it first, on any run.\n', setup)

    def test_low_is_below_high_when_more_goes_out_than_comes_in(self):
        """The band is a share of the money expected in, and the formula took it of the net: 30% of a net of -100 gave a Low of -70 and a High of -130."""
        cash = PLUGIN / 'skills/cash-flow-snapshot'
        skill = (cash / 'SKILL.md').read_text()
        self.assertIn('| Confidence band | ± weighted average payment variance as a % of expected inflows |', skill)
        self.assertIn('\nlow  = net_cash − band_pct × expected_inflows\nhigh = net_cash + band_pct × expected_inflows\n', skill)
        # nor can the inflows be less than nothing, as after a week with more refunds than sales
        self.assertIn('Where more comes off than comes in, the inflows are 0 and the difference is an outflow |\n'
                      # a bill that was due last week is still to be paid, and it was in no window
                      '| Expected outflows | AP due in window, each credit card\'s own bill with it (a bill already overdue counts in the first) + '
                      # the rent whose bill is among the bills due went out twice, and then not at all where the bill was for one instalment of it
                      'each payment of a fixed cost that falls in the window + each expense that an uploaded file dates in the window + all else that has yet to go out (Step 1), on the day it does + that difference, where there is one. What stands in two of these counts once, what the opening balance has taken off already (Step 1) not at all, and nothing more is left out: a bill in AP for one instalment of a fixed cost takes the place of that instalment alone |\n', skill)

    def test_the_worked_forecast_has_every_date_in_its_window(self):
        """Made in the last week of April, it had the payroll of April 15 in its first month, and a receipt of May 17 and the costs of May 1 in its second.
        Everything it says is counted again here from its own tables."""
        example = (PLUGIN / 'skills/cash-flow-snapshot/reference/examples/worked-example.md').read_text()
        made = datetime.date(2026, 4, 22)
        self.assertIn('The forecast is made on April 22, 2026.', example)
        day, short = lambda words: datetime.datetime.strptime(words + ' 2026', '%b %d %Y').date(), lambda date: f'{date:%b} {date.day}'
        usd = lambda n, plus='': f"{'−' if n < 0 else plus}USD {abs(n):,}"  # noqa: E731
        num = lambda words: int(words.replace(',', ''))  # noqa: E731
        lags = {name: [int(n) for n in rest] for name, *rest in re.findall(r'^\| (\w+ \w+) +\| (\d+) days +\| (\d+) days +\| (\d+) +\|$', example, re.M)}
        self.assertEqual(len(lags), 3)
        # weighted by the payments on record, the lags give the band
        paid = sum(n for *_, n in lags.values())
        lag, spread = (sum(row[i] * row[2] for row in lags.values()) / paid for i in (0, 1))
        band = round(100 * spread / lag, 1)
        self.assertIn(f'- band_pct = {spread:.4g} / {lag:.4g} = **{band}%** of the expected inflows', example)
        self.assertIn(f'Confidence band: ±{band}% of expected inflows', example)
        receipts = []
        for name, amount, due, late in re.findall(r'^\| (\w+ \w+) +\| INV-\d+ \| USD ([\d,]+) +\| (\w+ \d+) +\| (\d+|—) +\|$', example, re.M):
            self.assertEqual(late, str((made - day(due)).days) if made >= day(due) else '—')
            receipts.append((day(due) + datetime.timedelta(lags[name][0]), num(amount)))
            self.assertRegex(example, rf'(?m)^\| {name} +\| USD {amount} +\| {short(receipts[-1][0])} +\| Due {due} \+ {lags[name][0]}-day mean lag +\|$')
        self.assertEqual(len(receipts), 3)
        costs = [(num(amount), int(dom)) for amount, dom, following in re.findall(r'^- .+: USD ([\d,]+) — hits the (\d+)(?:st|th) of each month, next (May \d+)$', example, re.M) if day(following).day == int(dom)]
        self.assertEqual(len(costs), 3)
        balance = num(re.search(r'^\*\*Opening balance \(QuickBooks\):\*\* USD ([\d,]+) as of Apr 22$', example, re.M)[1])
        self.assertIn(f'Opening balance: {usd(balance)} as of Apr 22, 2026\n', example)
        spent = lambda first, last: sum(cost for cost, dom in costs for n in range((last - first).days + 1) if (first + datetime.timedelta(n)).day == dom)  # noqa: E731
        came = lambda first, last: sum(amount for when, amount in receipts if first <= when <= last)  # noqa: E731
        for first, last in ((0, 30), (31, 60), (61, 90)):
            window = made + datetime.timedelta(first), made + datetime.timedelta(last)
            inflows, outflows = came(*window), spent(*window)
            net = inflows - outflows
            nets = [usd(n, '+') for n in (net, round(net - inflows * band / 100), round(net + inflows * band / 100))]
            self.assertRegex(example, rf'(?m)^\| {first}–{last}d, to {short(window[1])} +\| ' + ' +\\| '.join(map(re.escape, [usd(inflows), usd(outflows), *nets])) + r' +\|$')
            self.assertRegex(example, rf'(?m)^\| {last}-day net \| ' + ' \\| '.join(map(re.escape, nets)) + r' \|$')
        # the skill asks for a table, because a code block is hard to read on a phone, and the example had one
        self.assertIn('Use a markdown table for the forecast, not a fenced\ncode block', (PLUGIN / 'skills/cash-flow-snapshot/SKILL.md').read_text())
        self.assertNotIn('```', example)
        self.assertIn(f'**Cash Flow Snapshot — {short(made)} → {short(window[1])}, 2026**\n', example)
        # the risks: the days before the next payroll with the least that may come in, and the payroll of the month without income
        payroll, eve = max(cost for cost, _ in costs), datetime.date(2026, 5, 14)
        least = round(came(made, eve) * (1 - band / 100))
        left = balance + least - spent(made, eve)
        name, due = re.findall(r'^\| (\w+ \w+) +\| INV-\d+ \| USD [\d,]+ +\| (\w+ \d+) ', example, re.M)[-1]  # the late payer: the money comes after the payroll
        (paid_on, owed), late, month = receipts[-1], lags[name][0], usd(spent(made, made + datetime.timedelta(30)))
        for words in (f'1. **No income after {short(paid_on)}:** QuickBooks has no other invoice, and {month} goes out each month.\n',
                      f'\n- No income after {short(paid_on)}: QuickBooks has no other invoice, and {month} goes\n  out each month. ',
                      f'2. **Payroll crunch:** Payroll ({usd(payroll)}) hits May 15. ', f'\n- Payroll crunch: USD {payroll // 1000}K payroll hits May 15. ',
                      f'3. **Late-payer risk:** {name} historically pays {late} days late. Their {usd(owed)}\n   invoice (due {due}) shifts to {short(paid_on)} — after payroll.\n',
                      f'\n- Late-payer: {name} (mean {late}-day lag) shifts {usd(owed)} past payroll date.\n', '\n⚠ Risks flagged: 3\n',
                      f'The opening balance of {usd(balance)}, plus\n   low-band inflows of {usd(least)} on April 28–29, minus {usd(spent(made, eve))} for rent and software on May 1,\n'
                      f'   leaves {usd(left)} on May 14. Shortfall risk: {usd(payroll - left)}.',
                      f'Low-band cash on hand on May 14:\n  {usd(left)}. Shortfall risk: {usd(payroll - left)}.',
                      f'The expected balance is {usd(balance + came(made, day("May 22")) - spent(made, day("May 22")))} on May 22 and '
                      f'{usd(balance + came(made, day("Jun 15")) - spent(made, day("Jun 15")))} after the payroll of June 15.',
                      f'Expected balance after the payroll of Jun 15: {usd(balance + came(made, day("Jun 15")) - spent(made, day("Jun 15")))}.'):
            self.assertIn(words, example)
        self.assertGreater(receipts[-1][0], eve + datetime.timedelta(1))  # so the late payer's money comes after the payroll

    def test_a_customers_lag_is_how_late_an_invoice_is_paid(self):
        """The example took it from a processor's payouts, which show when money arrives and not how late a customer pays. And the
        skill counted it from the invoice's own date, and then added it to the due date."""
        cash = PLUGIN / 'skills/cash-flow-snapshot'
        self.assertIn('- **Mean payment lag** — average days to receipt: for an invoice from its due date, which Step 4 adds the lag to, until the day the customer paid, and else from the transaction date. '
                      'A customer without a paid invoice, beside others who have some, gets the mean of them all and the ±30% below. '
                      'Where no source shows a paid invoice of anyone, take the due dates of the open ones as they are, and the ±30% for them alone: '
                      'other receipts, such as those in a CSV, keep the band of their own payments. '
                      # an invoice due last week had its day before the first window, and nobody was asked or told. One paid by card yesterday is in the bank in two days, so its day is not past
                      'An open invoice whose expected day (Step 4) is past already, with a lag or without one, would fall in no window: ask the owner on which day that money will be in the bank, '
                      'and take that day. '
                      "Where the owner can't say, it is in no total, and every output names it with its amount\n",
                      (cash / 'SKILL.md').read_text())
        # the aging report has no paid invoice on it, so the ledger is asked for those too
        self.assertIn('It holds only what is still open, so for Step 3 pull each customer\'s last 12 paid invoices as well, with the due date and the day of the payment, and for Step 1 the cash sales of the last 56 full days and, where the balance is older than today, all that has come in and gone out since its day\n', (cash / 'SKILL.md').read_text())
        example = (cash / 'reference/examples/worked-example.md').read_text()
        self.assertIn('**Historical payment lag (from the invoices paid in QuickBooks, due date to payment):**', example)
        self.assertIn('| Due Apr 10 + 18-day mean lag ', example)
        self.assertNotIn('processor', example)
        # counted from the due date the mean can be nothing or less, and the band is divided by it. And half ten days early and half ten days late is no sure thing
        band = (cash / 'SKILL.md').read_text().partition('band_pct = weighted_avg_stddev_days / avg_payment_lag_days')[2].partition('### Step 5')[0]
        # a new customer's invoice beside those of two who always pay on day 10 stood there with ±0%
        self.assertIn('\nAn inflow that Step 3 gives ±30% keeps it: leave its customer out of `band_pct`, take `band_pct` of the other inflows only, and add 30% of that one to the result. ', band)
        self.assertIn('Where the average lag is 1 day or less, as with customers who pay on or before the due date, do not divide by it: take ±5% if the average standard ' 'deviation is 1 day or less too, else ±30%', band)
        self.assertIn("If mean lag ≤ 1 day, don't attempt the division. Set band_pct to 5% where the standard deviation is ≤ 1 day too (low variance, near-immediate settlement), "
                      'else to 30%', ' '.join((cash / 'reference/gotchas.md').read_text().split()))

    def test_a_payout_is_compared_after_fees_and_refunds(self):
        """A payout with a refund in it is right, and was flagged when only the fee was taken off. So is one with a
        reserve in it that the processor released."""
        for rel in ('SKILL.md', 'reference/gotchas.md'):
            text = ' '.join((PLUGIN / 'skills/month-end-prep' / rel).read_text().split())
            self.assertRegex(text, r'gross (amount )?minus [^.]*fees, refunds, chargebacks and amounts held back, plus [^.]*released', rel)

    def test_a_payment_is_counted_once_and_in_full(self):
        cash = ' '.join((PLUGIN / 'skills/cash-flow-snapshot/reference/gotchas.md').read_text().split())
        # 100 paid and 20 sent back for goods that came back: 100 - 20 - (100 - 20), so nothing is owed, credit note or not
        self.assertIn('about every refund that has no credit note beside it. Where the customer no longer owes that money, ' 'as for goods that came back, the refund counts as a credit note. Then subtract the credit notes and every payment ' 'on that invoice from the invoice total', cash)
        # 60 of 100 paid by bank transfer: 40 are owed, not 100. And 100 paid by card, 97 of it paid out: 100 came off, not 197
        self.assertIn('A customer can pay through a processor, by bank transfer, by check or in cash, and one payment can stand in the ledger, ' "in the bank's entries and at the processor: count it once, before the processor's fee and less what was refunded. " "A processor's payout to the bank is not a payment by the customer. Ask the owner about payments that no connected source shows", cash)
        # an online order that a till's processor settled counts once, and a sale at that till still counts
        report = (PLUGIN / 'skills/report-builder/SKILL.md').read_text()
        self.assertIn('pick one as the revenue source and note which, and add from the other only the sales the first one does not have', report)
        report = (PLUGIN / 'skills/report-builder/reference/data_sources.md').read_text()
        self.assertIn('appears in both, and counts once.', report)
        self.assertIn('use the other only for fees, timing and the sales the first one does not have', report)
        pulse = (PLUGIN / 'skills/business-pulse/reference/output_template.md').read_text()
        self.assertNotIn('SQUARE_TOTAL', pulse)
        self.assertIn('one entry for each connected processor, Square included', pulse)
        sales = (PLUGIN / 'skills/business-pulse/reference/data_sources.md').read_text().partition('## Revenue & Sales')[2]
        self.assertEqual([r[0] for r in table(sales, '| Metric') if 'Square' in ' '.join(r)], ['7-day settlement total'])
        # added up over two processors, a sales trend would be a second revenue figure beside the one that the skill takes from one source
        self.assertIn('report the settlements combined and per source, and the sales trend per source only: the pulse takes its revenue trend from one source', sales)
        plan = (PLUGIN / 'skills/cash-flow-snapshot/SKILL.md').read_text().partition('Pull from every one that is, in one batch:')[2]
        self.assertEqual(re.findall(r'^\d\. (.*?) \u2014', plan.partition('If no connector is live')[0], re.M), ['The ledger', 'Each connected payment processor but Square', 'Square', 'Shopify', 'CSV upload'])
        close = (PLUGIN / 'skills/month-end-prep/reference/gotchas.md').read_text()
        self.assertIn('where it has no such field, the gross amount minus everything that report takes', close)
        self.assertNotIn('transaction_info', close)              # one processor's own field names
        zoho = (PLUGIN / 'skills/month-end-prep/reference/zoho-books-reconcile.md').read_text()
        self.assertIn('with several, in each one', zoho)

    def test_an_export_that_ranks_products_names_the_items(self):
        content = (PLUGIN / 'skills/content-strategy/SKILL.md').read_text()
        exports = content.partition('**No connectors at all?**')[2].partition('Any one of those carries product name')[0]
        self.assertIn('with the item names', exports)
        self.assertIn('An export of totals only cannot rank products', exports)
        live = content.partition('**Connector-specific notes:**')[2].partition('**No connectors at all?**')[0]
        self.assertIn('Fetch merchant transactions with their item names. Totals only cannot rank products', live)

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
        """Intuit's older QuickBooks connector is due to stop working in January 2027. While the plugin carries it, the README, the onboarding and
        the line that "check my setup" reads say so, and the onboarding says it before the person connects it or where they have it."""
        self.assertIn('intuit-quickbooks', json.loads((PLUGIN / '.mcp.json').read_text())['mcpServers'], 'when it goes, these sentences go too')
        self.assertIn("The QuickBooks connector in this list is Intuit's older one, due to stop working in January 2027.", (PLUGIN / 'README.md').read_text())
        self.assertIn("is Intuit's older one, due to stop working in January 2027; the newer one comes with the Intuit QuickBooks plugin (United States only, read 30 Dec 2026). When the person names QuickBooks or has this connector connected, say so in one line "
                      "before anything is connected, and offer the plugin now, or outside the United States offer to work from files they export from QuickBooks.", (SKILL / 'SKILL.md').read_text())
        self.assertIn('due to stop working in January 2027', json.loads((PLUGIN / DECLARED).read_text())['connectors']['intuit-quickbooks']['what'])

    def test_a_photo_in_canva_is_never_replaced_by_an_upload(self):
        for skill in ('canva-creator', 'social-content-engine'):
            text = ' '.join((PLUGIN / 'skills' / skill / 'SKILL.md').read_text(encoding='utf-8').split())
            self.assertIn('upload no file in its place', text, skill)
            self.assertIn('uploaded only when they chose that file and said yes to sending it', text, skill)
            self.assertNotIn('is uploaded from its file', text, skill)

    def test_a_link_somebody_sends_is_not_the_copy_until_canva_says_so(self):
        """The next step replaces the design's text and photos: only a design made after we asked, with its own ID and the name we gave, goes back."""
        guides = [(PLUGIN / 'skills' / skill / 'reference/canva-api.md').read_text(encoding='utf-8') for skill in ('canva-creator', 'social-content-engine')]
        self.assertEqual(*guides)
        text = ' '.join(guides[0].partition('## Design copy (Free)')[2].partition('\n---\n')[0].split())
        for words in ('A link the person sends is not the copy until Canva says so', 'only if all three hold: it was made after you asked (`created_at`)',
                      "its `id` is not the original's and not another row's, and its title is the name you gave", 'give no link back, and ask for a fresh copy',
                      'If you cannot read designs, give no link back either'):
            self.assertIn(words, text)
        self.assertLess(text.index('get confirmation of the one to copy'), text.index('ask for one copy per row'))
        for skill in ('canva-creator', 'social-content-engine'):
            self.assertIn('a link the owner sends is checked first', ' '.join((PLUGIN / 'skills' / skill / 'SKILL.md').read_text(encoding='utf-8').split()), skill)


def usd(cell):
    """The one amount in a cell of a table, cents and all. A dash stands for none, and anything else is a mistake in the table."""
    if cell == '\u2014':
        return 0
    amount, = re.findall(r'^\**USD (\d{1,3}(?:,\d{3})*(?:\.\d\d)?)\**$', cell)
    return float(amount.replace(',', ''))


class TaxForms(unittest.TestCase):
    """The bundled tax skill against the IRS Instructions for Forms 1099-MISC and 1099-NEC (December 2026) and IRS
    Publication 1099 (2026). The skill's description still says 600: a description changes only after its own test
    (AGENTS.md)."""
    TAX = PLUGIN / 'skills/tax-season-organizer'

    def read(self, rel):
        return (self.TAX / rel).read_text()

    def part(self, rel, title):
        return self.read(rel).partition(f'\n{title}')[2].partition('\n---\n')[0].partition('\n### ')[0]

    def test_a_missed_installment_is_not_asked_for_twice(self):
        self.assertIn('(total annual liability − payments made − any catch-up shown on its own line) ÷ installments of that tax year still to come', self.read('SKILL.md'))
        self.assertIn('minus payments already made and any catch-up, divided by the', self.read('reference/output-formats.md'))
        self.assertIn('Take the catch-up out before you divide, or it is asked for twice.', self.read('reference/calculation-assumptions.md'))

    def test_the_limit_is_given_by_the_year_of_the_payment(self):
        skill = self.read('SKILL.md').partition('\n---\n')[2]
        for words in ("### 3. Apply the limit for the year the payment was made\n**Choose the limit by the year of payment:** USD 600 for payments made in 2025 and earlier; USD 2,000 for payments made in 2026; ",
                      '→ Identify payees at the limit for the payment year or more (USD 600 through 2025, USD 2,000 for 2026', '), and any you took backup withholding from\n→ Flag records missing W-9 / EIN\n→ Output: 1099-NEC and 1099-MISC candidate lists + missing W-9 action list\n'):
            self.assertIn(words, skill)
        for text in (skill, self.read('reference/output-formats.md'), self.read('reference/gotchas.md'), (PLUGIN / 'shared/currency-and-locale.md').read_text()):
            for line in text.splitlines():
                if re.search(r'\b(600|599)\b', line):
                    self.assertRegex(line, '2025|attorney')

    def test_the_kinds_with_a_limit_of_their_own_keep_it(self):
        """The instructions, "Specific Instructions for Form 1099-MISC", boxes 2, 4 and 10: royalties count from USD 10 on, what an attorney got in a settlement from USD 600 on, and tax held back makes a form due whatever the amount."""
        step = self.part('SKILL.md', '### 3. Apply the limit')
        for words in ('Other limits, for 2026 as for the years before: gross proceeds paid to an attorney, as in a settlement, USD 600 (box 10), royalties USD 10 (box 2; surface royalties are rent)\n',
                      'any payee you took backup withholding from (not wage withholding) is flagged for 1099-NEC or 1099-MISC, whatever the amount and whoever the payee. The payments say which form it is, and the packet how much was withheld (box 4)\n',
                      "flag payees USD 200 or less under the limit for that kind of payment (for 2026: from USD 1,800 where it is USD 2,000, from USD 400 for attorney gross proceeds; ", "; not for royalties)"):
            self.assertIn(words, step)
        formats = ' '.join(self.part('reference/output-formats.md', '## Path 2').split())
        self.assertIn("kind of payment, with an amount for each kind that has a box of its own on the form (rent, royalties, prizes and awards, an attorney's gross proceeds) and for backup withholding, data sources, ", formats)
        self.assertIn('Payees near the limit for their kind of payment (step 3 of `SKILL.md`; none for royalties)', formats)

    def test_what_was_settled_by_card_counts_toward_no_limit(self):
        self.assertTrue((step := self.part('SKILL.md', '### 2. Aggregate by payee')).startswith('\n\nAsk the owner, once for the whole list, for what no source shows: who got a payment, what it was for (and how much for each thing, where there are several), how it was paid or settled, in which year, and how '
                                        'much it was in US dollars.\n\n'), step[:300])
        # the instructions, "Form 1099-K": what a card processor or a network settled is on neither of the two forms, whatever it was for. A payment that nobody can
        # say this of is counted, and so is a bank transfer that an app only carried out. The packet says so every time, and the owner hears of which
        self.assertRegex(self.part('SKILL.md', '### 3. Apply the limit'), r'(?m)^- \*\*First leave out card and business app payments:\*\* .+ Take them out of each payee\'s total and list them apart\. A personal \(friends-and-family\) transfer stays in, and so do an ordinary bank '
                                                                          r'transfer that an app or a processor only carried out and a payment of which nobody knows how it was made\.$')
        self.assertIn('\n\n**As you hand the packet over, tell the owner** of each payment of the four kinds that the list leaves out (step 2), and of each one of which nobody knows how it was '
                      'made: the payee, the amount and what to find out. Where the payee or the amount is unknown, say so ("payee unknown"), and say which payment it is by what the source shows of it, such as its date, its reference or its sum in its own currency.\n', self.part('SKILL.md', '### 5. Deliver'))
        # a processor can send an ordinary bank transfer, which no Form 1099-K reports
        for text in (self.part('SKILL.md', '### 1. Pull contractor payments'), self.part('reference/connector-queries.md', '## Payouts through a payment processor')):
            self.assertRegex(text, r'Same (1099-K caveat )?as for payment platforms,? (applies to|for) what was settled by card or by a payment network\. An ordinary bank transfer that the '
                                   r'processor only carried out is a direct payment\.')
        # the accountant is asked how it was settled, and not whether what a card settled needs a second form: it does not
        for rel, words in (('SKILL.md', 'and the **card and app payments** that were left out, for the accountant to confirm.'), ('reference/output-formats.md', 'by payee, so the accountant can check them and confirm that each was settled that way. Say, too, that a payment of which nobody knows how it was made is in the totals.'),
                           ('reference/gotchas.md', '> "Paid by card or as goods-and-services app payments: these are for the processor to report on > Form 1099-K, so they are not on your 1099-NEC or 1099-MISC. Personal transfers and ordinary bank transfers stay in."'),
                           ('reference/connector-queries.md', 'the accountant confirms that it was settled that way.'), ('reference/examples/year-end-1099.md', 'so they are in no total above: ')):
            text = ' '.join(self.read(rel).split())
            self.assertIn(words, text, rel)
            self.assertNotRegex(text, r'whether (you|a 1099-NEC|the business)[^.]* (also )?(need|issue)', rel)
        # one transfer that stands in the ledger and on the bank's statement is one payment. The instructions, "Box 1. Rents": one for a machine with its operator is rent and services, and counted whole as one of the two, or as both, so that a payee with enough of each had too much in two totals
        self.assertIn('sum payments by individual or business entity, each kind that has a limit of its own apart (step 3): services; rent, prizes and awards; royalties; and gross proceeds paid to an attorney. A prize or an award for work done is for services: it counts there, and not among the prizes and awards. One payment can be for several things, such as a machine with its operator (rent and services), or goods (but for the parts and materials of step 3) and the work of putting them in: each part counts where it belongs, by what the contract, the invoice or the owner says. A payment that two sources show '
                      "counts once: where you can't tell, ask the owner. While nobody can say how much each part is, or whether two entries are one payment, every total that the amount may belong in is a range, from without it to with all of it, such as USD 2,500 to 3,500. A total in which it counts however it is divided holds it whole: for a payment for rent and a prize, that is rent, prizes and awards together. Step 3 goes by the upper end of a range, and where only that end reaches the limit the form is a candidate. Two vendor records, or entries of two sources, are one payee for sure only where the tax number is the same: compare the two and write neither down. The same or a "
                      'similar name ("John Smith" vs "John A. Smith") or e-mail address makes them likely duplicates: flag these for human review rather than auto-merging, and ask the owner. Where a source tells its payees apart by name only, as an export can, one name can stand for two payees: ask about that too. Where nobody can say, a form that is due only because payments under that name were added up is a candidate (step 3).\n', step)

    def test_a_form_is_required_only_where_nothing_is_left_to_confirm(self):
        step = self.part('SKILL.md', '### 3. Apply the limit')
        self.assertEqual(re.findall(r'(?m)^- \*\*(Flag for .+?):\*\* (.+?)(?:\. Other limits, .+)?$', step), [
            ('Flag for 1099-NEC', "any payee paid the year's limit or more for services (contractors, freelancers, consultants, attorneys' fees, prizes and awards for "
                                  'services; not employees), with the parts and materials used for a service where supplying them was incidental to it'),
            # rent of 1,200 and a prize of 1,100 make one form due in 2026 (26 CFR 1.6041-1)
            ('Flag for 1099-MISC', "any payee paid the year's limit or more for rent, prizes and awards together (no prize or award for services, and none won with a paid ticket, step 2)")])
        # the plugin's other cut-offs are in whatever the business invoices in, and 200 of that, for a failed payment, is another line than 200 US dollars
        shared = ' '.join((PLUGIN / 'shared/currency-and-locale.md').read_text().split())
        self.assertIn("The skill works in US dollars then, whatever the stored currency, also for what counts as near that limit: that is USD 200, and not the `200` above.", shared)
        self.assertIn("`0.50`, `25`, and `200` are the plugin's rounding and attention cut-offs in whatever the business invoices in.", shared)
        self.assertIn('(`../../../shared/currency-and-locale.md`): "200" means 200 of whatever the business invoices in.', (PLUGIN / 'skills/business-pulse/reference/thresholds.md').read_text())
        # 1,900 by check and 200 in a way that nobody knows, in 2026: one rule put that payee among the candidates and the other near the limit
        self.assertIn('\n\nOne payee can have both forms. A form counts as required only where nothing is left to confirm on whether it is due, else as a candidate: '
                      'so it is where a payee reaches the limit only with payments of which nobody knows how they were made, only with a part of a payment that may not count or may belong on the other form (step 2 and below), or only together with a likely duplicate.\n', step)
        # the instructions, "Payments to corporations for legal services", "Exceptions" and "State or local sales taxes": USD 1,950 of rent with 100 of such a tax is under the limit of 2026
        self.assertIn('tax-exempt organizations and governments generally do not need a 1099-NEC, or a 1099-MISC for rent, royalties, prizes and awards, and a real estate agent or property manager none '
                      'for the rent they pass on. Some awards need none either: the IRS instructions name them, under box 3 and "Exceptions", such as a scholarship, or an award for past achievements, as in a civic or a scientific field, that the winner did not apply for, owes no work for and had the payer give to a charity. And two parts of a payment do not count: sales tax, where the law puts it on the business as the buyer and the payee only collects it, and a contractor\'s travel expenses that were paid back and that the contractor accounted for. Note each of these, but flag it for accountant confirmation. ', step)
        self.assertIn("Legal services are different: attorneys' fees (1099-NEC) and gross proceeds (1099-MISC box 10) are reported even to an incorporated law firm.", step)
        self.assertNotIn('S-corps', self.read('reference/gotchas.md'))

    def test_each_row_says_what_its_form_waits_for(self):
        formats = ' '.join(self.part('reference/output-formats.md', '## Path 2').split())
        # the counts told required forms from open ones, and no row said which it was
        self.assertIn('One per form. Columns: payee name, required or a candidate still to be confirmed (step 3 of `SKILL.md`), total to report (a range while an amount is in doubt, step 2), kind of payment, ', formats)
        self.assertIn('W-9 status (tax number on file, no tax number on file, unknown), notes: an exemption to verify, sales tax or repaid travel expenses in the total, a payment for several things that nobody could divide yet, a likely duplicate (of a payee or of a payment), or "ask the owner" where a candidate waits for anything else. No note speaks of the kinds of payment that step 2 leaves out. 4. ', formats)
        self.assertIn('number still to be confirmed, such as a corporation (counted apart), number without a tax number on file ', formats)

    def test_the_packet_says_what_it_leaves_out(self):
        """The packet names the same four kinds for everybody, so it tells nobody which of them this owner has. A Form 1042-S can take the place of a Form 1099,
        and a citizen's address abroad doesn't: the instructions to Form W-9 ask for it of a US person wherever they live."""
        step = self.part('SKILL.md', '### 2. Aggregate by payee')
        self.assertIn('**This list leaves out four kinds of payment.** The packet names all four in the same words every time, with no payee and no amount, for the accountant to ask the owner:\n\n- ', step)
        foreign, kinds, barter, unknown = re.findall(r'(?m)^- (.+)$', step)
        self.assertEqual(foreign, 'payments to a payee who is not a US person for tax. An address abroad does not say so: a US citizen who lives abroad gives a W-9 like anybody else. While '
                                  'nobody knows, the payee stays on the list, and the request for a W-9 settles it: a foreign person answers with another form, such as a Form W-8')
        for kind in ('license fees that are no royalties', 'medical care', 'settlements and damages (but for the money that goes to an attorney)', 'what an employee who died was still owed (wages, vacation pay and the like)', 'fish bought for cash to sell on', 'a prize whose winner paid for the chance of it, as with a raffle ticket (Form W-2G is for those)',
                     'any other income of the payee that is not for services, rent, royalties, a prize or an award', "Some of these need a form below the year's limit too"):
            self.assertIn(kind, kinds)
        # work given for work counts "at its fair market value", and no row says that its payee got one of them
        self.assertEqual((barter, unknown), ('work or goods given in place of money, which count at their value', "a payment of which the owner can't name the payee, the purpose, the year or the amount in US dollars"))
        formats, example = (' '.join(self.read(rel).split()) for rel in ('reference/output-formats.md', 'reference/examples/year-end-1099.md'))
        self.assertIn('ask the owner about the four kinds of payment that step 2 of `SKILL.md` leaves out and, from the forms for 2026 on, about tips, with the occupation they came from, and overtime, which have boxes of their own, and file on time. ', formats)
        self.assertIn('settled that way. A payment of which nobody knows how it was made is in the totals. ', example)
        # the packet has them in the skill's own words: a shorter list asked for "other kinds with rules of their own", and nobody could say which those are
        self.assertIn('- [ ] Ask Marcus about the four kinds of payment that this list leaves out: ' + '; '.join((foreign.split('. ')[0], kinds, barter, 'and ' + unknown)) + ' - [ ] File', example)
        self.assertNotRegex(example, r'source shows|sources show')
        # and each source's own gaps
        xero = ' '.join(self.part('reference/connector-queries.md', '## Xero \u2014 Year-end mode').split())
        self.assertIn("once with status `PAID` and once with `AUTHORISED` (still open, and can have been paid in part), grouped by the contact's ID \u2014 each time, and for every payee: ", xero)
        # its own list of what to leave out had all goods in it, so that fish bought for cash never reached the owner
        self.assertIn('sum per contact by payment year. Leave out what step 1 of `SKILL.md` leaves out. These reads leave out money sent without a bill, and a bill older than the call reaches: ask the owner '
                      "for Xero's Cash payments by vendor report (last section), which has both. Where it does not come, say so in the packet", xero)

    def test_a_tag_does_not_shorten_the_list(self):
        queries = self.read('reference/connector-queries.md')
        for text in (self.read('SKILL.md'), queries):
            self.assertNotRegex(text, r'Filter for:|few or no results|skip to the\s+W-9 check|expected\s+output of Path 2')
        # a quarterly estimate takes every expense, also one paid by card
        self.assertEqual(re.findall(r'(?m)^.*go(?:es)? before every line here\.$', queries), ['In year-end mode, steps 2 and 3 of `SKILL.md` say what counts, and go before every line here.'])
        pull = self.part('SKILL.md', '### 1. Pull contractor payments')
        # a search for services and rent finds no royalty and no settlement, and the owner is to hear of each payment that the list leaves out
        self.assertIn('**all payments made to individuals or businesses** in the tax year, whatever each was for: the list needs those for services, rent, royalties, prizes or awards, and to attorneys, and the owner hears of the '
                      'others that can need a form (step 5). Do not include an employee\'s wages, prizes, awards and repaid expenses (but for those of step 2, paid after the employee\'s death), payments for goods alone (but for the fish of step 2, and the parts and materials of step 3), telephone, freight, '
                      'storage and the like, refunds, internal transfers, or anything private: none of these needs one of the two forms, whether it was paid in money or in work or goods. A payment from which tax was withheld under the backup withholding rules stays, whatever it was for.', pull)
        self.assertNotIn('confirm these are for services', queries)
        self.assertIn('What a card processor or a third-party payment network settled is for them to report, on Form 1099-K (step 3).', pull)
        self.assertIn('A missing mark settles nothing: take these vendors through steps 2 and 3 of\n`SKILL.md` like the rest, which say who stands in the packet.', queries)
        # a payee in the summary was counted by its total, and nobody asked whether a card had settled it; and an archived contact was added up with the active one of its name, and so made a form required where nobody knew whether there are two
        self.assertIn('each time, and for every payee: the summary does not hold all of them, nor how each payment was made. Where the bills give no ID, group by `contact.name` and ask the owner whether any of these names stands for two contacts: Xero keeps no two active contacts of one name, but an archived one can share it. Where nobody can say, a form that is due only because bills of one name were added up is a candidate.', queries)
        self.assertIn("Xero's 1099 report or its Payable Invoice Summary does not take the place of that one: the first leaves out every contact not set up for it, the second the day of each "
                      'payment and what was paid without a bill\n', queries)
        self.assertIn('It holds only\n   the contacts set up for 1099 reporting, so it is the start of the candidate list', queries)
        # its vendor report lists the bills beside the payments on them
        self.assertIn('The report lists the bills beside the payments on them: count the payments.', queries)
        self.assertIn('Count payments, not bills: a list that has both has one payment in it twice. A search or a report by vendor can leave out a payment that names no payee: look for those too, and ask the owner who got them (step 2).', self.read('SKILL.md'))

    def test_amounts_are_added_up_in_one_currency(self):
        """Zoho Books gives an expense's `total` in the expense's own currency and `bcy_total` in the organization's. What is not known in US dollars is asked of the owner in step 2."""
        # the limit was in US dollars and every amount in the currency of the books, so that a US business with books in euros had its payees held against it in euros
        self.assertIn('\nBoth paths work in US dollars, and every amount carries its currency code; the 1099 limit is US law, in US dollars, and is named as such with the payment year. For books in another currency, ask the ' 'owner for the figures in US dollars and convert none by yourself: a payment that nobody knows in US dollars is told to the owner in its own currency (step 5 of Path 2).', self.read('SKILL.md'))
        quarter, _, zoho = ' '.join(self.part('reference/connector-queries.md', '## Zoho Books').split()).partition('**Year-end mode.**')
        self.assertIn("for January 1 through the quarter end, summed in the organization's own currency: an invoice on `total` times the `exchange_rate` it carries, an expense on `bcy_total`.", quarter)
        self.assertIn("Then `list_expenses` for the whole tax year, for an expense can name no vendor, and a search by `vendor_id` leaves it out. Sum them by vendor and payment year in US dollars: on `bcy_total`, the amount in the organization's own currency, where that is the US dollar, else on the `total` of an "
                      'expense in US dollars. Any other amount is not known in US dollars (step 2 of `SKILL.md`).', zoho)
        self.assertIn('Read every list to its last page before you add it up.', self.read('reference/connector-queries.md'))

    def test_a_bill_counts_by_the_day_of_each_payment(self):
        """Half of a bill paid in December and half in January is half in each year. The day it was paid in full put the whole of it in the second."""
        xero = ' '.join(self.part('reference/connector-queries.md', '## Xero \u2014 Year-end mode').split())
        self.assertIn('**Attribute each payment to the year it was made, not the year its bill was dated:** 1099 totals are by payment date, so a bill dated in December and paid in January belongs to '
                      "the later year, and one paid half in each to both. Read the dates and amounts from the bill's payments. `fully_paid_on_date` is the day of the last one: where the connector gives "
                      'no other, ask the owner for the payments on a bill that is dated in an earlier year than that, or is not paid in full (step 2 of `SKILL.md`).', xero)

    def test_squares_own_form_names_no_limit(self):
        """Payments by card go on Form 1099-K whatever they come to. The limit is one of third-party networks."""
        square = self.part('reference/connector-queries.md', '## Square')
        self.assertIn('**1099-K note:** a 1099-K from Square goes to the *business*, for its own\ncard receipts. That is', square)
        self.assertNotIn('threshold', square)

    def test_the_date_moves_when_it_falls_on_a_weekend(self):
        def due(*day):
            date = datetime.date(*day)
            while date.weekday() > 4 or date.month == 2 and date.weekday() == 0 and 15 <= date.day <= 21:  # the third Monday of February is a legal holiday
                date += datetime.timedelta(1)
            return f'{date:%B} {date.day}'
        # the instructions, "When To File": the second form has two dates for the payee and two for the IRS, and a packet with that form alone named none
        first, payee, paper, sent = due(2027, 1, 31), due(2027, 2, 15), due(2027, 2, 28), due(2027, 3, 31)
        self.assertIn(f'For 2026 payments: 1099-NEC to payees and the IRS by {first}, 2027; 1099-MISC to payees by {first}, 2027 ({payee} if it reports box 8 or 10), to the IRS by {paper}, 2027 on paper or {sent}, 2027 if e-filed. For another '
                      'year these are January 31, February 15, February 28 and March 31, or the next business day where one falls on a weekend or a legal holiday.', ' '.join(self.read('reference/output-formats.md').split()))
        self.assertIn(f'the 1099-NEC is due January 31 ({first}, 2027 for 2026 payments, as January 31 is a Sunday: the next business day), and the', ' '.join(self.read('SKILL.md').split()))

    def test_the_worked_example_adds_up(self):
        example = self.read('reference/examples/year-end-1099.md')
        ledger = {row[0].split(' (')[0]: usd(row[1]) for row in table(example, '| Vendor |')}
        # who is behind each name on the platform, so that two of them can't trade their amounts
        behind = {'jenna.torres': 'Jenna Torres', 'designbymike': 'Northwind Design (owner unknown)', 'Bob Nguyen': 'Bob Nguyen'}
        platform = {behind[row[0].partition('@')[0]]: usd(row[1]) for row in table(example, '| Recipient | Total sent |')}
        payees = table(example, '| Payee | Paid directly | Through the platform |')
        self.assertEqual({row[0]: usd(row[1]) for row in payees if usd(row[1])}, ledger)
        self.assertEqual({row[0]: usd(row[2]) for row in payees if usd(row[2])}, platform)
        self.assertEqual({row[3] for row in payees if usd(row[1]) and usd(row[2])}, {f'Likely the same person \u2014 {sign}; asked, Marcus confirms it. No form hangs on it: only what was paid directly counts' for sign in ('email match', 'same name')})  # no tax number says so
        people = {name: paid for name, paid in ledger.items() if name != 'FedEx'}
        due = {name: paid for name, paid in people.items() if paid >= 600}
        rows = table(example.partition('\n### 1099-NEC candidates\n')[2], '| Payee | Due? | Total to report | Kind |')
        self.assertEqual({(row[0], row[3]): usd(row[2]) for row in rows}, {(name, 'Services'): paid for name, paid in due.items()})
        self.assertEqual((len({row[0] for row in payees}), len({row[0] for row in rows})), (len(payees), len(rows)))  # nobody stands twice
        # a form that an exemption can still take away is a candidate, and not required
        maybe = {row[0]: 'corp' in row[6] for row in rows}
        self.assertEqual({row[0]: row[1] for row in rows}, {name: 'Candidate' if maybe[name] else 'Required' for name in maybe})
        for said, exempt in (('the limit for 2024 payments): 2 (Jenna Torres, Bob Nguyen)', False), ('Corporation exemption review needed: 2 (Apex, Spark)', True)):
            count, names = re.search(r'(\d) \((.+)\)$', said).groups()
            self.assertIn(said, example)
            self.assertEqual([int(count), [name[:4] for name in names.split(', ')]], [len(names.split(', ')), [name[:4] for name in maybe if maybe[name] == exempt]])
        self.assertIn(f'\n- Contractors paid: {len(people.keys() | platform.keys())}\n', example)
        self.assertIn(f'\n- Near the limit: {len([name for name, paid in people.items() if 400 <= paid < 600])}\n', example)
        # only a payee who needs a form is asked for a W-9
        self.assertIn('- Northwind Design: nothing paid directly → no 1099-NEC, so no W-9 needed\n', example)
        missing = {row[0]: due[row[0]] for row in rows if 'No tax number' in row[5]}
        self.assertEqual({name: usd(paid) for name, paid in re.findall(r'(?m)^\d\. \*\*(.+?)\*\* \u2014 paid (USD [\d,]+)\. No tax number on file\.$', example)}, missing)
        self.assertIn(f'\n- No tax number on file: {len(missing)} \u2014 action required before January 31\n', example)
        # what the platform settled stands apart, by payee, and in no total
        apart = example.partition('\n### Card and app payments\n')[2].partition('\n### ')[0]
        self.assertEqual({name: usd(paid) for name, paid in re.findall(r'(?:^|\u00b7 )([A-Z][\w ()]+?) (USD [\d,]+)(?= \u00b7|\.$)', apart, re.M)}, platform)
        # and the question on the four kinds names no payee
        anyone = '|'.join({word for name in (*ledger, *platform, *behind) for word in re.findall(r'\w{3,}', name.partition(' (')[0])})
        self.assertNotRegex(re.sub('Form W-2G', '', example.partition('\n- [ ] Ask Marcus about ')[2].partition('\n- [ ] ')[0]), rf'(?i)\A\s*\Z|\d|\b(?:{anyone})\b')

    def test_a_tax_number_is_no_proof_of_the_form(self):
        """A ledger holds the number and not the form it came on, so no number is no proof that the form is missing. And without a number a return is not held up: the IRS has the box left blank then (Publication 1099, part J). But it wants tax held back from what is paid to a payee who gave none and has to be reported (box 4 of either form), and nobody was told."""
        self.assertEqual(re.findall(r'(?m)^(?:For each flagged payee, .+|- \W+(?:Tax number|No tax number) .+)$', self.part('SKILL.md', '### 4. Check W-9 status')), [
            'For each flagged payee, note whether the ledger holds a tax number. It does not say that the W-9 itself came in, so the packet asks for that. Mark as:',
            "- \u2705 Tax number on file (EIN/SSN recorded in the ledger's vendor or contact record)", '- \u26a0\ufe0f No tax number on file \u2014 ask for a W-9 before filing. A form that is due is filed on time also without it, with the box for the number left blank where the payee gave none. What is paid to a payee who has given none is subject to backup withholding (box 4), so far as it has to be reported, and from the year\'s first payment where a form was due for the year before: say so, for the accountant to settle'])
        self.assertIn('collect missing W-9s, confirm that a W-9 came in for each tax number on file, confirm unknowns, review near-threshold payees, verify the exemptions and any sales tax or repaid travel expenses in the totals, confirm card and app payments left out', ' '.join(self.read('reference/output-formats.md').split()))
        example = self.read('reference/examples/year-end-1099.md')
        # and the number itself goes nowhere: each search notes that there is one, and two are only compared
        queries = self.read('reference/connector-queries.md'); self.assertEqual([line for line in queries.splitlines() if re.search(r'\bEIN ?/ ?SSN\b(?! status)|\bcapture\b.*\bnumber\b', line)], [])
        self.assertIn('\n- Whether an EIN or SSN is on file (from vendor profile \u2014 the W-9 signal). Not the number itself: where two records look like one payee, note only whether theirs are the same\n', queries)
        on_file = [row[0] for row in table(example.partition('\n### 1099-NEC candidates\n')[2], '| Payee | Due? |') if 'EIN on file' in row[5]]
        self.assertIn(f"\n- [ ] Confirm that a W-9 came in from {', '.join(on_file[:-1])} and {on_file[-1]}\n", example)
        for path in sorted(self.TAX.rglob('*.md')):
            self.assertNotRegex(path.read_text(), r'W-9 (?:not )?on\s+file|must (?:collect|provide)|block\s+filing|before you can file', path.name)
        for text, who in ((example, 'Ask these payees for a W-9 before you file.'), (' '.join(self.read('reference/output-formats.md').split()), 'Numbered list of the flagged payees with no tax number on file (step 4 of `SKILL.md`), landlords and others as well as contractors, to ask for a W-9 before filing, ')):
            self.assertEqual([words for words in (who, 'is filed on time also without it, with the box for the number left blank where the payee gave none', 'hat is paid to a payee who has given none is subject to backup withholding (box 4), so far as it has to be reported, and from the year\'s first payment where a form was due for the year before') if words not in text], [])

    def test_the_bundled_texts_own_lines_stand(self):
        """Who sees a private payment is not ours to change: the search leaves them out, and the owner is asked for those that were for the business. Without a connection the year-end path asks each ledger for its payments by payee: a P&L can leave the payees out, and Xero's 1099 report every contractor not set up for it."""
        pull = self.part('reference/connector-queries.md', '## Payment platforms')
        self.assertEqual([part for part in pull.split('\n\n') if re.search(r'(?i)personal|private', part)], ['**Exclude:** personal payments ("Friends & Family"), refunds, disputes, transfers\nto own accounts. Ask the owner which personal payments were for the business: those count (step 3 of `SKILL.md`).'])
        self.assertIn('payments sent, and ask the owner which personal transfers paid for the business. ', self.part('SKILL.md', '### 1. Pull contractor payments'))
        self.assertEqual(len(re.findall(r'(?m)^\d\. ', upload := self.read('reference/connector-queries.md').partition('## Desktop / CSV fallback')[2])), 1)
        self.assertRegex(upload, r"For the year-end path ask for the year's payments by payee instead, .*: QuickBooks' Transaction List by Vendor \(.*\), Xero's Cash payments by vendor report, with every account they pay from, Zoho Books' Payments Made report by vendor and its list of expenses, for what was paid without a bill, or the like from another ledger, and the payments that name no payee where that leaves them out\. ")
        # Zoho Books was asked for what is still owed as the other choice, and NetSuite for the payments on bills alone
        for words in ('ask for the **Payments Made** or a like export from Reports that lists each payment by vendor (**Vendor Balances** lists what is still owed, so a vendor paid in full can be missing) for the payee list when the business uses bills.',
                      'vendor payments of every type (bill payments, prepayments, checks, card charges), by payee and also where none is named, via `ns_runCustomSuiteQL` for the year-end path.'): self.assertIn(words, ' '.join(self.read('reference/connector-queries.md').split()))
        self.assertRegex(self.part('reference/connector-queries.md', '### ' + re.search(r'steps 2 and 3 of "(.+?)"', upload)[1]), r'(?s)\n2\. .*\*\*Transaction List by Vendor\*\* report \(QuickBooks .*\n3\. .*Map columns: payee name')

    def test_the_lines_cut_with_two_names_are_whole_again(self):
        for rel, words in (('SKILL.md', '**Payment platforms:** Pull all "Goods & Services" payments sent, '),
                           ('SKILL.md', '**Payouts through a payment processor:** Pull all transfers/payouts made to external parties.'),
                           ('reference/connector-queries.md', '\n## Payment platforms \u2014 Year-end mode\n'),
                           ('reference/connector-queries.md', '\n## Payouts through a payment processor \u2014 Year-end mode\n'),
                           ('reference/connector-queries.md', '- **No contractor or payee detail.** MYOB has no role in 1099 prep.'),
                           ('reference/output-formats.md', '\n6. **Card and app payments** \u2014 '),
                           ('reference/gotchas.md', '\n## 1099-K overlap\n'),
                           ('reference/examples/year-end-1099.md', '\n### Card and app payments\n')):
            self.assertIn(words, self.read(rel), rel)
        for path in sorted(self.TAX.rglob('*.md')):
            self.assertNotRegex(path.read_text(), r'\n\n\n|\n\n[a-z][a-z ]+ (threshold|payments|skill needs)', path.name)


if __name__ == '__main__':
    unittest.main()
