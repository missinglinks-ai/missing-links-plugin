#!/usr/bin/env python3
"""plugin_preflight: the local checks a plugin package passes before a pull request.
    python plugin_preflight.py <plugin dir> [--base-version X.Y.Z] [--rules FILE] [--private-list-env NAME]
                               [--repo DIR] [--also "<command>"]... [--no-validate] [--run-tests]

Each check prints PASS, FAIL, WARN or UNRUN; one that could not run says so and is never shown as a pass.
Exit: 0 no FAIL, 1 any FAIL, 2 bad input. Standard library only; nothing leaves your computer. A private word list is named by an
environment variable (only counts and file:line print); one asked for and unreadable is a FAIL. --run-tests runs the package's
tests (your rights, no sandbox, temporary copy, `python3 -B -I`, reduced environment). --rules: JSON with allowed_top,
repo_hygiene [{name, pattern}], size, fixed_recipient {pattern}, email_allow.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TEXT = {".md", ".json", ".py", ".txt", ".yaml", ".yml", ".toml", ".sh", ".js", ".mjs", ".ts", ".html", ".csv", ".css"}
CODE = {".py", ".sh", ".js", ".mjs", ".ts"}
JUNK_NAMES = {"__pycache__", ".DS_Store", ".env", "Thumbs.db", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
JUNK_SUFFIXES = {".pyc", ".pyo"}
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
SKILL_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SHAPES = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "phone": re.compile(r"(?<![\w.])\+\d{1,3}[ -]?\d{2,4}[ -]?\d{3,4}[ -]?\d{3,4}\b"),
    "secret": re.compile(r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}"
                         r"|-{5}BEGIN [A-Z ]*PRIVATE KEY-{5}|xox[bp]-[A-Za-z0-9-]{10,})"),
    "home-path": re.compile(r"/(?:home|Users)/[A-Za-z_][\w-]*/|\b[A-Za-z]:\\(?:Users|Documents and Settings)\\"),
}
EMAIL_ALLOW = r"@example\.(com|org|net)$|^noreply@"
PRIVATE_REFS = {
    "page-link": re.compile(r"claude\.ai/(artifact|public/artifacts|share|chat|project|code/session)"
                            r"|docs\.google\.com/|drive\.google\.com/|sharepoint\.com/|onedrive\.live\.com/"),
    "trigger-or-session-id": re.compile(r"\btrig_[A-Za-z0-9]{6,}|\bsession_[A-Za-z0-9]{10,}"),
    "fixed-recipient-send": re.compile(r"\b(?:whatsapp|teams|outlook|slack|sms)_send\w*|\bsend_(?:email|message)\b", re.I),
    "approval-trace": re.compile(r"\banswer_verbatim\b|\bapproved (?:by|at|on) \S|\bsigned off (?:by|at|on) \S", re.I),
}
QUOTE_WITH_TIME = re.compile(r"[\"\u201c][^\"\u201d]{12,}[\"\u201d].*\b(20\d\d-\d\d-\d\d|\d{1,2}:\d\d)\b"
                             r"|\b(20\d\d-\d\d-\d\d|\d{1,2}:\d\d)\b.*[\"\u201c][^\"\u201d]{12,}[\"\u201d]")
MADE_UP = re.compile(r"fictional|made[- ]up|invented example|placeholder", re.I)
NET_SIGNS = re.compile(r"https?://(?!example\.)|\bcurl\b|\bwget\b|requests\.(get|post)|urllib\.request|"
                       r"\b(?:import|from)\s+(?:socket|ssl|http|urllib\w*|ftplib|smtplib|poplib|imaplib|telnetlib|xmlrpc"
                       r"|requests|httpx|aiohttp|websockets|paramiko|pycurl)\b|\bhttp\.client\b|"
                       + "Web" + "Fetch|Web" + "Search")
README_NET = re.compile(r"fetch|download|network|web|online", re.I)
README_NO_NET = re.compile(r"\bno (network|internet|web)\b|\bnot? (use|uses|reach|reaches|touch|touches|access|accesses) (the )?(network|internet)\b"
                           r"|\bnever (use|uses|reach|reaches|touch|touches|access|accesses) (the )?(network|internet)\b|\bnothing leaves\b|\boffline only\b", re.I)
README_SAYS = re.compile(r"runs|sends|fetches|network|leaves (your|the) (machine|computer)|nothing leaves|reads", re.I)
REGEX_MARKS = re.compile(r"[\\\[\]()|?*+^${}]")

def files_of(pkg: Path, errors=None):
    """Every path under pkg (symlinked folders listed, not entered); an unreadable folder is named in `errors`."""
    def bad(exc):
        if errors is not None:
            errors.append(f"{Path(os.path.relpath(exc.filename, pkg)).as_posix()} (unreadable folder)")
    out = []
    for d, dirs, names in os.walk(pkg, onerror=bad):
        dirs[:] = [x for x in dirs if x != ".git"]
        out += [Path(d, n) for n in names + dirs if n != ".git"]
    return sorted(out)

def linked(pkg: Path, p: Path) -> bool:
    """True when p, or any folder on the way to it from pkg, is a symlink."""
    parts = p.relative_to(pkg).parts
    return any(pkg.joinpath(*parts[:i]).is_symlink() for i in range(1, len(parts) + 1))

def text_files(pkg: Path, skipped=None):
    """Every UTF-8 text file; binaries are skipped. A symlink is never followed and an unreadable file is named
    in `skipped`, never passed over silently."""
    skipped = [] if skipped is None else skipped
    for p in files_of(pkg, skipped):
        rel = p.relative_to(pkg).as_posix()
        if p.is_symlink() or pkg.resolve() not in p.resolve().parents:
            skipped.append(f"{rel} (symlink)")
        elif p.is_file():
            try:
                raw = p.read_bytes()
                if b"\0" not in raw:
                    yield p, raw.decode("utf-8")
            except UnicodeDecodeError:
                pass
            except OSError:
                skipped.append(f"{rel} (unreadable)")

def load_rules(path):
    if not path:
        return {}
    rules = read_json(Path(path).read_text(encoding="utf-8"))
    if not isinstance(rules, dict):
        raise ValueError("rules must be a JSON object")
    for k, typ in (("allowed_top", list), ("repo_hygiene", list), ("size", dict), ("fixed_recipient", dict)):
        if not isinstance(rules.get(k, typ()), typ):
            raise ValueError(f"rules: {k} must be a {typ.__name__}")
    for pat in [r["pattern"] for r in rules.get("repo_hygiene", [])] + [rules.get("email_allow", ""), rules.get("fixed_recipient", {}).get("pattern", "")]:
        re.compile(pat)  # a bad pattern is bad input, not a crash later
    return rules

def private_pattern(term: str):
    """A list line with pattern syntax is a pattern (lower case matches any case, a capital as written); a plain
    word is matched whole, any case. Reading a pattern as a literal word would silently pass what it should catch."""
    if REGEX_MARKS.search(term):  # an invalid pattern raises re.error: the list is unusable, never read as a word
        plain = re.sub(r"\\[a-zA-Z]", "", term)
        return re.compile(term, 0 if any(c.isupper() for c in plain) else re.I)
    return re.compile(r"\b" + re.escape(term) + r"\b", re.I)

def read_private(env_name):
    """(patterns, None) or (None, None) when no list was asked for or (None, why) when one was asked for and cannot be used."""
    if not env_name:
        return None, None
    path = os.environ.get(env_name)
    if not path:
        return None, "the variable is not set"
    try:
        terms = [t.strip() for t in Path(path).read_text(encoding="utf-8").splitlines()]
    except (OSError, ValueError):
        return None, "the file cannot be read"
    terms = [t for t in terms if t and not t.startswith("#")]
    if not terms:
        return None, "the list is empty"
    bad = 0
    pats = []
    for t in terms:
        try:
            pats.append(private_pattern(t))
        except re.error:
            bad += 1
    return (None, f"{bad} line(s) in the list are not valid patterns") if bad else (pats, None)

YAML_ESCAPES = {"0": "\0", "a": "\a", "b": "\b", "t": "\t", "\t": "\t", "n": "\n", "v": "\v", "f": "\f", "r": "\r", "e": "\x1b", " ": " ",
                '"': '"', "/": "/", "\\": "\\", "N": "\x85", "_": "\xa0", "L": "\u2028", "P": "\u2029"}
LINE_END = r"[ \t]*\n((?:[ \t]*\n)*)[ \t]*|[ \t]+"  # or blanks with no line end behind them, taken whole: a long run is read once, not from each of its places
IN_DOUBLE_QUOTES = re.compile(r"\\\n((?:[ \t]*\n)*)[ \t]*|" + LINE_END + r"|\\(?:x([\da-fA-F]{2})|u([\da-fA-F]{4})|U([\da-fA-F]{8})|(.))", re.S | re.A)
QUOTED = r"""("(?:[^"\\]|\\.)*"|'(?:[^']|'')*')"""
SPACE = " \t"  # all that YAML takes for white space in a line: a no-break space is a character of the text
# what a reader of YAML takes for nothing, for true or false, or for a number or a date where it stands without quotes. The readers differ, so this
# is what at least one release of PyYAML 6, yaml 2 or js-yaml from 3.13 on takes so, and the single y and n that YAML 1.1 lists. Only the digits
# 0 to 9 make a number (re.A): those of another script are text
NOT_TEXT = re.compile("|".join((
    r"~|null|Null|NULL|true|True|TRUE|false|False|FALSE|[-+]?\.(?:inf|Inf|INF|nan|NaN|NAN)",
    r"<<|=|y|Y|yes|Yes|YES|n|N|no|No|NO|on|On|ON|off|Off|OFF",
    r"[-+]?(?:0b[01_]+|0o[0-7_]*[0-7]|0x[\da-fA-F_]+|0[0-7_]*|[1-9][\d_]*(?::[0-5]?\d)*)",  # 1:30 is 90
    r"[-+]?\d[\d_]*(?:\d|(?::[0-5]?\d)*\.[\d_]*|(?:\.[\d_]*)?[eE][-+]?\d+)",
    r"[-+]?\.\d+(?:[eE][-+]?\d+)?|\.(?:\d[\d_]*|[\d_]+(?:\d|[eE][-+]?\d+))",
    r"\d{4}-\d\d-\d\d|\d{4}-\d\d?-\d\d?(?:[Tt]|[ \t]+)\d\d?:\d\d:\d\d(?:\.\d*)?(?:[ \t]*(?:Z|[-+]\d\d?(?::\d\d)?))?")), re.A)

