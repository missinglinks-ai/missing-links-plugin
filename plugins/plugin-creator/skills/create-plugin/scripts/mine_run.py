#!/usr/bin/env python3
"""Mine one Claude Code transcript for what a plugin should carry.
    python mine_run.py mine <transcript.jsonl> --out <private folder>

`mine` writes mine.json and mine.md: tool steps, repeated identical calls, failed calls, typed messages that look like
corrections (a lead list, not a verdict) and ones that answered an assistant question. Rows copied into a forked session
count once (by uuid); injected text is dropped. The output holds the person's own words: keep it in a private folder,
never in the plugin. Standard library only. Exit: 0 done, 2 bad input (no user or assistant row is bad input).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from collections import Counter
from pathlib import Path

INJECTED = ("<system-reminder", "<command-", "<local-command", "Caveat:", "[Request interrupted",
            "<task" + "-notification", "This session is being continued", "Base directory for this skill")
CUES = re.compile(r"^\s*(no\b|nope|not that|wrong|that'?s not|don'?t|do not|stop\b|instead\b|actually\b|i meant|"
                  r"you missed|you forgot|again\b|still\b|why did you|undo|revert)|\b(not what i|should have|"
                  r"i said|please redo|try again|that is wrong|isn'?t right|"
                  # a rule given in passing ("Good, never overwrite one"), which reads like praise
                  r"never (?!mind\b)\w+|(?<!as )always \w+|from now on|next time|leave (?:\w+ ){0,3}out)\b", re.I)

def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
    return ""

def read_rows(path: Path) -> list[dict]:
    rows, seen, bad = [], set(), 0
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                bad += 1
                continue
            if not isinstance(row, dict) or not isinstance(row.get("type"), str):
                bad += 1
                continue
            key = row.get("uuid")
            if key:
                if key in seen:
                    continue
                seen.add(key)
            rows.append(row)
    if not any(r["type"] in ("user", "assistant") for r in rows):
        raise ValueError(f"{path.name}: no line is a user or assistant transcript row ({bad} malformed); nothing written")
    return rows

def typed(row: dict) -> str | None:
    """The text a person typed in a user row, or None for tool results and injected text."""
    if row.get("type") != "user" or row.get("isMeta"):
        return None
    c = (row.get("message") or {}).get("content")
    if isinstance(c, list) and any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
        return None
    t = text_of(c).strip()
    return None if not t or t.startswith(INJECTED) else t

def mine(rows: list[dict]) -> dict:
    steps, failed, corrections, supplied = [], [], [], []
    calls = Counter()
    names: dict[str, str] = {}
    asked = False
    for i, row in enumerate(rows):
        if row.get("type") == "assistant":
            parts = (row.get("message") or {}).get("content") or []
            for c in parts if isinstance(parts, list) else []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    full = json.dumps(c.get("input"), sort_keys=True, ensure_ascii=False)
                    names[c.get("id", "")] = c.get("name", "?")
                    steps.append({"n": len(steps) + 1, "tool": c.get("name", "?"), "input": full[:200]})
                    calls[(c.get("name", "?"), full)] += 1  # compared whole; shown cut
            says = text_of(parts).strip()
            asked = says.endswith("?") if says else asked
        elif row.get("type") == "user":
            c = (row.get("message") or {}).get("content")
            for x in c if isinstance(c, list) else []:
                if isinstance(x, dict) and x.get("type") == "tool_result" and x.get("is_error"):
                    failed.append({"tool": names.get(x.get("tool_use_id", ""), "?"), "row": i,
                                   "error": text_of(x.get("content"))[:200]})
            t = typed(row)
            if t:
                if CUES.search(t) and steps:
                    corrections.append({"row": i, "after_step": len(steps), "text": t[:500]})
                elif asked:
                    supplied.append({"row": i, "text": t[:300]})
                asked = False
    waste = [{"tool": k[0], "input": k[1][:200], "times": n} for k, n in calls.items() if n > 1]
    return {"tool_steps": steps, "repeated": sorted(waste, key=lambda w: -w["times"]), "failed": failed,
            "corrections": corrections, "supplied": supplied}

def render(m: dict) -> str:
    out = ["# Run mined (private: holds the person's own words)", "",
           f"{len(m['tool_steps'])} tool steps, {len(m['repeated'])} repeated calls, {len(m['failed'])} failed, "
           f"{len(m['corrections'])} possible corrections, {len(m['supplied'])} facts supplied.", ""]
    for title, key, fmt in (
            ("Possible corrections (read each in context)", "corrections", lambda r: f"- after step {r['after_step']}: {r['text']}"),
            ("Facts the user supplied", "supplied", lambda r: f"- {r['text']}"),
            ("Repeated identical calls (waste?)", "repeated", lambda r: f"- {r['tool']} x{r['times']}: {r['input']}"),
            ("Failed calls", "failed", lambda r: f"- {r['tool']}: {r['error']}")):
        out += [f"## {title}", *(fmt(r) for r in m[key]), ""]
    return "\n".join(out)

# Decided once at import: a folder handle, no-follow opens, and the calls below taking dir_fd (os.replace takes
# src_dir_fd and dst_dir_fd wherever os.rename is listed). Where any is missing (Windows) the same steps run on plain
# paths: the symlink and mode checks stay, but nothing is held open between them.
_DIRFD_OK = (hasattr(os, "O_DIRECTORY") and hasattr(os, "O_NOFOLLOW") and os.rename in os.supports_dir_fd
             and all(f in os.supports_dir_fd for f in (os.open, os.link, os.unlink, os.stat)))
_LOCK = ".mine-write.lock"

def _no_symlinks(out: Path):
    for part in (out, *out.parents):
        if part.is_symlink():
            raise ValueError(f"{part} is a symlink; name a real folder")

def _windows_note(existed: bool, out, nt=None):
    """The one-line notice printed on Windows, where folder and file permissions are not checked; None elsewhere."""
    if not (os.name == "nt" if nt is None else nt):
        return None
    if existed:
        return (f"note: {out} already existed; its access permissions are not checked on Windows, so the reports "
                "are private only if that folder is")
    return f"note: {out} was created inside its parent's permissions; Windows modes are not set, so check who can read it"

def _folder_id(st):
    """(device, inode, creation time or None). Where the inode is 0 the creation time stands in for it: st_birthtime_ns
    where there is one, else st_ctime_ns on Windows (creation time there); None where neither is stable, and then
    only the symlink check remains."""
    born = getattr(st, "st_birthtime_ns", None)
    if born is None and os.name == "nt":
        born = st.st_ctime_ns
    return (st.st_dev, st.st_ino, born)

def _drop_new(out: Path, made):
    """Remove the empty folder this call created, only if the path still names that very folder."""
    try:
        now = os.lstat(out)
        if made and (now.st_dev, now.st_ino) == made:
            os.rmdir(out)  # only ever removes an empty folder
    except OSError:
        pass

def write_private(out: Path, files: dict, force: bool = False):
    """Write the reports into a private folder. A folder this call creates is made with mode 700 (the umask can only
    remove bits; if that leaves the owner without full access the call refuses and removes the empty folder); no folder
    is ever chmodded, and an existing folder is refused when it is not a folder or grants group or other any permission. Refuses a folder that is,
    or sits under, a symlink. Where the platform allows, the folder is opened once and every later step is relative to
    that handle, so nothing is checked and then used by path; otherwise plain paths are used after the same checks, the folder's identity is checked again before every publishing
    step and cleanup (a swap between a re-check and the following call cannot be excluded without folder handles). A
    lock file in the folder refuses a second run at the same time. Each report is written to a new private temp file
    first and published only when all are complete; without force a report that already exists is never replaced. With
    force the earlier reports are kept under backup names until all are published, and a failed call puts every one
    back and removes what it made, so the folder holds the earlier pair, or nothing; when a report cannot be put
    back the error says so and the earlier copy is kept under its backup name."""
    out = Path(os.path.abspath(out))
    _no_symlinks(out)
    created = False
    if not out.exists():
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            os.mkdir(out, 0o700)
            created = True
        except FileExistsError:
            pass
    made = None
    if created and os.name != "nt":  # before opening: a umask can leave the owner unable to open the new folder
        try:
            fresh = os.lstat(out)
            made = (fresh.st_dev, fresh.st_ino)
            low = fresh.st_mode & 0o700 != 0o700
        except OSError:
            low = True
        if low:
            _drop_new(out, made)
            raise ValueError(f"{out} was created under a umask that removes the owner's own access; nothing written")
    dirfd = _DIRFD_OK
    try:
        dfd = os.open(out, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW) if dirfd else None
        if not dirfd and not out.is_dir():
            raise NotADirectoryError(str(out))
    except OSError as exc:
        _drop_new(out, made)
        raise ValueError(f"{out} is not a folder that can be opened ({exc.__class__.__name__}); nothing written") from None
    # relative to the handle where there is one, else plain paths
    p = (lambda n: n) if dirfd else (lambda n: str(out / n))
    dk = {"dir_fd": dfd} if dirfd else {}
    rk = {"src_dir_fd": dfd, "dst_dir_fd": dfd} if dirfd else {}
    lk = {**rk, "follow_symlinks": False} if dirfd else {}
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    tag = f"{os.getpid()}.{os.urandom(4).hex()}"
    temps, backups, new, published, lock = {}, {}, [], [], None
    ident = None
    accepted = False

    def recheck():  # plain paths only: the path must still name the folder checked at the start
        if dirfd or ident is None:
            return
        _no_symlinks(out)
        try:
            now = os.stat(out)
        except OSError:
            now = None
        if now is not None and not ident[1] and ident[2] is not None:  # no inode: compare the creation time instead
            same = (now.st_dev, _folder_id(now)[2]) == (ident[0], ident[2])
        else:
            same = now is not None and (not ident[1] or (now.st_dev, now.st_ino) == ident[:2])
        if not same:
            raise ValueError(f"{out} changed during the write; stopped, nothing more written or deleted by path")
    try:
        if dirfd:  # the path must still name the folder that was opened, or a parent was swapped meanwhile
            _no_symlinks(out)
            try:
                same = os.path.samestat(os.fstat(dfd), os.lstat(out))
            except OSError:
                same = False
            if not same:
                raise ValueError(f"{out} changed while it was being opened; nothing written")
        st = os.fstat(dfd) if dirfd else os.stat(out)
        if not stat.S_ISDIR(st.st_mode):
            raise ValueError(f"{out} is not a folder; nothing written")
        if created and os.name != "nt" and st.st_mode & 0o700 != 0o700:
            _drop_new(out, made)
            raise ValueError(f"{out} was created under a umask that removes the owner's own access; nothing written")
        accepted = True
        note = _windows_note(not created, out)
        if note:
            print(note, file=sys.stderr)
        ident = _folder_id(st)
        if os.name != "nt" and st.st_mode & 0o077:
            raise ValueError(f"{out} lets other people in (mode {st.st_mode & 0o777:o}); name a new folder, or "
                             "tighten this one yourself (chmod 700); nothing written")
        recheck()  # plain paths: a folder swapped before this point gets no lock file
        try:
            os.close(os.open(p(_LOCK), os.O_WRONLY | os.O_CREAT | os.O_EXCL | nofollow, 0o600, **dk))
            lock = _LOCK
        except FileExistsError:
            raise ValueError(f"{out / _LOCK} exists: another run is writing here (or one was killed; remove it "
                             "yourself once you are sure); nothing written") from None
        existing = set()
        for name in files:
            try:
                info = os.stat(p(name), follow_symlinks=False, **dk)
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(info.st_mode):
                raise ValueError(f"{out / name} is a symlink or not a plain file; nothing written")
            if not force:
                raise ValueError(f"{out / name} exists; pass --force to replace it")
            existing.add(name)
        for name, text in files.items():
            tmp = f".{name}.{tag}.tmp"
            recheck()
            fd = os.open(p(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | nofollow, 0o600, **dk)
            temps[name] = tmp
            if hasattr(os, "fchmod"):
                try:
                    os.fchmod(fd, 0o600)  # the umask cuts the mode given to open; a report must stay readable by its owner
                except BaseException:
                    os.close(fd)
                    raise
            with os.fdopen(fd, "w", encoding="utf-8", errors="backslashreplace") as fh:  # half of a cut emoji (\ud83d) as its escape
                fh.write(text)
        for name in existing:  # a second name for the old report, kept until every new one is in place
            bak = f".{name}.{tag}.bak"
            recheck()
            os.link(p(name), p(bak), **lk)
            backups[name] = bak
        try:
            for name in files:
                recheck()
                if force:
                    os.replace(p(temps[name]), p(name), **rk)
                    del temps[name]
                else:
                    try:
                        os.link(p(temps[name]), p(name), **lk)
                    except FileExistsError:
                        raise ValueError(f"{out / name} exists; pass --force to replace it") from None
                published.append(name)
                if name not in backups:
                    new.append(name)
                if not force:
                    recheck()
                    os.unlink(p(temps.pop(name)), **dk)
        except BaseException as exc:
            lost = []
            for i, name in enumerate(published):  # put the earlier pair back, remove what this call created
                try:
                    recheck()
                    if name in backups:
                        os.replace(p(backups[name]), p(name), **rk)
                        del backups[name]
                    elif name in new:
                        os.unlink(p(name), **dk)
                except ValueError:  # the folder changed: touch nothing more by path, name what was left
                    lost.extend(f"{n} (not restored: the folder changed)" for n in published[i:])
                    break
                except OSError as err:
                    lost.append(f"{name} ({err.__class__.__name__}: {err})")
            if lost:  # never hide a mixed pair: keep the earlier copies and say where they are
                kept = ", ".join(backups[n] for n in published if n in backups) or "none"
                for n in published:
                    backups.pop(n, None)
                raise ValueError(f"write failed ({exc}) and could not be undone for: {'; '.join(lost)}; earlier "
                                 f"copies kept in {out} as: {kept}") from exc
            raise
        recheck()
        for name in list(backups):  # the new reports are all in place: an old copy that stays is no failed write
            recheck()
            bak = backups.pop(name)
            try:
                os.unlink(p(bak), **dk)
            except OSError:
                print(f"warning: could not remove the earlier copy {out / bak}; remove it yourself", file=sys.stderr)
    finally:
        for tmp in (*temps.values(), *backups.values(), *([lock] if lock else [])):
            try:
                recheck()  # before each delete: never delete by path in a folder that is no longer the one checked
            except ValueError:
                break
            try:
                os.unlink(p(tmp), **dk)
            except OSError:
                if tmp == lock:
                    print(f"warning: could not remove the lock file {out / lock}; remove it yourself", file=sys.stderr)
        if dirfd:
            os.close(dfd)
        if created and not accepted:
            _drop_new(out, made)

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    mn = sub.add_parser("mine")
    mn.add_argument("transcript", type=Path)
    mn.add_argument("--out", type=Path, required=True)
    mn.add_argument("--force", action="store_true", help="replace mine.json and mine.md if they exist")
    a = ap.parse_args(argv)
    try:
        result = mine(read_rows(a.transcript))
        write_private(a.out, {"mine.json": json.dumps(result, indent=1, ensure_ascii=False), "mine.md": render(result)},
                      a.force)
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        print(f"input: {exc}", file=sys.stderr)
        return 2
    print(f"{len(result['corrections'])} possible corrections, {len(result['repeated'])} repeated calls; "
          f"written to {a.out}")
    return 0

if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")  # a character that the screen cannot show is printed as its escape
    sys.exit(main())
