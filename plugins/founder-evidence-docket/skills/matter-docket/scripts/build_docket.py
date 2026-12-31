#!/usr/bin/env python3
"""Build the docket page: one self-contained, dated HTML file from the docket record (docket.json).

Usage:
  python build_docket.py DOCKET_JSON OUT_HTML [--today 2033-03-31] [--stale-days 14] [--no-images]
         [--evidence-dir DIR] [--tokens YOUR_COLOURS.css]

The page wears the shared Missing Links look (look.py), light and dark, with no scripts and no fonts or images
fetched from anywhere: it makes no network request. Page images named in the record are embedded from your own folder.
Print it to PDF with the browser's own Print command, or with the optional to_pdf.py.

At the top it shows "last swept" and "next check by". When the last sweep is older than
--stale-days (default 14), or the next check date has passed, it prints a warning banner.

Checks that refuse the build (exit 3), because each protects the reader:
  * an identity paper (restricted: true) that carries its text, a page image, or more than the last
    four digits of its number;
  * a date in the "dates to check with counsel" table with no lawyer-given period or no source for
    that period, or graded confirmed with no written confirmation named;
  * a voice note or translation graded confirmed with no person named who checked it;
  * a draft resting on an undecided proposal (rests_on names an ID that is neither a ruling nor an
    accepted decision).

  * a line graded confirmed whose basis is the user's own word or the package's estimate, or a court
    event graded confirmed whose basis is not an official record or court paper;
  * a counsel date whose period was not given in writing by a lawyer or the court (period_given_by
    lawyer or court, and period_source citing a written item in the record: a D or C id, never a voice
    note, a ruling or anyone's own knowledge);
  * a law claim ("law_claims") graded confirmed that lacks any of its six parts (instrument, provision,
    short quote, source, version of the text, grade), or a practice row (what an office does, as opposed
    to what the text says) graded confirmed.

Citation check (deterministic, in lines_of/check_citation): a chronology line or decision whose cited paper
is not in the record, has no file, resolves outside the evidence folder (meta.evidence_dir, default the
docket's own folder), is missing or is empty is capped at LOW and counts as open; an entry with no citation
cannot be above LOW; each missing paper goes to the top of "what would make this real". The user's own ruling or
accepted decision is not a paper: cited there, it is not asked for, and never confirms the line. Whether the cited part
supports the claim is a reviewer's judgment: it stays "unchecked" unless the entry carries support_checked_by (a blank
name is no review).

Every graded claim type is checked the same way. A hearing graded confirmed (its "source"), a counsel
date graded confirmed (its "confirmed_by") and a law claim graded confirmed (its "source") stand only when
every cited D, C or V id is registered in the record and its file is present and readable (a voice note
passes on a non-empty transcript held in the record); a law claim that gives a quote also needs that quote
found in the cited file (a plain-text copy; a PDF or image cannot be searched here). A hearing also needs a
cited D paper registered with basis record and record_kind order or cause-list (a statute, a bank letter or
any other paper does not confirm one).
Otherwise the row is shown as inferred with the reason. An unregistered id never confirms anything. A chronology line or decision
graded confirmed counts as confirmed only when its cited part has been read (support_checked_by); until
then it counts as inferred and is shown "needs reading".

Evidence folder: --evidence-dir, when given, is the folder and wins over anything in the record. Otherwise the
record's meta.evidence_dir must be a relative folder inside the docket's own folder; an absolute path or one
that climbs out of it is refused (exit 3), so a record cannot point the citation check at other files.

Correspondence: the page is the copy you may share, so it never carries a question, an answer, a recipient,
a channel, a sender or a draft. The asks table shows only that a question is out, when it was sent, its follow-up date
and whether an answer arrived (with its date); the full record stays in the private docket. A hearing row shows
only the ids of the papers it cites, and its owed-by text is withheld when it names a known channel (email, Slack etc.), number or email address.

Warning banners (the page still builds): a paper dated later than the day it was received or later than
today (check for a misread date or a backdated paper); an ask you sent whose follow-up date passed with
no answer ("asks"); two roles that share a spelling of a name ("aliases" in the cast).

Sources, in order of trust (each line carries "basis"): record (official record or court paper),
document (any other paper), message (message, photo or voice note), user-stated (what the user says
or rules: at most inferred, kept in their words), estimate (worked out here: at most inferred).
Only a paper makes a line confirmed. A line with no basis recorded counts as inferred at most.

Grades must be one of confirmed, inferred, open (exit 2 otherwise).
A missing output folder is created.
Output: OUT_HTML, and a JSON summary on stdout with run_id, inputs_sha256 and generated_at.
Standard library only. Exit codes: 0 ok; 2 bad input; 3 refused by a check.
"""
import argparse
import base64
import datetime as dt
import glob
import hashlib
import hmac
import html
import itertools
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import look  # noqa: E402

GRADES = {"confirmed", "inferred", "open"}
BASES = ["record", "document", "message", "user-stated", "estimate"]
CONFIRMABLE = {"record", "document", "message"}
LAW_PARTS = ("instrument", "provision", "quote", "source", "version")
WRITTEN_ID = re.compile(r"\b([DC]\d+)\b")
# A legal period stated in a draft ("goes stale after six months", "hard to recover after three years").
# A sentence counts when it names a legal-time word and a span; a span that looks back ("two weeks ago",
# "the last three years", "the past month") is a date in the past, not a period.
PERIOD_WORD = re.compile(r"(?i)\b(?:laps\w*|expir\w*|limitation|stale|time[- ]?barred|deadline|appeal|recover\w*|run(?:s)? out)\b")
PERIOD_SPAN = re.compile(
    r"(?i)\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty[- ]five|"
    r"sixty|ninety|hundred)\s+(?:day|week|month|year)s?\b")
LOOKS_BACK_BEFORE = re.compile(r"(?i)\b(?:last|past)\s+$")
LOOKS_BACK_AFTER = re.compile(r"(?i)^\s+ago\b")


class _PeriodInText:
    """search(sentence) is truthy when the sentence states a legal period."""
    @staticmethod
    def search(sentence):
        if not PERIOD_WORD.search(sentence):
            return None
        for m in PERIOD_SPAN.finditer(sentence):
            if LOOKS_BACK_BEFORE.search(sentence[:m.start()]) or LOOKS_BACK_AFTER.match(sentence[m.end():]):
                continue
            return m
        return None


PERIOD_IN_TEXT = _PeriodInText()
# A line that says someone did not answer. Silence on the channels swept is never proof of silence.
NO_REPLY = re.compile(r"(?i)\b(?:no reply|not replied|went quiet|did not (?:reply|respond|answer)|unresponsive|no response|never replied)\b")
E = html.escape
# A channel or number named in free text (the shareable page never carries one).
CHANNEL = re.compile(r"(?i)\b(?:whatsapp|telegram|signal|sms|e-?mail|messenger|wechat|viber|instagram|facebook|"
                     r"imessage|text message|mobile|phone|number ending|slack|discord|skype|linkedin|snapchat|threema|(?:microsoft|ms) teams)\b")
HEARING_KINDS = ("order", "cause-list")


class BadInput(Exception):
    pass


class Refused(Exception):
    pass


# ---- Optional detection engine -------------------------------------------------------------------------------
# When Node 20+ and the detection engine are installed, detected values are replaced by tokens and
# the rest of the text stays readable; the built-in screen above then runs on the masked text as a second net.
# Anything missing or wrong means the built-in screen alone, exactly as before.
_MASKED = {}  # a text the engine found something in: what the page shows instead, and the two pairs of own_words()
# The engine's own secret types (SECRET_TYPES in its index.js): masked even where the built-in screen shows the shape.
_SECRET_TYPES = ("PRIVATE_KEY", "API_KEY", "SECRET", "TOKEN", "PASSWORD")
_ENGINE_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "detect_spans.mjs")


def _masked(text):
    return _MASKED.get(text, (text,))[0] if isinstance(text, str) else text


# SHA-256 digests of engine releases that may be used (see _engine_digest). An engine folder whose digest is not here
# is never run: it would be handed private text.
_TRUSTED_ENGINES = frozenset({
    ("8c99375fdc23e067f33f5b338ad3202a"
     + "4037072c2d4c120d7392596fa816dc07"),  # sensitive-data-detectors 0.1.0 (a public content digest)
})


def _engine_digest(engine):
    """SHA-256 over the engine's code: every regular file under <engine>/src and <engine>/vendor (recursive, symlinks
    never followed; the engine loads code from both), sorted by POSIX path relative to the engine folder, one line
    each of: relative path, NUL, the file's SHA-256 hex, newline. None when src is missing or either holds a symlink."""
    rows = []
    try:
        if not os.path.isdir(os.path.join(engine, "src")):
            return None
        for part in ("src", "vendor"):
            root = os.path.join(engine, part)
            if os.path.islink(root):
                return None
            if not os.path.isdir(root):
                continue
            for top, dirs, files in os.walk(root, followlinks=False):
                for n in dirs + files:
                    if os.path.islink(os.path.join(top, n)):
                        return None
                for n in files:
                    fp = os.path.join(top, n)
                    if os.path.isfile(fp):
                        with open(fp, "rb") as fh:
                            rows.append((os.path.relpath(fp, engine).replace(os.sep, "/"),
                                         hashlib.sha256(fh.read()).hexdigest()))
    except OSError:
        return None
    rows.sort()
    h = hashlib.sha256()
    for rel, d in rows:
        h.update(f"{rel}\0{d}\n".encode("utf-8", "surrogateescape"))
    return h.hexdigest()