def only_notes(lines) -> bool:
    """True where each line is empty or a comment."""
    return all(x.strip(SPACE)[:1] in ("", "#") for x in lines)

def tab_in_front(lines) -> bool:
    """True where a line begins with a tab, or with spaces and a tab: in front of a line YAML takes spaces alone."""
    return any(x.lstrip(" ")[:1] == "\t" for x in lines)

def folded(text: str) -> str:
    """One line end inside a value reads as a space, and each blank line as a line end."""
    return re.sub(LINE_END, lambda m: m[0] if m[1] is None else "\n" * m[1].count("\n") or " ", text)

def one_character(m) -> str:
    """What an escape or a line end between double quotes stands for. An escape that YAML does not know raises, and so does half of a
    character (\\ud800 to \\udfff, alone or in a pair): YAML has no such thing, and encode() refuses it."""
    if m[1] is not None:  # a backslash at the end of a line: the line end goes
        return "\n" * m[1].count("\n")
    if m[0][0] != "\\":
        return folded(m[0])
    code = m[3] or m[4] or m[5]
    return chr(int(code, 16)).encode().decode() if code else YAML_ESCAPES[m[6]]

def unquoted(v: str, beside_key: bool):
    """A YAML value without its quotes and without a comment after it. None where it is not text as it stands."""
    m = re.fullmatch(QUOTED + r"(?:[ \t\n]+(#.*))?", v, re.S)
    if m and not only_notes((m[2] or "").split("\n")):
        return None
    if m and v[0] == "'":
        return folded(m[1][1:-1]).replace("''", "'")
    if m:
        try:
            return IN_DOUBLE_QUOTES.sub(one_character, m[1][1:-1])
        except (KeyError, ValueError, OverflowError):
            return None
    if re.match(r"[\"'*&!%@`|>\[\]{},]|[-?:]([ \t\n]|$)", v):
        return None
    text, *note = re.split(r"(?<![ \t\n])[ \t\n]+(?=#)", v, maxsplit=1)
    if re.search(r":([ \t\n]|$)", text):  # to YAML a map or an error. Claude reads one line with ": " in it, beside its key, as text
        line, *under = v.split("\n")
        line = line.rstrip(SPACE)
        return line if beside_key and ": " in line[:len(text) + 1] and only_notes(under) else None  # a ": " in a comment alone is no such line
    text = folded(text)  # first: a date and a time on two lines are one value, and no text
    return text if only_notes("".join(note).split("\n")) and not NOT_TEXT.fullmatch(text) else None

