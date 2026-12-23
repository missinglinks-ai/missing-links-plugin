#!/usr/bin/env python3
"""Every line that runs the report checker handles its four exit codes, in the full edition.

  python3 plugins/missing-links/tests/test_report_callers.py
Exit 3 is NEEDS A LOOK: the word checks found nothing, but something could not be
checked, so the words are written only after the person says yes to them. A caller
that treats 3 as 0 would write words nobody looked at. Each caller also says how to run
the checker from its reference when the script is not present. The Directory edition is
chat-only: it runs no checker, carries no card and names no reports folder.
Every card file says one delivery rule: with the reports folder the chat writes the
four kinds of file into to-missing-links, each after the person's yes and its own reader
check of to-missing-links and the folder that holds it; without it the person sends the
approved words, and no card offers a second way to send a written report. The reports
folder has one reader, is offered at setup and so is not retired.
An answer on a Receipt card is written only on the tap of its own button, the "It works" answer
on the tap of "It works" and the "Still broken" answer on the tap of "Send this answer", said in
the write sentence itself with the card having shown those exact words; no tap, press, click,
choice or selection of "Still broken" writes anything, read over the whole sentence; and before
each answer is written the chat lists to-missing-links again and compares the answers for the
report with those the card was built from: unchanged, it writes; only answers of the tapped
verdict arrived, it writes nothing and says the answer is recorded; anything else, the card comes
back for a fresh tap. The three card files say this flow in the same words, and each of six
planted defects turns the matching check red.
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
THREE_AS_ZERO = re.compile(r"exit 3[:,]?\s*(?:then\s+)?(?:write|go on)\b|exits? (?:0 or 3|3 or 0)\b|"
                           r"exit 3[^.;]*\bpass", re.IGNORECASE)
ZERO_AS_WRITE = re.compile(r"exit 0: write\b", re.IGNORECASE)
EITHER_EDITION = (
    "--own",
    "standard input",
    "--no-record",
    "if the script is not present, save the code block in references/check-report.md as check_report.py "
    "and run it the same way.",
    "the chat says the check is missing",
)
AUTHOR_READER = re.compile(r"shared with (?:the plugin's )?author\b")
DROPPED_RULES = (
    "leave delivery to the person",
    "delivered by the person",
    "the only file the chat writes",
    "the person saves it into",
    "for them to save into",
    "to save or send",
)
# A write sentence names to-missing-links, or says the chat writes, files or saves, or something is written,
# filed or saved, a report, a follow-up, a requirement or an answer, or, about an answer or a verdict, that it
# writes it, sends it, puts it or stores it; the later kinds must name the folder too, and the tests say so.
# The whole sentence up to its full stop is one unit: no check splits it at a colon or a semicolon.
WRITTEN_THING = r"(?:report|follow-up|requirement|answer)s?\b"
CHAT_WRITE = re.compile(r"\b(?:write|writes|written|writing|filed|files|saved)\b.*\bin(?:to)? to-missing-links\b|"
                        r"\bto-missing-links\b.*\b(?:write|writes|written|filed|files|saved)\b|requirement-yyyymmdd|"
                        r"\b(?:the|each) (?:[\w\"'’-]+ )?" + WRITTEN_THING +
                        r".*?(?<!nothing )\bis (?:written|filed|saved)\b|"
                        r"(?<!never )\b(?:writes|files|saves) (?:(?:the|a|an|each|its|their) )?(?:[\w\"'’-]+ )?" +
                        WRITTEN_THING)
FOLDER = "to-missing-links"
READER_CHECK = ("before writing, the chat checks that to-missing-links itself and the reports folder that holds it "
                "are still shared only with missing links support (missinglinks.ai/support); if anyone else can "
                "read either, or the check cannot be made, it stops, shows the person who can read them, and "
                "writes nothing.")
# The yes of a report, a follow-up or a requirement, in the write sentence itself.
FRESH_YES = re.compile(r"\bfresh yes\b")
# A write sentence that writes the person's answer on a Receipt card.
ANSWER_WRITE = re.compile(r"\banswers?\b|\bverdict\b|\.accepted-|\.still-failing-|"
                          r"\"(?:it works|still broken|send this answer)\"")
ANSWER_VERB = re.compile(r"\b(?:writes|sends|send|puts) it\b|\bstores\b")
# The yes of an answer, both in the write sentence itself: the tap of its own button, after the card showed the words.
# Each button's tap names its own answer after it, and no other: the "It works" answer for "It works", the
# "Still broken" answer for "Send this answer".
BUTTONS = ((re.compile(r"\btap of \"it works\""), re.compile(r"\.accepted-|\"it works\" answer")),
           (re.compile(r"\btap of \"send this answer\""), re.compile(r"\.still-failing-|\"still broken\" answer")))
SHOWN_FIRST = "after the card has shown those exact words"
# Within the next two sentences after each answer write: the chat looks at to-missing-links again on the tap and
# compares what it finds with what the card was built from.
SAME_VERDICT = ("if every answer the card was not built from has the same verdict as the tap and that is now the "
                "verdict that counts, it writes nothing, tells the person the answer is already recorded, and asks for "
                "no further tap; ")
ANYTHING_ELSE = ("if anything else changed (any answer file for this report that the card was not built from, whatever "
                 "its timestamp, or the file name shown is taken), it writes nothing, shows the card again built from "
                 "what is there now, and waits for a fresh tap.")
FRESH_LOOK = ("on an answer's tap, before writing, the chat lists to-missing-links again and compares the answers for "
              "this report with the ones the card was built from: if nothing changed and the file name shown is free, "
              "it writes; " + SAME_VERDICT + ANYTHING_ELSE)
# The two-tap flow and what the card shows before any tap, in the same words in every card.
ANSWER_YES = ("for an answer, the yes is the person's tap of \"it works\" for the \"it works\" answer or their tap of "
              "\"send this answer\" for the \"still broken\" answer, after the card has shown those exact words")
IT_WORKS_SHOWN = ("every time and before any tap, the card shows the \"it works\" answer in full, its file name and "
                  "its full text, and its one reader")
TWO_TAPS = ("the first tap of \"still broken\" writes nothing and only asks the person what happened; once their "
            "words have passed the word check, the card shows the \"still broken\" answer in full, its file name and "
            "its full text, and its one reader, and waits for the person's tap of \"send this answer\".")
OLD_CARD_WORDS = ("the exact answer each button would send", "on their tap of that button",
                  "for an answer, the tap is the yes", "the answer is filed on the person's tap",
                  "newer than those the card was built from", "tap of \"it works\" or \"send this answer\"")
# A sentence that pairs a tap, press, click, choice or selection of "Still broken" with a write, once the words that
# say nothing is written and the button names themselves are taken out.
STILL_BROKEN_TAP = re.compile(r"\b(?:tap(?:s|ped|ping)?|press(?:es|ed|ing)?|click(?:s|ed|ing)?|choos(?:e|es|ing)|chose|"
                              r"select(?:s|ed|ing)?)\b(?:\s+[a-z'’]+){0,3}\s+\"still broken\"|"
                              r"\"still broken\" (?:tap|button)\b")
WRITE_WORD = re.compile(r"\b(?:write|writes|written|writing|filed|files|saved|saves|send|sends|sent|puts it|stores?|"
                        r"stored)\b")
NOTHING_WRITTEN = re.compile(r"\bwrites nothing\b|\bnothing is (?:ever )?(?:written|filed|saved|sent)\b|\bsends nothing\b|"
                             r"\"(?:it works|still broken|send this answer)\"")
EARLIER_FOLDER = ("a folder made by an earlier version may still be shared with whoever passed the page or plugin on: "
                  "the chat then offers to stop that sharing, which is the person's step, and until only missing "
                  "links support can read the folder the chat hands the approved words to the person and writes "
                  "nothing into it.")
SECOND_DELIVERY = ("so they can send it themselves if they wish", "also show the person each report as text")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+|(?<=[.!?][\"”])\s+")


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


def prose_sentences(path):
    """Each sentence of the prose lines, in order, with the number of its line."""
    return text_sentences(path.read_text(encoding="utf-8"))


def text_sentences(text):
    """Each sentence of a text's prose lines, in order, with the number of its line."""
    return [(number, sentence) for number, line in text_lines(text)
            for sentence in SENTENCE_END.split(line) if sentence]