def _version_key(v):
    """Sort key of a version folder name: its numeric parts, then a final release above its pre-releases (which sort by their text)."""
    core = re.split(r"[+]", v, 1)[0]
    num, _, pre = core.partition("-")
    return (tuple(int(x) if x.isdigit() else 0 for x in num.split(".")), 0 if pre else 1, pre)


def _engine_dir(environ=None):
    """The trusted detection engine folder, or None: DOCKET_DISCLOSURE_ENGINE first, then installed plugins (newest
    version wins; a final release beats its pre-release). A folder is used only when its digest is a known release."""
    environ = os.environ if environ is None else environ

    def ok(p):
        return bool(p) and os.path.isfile(os.path.join(p, "src", "index.js")) and _engine_digest(p) in _TRUSTED_ENGINES

    given = environ.get("DOCKET_DISCLOSURE_ENGINE")
    if ok(given):
        return given
    roots = glob.glob(os.path.join(os.path.expanduser("~"), ".claude*"))
    if environ.get("CLAUDE_CONFIG_DIR"):
        roots.append(environ["CLAUDE_CONFIG_DIR"])
    found = []
    for r in dict.fromkeys(roots):
        for p in glob.glob(os.path.join(glob.escape(r), "plugins", "cache", "*", "*", "*",
                                        "vendor", "sensitive-data-detectors")):
            if ok(p):
                found.append((_version_key(os.path.basename(os.path.dirname(os.path.dirname(p)))), p))
    return max(found)[1] if found else None


def _node():
    """Path of node, or None. Its version (20 or higher) is checked by detect_spans.mjs itself."""
    return shutil.which("node")


def _page_strings(v, out):
    """Every string a record holds, and each all-scalar list joined as esc() joins it."""
    if isinstance(v, str):
        out.add(v)
    elif isinstance(v, dict):
        for x in v.values():
            _page_strings(x, out)
    elif isinstance(v, (list, tuple)):
        if v and all(isinstance(x, (str, int, float)) and not isinstance(x, bool) for x in v):
            out.add(", ".join(str(x) for x in v))
        for x in v:
            _page_strings(x, out)


def _exempt(value):
    """Values the built-in screen shows on purpose: a real date, a case number shape, a 64-character hex digest."""
    if re.fullmatch(r"[0-9a-fA-F]{64}", value):
        return True
    return not _CASE_NO.sub(" ", _DATE.sub(_real_date, value)).strip()