def joined(lines, stays) -> tuple:
    """(text, blank lines at its end). YAML reads one line end as a space and each blank line as a line end; where
    stays(line before, line after) is true, the line end itself stays too."""
    text, last, gap = "", "", 0
    for line in lines:
        if not line:
            gap += 1
            continue
        text += ("\n" * gap if not last else "\n" * (gap + 1) if stays(last, line) else "\n" * gap or " ") + line
        last, gap = line, 0
    return text, gap

def yaml_text(first: str, *more: str):
    """The text of one key, to the character, from the rest of its line and the lines under it as they stand in the
    file. None where it is not text as it stands."""
    lines = [first, *more]
    start = next((i for i, x in enumerate(lines) if not only_notes([x])), None)  # a comment may come first
    if start is None:
        return ""
    above, under, value = lines[1:start + 1], lines[start + 1:], "\n".join(lines[start:])
    head = re.fullmatch(r"([>|])([-+]?[1-9]?|[1-9][-+])([ \t]+#.*)?", lines[start].strip(SPACE))
    if head:  # a block: only its indent goes, and a quote in it is part of the text
        begins = next((i for i, x in enumerate(under) if x.strip(" ")), len(under))
        indent = max([1, *(len(x) - len(x.lstrip(" ")) for x in under[:begins + 1])])
        given = re.sub(r"\D", "", head[2])
        width = int(given or indent)
        end = next((i for i, x in enumerate(under) if x[:width].strip(" ")), len(under))  # a line further left ends it
        if tab_in_front([*above, *under[end:], *([] if given else under[begins:begins + 1])]) or not only_notes(under[end:]):
            return None  # where no number gives the indent, the first line of the text shows it
        text, gap = joined([x[width:] for x in under[:end]], lambda a, b: head[1] == "|" or a[0] in SPACE or b[0] in SPACE)
        return text + ("" if "-" in head[2] else "\n" * (bool(text) + gap * ("+" in head[2])))
    quotes = re.match(QUOTED, value.lstrip(SPACE), re.S)  # a line that begins between them may begin with spaces and a tab
    if tab_in_front([*above, *under[quotes[0].count("\n") if quotes else 0:]]):
        return None
    return unquoted(value.strip(SPACE + "\n"), start == 0)

