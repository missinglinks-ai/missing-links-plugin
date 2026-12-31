#!/usr/bin/env python3
"""Every line that runs the report checker handles its four exit codes, and no card writes into a reports folder.

  python3 plugins/missing-links/tests/test_report_callers.py
Exit 3 is NEEDS A LOOK: the word checks found nothing, but something could not be
checked, so the words leave the chat only after the person says yes to them. A caller
that treats 3 as 0 would send words nobody looked at. Each caller also says what happens
when the check cannot be run, and each file a card names with its folder (references/...,
scripts/...) is in the plugin. The Directory edition is
chat-only: it runs no checker, carries no card and names no reports folder.
A report goes to Missing Links support by one delivery rule, stated in the three card
files. The "Missing Links · reports" folder of earlier versions is retired: no card
writes into its lanes or reads receipts from them, no card offers answers on a Receipt
card, and declared.json retires the folder with a note that keeps the person's files.
Each planted defect turns the matching check red.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TREES = (ROOT / "plugins/missing-links/skills",)
DIRECTORY = ROOT / "directory/missing-links"
GENERATED_CHECKER = "missing-links/references/check-report.md"
INSTALLED_CARDS = ("missing-links/references/report.md", "missing-links/references/boot-pack-r5.md")
START_HERE = "missing-links-pages/assets/design-system/assets/StartHere/boot-pack.md"
CARDS = INSTALLED_CARDS + (START_HERE,)
R5 = "missing-links/references/boot-pack-r5.md"
RECONCILE_DECLARED = "missing-links-reconcile/references/declared.json"

CALLER = re.compile(r"check_report|check-report|\bchecker\b|report[- ]word check|\bexits? (?:code )?[0-3]\b",
                    re.IGNORECASE)
PHRASES = (
    "exit 0: go on",
    "exit 1: ask for the words again in general terms",
    "exit 2: stop and report the fault",
    "exit 3: show the person the exact words and go on only after they say yes to that text",
)
THREE_AS_ZERO = re.compile(r"exit 3[:,]?\s*(?:then\s+)?(?:write|send|go on)\b|exits? (?:0 or 3|3 or 0)\b|"
                           r"exit 3[^.;]*\bpass", re.IGNORECASE)
ZERO_AS_WRITE = re.compile(r"exit 0: (?:write|send)\b", re.IGNORECASE)
WHOLE_RUN = (
    "--own",
    "standard input",
    "--no-record",
    "the chat says the check is missing",
)
# a name goes from one blank to the next, so what touches it belongs to it, such as ../ or C: before the folder. A blank within backticks, quote marks or < >, or behind a backslash, ends no name. The first group is a command that stands in no quote marks: from python3 to the end of its line, or to a link. The third is what a link points to
QUOTED = r"""`[^`]*`|(?<!\w)"[^"\n]*"|(?<!\w)'[^'\n]*'(?!\w)|<[^<>\n]*>"""; WITHIN, GAP = r"(?:(?!\\?\n[ \t]*\n)(?:\\[\s\S]|[^%s\\]))*", r"[ \t]*(?:\n[ \t]*)?"; TITLE = rf"""(?:(?=\s){GAP}(?:"{WITHIN % '"'}"|'{WITHIN % "'"}'|\({WITHIN % '()'}\)))?"""; NAME, WORD = re.compile(rf"[\[(|*]*python3 ((?:(?!(?:(?<![^\s(|*])\[[^\[\]\n]*)?\]\().)*)|({QUOTED})|\]\({GAP}((?:<[^<>\n]*>|(?![`\"'<])(?:[^()\s]|\([^()\s]*\))+)(?={TITLE}{GAP}\))|(?![\s`\"'<])(?:[^()\n]|\([^()\n]*\))+?(?={GAP}\))){TITLE}{GAP}\)|((?:\\ |(?!\]\(|{QUOTED})[^ \t\n])+)"), re.compile(rf"(?:{QUOTED}|\\ |[^ \t\n])+")
# The lanes of the retired reports folder, and the words of its Receipt-card answers. No card names them.
LANES = ("to-missing-links", "from-missing-links")
RECEIPT_WORDS = ("receipt card", "\"it works\"", "\"still broken\"", "\"send this answer\"", ".receipt.json",
                 ".built.json", ".follow-up.md", "offered once at setup")