def _mask_one(text, spans, key):
    cut = []
    for a, b, k in sorted(spans, key=lambda x: (x[0], -(x[1] - x[0]))):
        if cut and a < cut[-1][1]:
            if b - a > cut[-1][3]:
                cut[-1][2] = k
                cut[-1][3] = b - a
            cut[-1][1] = max(cut[-1][1], b)
        else:
            cut.append([a, b, k, b - a])
    out, pos = [], 0
    for a, b, k, _ in cut:
        tag = hmac.new(key, text[a:b].encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()[:6]
        out.append(f"{text[pos:a]}[{re.sub('[^A-Z0-9_]', '_', k.upper())}-{tag}]")
        pos = b
    return "".join(out) + text[pos:]


def _stage_engine(engine):
    """Copy the engine's src and vendor (regular files only; a symlink anywhere refuses) into a fresh private folder
    and return it when the COPY's digest is a known release, else None. Node runs against the copy, so what was
    checked is what runs. The caller removes the folder."""
    try:
        tmp = tempfile.mkdtemp(prefix="docket-engine-")
    except (OSError, ValueError):
        return None
    try:
        os.chmod(tmp, 0o700)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
        for part in ("src", "vendor"):
            root = os.path.join(engine, part)
            if os.path.islink(root):
                raise ValueError(root)
            if not os.path.isdir(root):
                continue
            for top, dirs, files in os.walk(root, followlinks=False):
                rel = os.path.relpath(top, engine)
                os.makedirs(os.path.join(tmp, rel), exist_ok=True)
                for n in dirs + files:
                    if os.path.islink(os.path.join(top, n)):
                        raise ValueError(n)
                for n in files:
                    fp = os.path.join(top, n)
                    if not stat.S_ISREG(os.lstat(fp).st_mode):
                        raise ValueError(fp)
                    with os.fdopen(os.open(fp, flags), "rb") as src, open(os.path.join(tmp, rel, n), "wb") as dst:
                        shutil.copyfileobj(src, dst)
        if _engine_digest(tmp) in _TRUSTED_ENGINES:
            with open(os.path.join(tmp, "package.json"), "w", encoding="utf-8") as fh:
                fh.write('{"type":"module"}')   # outside the digest: the engine's own package folder says this
            return tmp
    except (OSError, ValueError):
        pass
    shutil.rmtree(tmp, ignore_errors=True)
    return None


def _node_env():
    """The environment for the Node run: only the few settings a program needs to start. Nothing else is passed
    on, so no setting that makes Node or the system loader pull in extra code reaches that process."""
    keep = ("PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "HOME", "USERPROFILE", "TMPDIR", "TEMP", "TMP",
            "LANG", "LC_ALL")
    return {k: v for k, v in os.environ.items() if k.upper() in keep}


def prime_engine(record, node=None, engine=None):
    """Mask every string of the record in one engine run. Returns True when the engine path is active; on any
    problem nothing is masked and the built-in screen runs alone."""
    _MASKED.clear()
    node = node or _node()
    engine = engine or _engine_dir()
    if not (node and engine and os.path.isfile(_ENGINE_SCRIPT)):
        return False
    seen = set()
    _page_strings(record, seen)
    # Strings under four characters are skipped on purpose: nothing that short can hold an address or a number.
    texts = sorted(t for t in seen if len(t) >= 4)
    stage = _stage_engine(engine)   # whatever the folder's origin, only a release-matching private copy is run
    if stage is None:
        return False
    try:
        r = subprocess.run([node, _ENGINE_SCRIPT, stage], input=json.dumps({"texts": texts}), capture_output=True,
                           text=True, encoding="utf-8", timeout=10, env=_node_env())
        if r.returncode != 0:
            return False
        found = json.loads(r.stdout)["spans"]
        if (not isinstance(found, list) or len(found) != len(texts)
                or not all(isinstance(sp, list) and all(isinstance(x, dict) for x in sp) for sp in found)):
            return False
        key, masked = os.urandom(32), {}
        for t, sp in zip(texts, found):
            keep, spared = [], []
            for x in sp:
                a, b, k = x["start"], x["end"], x["type"]
                if (type(a) is not int or type(b) is not int or not isinstance(k, str)
                        or not 0 <= a < b <= len(t)):
                    return False
                (keep if k in _SECRET_TYPES or not _exempt(t[a:b]) else spared).append((a, b, k))
            # own_words() lets a row of real dates, court numbers and clock times stand that the engine takes for a phone number. What it
            # finds in a court's number by another name is masked there, also the number with its year (3941/2018 in CO/3941/2018)
            forms = [_mask_one(t, keep, key)]
            for dates in (True, False) if keep or spared else ():
                rows, courts = _known_rows(t, dates)
                own = [x for x in keep if x[2] != "PHONE_NUMBER" or not rows.issuperset(range(*x[:2]))]
                own += [x for x in spared if x[2] != "PHONE_NUMBER" and not courts.isdisjoint(range(*x[:2]))]
                forms.append((_mask_one(t, own, key), _mask_one(_blank(t, rows), own, key)))
            if {forms[0], *(shown for shown, _ in forms[1:])} != {t}:
                masked[t] = forms
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        return False
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    _MASKED.update(masked)
    return True


def named(v):
    return bool(str(v or "").strip())


def own_words(text, dates=True):
    """A paper's own words (the original and the translation of a document), or without dates the case of a hearing: what
    the page shows, and what the built-in screen looks for a phone number in: the same without the rows of _known_rows."""
    return _MASKED[text][1 if dates else 2] if text in _MASKED else (text, _blank(text, _known_rows(text, dates)[0]))


def _screen(t, figures=None):
    """The built-in screen: an email address or phone number withholds the whole text. figures: the text that a phone
    number is looked for in, where it is not t itself (own_words)."""
    if EMAIL.search(t):
        return "(withheld: holds an email address; see the private docket)"
    if has_phone(t if figures is None else figures):
        return "(withheld: holds a phone number; see the private docket)"
    return t


def shown(text):
    """The one place page text is cleared: an email address or phone number is withheld whatever the docket holds,
    however it was written (the logger's checks are not trusted). When the detection engine ran (see prime_engine),
    detected values are already tokens and this screen is the second net."""
    return _screen(_masked("" if text is None else str(text)))


def esc(v):
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return E(shown(", ".join(str(x) for x in v)))
    return E(shown(v))


def esc_raw(v):
    """Escape only: for hashes, which are not free text."""
    return E("" if v is None else str(v))


def para(t, papers_words=False):
    """The whole text is screened first (a number may wrap across lines); withheld text is one paragraph."""
    s = "" if t is None else str(t)
    s, figures = own_words(s) if papers_words else (_masked(s), None)
    w = _screen(s, figures)
    if w != s:
        return f"<p>{E(w)}</p>"
    return "".join(f"<p>{E(x)}</p>" for x in s.split("\n") if x.strip())


def sha12(v):
    """First 12 characters of a hash, only when the whole value is a 64-character hex hash; anything else prints nothing."""
    s = "" if v is None else str(v)
    return s[:12] if re.fullmatch(r"[0-9a-fA-F]{64}", s) else ""


def grade(g):
    return chip((g or "open").strip(), "g")


def parse_date(s, what):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        raise BadInput(f"{what} is not an ISO date (YYYY-MM-DD): {s!r}")


def walk_grades(d):
    """Every value under a key named 'grade' or ending in '_grade' must be one of the three grades."""
    bad = []

    def rec(x, path):
        if isinstance(x, dict):
            for k, v in x.items():
                if (k == "grade" or k.endswith("_grade")) and isinstance(v, str) and v not in GRADES:
                    bad.append(f"{path}.{k}={v!r}")
                rec(v, f"{path}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                rec(v, f"{path}[{i}]")
    rec(d, "docket")
    return bad


LIST_PARTS = ("documents", "chats", "voice", "chronology", "decisions", "hearings", "counsel_dates", "asks",
              "gaps", "drafts", "rulings", "updates")


def docket_shape(d):
    """A plain message when the record is not an object, its meta is not an object, or a part the code walks is not
    a list of objects; '' when the shape is usable."""
    if not isinstance(d, dict):
        return "the docket record must be a JSON object"
    if not isinstance(d.get("meta", {}), dict):
        return "meta must be an object"
    for k in LIST_PARTS:
        v = d.get(k, [])
        if not isinstance(v, list) or not all(isinstance(x, dict) for x in v):
            return f"{k} must be a list of objects"
    return ""


def id_text(v):
    """An id as text, "" where there is none: what cites null or a blank cites nothing, also where a ruling or a paper
    has no id."""
    s = "" if v is None else str(v)
    return s if s.strip() else ""


def decided_ids(d):
    """The user's own standing rulings and accepted decisions: in the record, applied, and never a paper."""
    ids = {id_text(r.get("id")) for r in d.get("rulings", [])} | {
        id_text(x.get("id")) for x in d.get("decisions", []) if x.get("status") == "accepted"}
    return ids - {""}


def paper(d, cid):
    """The document, chat or voice note in the record with this id, or None."""
    cid = id_text(cid)
    return next((x for k in ("documents", "chats", "voice") for x in d.get(k, []) if cid and id_text(x.get("id")) == cid), None)


def checks(d):
    bad = walk_grades(d)
    if bad:
        raise BadInput("grades must be confirmed, inferred or open: " + "; ".join(bad[:5]))
    decided = decided_ids(d)
    for dr in d.get("drafts", []):
        stray = [i for i in dr.get("rests_on", []) if id_text(i) not in decided]
        if stray:
            raise Refused(f"draft to {dr.get('to')}: rests on {', '.join(map(str, stray))}, which the user has not decided "
                          "(keep a proposal beside the draft until they accept it)")
    for doc in d.get("documents", []):
        if doc.get("restricted"):
            if doc.get("original") or doc.get("translation") or doc.get("image"):
                raise Refused(f"{doc.get('id')}: identity papers are listed, never reproduced "
                              "(remove original, translation and image)")
            last4 = str(doc.get("id_last4", ""))
            if last4 and not re.fullmatch(r"\d{1,4}", last4):
                raise Refused(f"{doc.get('id')}: show only the last four digits of an identity number")
        if doc.get("translation_grade") == "confirmed" and not named(doc.get("translation_checked_by")):
            raise Refused(f"{doc.get('id')}: a machine or helper translation stays 'inferred' until a person "
                          "who reads the language confirms it (set translation_checked_by)")
    for v in d.get("voice", []):
        if v.get("grade") == "confirmed" and not named(v.get("checked_by")):
            raise Refused(f"{v.get('id')}: speech recognition stays 'inferred' until a person who knows "
                          "the language confirms the reading (set checked_by)")
    for kind in ("chronology", "decisions", "hearings"):
        for i, x in enumerate(d.get(kind, []), 1):
            b = x.get("basis")
            if b is not None and b not in BASES:
                raise BadInput(f"{kind} {x.get('id') or i}: basis must be one of {', '.join(BASES)} (was {b!r})")
            if x.get("grade") == "confirmed" and b in ("user-stated", "estimate"):
                raise Refused(f"{kind} {x.get('id') or i}: graded confirmed but rests on {b}. What the user says or "
                              "rules, or what this package works out, stays inferred until a paper shows it.")
    for i, h in enumerate(d.get("hearings", []), 1):
        if h.get("grade") == "confirmed" and h.get("basis") != "record":
            raise Refused(f"hearing row {i}: confirmed needs an order copy or cause-list entry (basis record); "
                          "a chat or a voice note keeps it inferred")
    known = written_ids(d)
    for i, c in enumerate(d.get("counsel_dates", []), 1):
        why = period_problem(c, known)
        if why:
            raise Refused(f"counsel date row {i}: {why} This page never states a deadline from its own knowledge.")
        if c.get("grade") == "confirmed" and not named(c.get("confirmed_by")):
            raise Refused(f"counsel date row {i}: 'confirmed' needs the lawyer's written confirmation named")
    for i, dr in enumerate(d.get("drafts", []), 1):
        for sentence in re.split(r"(?<=[.!?])\s+", str(dr.get("text", ""))):
            if PERIOD_IN_TEXT.search(sentence) and not (set(WRITTEN_ID.findall(str(dr.get("period_source", "")))) & known):
                raise Refused(f"draft {i}: it states a legal period ({sentence.strip()[:80]!r}). A draft asks the lawyer "
                              "for the period; it never tells anyone one from the package's own knowledge.")
    for kind in ("chronology", "hearings"):
        for i, x in enumerate(d.get(kind, []), 1):
            if x.get("grade") == "confirmed" and NO_REPLY.search(str(x.get("what") or x.get("event") or "")):
                raise Refused(f"{kind} {x.get('id') or i}: 'no reply' is graded confirmed. Say which channels were "
                              "swept and grade it inferred: a reply may sit on a number nobody swept.")
    for i, c in enumerate(d.get("law_claims", []), 1):
        miss = [k for k in LAW_PARTS if not str(c.get(k) or "").strip()]
        if c.get("kind") == "practice" and c.get("grade") == "confirmed":
            raise Refused(f"law claim {i}: what an office does in practice is graded inferred at most; follow "
                          "the text and show the practice in its own row")
        if miss and c.get("grade") == "confirmed":
            raise Refused(f"law claim {i}: unfinished, missing {', '.join(miss)}. A legal claim with a part "
                          "missing is never confirmed.")
    for i, a in enumerate(d.get("asks", []), 1):
        for k in ("sent_on", "follow_up_by", "answered_on"):
            if a.get(k):
                parse_date(a[k], f"asks[{i}].{k}")
    for doc in d.get("documents", []):
        for c in doc.get("corrections", []):
            if c.get("status") not in ("applied", "rejected"):
                raise Refused(f"{doc.get('id')}: every verifier finding is applied or rejected with a reason, "
                              f"never just printed (status was {c.get('status')!r})")


def iso_or_none(s):
    try:
        return dt.date.fromisoformat(str(s)[:10]) if s and re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", str(s)) else None
    except ValueError:
        return None


def waits_for_answer(d, n, today):
    """Is ask n still without an answer? One that names gaps waits for each that is not closed, until that person has answered about it
    since, on whichever row, or somebody said they do not have it, or until the day it was promised for. On the same day only its own or a later row counts."""
    def key(name):
        return re.sub(r"^the ", "", " ".join(str(name or "").split()).casefold())
    cast = {}                                                     # a role or alias that one person carries stands for that person
    for c in d.get("cast", []):
        for name in [c.get("name"), c.get("role"), *(c.get("aliases") or [])] if c.get("name") else []:
            cast.setdefault(key(name), set()).add(key(c["name"]))

    def who(name):
        same = cast.get(key(name), ())
        return next(iter(same)) if len(same) == 1 else key(name)
    asks = d["asks"]
    ask, gaps = asks[n], set(asks[n].get("gaps") or [])
    if ask.get("unasked") or ask.get("taken_back") or not gaps:
        return not (ask.get("unasked") or ask.get("taken_back") or ask.get("answered_on"))
    told, promised = {g.get("id") for g in d.get("gaps", []) if gap_closed(g, d)}, {}
    for k, a in enumerate(asks):
        for x in [] if a.get("taken_back") else [a] + list(a.get("later") or []):
            if who(ask.get("to")) in (who(a.get("to")), who(x.get("not_with"))) and x.get("answered_on") and (str(x["answered_on"]), k) >= (str(ask.get("sent_on") or ""), n):
                told |= set(x.get("about") or a.get("gaps") or [])
            if x.get("left_by") and who(x.get("left_with") or a.get("to")) == who(ask.get("to")):
                for g in x.get("about") or a.get("gaps") or []:           # the newest day named for it
                    if str(x.get("answered_on")) >= promised.get(g, ("",))[0]:
                        promised[g] = (str(x.get("answered_on")), str(x["left_by"]))
    return not gaps <= told | {g for g, (_, by) in promised.items() if by >= today.isoformat()}


def warning_notes(d, today):
    """Warnings that do not stop the build: a paper dated after it was received (or after today), an ask
    whose follow-up date passed with no answer, and one name spelling shared by two roles."""
    notes = []
    for x in d.get("documents", []):
        paper, got = iso_or_none(x.get("date")), iso_or_none(x.get("received_on"))
        if paper and got and paper > got:
            notes.append(f"{shown(x.get('id'))} is dated {paper.isoformat()}, after the day it was received "
                         f"({got.isoformat()}). Check for a misread date or a backdated paper before relying on it.")
        elif paper and paper > today:
            notes.append(f"{shown(x.get('id'))} is dated {paper.isoformat()}, after today. Check the date.")
    for n, a in enumerate(d.get("asks", [])):
        due = iso_or_none(a.get("follow_up_by"))
        if due and due < today and waits_for_answer(d, n, today):
            notes.append(f"No {'full ' if a.get('answered_on') else ''}answer yet to your ask of {shown(a.get('sent_on')) or 'an earlier date'}"
                         f"; you planned to follow up by {due.isoformat()}.")
    seen = {}
    for c in d.get("cast", []):
        for s in [c.get("name")] + list(c.get("aliases") or []):
            key = re.sub(r"\W+", "", str(s or "")).lower()
            if key:
                seen.setdefault(key, set()).add(c.get("role"))
    for key, roles in seen.items():
        if len(roles) > 1:
            notes.append("One spelling is used for more than one role: " + ", ".join(sorted(shown(r) for r in roles))
                         + ". Settle who is who before relying on a chat or a paper from either.")
    return notes


def written_ids(d):
    """IDs of written items in the record: documents (D...) and chat exports (C...)."""
    return {str(x.get("id")) for x in d.get("documents", []) + d.get("chats", []) if x.get("id")}


def period_problem(c, known):
    """Why a counsel-date row may not stand, or '' if it may. The period must come from the user's lawyer or
    the court, in writing: its source must cite a D or C item that is in the record."""
    if not named(c.get("period")) or not named(c.get("period_source")):
        return "no period given by your own lawyer or the court, or no source for it."
    if str(c.get("period_given_by", "")).lower() not in ("lawyer", "court"):
        return "the period must be given by your lawyer or the court (period_given_by lawyer or court)."
    cited = set(WRITTEN_ID.findall(str(c["period_source"])))
    if not cited & known:
        return ("the period's source must cite the lawyer's or the court's written word held in the record "
                "(a D or C id); a voice note, a ruling or anyone's own knowledge is not enough.")
    return ""


def counted_grade(x):
    """The grade a line counts at. Only a paper (record, document or message) whose cited part has been
    read (support_checked_by) can make it confirmed; an unread citation counts as inferred."""
    g = x.get("grade") or "open"
    if g == "confirmed" and (x.get("basis") not in CONFIRMABLE or not named(x.get("support_checked_by"))):
        return "inferred"
    return g


class FlagDir(str):
    pass


def evidence_root(d, base):
    """The evidence folder. The --evidence-dir flag wins. Otherwise meta.evidence_dir must be a relative folder
    inside the docket file's folder (an absolute path or one that climbs out is refused), or the folder itself."""
    meta = d.get("meta") or {}
    rel = meta.get("evidence_dir")
    if isinstance(rel, FlagDir):        # a type a JSON record cannot hold: set only by apply_checks from the flag
        return str(rel)
    home = os.path.realpath(base or ".")
    if not named(rel):
        return home
    if os.path.isabs(str(rel)):
        raise Refused("meta.evidence_dir must be a folder inside the docket's own folder, not an absolute path "
                      "(use --evidence-dir to name another folder)")
    p = os.path.realpath(os.path.join(home, str(rel)))
    try:
        inside = os.path.commonpath([home, p]) == home
    except ValueError:
        inside = False
    if not inside:
        raise Refused("meta.evidence_dir climbs out of the docket's own folder; keep the papers inside it "
                      "(use --evidence-dir to name another folder)")
    return p


def check_citation(d, cid, root):
    """Deterministic existence check for one cited item. Returns (ok, file_or_id, reason).
    Passes only when the id is in the record, its file path resolves INSIDE the evidence folder, the file
    exists and is not empty (a voice note passes on a non-empty transcript held in the record). Whether the
    cited part SUPPORTS the claim is a judgment step for a reviewer (see the skill), never decided here."""
    item = paper(d, cid)
    if item is None:
        return False, str(cid), "not in the record"
    rel = item.get("file")
    if not rel:
        if item in d.get("voice", []) and str(item.get("transcript") or "").strip():
            return True, str(cid), ""
        return False, str(cid), "no file recorded"
    if os.path.isabs(str(rel)):
        return False, "a paper outside the case folder", "refused: outside the evidence folder"
    p = os.path.realpath(os.path.join(root, str(rel)))
    if os.path.commonpath([root, p]) != root:
        return False, "a paper outside the case folder", "refused: outside the evidence folder"
    if not os.path.isfile(p):
        return False, str(rel), "file missing or unreadable"
    try:
        if os.path.getsize(p) == 0:
            return False, str(rel), "file is empty"
        with open(p, "rb") as fh:
            fh.read(1)
    except OSError:
        return False, str(rel), "file missing or unreadable"
    return True, str(rel), ""


def cited_problem(d, text, root):
    """Why the ids cited in a free-text source cannot confirm anything, or '' if they can. Every cited
    D, C or V id must be registered with a readable file (or a held transcript); at least one must be cited."""
    ids = list(dict.fromkeys(re.findall(r"\b([DCV]\d+)\b", str(text or ""))))
    if not ids:
        return "it cites no registered paper (a D, C or V id)"
    for cid in ids:
        ok, f, why = check_citation(d, cid, root)
        if not ok:
            return f"{cid}: {why}"
    return ""


def norm_text(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def quote_problem(d, source, quote, root):
    """'' when the quote is found in a cited plain-text file, else the reason it was not."""
    if not norm_text(quote):
        return ""
    for cid in dict.fromkeys(re.findall(r"\b([DCV]\d+)\b", str(source or ""))):
        item = next((x for k in ("documents", "chats", "voice") for x in d.get(k, []) if str(x.get("id")) == cid), None)
        hay = ""
        if item is not None and item.get("file"):
            p = os.path.realpath(os.path.join(root, str(item["file"])))
            try:
                with open(p, "rb") as fh:
                    hay = fh.read(5_000_000).decode("utf-8", "ignore")
            except OSError:
                hay = ""
        elif item is not None:
            hay = str(item.get("transcript") or "")
        if norm_text(quote) in norm_text(hay):
            return ""
    return "the quoted passage was not found in the cited text (cite a plain-text copy, or read it and say so)"


def apply_checks(d, base, evidence_dir=None):
    """Copy of the record with every claim that its papers do not support shown at the grade it earns, and
    why. Hearings, counsel dates and law claims graded confirmed need registered, readable papers; chronology
    lines and decisions are graded as lines_of counts them. The original record is never changed."""
    import copy
    r = copy.deepcopy(d)
    if not isinstance(r.get("meta"), dict):
        r["meta"] = {}
    r["meta"].pop("_evidence_dir_from_flag", None)        # a record never switches the flag on itself
    if named(evidence_dir):                               # only this argument can name another folder
        r["meta"]["evidence_dir"] = FlagDir(os.path.realpath(str(evidence_dir)))
    root = evidence_root(r, base)

    def down(x, grade, why):
        x["grade"] = grade
        x["why_grade"] = why

    official = {str(x.get("id")) for x in r.get("documents", []) if x.get("basis") == "record"}
    orders = {str(x.get("id")) for x in r.get("documents", [])
              if x.get("basis") == "record" and x.get("record_kind") in HEARING_KINDS}
    for h in r.get("hearings", []):
        if h.get("grade") == "confirmed":
            p = cited_problem(r, h.get("source"), root)
            if p:
                down(h, "inferred", "downgraded: " + p)
            elif not set(re.findall(r"\b(D\d+)\b", str(h.get("source")))) & orders:
                down(h, "inferred", "downgraded: only an order or cause list (a D paper registered with basis record "
                     "and record_kind order or cause-list) confirms a court event; a statute, voice note, chat or "
                     "other paper does not confirm a court event")
    for c in r.get("counsel_dates", []):
        if c.get("grade") == "confirmed":
            p = cited_problem(r, c.get("confirmed_by"), root)
            q = cited_problem(r, c.get("period_source"), root)
            if p:
                down(c, "inferred", "downgraded: the written confirmation " + p)
            elif q:
                down(c, "inferred", "downgraded: the paper giving the period: " + q)
            elif not WRITTEN_ID.search(str(c.get("confirmed_by"))):
                down(c, "inferred", "downgraded: a voice note alone does not confirm a date; cite the written confirmation")
    for c in r.get("law_claims", []):
        if c.get("grade") == "confirmed":
            ids = re.findall(r"\b([DCV]\d+)\b", str(c.get("source")))
            if any(i not in official for i in ids):
                p = "only an official paper (registered with basis record) can confirm a legal claim, not a chat, voice note or summary"
            else:
                p = cited_problem(r, c.get("source"), root) or quote_problem(r, c.get("source"), c.get("quote"), root)
                p = p and "the official text is not present: " + p
            if p:
                down(c, "inferred", "downgraded: " + p)
    for doc in r.get("documents", []):
        ok, f, why = check_citation(r, doc.get("id"), root)
        for k in doc.get("key_facts") or []:
            if k.get("grade") == "confirmed" and not ok:
                down(k, "inferred", f"downgraded: the paper is not present ({f}: {why})")
    ls = lines_of(r, base)
    items = [x for k in ("chronology", "decisions") for x in r.get(k, [])]
    for x, ln in zip(items, ls):
        if x.get("grade") in ("confirmed", "inferred") and ln["grade"] == "open" and ln["check"]["failed"]:
            down(x, "open", "downgraded: " + "; ".join(f"{f['cited'] or 'no citation'}: {f['why']}" for f in ln["check"]["failed"]))
        elif x.get("grade") == "confirmed" and ln["grade"] != "confirmed":
            if ln["basis"] not in CONFIRMABLE:
                down(x, "inferred", "rests on " + ln["basis"])
            elif rests_on_own_word(r, x):
                down(x, "inferred", "rests on your own ruling, not on a paper")
            else:
                down(x, "inferred", "needs reading: the cited part has not been checked (no support_checked_by)")
    return r


def rests_on_own_word(d, x):
    """True when a line cites nothing but the user's own rulings or accepted decisions."""
    cited = {id_text(e) for e in (x.get("evidence") or [])}
    return bool(cited) and cited <= decided_ids(d) and not any(paper(d, e) for e in cited)


def entry_check(d, x, root):
    """Citation check for a chronology line or decision. Support-by-the-cited-part stays 'unchecked' unless a
    reviewer set support_checked_by on the entry. Such a line may cite the user's own ruling or accepted decision: it
    is in the record and there is no paper to look for. It never confirms the line (rests_on_own_word)."""
    cited, own = [id_text(e) for e in (x.get("evidence") or [])], decided_ids(d)
    results = [(True, c, "") if c in own and paper(d, c) is None else check_citation(d, c, root) for c in cited]
    failed = [{"cited": c, "document": f, "why": w} for c, (ok, f, w) in zip(cited, results) if not ok]
    if not cited:
        failed = [{"cited": "", "document": "", "why": "no citation"}]
    return {"ok": not failed, "failed": failed,
            "support": "checked by " + str(x["support_checked_by"]) if not failed and named(x.get("support_checked_by")) else "needs reading"}


PRIORITY = {"now": 0, "soon": 1, "later": 2}
LEVELS = ["low", "medium", "high"]


def level_for(conf, opn, stale):
    """The stated rule. high: at least 70% of lines confirmed and at most 10% open; medium: at least
    40% confirmed and at most 30% open; otherwise low. A stale sweep lowers the level by one step."""
    lv = 2 if (conf >= 0.7 and opn <= 0.1) else 1 if (conf >= 0.4 and opn <= 0.3) else 0
    if stale:
        lv = max(0, lv - 1)
    return LEVELS[lv]


def lines_of(d, base=None):
    """Chronology lines and decisions: the lines a reader relies on. A line whose citation check fails
    (none cited, cited paper missing, empty, outside the folder) is capped at LOW and counts as open."""
    root = evidence_root(d, base)
    out = []
    for kind, items in (("chronology", d.get("chronology", [])), ("decision", d.get("decisions", []))):
        for i, c in enumerate(items, 1):
            chk = entry_check(d, c, root)
            ref = c.get("id") or f"line {i} ({c.get('date', '')})" if kind == "chronology" else c.get("id", "")
            grade = counted_grade(c)
            if grade == "confirmed" and rests_on_own_word(d, c):
                grade = "inferred"
            out.append({"ref": ref, "kind": kind, "id": c.get("id", ""), "grade": grade if chk["ok"] else "open",
                        "basis": c.get("basis") or "not recorded", "evidence": c.get("evidence") or [],
                        "matter": c.get("matter") or "general", "check": chk,
                        "level": "low" if not chk["ok"] else {"confirmed": "high", "inferred": "medium"}.get(grade, "low")})
    return out


def gap_closed(g, d):
    """Closed only when every item named in closed_by is in the register and was read; a hand-made or broken closing counts as open."""
    by = g.get("closed_by") or []
    by = {str(x) for x in (by if isinstance(by, list) else [by])}
    return bool(by) and not by - {str(x.get("id")) for k in ("documents", "chats", "voice") for x in d.get(k, []) if x.get("read_on")}


def rank_gaps(d, base=None):
    """Rank the gaps by effect: how many not-yet-confirmed lines each would move.

    A gap moves a line when the line's id is in the gap's "moves" list, or one of the line's evidence
    IDs is. Ties break by priority (now, soon, later), then by the order the gaps were written.
    """
    lines = lines_of(d, base)
    weak = [ln for ln in lines if ln["grade"] != "confirmed"]
    ranked = []
    # A cited paper that is missing, empty or unreadable goes first: nothing is established until it is here.
    missing = {}
    for ln in lines:
        for f in ln["check"]["failed"]:
            if f["document"]:
                missing.setdefault(f["document"], {"why": f["why"], "hit": []})["hit"].append(ln["ref"])
    for pos, (doc, m) in enumerate(sorted(missing.items(), key=lambda kv: (-len(kv[1]["hit"]), kv[0]))):
        ranked.append((-10**6, -1, pos, {"item": doc, "why": "Cited by an entry but " + m["why"] + "; the entry is capped at low",
                                         "priority": "now", "who": "you", "handover": "place the file in the evidence folder",
                                         "moves": []}, m["hit"]))
    for pos, g in enumerate(d.get("gaps", [])):
        if gap_closed(g, d):
            continue
        moves = set(g.get("moves") or [])
        hit = [ln["ref"] for ln in weak if (ln["id"] and ln["id"] in moves) or moves & set(ln["evidence"])]
        ranked.append((-len(hit), PRIORITY.get(str(g.get("priority", "")).lower(), 3), pos, g, hit))
    ranked.sort(key=lambda r: r[:3])
    return [dict(g, effect=len(hit), would_move=hit) for _, _, _, g, hit in ranked]


def confidence(d, today, stale_days, base=None):
    m = d.get("meta", {})
    last = parse_date(m["last_swept"], "meta.last_swept") if m.get("last_swept") else None
    age = (today - last).days if last else None
    stale = age is None or age > stale_days
    lines = lines_of(d, base)

    def shares(ls):
        n = len(ls) or 1
        c = sum(1 for x in ls if x["grade"] == "confirmed") / n
        o = sum(1 for x in ls if x["grade"] == "open") / n
        return round(c, 3), round(1 - c - o, 3), round(o, 3)

    c, i, o = shares(lines)
    reads = [parse_date(x["read_on"], "read_on") for x in d.get("documents", []) + d.get("voice", [])
             if x.get("read_on")]
    per = {}
    for mt in sorted({x["matter"] for x in lines}):
        ls = [x for x in lines if x["matter"] == mt]
        pc, pi, po = shares(ls)
        per[mt] = {"level": level_for(pc, po, stale), "lines": len(ls), "confirmed": pc, "inferred": pi, "open": po}
    ranked = rank_gaps(d, base)
    lvl = level_for(c, o, stale) if lines else "low"
    by_basis = {b: sum(1 for x in lines if x["basis"] == b) for b in BASES + ["not recorded"]}
    reason = (f"{round(c * 100)}% of {len(lines)} chronology lines and decisions rest on confirmed evidence, "
              f"{round(i * 100)}% inferred, {round(o * 100)}% open; "
              + (f"last swept {age} days ago" if age is not None else "never swept")
              + (f" (over the {stale_days}-day limit, so one level lower)" if stale else ""))
    return {"level": lvl, "reason": reason, "rule": " ".join(level_for.__doc__.split()[3:]),
            "lines": len(lines), "weight_by_grade": {"confirmed": c, "inferred": i, "open": o},
            "lines_by_basis": {k: v for k, v in by_basis.items() if v},
            "days_since_sweep": age, "stale": stale,
            "oldest_reading_days": (today - min(reads)).days if reads else None,
            "moves_most": (ranked[0]["item"] if ranked and ranked[0]["effect"] else None),
            "per_matter": per,
            "entries": [{"ref": x["ref"], "level": x["level"], "citation_ok": x["check"]["ok"],
                         "failed": x["check"]["failed"], "support": x["check"]["support"]} for x in lines]}


def img_tag(path, base, alt):
    p = path if os.path.isabs(path) else os.path.join(base, path)
    ext = os.path.splitext(p)[1].lower()
    mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(ext)
    if not mime or not os.path.isfile(p):
        return f'<p class="meta">Page image not found here: {E(shown(path))}</p>'
    with open(p, "rb") as fh:
        b64 = base64.b64encode(fh.read()).decode()
    return f'<img class="orig" alt="{E(alt)}" src="data:{mime};base64,{b64}">'


CSS = """
html{background:var(--bg);-webkit-text-size-adjust:100%}
body{font:400 16px/1.5 var(--font-text);color:var(--ink);background:var(--bg);margin:0;overflow-wrap:break-word}
main{max-width:1040px;margin:0 auto;padding:28px 16px 48px}
h1,h2,h3{font-family:var(--font-display);font-weight:400;text-wrap:balance;break-after:avoid}
h1{font-size:clamp(28px,5.5vw,42px);line-height:1.14;letter-spacing:-.015em;margin:0 0 8px}
h2{font-size:24px;line-height:1.2;margin:40px 0 10px}
h3{font-size:18px;line-height:1.35;margin:18px 0 6px}
.meta{color:var(--ink2);font-size:14px}
h3 .meta,h3 .ml-chip{font-family:var(--font-text)}
.status{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
.status span{border:1px solid var(--rule);border-radius:10px;padding:4px 10px;font-size:14px}
.banner{border:2px solid var(--c4);border-radius:14px;padding:10px 14px;font-weight:700;margin:10px 0}
.notice{border-left:3px solid var(--ink2);padding:4px 14px;margin:20px 0;font-size:15px;color:var(--ink2)}
.notice b{color:var(--ink)}
table{border-collapse:collapse;width:100%;font-size:14px;line-height:1.45;margin:8px 0}
td,th{border-bottom:1px solid var(--rule);padding:8px 10px 8px 0;vertical-align:top;text-align:left}
th{border-bottom:2px solid var(--ink);vertical-align:bottom}
td p{margin:0 0 8px}td p:last-child{margin:0}
.kv td:first-child{width:9em;color:var(--ink2)}
.box{border:1px solid var(--rule);border-radius:16px;padding:12px 16px;margin:12px 0;background:var(--card);break-inside:avoid}
.box h3{margin-top:4px}
.mean{border-left:4px solid var(--c3)}.corr{border-left:4px solid var(--gold)}
.orig{max-width:100%;border:1px solid var(--rule);margin:8px 0}
.rtl{direction:rtl;text-align:right}
code{font-size:13px}
@media (max-width:640px){table{font-size:15px}.box .ml-cards tr{background:none}}
@media print{body{font-size:11pt}main{max-width:none;padding:0}table{font-size:9.5pt}h2{font-size:15pt}.sec{break-before:page}.conf{break-inside:auto}a{color:inherit}}
"""
CHIPS = {"confirmed": "ok", "inferred": "warn", "open": "open", "high": "ok", "medium": "warn", "low": "open"}


def chip(word, cls):
    """A grade or a level, in the shared look's three chips."""
    return f'<span class="{cls} {cls}-{E(word)} ml-chip {CHIPS.get(word, "open")}">{E(word)}</span>'


def table(headers, rows):
    """Cells arrive as safe markup. On a phone each row becomes a card, so nothing slides sideways; with no headers it is
    a list of names and values."""
    keys = [f' data-k="{E(x)}"' if x else "" for x in headers]
    cell = lambda k, c: f'<td class="{look.fit(re.sub("<[^>]*>", "", c))}"{k}>' + (f"<div>{c}</div>" if c else "") + "</td>"  # noqa: E731
    head = "<thead><tr>" + "".join(f"<th>{E(x)}</th>" for x in headers) + "</tr></thead>" if any(headers) else ""
    body = "".join("<tr>" + "".join(cell(k, c) for k, c in itertools.zip_longest(keys, r, fillvalue="")) + "</tr>" for r in rows)
    return f'<div class="ml-scroll"><table class="{"ml-cards" if head else "kv"}">{head}<tbody>{body}</tbody></table></div>'


def rests_on(d, conf, ranked):
    """The chain: what this file rests on. Its missing link is the paper that would move it most or, when none on the list
    would move a line, the first one that is not here yet."""
    parts = (("Papers", len(d.get("documents", [])), "listed"), ("Voice notes", len(d.get("voice", [])), "listed"),
             ("Hearings", len(d.get("hearings", [])), "logged"),
             ("Dates and decisions", conf["lines"], f'listed, {round(conf["weight_by_grade"]["confirmed"] * 100)}% confirmed'))
    links = [{"t": t, "s": f"{n} {says}"} for t, n, says in parts if n]
    most = conf["moves_most"]
    missing = most or next((g["item"] for g in ranked if g.get("item") and g.get("grade") != "confirmed"), None)
    if missing:
        titles = {}  # a paper that is cited but not here is known by its number or, where no number says so, its file: the chain gives its title
        for k in ("file", "id"):
            for x in d.get("documents", []) + d.get("voice", []):
                title = shown(x.get("title")) or (x.get("summary") and "Voice note: " + shown(x["summary"]))
                if title and x.get(k):
                    titles[str(x[k])] = title
        links.append({"t": titles.get(str(missing)) or shown(missing), "missing": True,
                      "s": "missing: it would settle the most" if most else "still missing"})
    return look.chain(links) if len(links) > 1 else ""


def source_ids(text):
    """A hearing's source on the shareable page: the ids of the papers it cites, never the free text."""
    ids = list(dict.fromkeys(re.findall(r"\b([DCV]\d+)\b", str(text or ""))))
    return ", ".join(ids) if ids else "no paper cited"


def _real_date(m):
    """Keep a match out of the phone screen only when it is a real date."""
    g = m.groups()
    if g[0] is not None:
        y, mo, da = int(g[0]), int(g[2]), int(g[3])
        ok = 1900 <= y <= 2099 and 1 <= mo <= 12 and 1 <= da <= 31
    else:
        a, b, y = int(g[4]), int(g[5]), int(g[6])
        ok = 1900 <= y <= 2099 and ((1 <= a <= 12 and 1 <= b <= 31) or (1 <= a <= 31 and 1 <= b <= 12))
    return " " if ok else m.group()


_DATE = re.compile(r"(?<![\d/-])(?:(\d{4})([-/])(\d{2})\2(\d{2})|(\d{1,2})/(\d{1,2})/(\d{4}))(?![\d/-])")
_CASE_NO = re.compile(r"(?<![\d/-])(?<!\d\.)\d{1,5}/(?:19|20)\d{2}(?![\d/-])(?!\.\d)")


# A row of figures goes on over any sign up to the next letter, ordinary or Arabic comma or semicolon, or colon without a figure or a plus sign on both sides.
_ROW = re.compile(r"(?:[\d_]|[^\w,;:\u060c\u061b]|(?<=[\d+]):(?=[\d+]))+")  # the last two are the comma and the semicolon of Arabic script
# A date with a four-digit year and one kind of dot, dash or slash in it (30.03.2033, 2033.03.30), and a clock time (14:30).
_DAY = re.compile(r"(?<!\d)(?:(\d{4})([-/.])(\d{1,2})\2(\d{1,2})|(\d{1,2})([-/.])(\d{1,2})\6(\d{4}))(?!\d)")
_CLOCK = re.compile(r"(?<!\d)(?<!\d:)(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?(?!:?\d)")
# The codes that courts put in front of their own numbers, each from a court's own page or order. Each further one lets more of
# what looks like a phone number print, so none is added without asking the plugin's owner.
_COURTS = {"England and Wales": "BL BR CA CH CL CO CP CR FS HC KB PT QB",
           "UK Supreme Court and Privy Council": "UKSC JCPC",
           "DIFC Courts, Dubai": "ARB CFI SCT",
           "India": "CMA CRP CWP EP FA FAO IA LPA MA OA OS PIL RFA RSA SA WP",
           "Oklahoma": "CJ CM CS CV FD SC"}
# A court's own number, standing by itself: a code, a year and a number of up to six figures in either order, joined by dashes
# or slashes (CS-2033-044, CO/3941/2018).
_COURT_NO = re.compile(r"(?<![\w+/-])(?:" + "|".join(" ".join(_COURTS.values()).split()) + ")[-/]"
                       r"(?:(?:19|20)\d\d[-/]\d{1,6}|\d{1,6}[-/](?:19|20)\d\d)(?![\w/-])")


def _is_day(year, month, day):
    """A day on the calendar, 1900 to 2099: 31.02.2033 is not one."""
    try:
        return 1900 <= dt.date(int(year), int(month), int(day)).year <= 2099
    except ValueError:
        return False


def _without_day(m):
    """Nothing where the match is a real date, in either order of day and month; else the match itself."""
    year_month_day = [(m[1], m[3], m[4])] if m[1] else [(m[8], m[7], m[5]), (m[8], m[5], m[7])]
    return " " if any(_is_day(*d) for d in year_month_day) else m.group()


def _plain(c):
    """The character, a figure of another script as the ordinary one, or "+" for one that keeps its row withheld: a plus sign in
    any shape (its Unicode name says PLUS), and any other sign that is a figure or holds one, like a superscript or a fraction."""
    if c.isascii() or c.isdecimal():
        return c if c.isascii() else str(unicodedata.decimal(c))
    figure = any(x.isnumeric() for x in c + unicodedata.normalize("NFKC", c))
    return "+" if figure or "PLUS" in unicodedata.name(c, "") else c


def _known_rows(text, dates):
    """The places in a text that stand in a row with a court's own number or (dates) a real date in it, and no figures but
    those and clock times, with the letters in front of a court's number; and the places of all court numbers, in any row.
    Where there is any other figure in the row (45 30-03-2033) or a plus sign, it cannot be told from a phone number."""
    places, text = set(), "".join(map(_plain, text))
    left = _COURT_NO.sub(lambda m: re.sub(r"\d", " ", m.group()), text)   # as long as the text: a row has the same places in both
    for row in _ROW.finditer(text):
        rest = left[row.start():row.end()]
        rest = _DAY.sub(_without_day, rest) if dates else rest
        if rest != row.group() and not re.search(r"[\d+]", _CLOCK.sub(" ", rest)):
            places.update(range(*row.span()))
    courts = [range(*m.span()) for m in _COURT_NO.finditer(text)]
    return places.union(*(c for c in courts if c[-1] in places)), set().union(*courts)


def _blank(text, places):
    """The text with a space in each of these places."""
    return "".join(" " if i in places else c for i, c in enumerate(text)) if places else text


def has_phone(text):
    """Phone-number-shaped text: 7 or more digits, spaces, dashes, brackets or a leading plus allowed.
    Real dates and a standalone number/year case number are not numbers; short figures are left alone."""
    t = _CASE_NO.sub(" ", _DATE.sub(_real_date, "" if text is None else str(text)))
    return any(sum(c.isdigit() for c in m.group()) >= 7 for m in re.finditer(r"\+?\(?\d[\d\s()./-]*\d", t))


EMAIL = re.compile(r"[\w.+%-]+@[\w-]+(?:\.[\w-]+)+")


def has_contact(text):
    """Phone-number-shaped or email-address-shaped text."""
    return has_phone(text) or bool(EMAIL.search(str(text or "")))


def owed_shown(text):
    text = _masked(text)
    return ("(withheld: names a channel; see the private docket)"
            if CHANNEL.search(str(text or "")) or has_contact(text) else text)


def contact_shown(text):
    """Free text on the shared page (case, court, event): withheld when it holds an email address (case numbers are
    digits, so a phone shape is not tested here)."""
    text = _masked(text)
    return "(withheld: holds an email address; see the private docket)" if EMAIL.search(str(text or "")) else text


def case_cell(case):
    """The case of a hearing: a court's own number shows in it (own_words). All else is as in every other field."""
    return E(_screen(*own_words(case, dates=False))) if isinstance(case, str) else esc(contact_shown(case))


def answer_cell(a):
    """The shareable page shows only that an answer arrived, never its text."""
    if not (named(a.get("answer")) or a.get("answered_on")):
        return ""
    if not named(a.get("answer")):
        return esc(f"answer date {a.get('answered_on')} recorded; no answer text is saved")
    return esc(f"answer received {a.get('answered_on') or '(date not recorded)'}; full text in the private docket")


def grade_cell(x):
    return grade(x.get("grade")) + (f'<br><span class="meta">{E(shown(x["why_grade"]))}</span>' if x.get("why_grade") else "")


def is_rtl(text):
    t = str(text or "")[:400]
    return any("\u0590" <= ch <= "\u08ff" for ch in t)


def build(d, base, today, stale_days, images, theirs=None):
    m = d.get("meta", {})
    title = m.get("title") or "Docket"
    last = parse_date(m["last_swept"], "meta.last_swept") if m.get("last_swept") else None
    nxt = parse_date(m["next_check_by"], "meta.next_check_by") if m.get("next_check_by") else None
    H = [f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
         f'<meta name="viewport" content="width=device-width,initial-scale=1">'
         f'<meta name="color-scheme" content="light dark"><title>{E(shown(title))}</title>'
         f'<style>{look.tokens(theirs)}{look.PARTS}{CSS}</style></head><body>'
         + look.band("Affairs in Order", shown(m.get("as_of", today.isoformat())), mark=not theirs) + "<main>"]
    H.append(f"<h1>{E(shown(title))}</h1>")
    H.append(f'<p class="meta">Version of {E(shown(m.get("as_of", today.isoformat())))} · prepared for '
             f'{esc(m.get("prepared_for", "the family and their lawyer"))} · {esc(m.get("matter", ""))}</p>')
    H.append('<div class="status">'
             f'<span>Last swept: <b>{E(last.isoformat()) if last else "never"}</b></span>'
             f'<span>Next check by: <b>{E(nxt.isoformat()) if nxt else "not set"}</b></span>'
             f'<span>Canonical copy: {esc(m.get("canonical_copy", "not recorded"))}</span></div>')
    banners = []
    if not last:
        banners.append("Never swept. Run the update before relying on this page.")
    elif (today - last).days > stale_days:
        banners.append(f"Stale: last swept {(today - last).days} days ago (limit {stale_days}). "
                       "Run the update and re-sweep every channel and every number before relying on this page.")
    unswept = []
    for c in d.get("cast", []):
        for ch in c.get("channels") or []:
            try:
                seen = dt.date.fromisoformat(str(ch.get("last_swept") or "")[:10])
            except ValueError:
                seen = None
            if last and (seen is None or seen < last):
                unswept.append(f"{shown(c.get('role')) or 'someone'} (last swept {seen.isoformat() if seen else 'never'})")
    if unswept:
        banners.append("Not covered by the latest sweep: " + "; ".join(unswept) +
                       ". Anything on these channels since then is missing from this page.")
    if nxt and nxt < today:
        banners.append(f"The next check was due on {nxt.isoformat()} and has passed.")
    for c in d.get("counsel_dates", []):
        try:
            when = dt.date.fromisoformat(str(c.get("computed", ""))[:10])
        except ValueError:
            continue
        if when < today:
            banners.append(f"A date to check with counsel has passed: {shown(c.get('what')) or 'a date'} "
                           f"({when.isoformat()}). Ask your lawyer now.")
    banners += warning_notes(d, today)
    H += [f'<div class="banner">{E(b)}</div>' for b in banners]
    conf = confidence(d, today, stale_days, base)
    H.append(rests_on(d, conf, rank_gaps(d, base)))
    H.append(f'<div class="box conf"><b>How sure this is: {chip(conf["level"], "lv")}</b>'
             f' &mdash; {E(shown(conf["reason"]))}.'
             + (f' The one paper that would move it most: <b>{E(shown(conf["moves_most"]))}</b>.' if conf["moves_most"] else "")
             + f'<p class="meta">Rule: {E(conf["rule"])} Only a paper counts as confirmed: what you say or rule '
             f'yourself counts as inferred. Confidence in a reading is never advice on what it '
             f'means in law.</p>')
    if len(conf["per_matter"]) > 1 or "general" not in conf["per_matter"]:
        H.append(table(["Matter", "Level", "Lines", "Confirmed", "Inferred", "Open"],
                       [[E(shown(k)), chip(v["level"], "lv"), str(v["lines"]),
                         f'{round(v["confirmed"] * 100)}%', f'{round(v["inferred"] * 100)}%', f'{round(v["open"] * 100)}%']
                        for k, v in conf["per_matter"].items()]))
    H.append("</div>")
    H.append('<div class="notice"><b>Research record, not legal advice.</b> Every line carries its evidence and '
             'a grade: <b>confirmed</b> (read from a record here), <b>inferred</b> (derived, or someone said it; '
             'the line says how), <b>open</b> (not known; the line says what would settle it). Speech recognition '
             'and machine translation stay inferred until a person who reads the language checks them. What you '
             'say or rule yourself stays inferred until a paper shows it. Title, '
             'ownership, case status, orders, deadlines, settlement, fees and anything sent to another party are '
             'for your lawyer. Nothing here was sent, paid, filed or signed.</div>')
    if d.get("summary"):
        H.append('<div class="box mean"><b>In short</b><ul>' +
                 "".join(f"<li>{E(shown(s))}</li>" for s in d["summary"]) + "</ul></div>")

    if d.get("updates"):
        H.append("<h2>What changed</h2>")
        H.append(table(["Date", "What arrived or changed", "Evidence"],
                       [[esc(u.get("date")), esc(u.get("what")), esc(u.get("evidence"))]
                        for u in sorted(d["updates"], key=lambda u: u.get("date", ""), reverse=True)]))

    H.append("<h2>Court events (hearing log)</h2>")
    if d.get("hearings"):
        H.append(table(["Case", "Court", "Event date", "Event", "Next date", "Owed by whom before then",
                        "Source", "Basis", "Grade", "Entered"],
                       [[case_cell(h.get("case")), esc(contact_shown(h.get("court"))), esc(h.get("event_date")),
                         esc(contact_shown(h.get("event"))),
                         esc(h.get("next_date")), esc(owed_shown(h.get("owed"))), esc(source_ids(h.get("source"))),
                         esc(h.get("basis") or "not recorded"), grade_cell(h),
                         esc(h.get("entered_on"))]
                        for h in sorted(d["hearings"], key=lambda h: h.get("event_date", ""))]))
    else:
        H.append('<p class="meta">No court events recorded yet.</p>')

    H.append("<h2>Dates to check with counsel</h2>")
    H.append('<p class="meta">Each date is the event date plus a period your own lawyer gave, with its source. '
             'It stays open until the lawyer confirms it in writing. Whether the event day counts, and court '
             'holidays, are the lawyer\'s call. This page never supplies a period from its own knowledge.</p>')
    if d.get("counsel_dates"):
        H.append(table(["What", "Event (date)", "Period, in their words", "Given by (source)", "Computed date", "Grade",
                        "Confirmed in writing by"],
                       [[esc(c.get("what")), f'{esc(c.get("event"))} ({esc(c.get("event_date"))})',
                         esc(c.get("period")), f'{esc(c.get("period_given_by"))}: {esc(c.get("period_source"))}',
                         f'<b>{esc(c.get("computed"))}</b>',
                         grade_cell(c), esc(c.get("confirmed_by") if named(c.get("confirmed_by")) else "not yet")]
                        for c in d["counsel_dates"]]))
    else:
        H.append('<p class="meta">None recorded.</p>')

    sent = [a for a in d.get("asks", []) if not a.get("unasked") and not a.get("taken_back")]
    if sent:
        H.append("<h2>Asks you sent, and follow-up</h2>")
        H.append(table(["Ask", "Sent on", "Follow up by", "Answered on", "Answer"],
                       [["a question is out (text and recipient in the private docket)", esc(a.get("sent_on")),
                         esc(a.get("follow_up_by")), esc(a.get("answered_on") or "not yet"), answer_cell(a)]
                        for a in sent]))
    if d.get("law_claims"):
        H.append("<h2>Law claims (for your lawyer to check)</h2>")
        H.append('<p class="meta">Each claim needs its instrument, provision, a short quote, a source and the '
                 'version of the text. A row missing a part is unfinished. What an office does in practice is '
                 'shown as practice and never overrides the text.</p>')
        H.append(table(["Kind", "Instrument", "Provision", "Short quote", "Source", "Version", "Grade", "Note"],
                       [[esc(c.get("kind") or "text") + ("" if all(str(c.get(k) or "").strip() for k in LAW_PARTS)
                                                         else " <b>(unfinished)</b>"),
                         esc(c.get("instrument")), esc(c.get("provision")), esc(c.get("quote")),
                         esc(c.get("source")), esc(c.get("version")), grade_cell(c), esc(c.get("note"))]
                        for c in d["law_claims"]]))

    H.append('<h2 class="sec">What happened, in order</h2>')
    H.append(table(["Date", "Who", "What", "Evidence", "Source basis", "Grade"],
                   [[esc(c.get("date")), esc(c.get("who")), esc(c.get("what")), esc(c.get("evidence")),
                     esc(c.get("basis") or "not recorded"), grade_cell(c)]
                    for c in sorted(d.get("chronology", []), key=lambda c: c.get("date", ""))]))

    H.append('<h2 class="sec">Decisions and why</h2>')
    for a in d.get("decisions", []):
        H.append(f'<div class="box"><h3>{esc(a.get("id"))} · {esc(a.get("date"))} · {esc(a.get("title"))} '
                 f'<span class="ml-chip">{esc(a.get("status"))}</span> {grade_cell(a)} '
                 f'<span class="meta">basis: {esc(a.get("basis") or "not recorded")}</span></h3>')
        rows = [[f"<b>{lab}</b>", esc(a.get(k))] for k, lab in
                (("context", "Context"), ("decision", "Decision"), ("alternatives", "Alternatives"),
                 ("consequences", "Consequences"), ("decided_by", "Decided by"), ("evidence", "Evidence"),
                 ("open_questions", "Open questions"), ("skeptic", "Skeptic check (applied)")) if a.get(k)]
        H.append(table(["", ""], rows))
        H.append("</div>")

    docs = d.get("documents", [])
    H.append('<h2 class="sec">Evidence register</h2>')
    H.append(table(["ID", "Title", "Dated", "Received on", "Read on", "Pages",
                    "SHA-256 (first 12)", "Note"],
                   [[esc(x.get("id")), esc(x.get("title")), esc(x.get("date")),
                     esc(x.get("received_on") or "not recorded"), esc(x.get("read_on")),
                     esc(x.get("pages", "")), f'<code>{E(sha12(x.get("sha")))}</code>',
                     "identity paper: listed only" if x.get("restricted") else esc(x.get("note", ""))]
                    for x in docs] +
                   [[esc(v.get("id")), "Voice note: " + esc(v.get("summary", "")), esc(v.get("time")),
                     "", esc(v.get("read_on")), "", f'<code>{E(sha12(v.get("sha")))}</code>', ""]
                    for v in d.get("voice", [])]))

    H.append('<h2 class="sec">The papers: original, translation, meaning</h2>')
    for x in docs:
        if x.get("restricted"):
            continue
        H.append(f'<div class="box"><h3>{esc(x.get("id"))} · {esc(x.get("title"))}</h3>')
        H.append(f'<p class="meta">{esc(x.get("date"))} · language: '
                 f'{esc(x.get("language"))} · translation {grade(x.get("translation_grade"))}'
                 f'{" checked by " + esc(x.get("translation_checked_by")) if named(x.get("translation_checked_by")) else ""}</p>')
        if images and x.get("image"):
            H.append(img_tag(x["image"], base, f'{x.get("id")} original'))
        rtl = ' class="rtl"' if is_rtl(x.get("original")) else ""
        H.append(table(["Original", "Translation", "What it means"],
                       [[f"<div{rtl}>{para(x.get('original'), True)}</div>", para(x.get("translation"), True),
                         para(x.get("meaning"))]]))
        if x.get("key_facts"):
            H.append(table(["Key fact", "Where", "Grade"],
                           [[esc(k.get("fact")), esc(k.get("where")), grade_cell(k)]
                            for k in x["key_facts"]]))
        if x.get("corrections"):
            H.append('<div class="box corr"><b>Corrections (every finding applied or rejected)</b>')
            H.append(table(["Field", "Was", "Now", "Why", "By", "Result"],
                           [[esc(c.get("field")), esc(c.get("was")), esc(c.get("now")), esc(c.get("why")),
                             esc(c.get("by")), esc(c.get("status"))] for c in x["corrections"]]))
            H.append("</div>")
        if x.get("uncertain"):
            H.append('<p class="meta"><b>Uncertain readings:</b> ' + esc(" · ".join(x["uncertain"])) + "</p>")
        H.append("</div>")

    if d.get("voice"):
        H.append('<h2 class="sec">Voice notes</h2>')
        H.append(table(["ID", "Time", "Speaker", "Transcript", "Translation", "Grade", "Corrections"],
                       [[esc(v.get("id")), esc(v.get("time")), esc(v.get("speaker")),
                         para(v.get("transcript")), para(v.get("translation")),
                         grade(v.get("grade")) + (" checked by " + esc(v.get("checked_by")) if named(v.get("checked_by")) else ""),
                         esc("; ".join(f'{c.get("was")} -> {c.get("now")} ({c.get("status")})'
                                       for c in v.get("corrections", [])))]
                        for v in d["voice"]]))

    H.append('<h2 class="sec">What would make this real</h2>')
    H.append('<p class="meta">Ranked by effect: how many inferred or open lines each paper would settle. '
             'Send what you already hold first (upload a photo, paste the text, export the chat); '
             'ask a helper only for the rest.</p>')
    H.append(table(["#", "Missing", "The paper or reading that settles it", "Who can get it", "How to hand it over",
                    "What it changes", "Priority"],
                   [[str(k), esc(g.get("item")) + (f'<br><span class="meta">{esc(g.get("why"))}</span>' if g.get("why") else ""),
                     esc(g.get("settled_by") or g.get("how")), esc(g.get("who")), esc(g.get("handover")),
                     (f'{g["effect"]} line(s): {esc(g["would_move"])}' if g["effect"] else "no line yet")
                     + (f'<br><span class="meta">{esc(g.get("changes"))}</span>' if g.get("changes") else ""),
                     esc(g.get("priority"))] for k, g in enumerate(rank_gaps(d, base), 1)]))
    settled = [g for g in d.get("gaps", []) if gap_closed(g, d)]
    if settled:
        H.append("<h3>Settled since the first build</h3>")
        H.append(table(["Was missing", "Settled on", "By"],
                       [[esc(g.get("item")), esc(g.get("closed_on")),
                         ("not needed any more: " if g.get("not_needed") else "") + esc(g.get("closed_by"))] for g in settled]))
    waiting = [x for x in d.get("drafts", []) if (x.get("status") or "unsent") in ("waiting", "unsent", "given")]
    if waiting:
        H.append(f'<p class="meta">{len(waiting)} draft(s) waiting, not sent; recipient, channel and text '
                 'are in the private docket.</p>')

    H.append('<h2 class="sec">Who is who, and every channel swept</h2>')
    H.append(table(["Role", "Name", "Last swept (one line per channel; channels stay in the private docket)"],
                   [[esc(c.get("role")), esc(c.get("name")), esc(ch.get("last_swept") or "never")]
                    for c in d.get("cast", []) for ch in (c.get("channels") or [{}])]))
    if d.get("rulings"):
        H.append("<h3>Your standing rulings (applied, not re-argued)</h3>")
        H.append(table(["ID", "Ruling", "Date"], [[esc(r.get("id")), esc(r.get("ruling")), esc(r.get("date"))]
                                                  for r in d["rulings"]]))
    if d.get("goals"):
        H.append("<h3>Goals the missing list is tested against</h3><ul>" +
                 "".join(f"<li>{E(shown(g))}</li>" for g in d["goals"]) + "</ul>")
    restricted = [x for x in docs if x.get("restricted")]
    if restricted:
        H.append("<h3>Identity papers held (listed, never reproduced)</h3>")
        H.append(table(["ID", "What", "Number (last 4 only)", "Where the original is"],
                       [[esc(x.get("id")), esc(x.get("title")), esc(x.get("id_last4")), esc(x.get("held_at"))]
                        for x in restricted]))
    if d.get("versions"):
        H.append("<h3>Earlier versions (kept)</h3>" + table(["Date", "File"], [[esc(v.get("date")), esc(v.get("file"))]
                                                                                for v in d["versions"]]))
    H.append(f'<p class="meta">Built {E(today.isoformat())}. Self-contained page: no scripts, no fonts or '
             'images fetched from anywhere.</p>' + ("" if theirs else '<p class="ml-foot">Missing Links</p>') + "</main></body></html>")
    return "\n".join(H), banners, conf


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("docket_json")
    ap.add_argument("out_html")
    ap.add_argument("--today", help="date to build as (YYYY-MM-DD); default: today")
    ap.add_argument("--stale-days", type=int, default=14)
    ap.add_argument("--no-images", action="store_true", help="leave page images out (smaller file)")
    ap.add_argument("--tokens", help="your own colours: a CSS file that sets colours, nothing else (see look.py)")
    ap.add_argument("--evidence-dir", help="evidence folder to check cited papers in (wins over meta.evidence_dir)")
    a = ap.parse_args(argv)
    try:
        with open(a.docket_json, "rb") as fh:
            raw = fh.read()
        d = json.loads(raw.decode("utf-8-sig"))
        why = docket_shape(d)
        if why:
            raise BadInput(why)
        today = parse_date(a.today, "--today") if a.today else dt.date.today()
        if a.stale_days < 0:
            raise BadInput("--stale-days must be 0 or more")
        if a.tokens and os.path.exists(a.out_html) and os.path.samefile(a.tokens, a.out_html):
            raise BadInput("the page would go into your colours file: give the page another name")
        checks(d)
        if not isinstance(d.get("meta", {}), dict):
            raise BadInput("meta must be an object")
        d.setdefault("meta", {}).pop("_evidence_dir_from_flag", None)
        flag = os.path.abspath(a.evidence_dir) if a.evidence_dir else None
        d = apply_checks(d, os.path.dirname(os.path.abspath(a.docket_json)), flag)
        prime_engine(d)
        page, banners, conf = build(d, os.path.dirname(os.path.abspath(a.docket_json)), today, a.stale_days,
                                    not a.no_images, a.tokens)
    except (OSError, ValueError, BadInput, look.BadInput) as exc:
        print(f"Bad input: {exc}", file=sys.stderr)
        return 2
    except Refused as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 3
    try:
        os.makedirs(os.path.dirname(os.path.abspath(a.out_html)), exist_ok=True)
        with open(a.out_html, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(page)
    except OSError as exc:
        print(f"Could not write the page: {exc}", file=sys.stderr)
        return 2
    digest = hashlib.sha256(raw).hexdigest()
    print(json.dumps({"run_id": digest[:12], "inputs_sha256": digest, "generated_at": today.isoformat(),
                      "out": a.out_html, "documents": len(d.get("documents", [])),
                      "voice": len(d.get("voice", [])), "chronology": len(d.get("chronology", [])),
                      "decisions": len(d.get("decisions", [])), "gaps": len(d.get("gaps", [])),
                      "hearings": len(d.get("hearings", [])), "counsel_dates": len(d.get("counsel_dates", [])),
                      "banners": banners, "confidence": conf,
                      "what_would_make_this_real": [{"rank": k, "item": g.get("item"), "effect": g["effect"],
                                                     "would_move": g["would_move"], "who": g.get("who"),
                                                     "handover": g.get("handover")}
                                                    for k, g in enumerate(rank_gaps(d, os.path.dirname(os.path.abspath(a.docket_json))), 1)]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