HEADER = re.compile(r"---[ \t]*((?:\n.*?)??)\n---[ \t]*(?:\n|\Z)", re.S)  # each line of it with the line end before it, so that it may hold none
# a key in quotes, or as it stands: then it begins with none of YAML's own signs, nor with the --- or ... that begins or ends a document, and a comment ends it
KEY = re.compile(r"(?!(?:---|\.{3})[ \t])(?:" + QUOTED + r"""|((?:[^ \t?:,#&*!|>%@`"'\[\]{}-]|[-?:](?=[^ \t]))(?:[^ \t]|[ \t]+[^ \t#])*?))[ \t]*:(?=[ \t]|$)""")
# what may stand nowhere in a header, not even in a comment: the control characters but the tab, the three that older YAML takes for a
# line end, and a byte that is not UTF-8, which surrogateescape reads as a surrogate. Written as an escape between double quotes ("\x01") it is text.
# And a tab as the first thing in a line: there is a reader that refuses it wherever the line stands, between quotes too
STRAY = re.compile(r"(?<=\n)\t|[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff\ufffe\uffff]")

PROPERTY = re.compile(r"(?<![^ \t])[&!][^ \t]*")  # an anchor or a tag, which may stand before a value or on a line of its own over it

def begins(line: str) -> str:
    """The first character of a value whose first line this is, a blank where it is indented. Nothing where the line holds only an anchor, a tag or a comment."""
    rest = PROPERTY.sub("", line)
    return "" if only_notes([rest]) else rest[0]