def writes(sentence):
    """Whether a sentence writes a file into to-missing-links."""
    return bool(CHAT_WRITE.search(sentence) or (ANSWER_VERB.search(sentence) and ANSWER_WRITE.search(sentence)))


def write_sentences(sentences):
    """The index of each sentence that writes a file into to-missing-links, the reader check and the fresh look
    themselves left out."""
    return [index for index, (_, sentence) in enumerate(sentences)
            if writes(sentence) and READER_CHECK not in sentence and FRESH_LOOK not in sentence]


def reader_defects(sentences):
    """Each write that does not name to-missing-links or has no reader check of its own in it or right after it."""
    found = write_sentences(sentences)
    if not found:
        return ["no sentence writes into to-missing-links"]
    defects, used = [], set()
    for index in found:
        number, sentence = sentences[index]
        if FOLDER not in sentence:
            defects.append(f"{number}: a write that does not name to-missing-links: {sentence}")
        check = next((at for at in (index, index + 1) if at < len(sentences) and at not in used
                      and READER_CHECK in sentences[at][1]), None)
        if check is None:
            defects.append(f"{number}: no reader check of its own for: {sentence}")
        else:
            used.add(check)
    return defects


def button_defect(sentence):
    """Why an answer write does not tie each button to its own answer, or None. Each tap of a named button opens a
    stretch up to the next tap (the first also takes in what comes before it); each stretch names its own button's
    answer and no other answer."""
    taps = sorted((match.start(), number) for number, (tap, _) in enumerate(BUTTONS) for match in tap.finditer(sentence))
    if not taps:
        return "an answer write without the tap of a named button in it"
    for at, (start, number) in enumerate(taps):
        stretch = sentence[0 if at == 0 else start:taps[at + 1][0] if at + 1 < len(taps) else len(sentence)]
        for other, (_, answer) in enumerate(BUTTONS):
            if (other == number) != bool(answer.search(stretch)):
                return "an answer write whose button is not tied to its own answer"
    return None


