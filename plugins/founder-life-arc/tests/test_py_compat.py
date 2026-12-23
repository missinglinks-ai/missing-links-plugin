"""The scripts must run on every Python the README promises (3.10 or later).

Python 3.12 accepts an f-string nested inside another f-string with the same quote mark, for
example f"{esc(f"{x}")}". Python 3.10 and 3.11 reject the whole file with a SyntaxError. This test
fails on such a nesting under any version: older versions fail to compile the file, and 3.12 or
later reads the tokens and finds the same-quote nesting.
"""
import io
import sys
import tokenize
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
PKG = Path(__file__).resolve().parents[1]


def _quote(tok_text):
    """The quote mark a string token opens with: '"', "'", '\"\"\"' or "'''"."""
    body = tok_text.lstrip("rRbBuUfF")
    return body[:3] if body[:3] in ('"""', "'''") else body[:1]


def same_quote_nesting(source):
    """(line, text) for every string inside an f-string replacement field that reuses the outer quote."""
    fstart = getattr(tokenize, "FSTRING_START", None)
    fend = getattr(tokenize, "FSTRING_END", None)
    if fstart is None:  # before 3.12 such a file does not compile, which the test checks separately
        return []
    hits, stack = [], []
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type in (fstart, tokenize.STRING) and stack:
            outer, inner = stack[-1], _quote(tok.string)
            if inner == outer or (len(outer) == 1 and inner[:1] == outer):
                hits.append((tok.start[0], tok.line.strip()))
        if tok.type == fstart:
            stack.append(_quote(tok.string))
        elif tok.type == fend and stack:
            stack.pop()
    return hits


class PythonCompat(unittest.TestCase):
    def scripts(self):
        return sorted(p for p in PKG.rglob("*.py") if "__pycache__" not in p.parts)

    def test_every_script_compiles(self):
        for path in self.scripts():
            with self.subTest(path=str(path.relative_to(PKG))):
                compile(path.read_text(encoding="utf-8"), str(path), "exec")

    def test_no_nested_same_quote_fstring(self):
        hits = []
        for path in self.scripts():
            for line, text in same_quote_nesting(path.read_text(encoding="utf-8")):
                hits.append(f"{path.relative_to(PKG)}:{line}: {text}")
        self.assertEqual(hits, [], "nested same-quote f-strings parse only on Python 3.12+")

    def test_detector_sees_a_planted_nesting(self):
        if getattr(tokenize, "FSTRING_START", None) is None:
            self.skipTest("the tokenizer before 3.12 cannot read the planted line; compile covers it")
        planted = 'x = f"a {g(f"{y}")} b"\n'
        self.assertEqual(len(same_quote_nesting(planted)), 1)
        self.assertEqual(same_quote_nesting("x = f\"a {g(f'{y}')} b\"\n"), [])


if __name__ == "__main__":
    unittest.main()