def header_keys(text: str):
    """Each top-level key of the header with its lines and the number of its own, in the order they stand, and the number of the first line that is neither a key that is
    text nor part of the one above it. An indented line, a comment and a blank line are part of it, and an item of a list at the left edge where
    the value of the key begins with one: a key with a text beside it, or with an indented list, has no place for it."""
    m = HEADER.match(text)
    if not m:
        return None, None
    found, lines, odd, value = [], [], None, ""
    for n, line in enumerate(m.group(1).split("\n")[1:], 2):  # splitlines() would drop a blank last line, which a "|+" block keeps
        opens = KEY.match(line)
        if not opens or opens.end() > 1025:  # YAML looks for the colon of a key within 1,024 characters
            key = None
        else:  # None too where a plain key is no text to YAML: 1, true
            key = unquoted(opens[1], False) if opens[1] else None if NOT_TEXT.fullmatch(opens[2]) else opens[2]
        if key is not None:
            lines = [line[opens.end():]]
            found.append((key, lines, n))
            value = begins(lines[0])
            continue
        lines.append(line)
        if only_notes([line]) and (found or not tab_in_front([line])):
            continue
        value = value or begins(line)
        if not (odd or found and (line[0] in SPACE or value == "-" and re.match(r"-( +[^ \t]| *$)", line))):
            odd = n
    return found, odd

def frontmatter(text: str):
    """The text of the two keys that Claude chooses a skill by, each read whole."""
    found = header_keys(text)[0]
    return None if found is None else {k: yaml_text(*v) for k, v, _ in found if k in ("name", "description")}

# the fields of plugin.json and of the rules file that this script looks for
FIELDS = {"name", "version", "description", "allowed_top", "repo_hygiene", "pattern", "size", "warn_lines", "warn_files", "fail_lines", "fixed_recipient", "email_allow"}

def called(name: str) -> str:
    """A field in a message: by its name where this script looks for it. Any other name is the file's own and can hold a person's details, as every value can."""
    return f"the field {name!r}" if name in FIELDS else "a field"

class NoValue(str):
    """NaN, Infinity or -Infinity: Python alone reads them, and JSON and Claude do not."""

def read_json(text: str):
    """JSON as it is meant: a word that it does not have is refused by the field it stands in, and so is a field that stands twice, of which
    Python alone keeps the last without a word."""
    def word_in(value):
        return value if isinstance(value, NoValue) else next(filter(None, map(word_in, value)), None) if isinstance(value, list) else None
    def fields(pairs):
        found = {}
        for name, value in pairs:
            if name in found:
                raise ValueError(f"{called(name)} stands twice")
            if word_in(value):
                raise ValueError(f"{called(name)} holds {word_in(value)}, which is no value in JSON")
            found[name] = value
        return found
    try:
        value = json.loads(text, parse_constant=NoValue, object_pairs_hook=fields)
        if word_in(value):
            raise ValueError(f"{word_in(value)} is no value in JSON")
        return value
    except RecursionError:
        raise ValueError("its lists and maps are nested too deeply to read") from None

def reason(exc):
    """What is wrong in a file, in this script's own words. Of any other error only the kind, because its text can quote the file."""
    return exc if type(exc) is ValueError else exc.__class__.__name__