def yes_defects(sentences):
    """Each write without its yes in the sentence itself: a fresh yes, or for an answer the tap of its own button
    after the card has shown the words."""
    found = write_sentences(sentences)
    if not found:
        return ["no sentence writes into to-missing-links"]
    defects = []
    for index in found:
        number, sentence = sentences[index]
        if ANSWER_WRITE.search(sentence):
            defect = button_defect(sentence)
            if defect:
                defects.append(f"{number}: {defect}: {sentence}")
            if SHOWN_FIRST not in sentence:
                defects.append(f"{number}: an answer write without the card showing the words first: {sentence}")
        elif not FRESH_YES.search(sentence):
            defects.append(f"{number}: a write without its fresh yes in it: {sentence}")
    return defects


def first_tap_defects(sentences):
    """Each whole sentence that pairs a tap of "Still broken" with a write."""
    return [f"{number}: a write on the tap of \"Still broken\": {sentence}" for number, sentence in sentences
            if STILL_BROKEN_TAP.search(sentence) and WRITE_WORD.search(NOTHING_WRITTEN.sub("", sentence))]


def fresh_look_defects(sentences):
    """Each answer write without a fresh look of its own in the next two sentences."""
    answers = [index for index in write_sentences(sentences) if ANSWER_WRITE.search(sentences[index][1])]
    if not answers:
        return ["no sentence writes an answer"]
    defects, used = [], set()
    for index in answers:
        number, sentence = sentences[index]
        look = next((at for at in (index + 1, index + 2) if at < len(sentences) and at not in used
                     and FRESH_LOOK in sentences[at][1]), None)
        if look is None:
            defects.append(f"{number}: no fresh look of its own after: {sentence}")
        else:
            used.add(look)
    return defects


def card_word_defects(text):
    """The shared answer words a card lacks, and the old ones it still has."""
    text = normal(text)
    return ([f"missing: {words}" for words in (ANSWER_YES, IT_WORKS_SHOWN, TWO_TAPS, FRESH_LOOK) if words not in text] +
            [f"old words: {words}" for words in OLD_CARD_WORDS if words in text])


def caller_lines(tree):
    """Each prose line of a tree's Markdown that runs or names the checker, with where it is."""
    for path in sorted(tree.rglob("*.md")):
        rel = path.relative_to(tree).as_posix()
        if rel == GENERATED_CHECKER:
            continue
        for number, line in prose_lines(path):
            if CALLER.search(line):
                yield f"{tree.relative_to(ROOT).as_posix()}/{rel}:{number}", line


