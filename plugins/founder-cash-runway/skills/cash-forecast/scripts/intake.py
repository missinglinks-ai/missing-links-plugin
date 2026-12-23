"""Document intake for cashplan: file an upload, checksum it, and record the balance it shows, in one step.

Used by cashplan.py (`cashplan.py intake ...`); not run on its own.

Store layout (private, on the user's own machine):
  <store>/<institution-slug>/<received YYYY-MM-DD>/
      <original name>      byte-for-byte copy, never altered
      <original name>.txt  optional text copy written from reading the document
      PROVENANCE.txt       one `source:` line per filed document, plus `reading:` lines (a log
                           that grows, so it is never checksummed)
      SHA256SUMS           `<sha256> *<name>` for each document and text copy intake wrote
  <store>/index.jsonl      derived from the folders; rebuilt on every change

A folder that predates this tool is honoured as it is: intake only reads it (its SHA256SUMS,
or older per-file `<name>.sha256` files) and never rewrites its checksum list.

One step, all or nothing: everything is checked first, then the document is filed, then the
reading is recorded through the same code path as `record`. If recording fails, everything
this call wrote is put back, so the store is byte-identical to before.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
from pathlib import Path

import cashplan as cp

SUMS, PROV, INDEX, SIDE = "SHA256SUMS", "PROVENANCE.txt", "index.jsonl", ".sha256"
SUM_LINE = re.compile(r"^([0-9a-f]{64}) [ *](.+)$")


def slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    if not s:
        raise cp.BadInput("--institution needs letters or digits")
    return s


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def read_sums(folder: Path) -> dict:
    """Name -> sha256 from SHA256SUMS, plus older per-file `<name>.sha256` files."""
    out = {}
    f = folder / SUMS
    if f.exists():
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            m = SUM_LINE.match(line.strip())
            if m:
                out[m.group(2)] = m.group(1)
    for side in folder.glob("*" + SIDE):
        m = re.match(r"([0-9a-f]{64})", side.read_text(encoding="utf-8", errors="replace").strip())
        if m:
            out.setdefault(side.name[: -len(SIDE)], m.group(1))
    return out


def add_sums(folder: Path, names):
    """Add lines for the files this call wrote. Every line already there stays byte for byte."""
    names = sorted(n for n in names if n != PROV)
    f = folder / SUMS
    raw = f.read_bytes() if f.exists() else b""
    listed = read_sums(folder) if raw else {}
    if any(n in listed for n in names):  # a listed name whose file had gone: refresh that line only
        kept = [ln for ln in raw.decode("utf-8").splitlines()
                if not ((m := SUM_LINE.match(ln.strip())) and m.group(2) in names)]
        raw = ("\n".join(kept) + "\n").encode("utf-8") if kept else b""
    if raw and not raw.endswith(b"\n"):
        raw += b"\n"
    f.write_bytes(raw + "".join(f"{sha256(folder / n)} *{n}\n" for n in names).encode("utf-8"))


def is_text_copy(name: str, listed) -> bool:
    """`<doc>.txt`, `<doc stem>.txt` or `<doc stem>.raw.txt` beside a listed document."""
    if not name.endswith(".txt"):
        return False
    base = name[:-4]
    stems = {Path(n).stem for n in listed}
    return base in listed or base in stems or (base.endswith(".raw") and base[:-4] in stems)


def _clean(v) -> str:
    return str(v).replace("|", "/").replace("\n", " ").strip()


def _fields(line: str) -> dict:
    out = {}
    for part in line.split(" | "):
        k, _, v = part.partition(": ")
        out[k.strip()] = v.strip()
    return out


def folders(store: Path):
    """Every filed folder: one holding a SHA256SUMS or older per-file `<name>.sha256` files."""
    if not store.exists():
        return []
    return sorted({p.parent for p in store.rglob(SUMS)} | {p.parent for p in store.rglob("*" + SIDE)})


def rebuild_index(store: Path) -> list:
    rows = []
    for folder in folders(store):
        listed = read_sums(folder)
        prov = (folder / PROV).read_text(encoding="utf-8").splitlines() if (folder / PROV).exists() else []
        sources = {}
        readings = {}
        for line in prov:
            if line.startswith("source: "):
                f = _fields("from: " + line[len("source: "):])
                sources[f.get("file")] = f
            elif line.startswith("reading: "):
                f = _fields(line[len("reading: "):])
                readings.setdefault(f.get("file"), []).append(
                    {"account": f.get("account"), "balance": f.get("balance"), "as_of": f.get("as_of"),
                     "run_id": f.get("run")})
        docs = {n: h for n, h in listed.items() if n != PROV}
        for name in sorted(docs):
            if is_text_copy(name, {n for n in docs if n != name}):
                continue
            src = sources.get(name, {})
            period = src.get("period")
            rows.append({"sha256": listed[name], "institution": folder.parent.name, "received": folder.name,
                         "name": name, "path": (folder / name).relative_to(store).as_posix(),
                         "bytes": (folder / name).stat().st_size if (folder / name).exists() else None,
                         "period": period.split(" to ") if period else None,
                         "text_copy": name + ".txt" if name + ".txt" in listed else None,
                         "from": src.get("from"), "readings": readings.get(name, [])})
    return rows


def write_index(store: Path):
    rows = rebuild_index(store)
    (store / INDEX).write_bytes("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode("utf-8"))
    return rows


def find_hash(store: Path, digest: str):
    for folder in folders(store):
        for name, h in read_sums(folder).items():
            if h == digest and name != PROV:
                return folder / name
    return None


class Txn:
    """Remember every file and folder this call touches, so a failure puts them all back."""

    def __init__(self):
        self.saved, self.made = {}, []

    def touch(self, path: Path):
        path = Path(path)
        if path not in self.saved:
            self.saved[path] = path.read_bytes() if path.exists() else None

    def mkdir(self, path: Path):
        missing = []
        p = Path(path)
        while not p.exists():
            missing.append(p)
            p = p.parent
        path.mkdir(parents=True, exist_ok=True)
        self.made += reversed(missing)

    def rollback(self):
        for path, data in self.saved.items():
            if data is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(data)
        for d in reversed(self.made):
            try:
                d.rmdir()
            except OSError:
                pass


def coverage_gaps(store: Path, account: str, today: dt.date) -> list:
    """Stretches of the last 12 months that no filed statement for this account covers."""
    if not (store / INDEX).exists():
        return []
    spans = []
    for line in (store / INDEX).read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("period") and any(x.get("account") == account for x in r.get("readings", [])):
            spans.append(tuple(cp.day(x, "period") for x in r["period"]))
    if not spans:
        return []
    start = cp.add_months(today, -12) + dt.timedelta(days=1)
    end = min(today, max(b for _, b in spans))
    gaps, cursor = [], start
    for a, b in sorted(spans):
        if b < cursor:
            continue
        if a > cursor:
            gaps.append((cursor, min(a - dt.timedelta(days=1), end)))
        cursor = max(cursor, b + dt.timedelta(days=1))
    if cursor <= end:
        gaps.append((cursor, end))
    return [{"account": account, "from": a.isoformat(), "to": b.isoformat(),
             "ask": f"no statement on file covers {a.isoformat()} to {b.isoformat()}"} for a, b in gaps if a <= b]


def verify(store: Path) -> tuple:
    """Re-hash every filed folder. PROVENANCE.txt and the checksum files themselves are not
    documents; an unlisted text copy of a listed document is reported, not counted a problem."""
    report, clean = [], True
    for folder in folders(store):
        listed = {n: h for n, h in read_sums(folder).items() if n != PROV}
        present = {p.name for p in folder.iterdir() if p.is_file() and p.name not in (SUMS, PROV)
                   and not p.name.endswith(SIDE)}
        changed = sorted(n for n in listed if n in present and sha256(folder / n) != listed[n])
        missing = sorted(n for n in listed if n not in present)
        loose = sorted(present - set(listed))
        copies = [n for n in loose if is_text_copy(n, listed)]
        unlisted = [n for n in loose if n not in copies]
        state = "OK" if not (changed or missing or unlisted) else "PROBLEM"
        clean &= state == "OK"
        report.append({"folder": folder.relative_to(store).as_posix(), "status": state, "changed": changed,
                       "missing": missing, "unlisted": unlisted, "text_copies_not_checksummed": copies})
    return report, clean


def _target_name(folder: Path, name: str) -> str:
    if not (folder / name).exists():
        return name
    stem, suf, n = Path(name).stem, Path(name).suffix, 2
    while (folder / f"{stem}-{n}{suf}").exists():
        n += 1
    return f"{stem}-{n}{suf}"


def run(args) -> tuple:
    """Returns (command result, findings, exit code, input paths)."""
    import confidence as conf
    today = cp.day(args.today, "--today")
    plan_path = Path(args.plan) if args.plan else None
    if not (args.store or plan_path):
        raise cp.BadInput("intake needs --store, or --plan to keep documents beside it")
    store = Path(args.store) if args.store else plan_path.parent / "documents"
    if args.verify:
        report, clean = verify(store)
        return {"store": str(store), "folders": report, "clean": clean}, [], 0 if clean else 3, []

    # ---- check everything before touching anything
    for need in ("file", "institution", "from_"):
        if not getattr(args, need):
            raise cp.BadInput(f"intake needs --{need.rstrip('_')}")
    src = Path(args.file)
    if src.is_symlink() or not src.is_file():
        raise cp.BadInput(f"--file must be a regular file, not a link or a folder: {src}")
    if src.stat().st_size == 0:
        raise cp.BadInput(f"--file is empty: {src}")
    if args.text and (Path(args.text).is_symlink() or not Path(args.text).is_file()):
        raise cp.BadInput("--text must be a regular file")
    received = cp.day(args.received or args.today, "--received")
    period = None
    if args.period_from or args.period_to:
        if not (args.period_from and args.period_to):
            raise cp.BadInput("give both --period-from and --period-to")
        period = (cp.day(args.period_from, "--period-from"), cp.day(args.period_to, "--period-to"))
        if period[1] < period[0]:
            raise cp.BadInput("--period-to is before --period-from")
    plan, findings = None, []
    if args.account:
        if re.fullmatch(r"\d{8,}", args.account):
            raise cp.BadInput("--account is the plan's own account id, never an account number")
        if not plan_path or args.balance is None or not args.as_of:
            raise cp.BadInput("recording a reading needs --plan, --account, --balance and --as-of")
        plan = cp.Plan(cp.read_json(plan_path), today)
        plan.path = str(plan_path)
        findings = cp.check(plan)
        if cp.refusals(findings, cp.ACCOUNT_REFUSALS):
            raise cp.Refused(findings)
        if not any(str(a.get("id")) == args.account for a in plan.accounts):
            raise cp.BadInput(f"no account {args.account!r} in the plan")
        if cp.day(args.as_of, "--as-of") > today:
            raise cp.BadInput("--as-of cannot be after the date of read")
        if args.grade not in cp.GRADES:
            raise cp.BadInput("--grade must be confirmed, inferred or open")
        cp.money(args.balance, "--balance")
        args.out = args.out or str(plan_path)
        args.register = args.register or str(plan_path.parent / "register.jsonl")

    digest = sha256(src)
    inputs = [str(src)] + ([str(plan_path)] if plan else [])
    args._run_id = cp.new_run_id("intake", cp.sha256_files(inputs), args)
    txn = Txn()
    try:
        existing = find_hash(store, digest)
        written = []
        if existing:
            folder, name, filed = existing.parent, existing.name, False
        else:
            folder = store / slug(args.institution) / received.isoformat()
            txn.mkdir(folder)
            name = _target_name(folder, src.name)
            txn.touch(folder / name)
            shutil.copyfile(src, folder / name)
            written.append(name)
            if args.text:
                txn.touch(folder / (name + ".txt"))
                shutil.copyfile(args.text, folder / (name + ".txt"))
                written.append(name + ".txt")
            txn.touch(folder / PROV)
            with open(folder / PROV, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(f"source: {_clean(args.from_)} | received: {received.isoformat()} | file: {name}"
                         + (f" | period: {period[0].isoformat()} to {period[1].isoformat()}" if period else "")
                         + "\n")
            filed = True
        rel = (folder / name).relative_to(store).as_posix()
        result = {"filed": filed, "already_filed": None if filed else
                  f"already filed on {folder.name} at {rel}", "path": rel, "sha256": digest,
                  "store": str(store)}
        code = 0
        if args.account:
            args.source = f"{rel} (sha256 {digest[:12]})"
            for p in (args.out, args.register):
                txn.touch(Path(p))
            rec = conf.record(plan, args, findings)
            if rec.get("held"):
                txn.rollback()
                return ({"filed": False, "rolled_back": True, "why": "the reading was refused, so nothing was kept",
                         "record": rec}, findings, 3, inputs)
            txn.touch(folder / PROV)
            with open(folder / PROV, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(f"reading: file: {name} | account: {args.account} | balance: {rec['reading']['value']} | "
                         f"as_of: {rec['reading']['as_of']} | run: {args._run_id[0]}\n")
            result.update({"reading": rec["reading"], "previous": rec["reading"]["previous"],
                           "difference": rec["gap"], "before": rec["before"], "after": rec["after"],
                           "plan_written": rec["plan_written"], "register": rec["register"]})
        else:
            result["note"] = "filed; no balance recorded" if filed else "already filed; no balance recorded"
        if written:  # an already-filed document leaves its folder's checksum list as it was
            txn.touch(folder / SUMS)
            add_sums(folder, written)
        txn.touch(store / INDEX)
        write_index(store)
        if args.account and period:
            result["coverage_gaps"] = coverage_gaps(store, args.account, today)
        return result, findings, code, inputs
    except BaseException:
        txn.rollback()
        raise


def add_parser(sub):
    p = sub.add_parser("intake", help="File an uploaded document (checksummed, never altered) and record "
                                      "the balance it shows, in one step; or --verify the store",
                       description=__doc__.split("\n\n")[0])
    p.add_argument("--file", help="the uploaded document")
    p.add_argument("--institution", help="the bank or broker named on the document itself")
    p.add_argument("--from", dest="from_", help="who gave it and how, in plain words")
    p.add_argument("--store", help="the document store (default: documents beside the plan)")
    p.add_argument("--received", help="date received (default: --today)")
    p.add_argument("--text", help="a text copy written from reading the document, filed beside it")
    p.add_argument("--period-from")
    p.add_argument("--period-to")
    p.add_argument("--plan", help="the plan file; needed only to record a reading")
    p.add_argument("--account", help="the plan's account id (never an account number)")
    p.add_argument("--balance")
    p.add_argument("--as-of")
    p.add_argument("--basis", choices=("statement", "live"), default="statement")
    p.add_argument("--grade", default="confirmed")
    p.add_argument("--words", default=None)
    p.add_argument("--reconciled-on", default=None)
    p.add_argument("--replace", action="store_true")
    p.add_argument("--out", help="where to write the updated plan (default: the plan itself)")
    p.add_argument("--register", help="the reading register (default: register.jsonl beside the plan)")
    p.add_argument("--verify", action="store_true", help="re-hash every filed file against its SHA256SUMS")
    p.add_argument("--today", default=dt.date.today().isoformat())
    p.add_argument("--table", action="store_true")
    return p