# Words of the old rule, which left delivery to the person or wrote into the folder.
DROPPED_RULES = (
    "leave delivery to the person",
    "delivered by the person",
    "the only file the chat writes",
    "the person saves it into",
    "for them to save into",
    "to save or send",
    "a write to the person's \"missing links · reports\" folder",
    "a yes to a folder write",
)
# Said once in every card: the folder of earlier versions is no longer used and its files stay the person's.
OLD_FOLDER = ("a \"missing links · reports\" folder made by an earlier version is no longer used: nothing is written into "
              "it, and the files in it stay the person's. whoever it, a lane in it or a single file in it was shared with, "
              "such as the person who passed the plugin on, may still read what is there until each of those shares stops; "
              "the reconcile skill offers to stop each one, on its own yes.")
# The only other sentence that may name a reports folder: that none is needed.
NO_FOLDER_NEEDED = "no reports folder, permissions change or receipt polling is needed to report something."
# Once those two are taken out, no words may point the chat at a folder for reports.
FOLDER_WORDS = ("reports folder", "missing links · reports", "shared folder", "the old folder", "into the folder",
                "the folder for reports", "in the folder for", "to the folder", "reports/", "send_report", "my_space")
RETIRED_NAME = "Missing Links · reports folder"
RETIRED_STEP = "Missing Links morning check, receipts step"


def normal(line):
    """A line with backticks dropped, white space collapsed and lower-cased."""
    return " ".join(line.replace("`", "").split()).lower()


def prose_lines(path):
    """Each line outside ``` fences, normalised, with its line number."""
    return text_lines(path.read_text(encoding="utf-8"))


def text_lines(text):
    """Each line of a text outside ``` fences, normalised, with its line number."""
    fenced = False
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            yield number, normal(line)


def caller_lines(tree):
    """Each prose line of a tree's Markdown that runs or names the checker, with where it is."""
    for path in sorted(tree.rglob("*.md")):
        rel = path.relative_to(tree).as_posix()
        if rel == GENERATED_CHECKER:
            continue
        for number, line in prose_lines(path):
            if CALLER.search(line):
                yield f"{tree.relative_to(ROOT).as_posix()}/{rel}:{number}", line


def pointers(text):
    """The files that a text names with their folder. A command starts with python3, and each of its words is a name as it stands, with a full stop or a # that touches it. The lines of a block of code or of a quote (>) are read as any others, and so are the two parts of [a][b]. What a Markdown link points to is one, without < > around it or a ./ before it, and where it is defined too ([a]: scripts/b.py), also over the end of a line. Its title is not read. An escape in it (with %, & or \\) is not undone, so it is told. Elsewhere what stands between quote marks is one, blanks and all, whatever touches it, and without them brackets, a | and a * around a name are none of it, nor the other marks of the sentence behind a .md file (a script in plain words is told with those). Whatever else stands around a name, such as _, ~ or a tag, is told with it. What follows the # of a .md file outside a command, or of any file in a link, is a heading in it, but not where it has a / or a \\: then it can hold another name."""
    names = [[re.sub(r"(?s)([`\"'])(.*)\1|<(.*)>", r"\2\3", word) for word in WORD.findall(line or quoted[9:-1])] if line or quoted[1:].startswith("python3 ") else [re.sub(r"^(?:\./)+|#[^/\\]*$", "", re.sub(r"^<(.*)>$", r"\1", link)) or re.sub(r"(?is)(\.md)#[^/\\]*$", r"\1", quoted[1:-1] or re.sub(r"(?i)(\.md)[.,;:!?]+$", r"\1", re.sub(r"^[\[(|*]*((?:[^][()]|\([^()]*\))*?)(?:[\])|*][\])|*.,;:!?]*)?$", r"\1", bare)))] for line, quoted, link, bare in NAME.findall(re.sub(rf"(?m)^([ \t\d>*+.)-]*\[{WITHIN % ']['}\]):{GAP}((?:<[^<>\n]*>|[^\s<]\S*){TITLE})[ \t]*$", r"\1(\2)", re.sub(r"(?m)^([ \t\d>*+.)-]*)`{3,}(?=[^`\n]*$)|(?<=\])(?=\[)", r"\1 ", re.sub(r"(?m)^[ \t]*(?:>[ \t]*)+", "", text))))]
    return [name for some in names for name in some if re.search(r"(?i:references|scripts)[/\\]", name)]


def caller_defects(line):
    """Why a line that runs the checker mishandles an exit code, or is not runnable in either edition."""
    defects = [f"lacks {phrase!r}" for phrase in PHRASES + WHOLE_RUN if phrase not in line]
    if THREE_AS_ZERO.search(line):
        defects.append("treats exit 3 as exit 0")
    if ZERO_AS_WRITE.search(line):
        defects.append("writes or sends on exit 0 without going on through the rule")
    return defects