def manifest_of(pkg: Path):
    """(data, None) or (None, why). A symlinked manifest, or folder on the way to it, is checked first and never opened."""
    m = pkg / ".claude-plugin" / "plugin.json"
    if linked(pkg, m):
        return None, "plugin.json, or a folder on the way to it, is a symlink; not read"
    try:
        data = read_json(m.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, ".claude-plugin/plugin.json is missing"
    except (OSError, ValueError) as exc:
        return None, f"plugin.json does not parse: {reason(exc)}"
    return (data, None) if isinstance(data, dict) else (None, "plugin.json is not a JSON object")

def check_layout(pkg: Path, base_version, rules):
    out = []
    data, why = manifest_of(pkg)
    if why:
        return [("layout-manifest", "FAIL", why)]
    missing = [k for k in ("name", "version", "description") if not str(data.get(k, "")).strip()]
    out.append(("layout-manifest", "FAIL" if missing else "PASS", "missing: " + ", ".join(missing) if missing else f"{data['name']} {data['version']}"))
    version = str(data.get("version", ""))
    if version and not SEMVER.match(version):
        out.append(("layout-version", "FAIL", f"not X.Y.Z: {version}"))
    elif base_version and version == base_version:
        out.append(("layout-version", "FAIL", f"{version} equals the base; a change without a bump never ships"))
    elif base_version:
        out.append(("layout-version", "PASS", f"{base_version} -> {version}"))
    allowed = set(rules.get("allowed_top", []))
    if allowed:
        extra = sorted(p.name for p in pkg.iterdir() if p.name not in allowed and p.name != ".git")
        out.append(("layout-top-level", "FAIL" if extra else "PASS", "not allowed: " + ", ".join(extra) if extra else "allowed set only"))
    else:
        out.append(("layout-top-level", "UNRUN", "no allowed_top in the rules"))
    readme = pkg / "README.md"
    if linked(pkg, readme) or not readme.is_file():
        out.append(("layout-readme", "FAIL", "README.md is missing or a symlink"))
    else:
        ok = README_SAYS.search(readme.read_text(encoding="utf-8", errors="replace"))
        out.append(("layout-readme", "PASS" if ok else "WARN", "present" if ok else "does not say what it runs, reads or sends"))
    skills = sorted(pkg.glob("skills/*/SKILL.md"))
    if not skills and not (pkg / "commands").is_dir():
        out.append(("layout-contents", "FAIL", "no skills/*/SKILL.md and no commands/"))
    if not any((pkg / "tests").rglob("test*.py")):
        out.append(("layout-tests", "WARN", "no tests/test*.py"))
    bad = []
    for s in skills:
        text = "" if linked(pkg, s) else s.read_text(encoding="utf-8", errors="surrogateescape")
        fm, header = frontmatter(text), HEADER.match(text)
        name, desc = (fm or {}).get("name", ""), (fm or {}).get("description", "")
        stray = STRAY.search(header[0]) if header else None
        found, odd = header_keys(text)
        seen = set()
        twice = next((n for k, _, n in found or () if k in seen or seen.add(k)), None)
        if fm is None:
            bad.append(f"{s.parent.name}: no frontmatter")
        elif stray:
            code, line = ord(stray[0]), text.count("\n", 0, stray.start()) + 1
            what = "a byte that is not UTF-8" if 0xD800 <= code < 0xE000 else f"the character U+{code:04X}"
            what = "begins with a tab, where YAML takes spaces alone" if code == 9 else f"holds {what}, which YAML refuses or takes for a line end; take it out"
            bad.append(f"{s.parent.name}: line {line} of the header {what}")
        elif odd:
            bad.append(f"{s.parent.name}: line {odd} of the header is neither a key that is text to YAML, as it stands or in quotes and with its colon within 1,024 characters, nor part of the key above it (a line indented with spaces, a comment, blank, or an item of the list that is its value)")
        elif twice:
            bad.append(f"{s.parent.name}: line {twice} of the header holds a key that stands above it already; some YAML readers refuse that, others keep only the last; leave one")
        elif name is None:
            bad.append(f"{s.parent.name}: name must be text to YAML, in quotes where it would read as a number or as true or false")
        elif name != s.parent.name or not SKILL_NAME.match(name) or len(name) > 64:
            bad.append(f"{s.parent.name}: name {name!r} must match its folder (lowercase, digits, hyphens, at most 64)")
        elif desc is None:
            bad.append(f"{s.parent.name}: description must be text to YAML: no alias, anchor, tag, list, map, open quote, unknown escape or tab in front of a line, and in quotes where it begins with a sign such as @ or would read as true or false, a number or a date")
        elif not desc.strip() or len(desc) > 1024:
            bad.append(f"{s.parent.name}: description must be 1 to 1024 characters and not blank, is {len(desc)}")
    out.append(("skills-frontmatter", "FAIL" if bad else "PASS", "; ".join(bad) if bad else f"{len(skills)} skill(s) with a well-formed name and description"))
    return out

def check_junk(pkg: Path, label="junk-files"):
    junk = [str(p.relative_to(pkg)) for p in files_of(pkg) if p.name in JUNK_NAMES or p.suffix in JUNK_SUFFIXES]
    return [(label, "FAIL" if junk else "PASS", f"{len(junk)} found, first: {junk[0]}" if junk else "none")]

def scan(pkg: Path, private, rules, private_error=None):
    refs = dict(PRIVATE_REFS)
    if rules.get("fixed_recipient", {}).get("pattern"):
        refs["fixed-recipient-send"] = re.compile(refs["fixed-recipient-send"].pattern + "|" + rules["fixed_recipient"]["pattern"], re.I)
    hygiene = {r["name"]: re.compile(r["pattern"], re.I) for r in rules.get("repo_hygiene", [])}
    allow = re.compile(rules.get("email_allow", EMAIL_ALLOW), re.I)
    groups = {f"shape-{k}": [] for k in SHAPES}
    groups.update({f"private-{k}": [] for k in refs})
    groups.update({f"repo-{k}": [] for k in hygiene})
    groups["private-quote-with-time"] = []
    priv_hits, fetchers, lines_total, files_total = [], [], 0, 0
    skipped = []
    for p, text in text_files(pkg, skipped):
        rel = p.relative_to(pkg).as_posix()
        in_tests = rel.startswith("tests/")
        made_up = bool(MADE_UP.search(text))
        lines = text.splitlines()
        files_total, lines_total = files_total + 1, lines_total + len(lines)
        if NET_SIGNS.search(text) and not in_tests:
            fetchers.append(rel)
        for n, line in enumerate(lines, 1):
            where = f"{rel}:{n}"
            for k, rx in SHAPES.items():
                if any(not (k == "email" and allow.search(m.group(0))) for m in rx.finditer(line)):
                    groups[f"shape-{k}"].append(where)
            for k, rx in refs.items():  # tests too: a fixture ships like any file; plant cases from parts
                if rx.search(line):
                    groups[f"private-{k}"].append(where)
            for k, rx in hygiene.items():
                if rx.search(line):
                    groups[f"repo-{k}"].append(where)
            if not in_tests and QUOTE_WITH_TIME.search(line) and not made_up:
                groups["private-quote-with-time"].append(where)
            if private and any(rx.search(line) for rx in private):
                priv_hits.append(where)
    out = [(k, ("WARN" if k == "private-quote-with-time" else "FAIL") if w else "PASS",
            f"{len(w)} line(s), first: {w[0]}" if w else "0") for k, w in groups.items()]
    if not hygiene:
        out.append(("repo-hygiene", "UNRUN", "no repo_hygiene in the rules"))
    out.append(("scan-complete", "FAIL" if skipped else "PASS",
                f"{len(skipped)} not scanned, first: {skipped[0]}" if skipped else "every file scanned"))
    if private_error:
        out.append(("names-private-list", "FAIL", f"a private word list was asked for but {private_error}"))
    elif private is None:
        out.append(("names-private-list", "UNRUN", "no private word list given"))
    else:
        out.append(("names-private-list", "FAIL" if priv_hits else "PASS", f"{len(priv_hits)} line(s), first: {priv_hits[0]}" if priv_hits else "0"))
    readme = (pkg / "README.md").read_text(encoding="utf-8", errors="replace") if (pkg / "README.md").is_file() and not linked(pkg, pkg / "README.md") else ""
    code_fetchers = [x for x in fetchers if Path(x).suffix.lower() in CODE]
    if code_fetchers and README_NO_NET.search(readme):
        out.append(("private-undisclosed-network", "FAIL", f"{len(code_fetchers)} shipped script(s) reach the network, README claims no network; name the use; first: {code_fetchers[0]}"))
    elif fetchers and not README_NET.search(readme):
        out.append(("private-undisclosed-network", "FAIL", f"{len(fetchers)} file(s) reach the network, README does not say so; first: {fetchers[0]}"))
    else:
        out.append(("private-undisclosed-network", "PASS", f"{len(fetchers)} file(s) reach out; README covers it" if fetchers else "nothing reaches the network"))
    size = {"warn_lines": 1500, "warn_files": 40, "fail_lines": 20000, **rules.get("size", {})}
    state = "FAIL" if lines_total > size["fail_lines"] else "WARN" if lines_total > size["warn_lines"] or files_total > size["warn_files"] else "PASS"
    out.append(("size", state, f"{files_total} text files, {lines_total} lines (one pull request stays under {size['warn_lines']} lines and {size['warn_files']} files)"))
    return out

def run_tests(pkg: Path, env_name=None):
    """Opt-in. Runs the package's tests with the caller's rights (no sandbox) in a temporary copy of the package,
    `python3 -B -I`, environment reduced to PATH plus HOME and TMPDIR pointing at that temporary folder."""
    if not any((pkg / "tests").rglob("test*.py")):
        return [("tests", "UNRUN", "no tests/test*.py")]
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "pkg"
        shutil.copytree(pkg, copy, symlinks=True, ignore=shutil.ignore_patterns(".git"))  # links are copied as links
        links = [p.relative_to(copy).as_posix() for p in files_of(copy) if p.is_symlink()]
        if links:  # the guarantee comes from the copy: a link would let code outside the package run
            return [("tests", "FAIL", f"not run: the package holds {len(links)} symlink(s): " + ", ".join(links[:5]))]
        home = Path(tmp) / "home"
        home.mkdir()
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(home), "TMPDIR": str(home)}
        p = subprocess.run([sys.executable, "-B", "-I", "-m", "unittest", "discover", "-s", "tests"], cwd=copy, env=env,
                           capture_output=True, text=True)
    tail = (p.stderr or p.stdout).strip().splitlines()
    detail = "; ".join(x for x in (next((t for t in tail if t.startswith("Ran ")), ""), tail[-1] if tail else "") if x)
    return [("tests", "PASS" if p.returncode == 0 and "Ran 0 tests" not in p.stderr else "FAIL", detail + " (temporary copy; your rights; private list not passed)")]

