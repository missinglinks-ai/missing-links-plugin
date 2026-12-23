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
    rules = json.loads(Path(path).read_text(encoding="utf-8"))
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

def frontmatter(text: str):
    m = re.match(r"---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return None
    out = {}
    for line in m.group(1).splitlines():
        k, sep, v = line.partition(":")
        if sep and not line.startswith((" ", "\t")):
            out[k.strip()] = v.strip().strip("\"'")
    return out

def manifest_of(pkg: Path):
    """(data, None) or (None, why). A symlinked manifest, or folder on the way to it, is checked first and never opened."""
    m = pkg / ".claude-plugin" / "plugin.json"
    if linked(pkg, m):
        return None, "plugin.json, or a folder on the way to it, is a symlink; not read"
    try:
        data = json.loads(m.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, ".claude-plugin/plugin.json is missing"
    except (OSError, ValueError) as exc:
        return None, f"plugin.json does not parse: {exc.__class__.__name__}"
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
        fm = None if linked(pkg, s) else frontmatter(s.read_text(encoding="utf-8", errors="replace"))
        name, desc = (fm or {}).get("name", ""), (fm or {}).get("description", "")
        if fm is None:
            bad.append(f"{s.parent.name}: no frontmatter")
        elif name != s.parent.name or not SKILL_NAME.match(name) or len(name) > 64:
            bad.append(f"{s.parent.name}: name {name!r} must match its folder (lowercase, digits, hyphens, at most 64)")
        elif not desc or len(desc) > 1024:
            bad.append(f"{s.parent.name}: description must be 1 to 1024 characters, is {len(desc)}")
    out.append(("skills-frontmatter", "FAIL" if bad else "PASS", "; ".join(bad) if bad else f"{len(skills)} skill(s) well formed"))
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
        print(f"input: rules unreadable: {exc.__class__.__name__}", file=sys.stderr)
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
    sys.exit(main())