def folder_defects(text):
    """Each lane, Receipt-card word or old rule a card still carries, and the old-folder line if it lacks it."""
    text = normal(text)
    defects = [f"names the lane {lane}" for lane in LANES if lane in text]
    defects += [f"carries the Receipt-card words {words}" for words in RECEIPT_WORDS if words in text]
    defects += [f"carries the old rule {words!r}" for words in DROPPED_RULES if words in text]
    if text.count(OLD_FOLDER) != 1:
        defects.append(f"says the folder of earlier versions is no longer used {text.count(OLD_FOLDER)} times, not once")
    rest = text.replace(OLD_FOLDER, "").replace(NO_FOLDER_NEEDED, "")
    defects += [f"still points at a folder: {words}" for words in FOLDER_WORDS if words in rest]
    return defects


class CheckerCallers(unittest.TestCase):
    def test_every_card_runs_the_checker(self):
        for tree in TREES:
            lines = list(caller_lines(tree))
            for rel in CARDS:
                card = f"{tree.relative_to(ROOT).as_posix()}/{rel}"
                with self.subTest(file=card):
                    self.assertTrue(any(where.startswith(f"{card}:") for where, _ in lines),
                                    f"no line in {card} runs the checker")

    def test_every_caller_handles_four_exits_in_either_edition(self):
        for tree in TREES:
            for where, line in caller_lines(tree):
                with self.subTest(line=where):
                    self.assertEqual(caller_defects(line), [])


    def test_every_file_a_card_points_to_is_in_the_plugin(self):
        """A card that names a file nobody ships sends Claude looking for it just when a person reports a fault. Only a name with its folder is looked up: most bare ones are the person's own files."""
        self.assertEqual(pointers("Run `../scripts/bayes.py`, `scripts/bayes.py backup` or `python3 scripts/bayes.py --own \"my scripts/a.txt\"`, then read (references/a.md), or [this](scripts/a.md#b). `python3 C:scripts/bayes.py`, `scripts/a.md#b c`, `python3 scripts/bayes.py#b scripts/a.md#c`, `python3 scripts/bayes.py. (scripts/a.md)`, {dir}scripts/bayes.py; and\nrun python3 scripts/check_report.py.\nOr (python3 C:\"scripts/bayes.py\" my\\ scripts/a.txt, `scripts/a.md`.\nSee scripts/bayes.py#b, or references\\report.md; `scripts/a.md#b`,`scripts/c.md`, `scripts/bayes.py`'s, my\\ scripts/a.md#b,scripts/c.md or \"scripts/a.md#b\\references\\report.md\".\n[Run the checker](scripts/check_report.py), ([scripts/bayes.py](./scripts/bayes.py#b)), [python3 scripts/bayes.py](scripts/a.md b) or python3 [scripts/bayes.py](../scripts/bayes.py \"c\"), see **scripts/bayes.py**, (scripts/bayes.py(1)) [Run](<./scripts/check_report.py#usage>), [a](<../my scripts/a.md> 'c'), [a](././scripts/bayes.py 'b'), [a](./scripts/a.txt#b\n(c d)), [a](scripts/bayes.py#b/c), [a](scripts/a.md>), [a](scripts/a%2Emd) or python3 scripts/bayes.py[a](b).\n[b]: ./scripts/bayes.py#c \"d\"\n> [c]:\n  <./scripts/a.txt#b>\n[d]: scripts/c.md, then [e]: ./scripts/a.md\n```scripts/c.md\npython3 scripts/bayes.py references/a.md\n ```\n- ```\n  scripts/a.txt\n  ```\n1. [run]: ./scripts/check_report.py#usage\n[scripts/bayes.py][b]\n```scripts/a.md``` or `scripts/c.md`\n> [check]:\n>   ./scripts/check_report.py#usage\n>\n> \"scripts/c.md\"\n\n- > [run\n  >it]: ./scripts/bayes.py#a\n  > 'see scripts/a.md\n  > or b'\n\n> - > [Run](\n>   >./scripts/a.txt#b \"c \\\"d\\\"\\\n>   > scripts/a.md\")\n\n[a](./scripts/a.txt#b and \"scripts/c.md\")\n\n[b]: scripts/a.md \"c\n\nscripts/c.md\""),
                         ["../scripts/bayes.py", "scripts/bayes.py backup", "scripts/bayes.py", "my scripts/a.txt", "references/a.md", "scripts/a.md", "C:scripts/bayes.py", "scripts/a.md", "scripts/bayes.py#b", "scripts/a.md#c", "scripts/bayes.py.", "(scripts/a.md)", "{dir}scripts/bayes.py;", "scripts/check_report.py.", "C:scripts/bayes.py", "my\\ scripts/a.txt,", "scripts/a.md.", "scripts/bayes.py#b,", "references\\report.md", "scripts/a.md", "scripts/c.md", "scripts/bayes.py", "my\\ scripts/a.md#b,scripts/c.md", "scripts/a.md#b\\references\\report.md", "scripts/check_report.py", "scripts/bayes.py", "scripts/bayes.py", "scripts/bayes.py", "scripts/a.md b", "scripts/bayes.py", "../scripts/bayes.py", "scripts/bayes.py", "scripts/bayes.py(1)", "scripts/check_report.py", "../my scripts/a.md", "scripts/bayes.py", "scripts/a.txt", "scripts/bayes.py#b/c", "scripts/a.md>", "scripts/a%2Emd", "scripts/bayes.py[a", "scripts/bayes.py", "scripts/a.txt", "scripts/c.md", "./scripts/a.md", "scripts/c.md", "scripts/bayes.py", "references/a.md", "scripts/a.txt", "scripts/check_report.py", "scripts/bayes.py", "scripts/a.md", "scripts/c.md", "scripts/check_report.py", "scripts/c.md", "scripts/bayes.py", "scripts/a.txt", "scripts/a.txt#b and \"scripts/c.md\"", "scripts/a.md", "scripts/c.md\""])
        for tree in TREES:
            for rel in CARDS:
                card, named = f"{tree.relative_to(ROOT).as_posix()}/{rel}", set(pointers((tree / rel).read_text(encoding="utf-8")))
                self.assertTrue(named, f"{card} points to no file")
                for name in sorted(named):
                    with self.subTest(file=card, names=name):
                        self.assertIn(name, {f.relative_to(tree / "missing-links").as_posix() for f in (tree / "missing-links").rglob("*") if f.is_file()})  # one of its own files, so not one of this computer, nor one above it