def run_validate(pkg: Path):
    exe = shutil.which("claude")
    if not exe:
        return [("validate", "UNRUN", "claude is not on PATH")]
    out = []
    for label, extra in (("validate", []), ("validate-strict", ["--strict"])):
        p = subprocess.run([exe, "plugin", "validate", *extra, str(pkg)], capture_output=True, text=True)
        out.append((label, "PASS" if p.returncode == 0 else ("WARN" if extra else "FAIL"), "passed" if p.returncode == 0 else "failed"))
    return out

def run_also(commands, repo: Path):
    out = []
    for cmd in commands:
        try:
            p = subprocess.run(shlex.split(cmd), cwd=repo, capture_output=True, text=True)
            out.append((f"also: {cmd}", "PASS" if p.returncode == 0 else "FAIL", f"exit {p.returncode}"))
        except (OSError, ValueError) as exc:
            out.append((f"also: {cmd}", "FAIL", f"could not run: {exc.__class__.__name__}"))
    return out

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("package", type=Path)
    ap.add_argument("--rules", type=Path)
    ap.add_argument("--base-version")
    ap.add_argument("--private-list-env")
    ap.add_argument("--repo", type=Path, default=Path.cwd())
    ap.add_argument("--also", action="append", default=[])
    ap.add_argument("--no-validate", action="store_true")
    ap.add_argument("--run-tests", action="store_true", help="run the package's own tests (your rights, no sandbox)")
    a = ap.parse_args(argv)
    if not a.package.is_dir():
        print(f"input: {a.package} is not a folder", file=sys.stderr)
        return 2
    if a.base_version and not SEMVER.match(a.base_version):
        print("input: --base-version is not X.Y.Z", file=sys.stderr)
        return 2
    try:
        rules = load_rules(a.rules)
    except (OSError, ValueError, re.error, KeyError, TypeError) as exc:
        print(f"input: rules unreadable: {reason(exc)}", file=sys.stderr)
        return 2
    private, why = read_private(a.private_list_env)
    results = check_layout(a.package, a.base_version, rules) + check_junk(a.package) + scan(a.package, private, rules, why)
    if a.run_tests:
        results += run_tests(a.package)
    else:
        results.append(("tests", "UNRUN", "package tests were not run; pass --run-tests to run them (your rights, no sandbox)"))
    if not a.no_validate:
        results += run_validate(a.package)
    results += run_also(a.also, a.repo)
    for name, state, detail in results:
        print(f"{state:5} {name}: {detail}")
    fails = sum(1 for _, s, _ in results if s == "FAIL")
    print(f"{fails} FAIL, {sum(1 for _, s, _ in results if s == 'WARN')} WARN, {sum(1 for _, s, _ in results if s == 'UNRUN')} UNRUN")
    return 1 if fails else 0

if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")  # a character that the screen cannot show is printed as its escape
    sys.exit(main())