class CheckerCallers(unittest.TestCase):
    def test_no_caller_treats_needs_a_look_as_write(self):
        for tree in TREES:
            lines = list(caller_lines(tree))
            for rel in CARDS:
                card = f"{tree.relative_to(ROOT).as_posix()}/{rel}"
                with self.subTest(file=card):
                    self.assertTrue(any(where.startswith(f"{card}:") for where, _ in lines),
                                    f"no line in {card} runs the checker")
            for where, line in lines:
                with self.subTest(line=where):
                    for phrase in PHRASES:
                        self.assertIn(phrase, line)
                    self.assertIsNone(THREE_AS_ZERO.search(line))
                    self.assertIsNone(ZERO_AS_WRITE.search(line))

    def test_every_caller_runs_in_either_edition(self):
        for tree in TREES:
            for where, line in caller_lines(tree):
                with self.subTest(line=where):
                    for words in EITHER_EDITION:
                        self.assertIn(words, line)

    def test_one_delivery_rule_in_every_card(self):
        for tree in TREES:
            for rel in CARDS:
                with self.subTest(file=f"{tree.relative_to(ROOT).as_posix()}/{rel}"):
                    text = normal((tree / rel).read_text(encoding="utf-8"))
                    self.assertIn(READER_CHECK, text)
                    self.assertIn(EARLIER_FOLDER, text)
                    for words in DROPPED_RULES:
                        self.assertNotIn(words, text)
            with self.subTest(file=f"{tree.relative_to(ROOT).as_posix()}/{R5}"):
                r5 = (tree / R5).read_text(encoding="utf-8").splitlines()
                morning = [normal(line) for line in r5 if "morning-check" in line]
                self.assertTrue(morning, "no morning-check line")
                for line in morning:
                    self.assertNotIn("from-missing-links", line)
                self.assertIn("reports they send to support are read", normal("\n".join(r5)))

    def test_folder_has_one_reader_wherever_named(self):
        for tree in TREES:
            for rel in CARDS:
                for number, line in prose_lines(tree / rel):
                    with self.subTest(line=f"{tree.relative_to(ROOT).as_posix()}/{rel}:{number}"):
                        self.assertIsNone(AUTHOR_READER.search(line))

    def cards(self):
        """Each card file of the full edition, with its name."""
        for tree in TREES:
            for rel in CARDS:
                yield f"{tree.relative_to(ROOT).as_posix()}/{rel}", tree / rel

    def test_every_chat_write_checks_the_reader(self):
        for card, path in self.cards():
            with self.subTest(file=card):
                self.assertEqual(reader_defects(prose_sentences(path)), [])

    def test_every_chat_write_has_its_yes(self):
        for card, path in self.cards():
            with self.subTest(file=card):
                self.assertEqual(yes_defects(prose_sentences(path)), [])

    def test_first_still_broken_tap_writes_nothing(self):
        for card, path in self.cards():
            with self.subTest(file=card):
                self.assertEqual(first_tap_defects(prose_sentences(path)), [])

    def test_every_answer_write_takes_a_fresh_look(self):
        for card, path in self.cards():
            with self.subTest(file=card):
                self.assertEqual(fresh_look_defects(prose_sentences(path)), [])

    def test_cards_agree_on_the_two_taps(self):
        for card, path in self.cards():
            with self.subTest(file=card):
                self.assertEqual(card_word_defects(path.read_text(encoding="utf-8")), [])

    def test_each_planted_case_goes_red(self):
        path = TREES[0] / INSTALLED_CARDS[0]
        good = path.read_text(encoding="utf-8")
        verdict_end = "\n- **The naming step.**"
        send_tap = 'tap of "Send this answer", after the card has shown those exact words, the chat writes into'
        planted = {
            "a send on the first tap, behind a colon": (first_tap_defects, good.replace(
                verdict_end, ' On the first tap of "Still broken": send it immediately.' + verdict_end, 1)),
            "a still-broken write on the tap of It works": (yes_defects, good.replace(
                send_tap, send_tap.replace('"Send this answer"', '"It works"'), 1)),
            "the same-verdict branch deleted": (card_word_defects, good.replace(SAME_VERDICT, "")),
            "anything else reduced to a newer answer": (card_word_defects, good.replace(
                ANYTHING_ELSE[:ANYTHING_ELSE.index(", it writes nothing")], "if it holds a newer answer")),
            "a press of Still broken that writes": (first_tap_defects, good.replace(
                verdict_end, ' Pressing "Still broken" writes it into `to-missing-links`.' + verdict_end, 1)),
            "a writes-it sentence with no folder": (reader_defects, good.replace(verdict_end, ' On the person\'s tap of '
                '"It works", after the card has shown those exact words, the chat writes it.' + verdict_end, 1)),
        }
        for name, (defects, text) in planted.items():
            with self.subTest(case=name):
                self.assertNotEqual(text, good)
                clean = defects(good) if defects is card_word_defects else defects(text_sentences(good))
                found = defects(text) if defects is card_word_defects else defects(text_sentences(text))
                self.assertEqual(clean, [])
                self.assertNotEqual(found, [])

    def test_no_second_delivery_offer(self):
        for tree in TREES:
            for rel in CARDS:
                with self.subTest(file=f"{tree.relative_to(ROOT).as_posix()}/{rel}"):
                    text = normal((tree / rel).read_text(encoding="utf-8"))
                    for words in SECOND_DELIVERY:
                        self.assertNotIn(words, text)

    def test_offered_folder_is_not_retired(self):
        for tree in TREES:
            with self.subTest(file=f"{tree.relative_to(ROOT).as_posix()}/{RECONCILE_DECLARED}"):
                declared = json.loads((tree / RECONCILE_DECLARED).read_text(encoding="utf-8"))
                for item in declared["retired"]:
                    self.assertNotIn("reports folder", item["name"])
                self.assertNotIn("retires the shared reports folder", declared["retired_note"])
            with self.subTest(file=f"{tree.relative_to(ROOT).as_posix()}/{R5}"):
                self.assertIn("missing links · reports", normal((tree / R5).read_text(encoding="utf-8")))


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
                        self.assertNotIn(FOLDER, line)
                        self.assertNotIn("reports folder", line)


if __name__ == "__main__":
    unittest.main()