class OneRoute(unittest.TestCase):
    def test_no_card_writes_into_a_reports_folder(self):
        for tree in TREES:
            for rel in CARDS:
                with self.subTest(file=f"{tree.relative_to(ROOT).as_posix()}/{rel}"):
                    self.assertEqual(folder_defects((tree / rel).read_text(encoding="utf-8")), [])

    def test_morning_check_reads_no_receipts(self):
        for tree in TREES:
            for rel in (R5, START_HERE):
                with self.subTest(file=f"{tree.relative_to(ROOT).as_posix()}/{rel}"):
                    text = normal((tree / rel).read_text(encoding="utf-8"))
                    start, end = text.find("12. checks on a schedule"), text.find("13. reports and requests")
                    self.assertTrue(0 <= start < end, "no section 12 before section 13")
                    schedules = text[start:end]
                    self.assertIn("morning-check", schedules)
                    for lane in LANES:
                        self.assertNotIn(lane, schedules)
                    self.assertNotIn("receipt", schedules)
            with self.subTest(file=f"{tree.relative_to(ROOT).as_posix()}/{R5}"):
                self.assertIn("reports they send to support are read", normal((tree / R5).read_text(encoding="utf-8")))

    def test_the_old_folder_is_retired_and_its_files_kept(self):
        for tree in TREES:
            with self.subTest(file=f"{tree.relative_to(ROOT).as_posix()}/{RECONCILE_DECLARED}"):
                declared = json.loads((tree / RECONCILE_DECLARED).read_text(encoding="utf-8"))
                items = [item for item in declared["retired"] if item["name"] == RETIRED_NAME]
                self.assertEqual(len(items), 1)
                item = items[0]
                for key in ("was", "why", "since", "probe", "note"):
                    self.assertTrue(item.get(key), key)
                self.assertIn("Never delete the files in it", item["note"])
                self.assertIn("each on its own yes", item["note"])
                self.assertIn("a single file in it", item["note"])
                self.assertIn("Claude never decides that nobody else can read them", item["note"])
                self.assertIn("reports_retired: true", item["note"])
                self.assertIn("never search the person's storage by name", item["probe"])
                for state in ("STILL THERE when manifest.json has a `reports` value",
                              "GONE only when manifest.json has `reports_retired` set to true", "Otherwise UNKNOWN"):
                    self.assertIn(state, item["probe"])
                # A record's version never stands for an answer: a fresh setup after a reinstall can sit beside an old folder.
                self.assertIsNone(re.search(r"\bor later\b|\b0\.\d+\.\d+\b", item["probe"]))
                self.assertNotIn("connector", item["why"].split("(")[1].split(")")[0])
                self.assertEqual(item["since"], "0.3.11")
                steps = [step for step in declared["retired"] if step["name"] == RETIRED_STEP]
                self.assertEqual(len(steps), 1)
                self.assertIn("UNKNOWN", steps[0]["probe"])
                self.assertIn("\"morning-check\"", steps[0]["probe"])  # the name the pack gives the task
                self.assertIn("keep everything else the person put in that task", steps[0]["note"])
                self.assertNotIn("reports folder is offered", declared["retired_note"])

    def test_no_answer_naming_step_is_shipped(self):
        """The step that named answers on a Receipt card went with the reports folder: no file of it ships, and no
        shipped skill file names it (declared.json keeps its dated history)."""
        for tree in TREES:
            for rel in ("missing-links/references/answer-name.md", "missing-links/scripts/answer_name.py"):
                with self.subTest(file=rel):
                    self.assertFalse((tree / rel).exists())
            for path in sorted(tree.rglob("*")):
                if path.is_file() and path.suffix in (".md", ".json", ".py") and path.name != "declared.json":
                    with self.subTest(file=path.relative_to(ROOT).as_posix()):
                        self.assertNotIn("answer_name", path.read_text(encoding="utf-8"))
                        self.assertNotIn("answer-name", path.read_text(encoding="utf-8"))

    def test_each_planted_case_goes_red(self):
        good = (TREES[0] / INSTALLED_CARDS[0]).read_text(encoding="utf-8")
        good_caller = next(line for _, line in text_lines(good) if CALLER.search(line))
        planted_cards = {
            "a write into a lane": good + "\nThe chat writes the report into `to-missing-links`.\n",
            "receipts read back": good + "\nRead `from-missing-links` and show any new receipt.\n",
            "a Receipt-card answer": good + '\nOn the tap of "It works", the answer is written.\n',
            "the old folder route": good + '\nElse a write to the person\'s "Missing Links · reports" folder.\n',
            "the old-folder line deleted": good.replace(
                'A "Missing Links · reports" folder made by an earlier version is no longer used', "A folder"),
            "the old line kept, a folder write added in other words": good + "\nAlso save the report into the reports folder.\n",
            "the forwarder's access left out": good.replace("may still read what is there until each of those shares stops",
                                                            "can no longer read it"),
            "the notice said twice": good + "\n" + good[good.index('A "Missing Links · reports" folder'):good.index("each one, on its own yes.") + len("each one, on its own yes.")] + "\n",
            "a folder for reports in other words": good + "\nKeep a copy in the folder for reports.\n",
            "a reports/ path": good + "\nSave a copy under `reports/`.\n",
            "the connector route back": good + "\nFirst try the connector's send_report.\n",
        }
        self.assertEqual(folder_defects(good), [])
        for name, text in planted_cards.items():
            with self.subTest(case=name):
                self.assertNotEqual(text, good)
                self.assertNotEqual(folder_defects(text), [])
        planted_callers = {
            "exit 3 treated as 0, every phrase kept": good_caller + " exit 3: go on.",
            "exit 0 sends, every phrase kept": good_caller + " exit 0: send.",
            "3 and 0 joined, every phrase kept": good_caller + " exits 0 or 3 go on.",
            "nothing said when the check cannot run": good_caller.replace(WHOLE_RUN[3], ""),
        }
        self.assertEqual(caller_defects(good_caller), [])
        for name, line in planted_callers.items():
            with self.subTest(case=name):
                self.assertNotEqual(line, good_caller)
                self.assertNotEqual(caller_defects(line), [])


class DirectoryEdition(unittest.TestCase):
    def test_the_directory_edition_runs_no_checker_and_carries_no_card(self):
        skills = DIRECTORY / "skills"
        for rel in (GENERATED_CHECKER, RECONCILE_DECLARED) + CARDS:
            with self.subTest(file=rel):
                self.assertFalse((skills / rel).exists())
        for path in sorted(DIRECTORY.rglob("*")):
            if path.is_file() and path.suffix in (".md", ".json"):
                rel = path.relative_to(ROOT).as_posix()
                lines = path.read_text(encoding="utf-8").splitlines()
                for number, line in enumerate(map(normal, lines), 1):
                    with self.subTest(line=f"{rel}:{number}"):
                        self.assertIsNone(CALLER.search(line))
                        for lane in LANES:
                            self.assertNotIn(lane, line)
                        self.assertNotIn("reports folder", line)


if __name__ == "__main__":
    unittest.main()
