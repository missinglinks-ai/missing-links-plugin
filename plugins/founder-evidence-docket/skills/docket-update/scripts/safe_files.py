"""How the scripts of this folder save a file: one change at a time, into the file itself, never over somebody else's words.

only_one and put are the same as in ../../matter-docket/scripts/people_papers.py (the two skills can be installed apart).
Not a command. Standard library only; no network.
"""
import contextlib
import hashlib
import os


class Refused(Exception):
    pass


@contextlib.contextmanager
def only_one(path):
    """Hold PATH.saving while a file is read, changed and written: two changes never overwrite each other."""
    if os.path.islink(path):
        raise Refused(f"{path} is a link to somewhere else: name the file itself")
    path = os.path.realpath(path)
    try:
        os.close(os.open(path + ".saving", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    except FileExistsError:
        raise Refused(f"another change is being saved; run this again. If nothing else runs, a save broke off: see {path}.saving, the old text") from None
    try:
        yield path
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(path + ".saving")


def write_whole(fh, data):
    fh.seek(0)
    fh.write(data)
    fh.truncate()
    fh.flush()
    os.fsync(fh.fileno())


def put(path, body, before):
    """Write into the file itself, so that its owner, its group and every access right stay. before is what it held when it was
    read, None for a new file; anything else there now was written by somebody else and stays. When the write fails, the old
    text is put back, and a new file goes away again. Until it is done the old text is in PATH.saving, in case the power goes."""
    data = body.encode("utf-8")
    if before is None:
        try:
            fh = os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR | getattr(os, "O_BINARY", 0), 0o600), "r+b")
        except FileExistsError:
            raise Refused(f"{path} was made by something else meanwhile; run this again") from None
    elif not os.access(path, os.W_OK):
        raise Refused(f"{path} is write-protected; take that off, then run this again")
    else:
        fh = open(path, "r+b")
    try:
        with fh:
            if before is not None and fh.read() != before:
                raise Refused(f"{path} was changed by something else meanwhile; run this again")
            if before is not None:
                with open(path + ".saving", "r+b") as kept:
                    write_whole(kept, before)
            try:
                write_whole(fh, data)
            except BaseException:
                try:
                    write_whole(fh, before or b"")
                except OSError:                                   # neither text could be written: keep the old one
                    os.replace(path + ".saving", path + ".before")
                    raise Refused(f"{path} may be damaged; the text as it was is in {path}.before") from None
                raise
    except BaseException:
        if before is None:
            os.remove(path)
        raise


def signed(page, script):
    """The page with a last line that names the script and the page's own fingerprint."""
    return page + f"\n<!-- {script} {hashlib.sha256(page.encode('utf-8')).hexdigest()} -->\n"


def check_name(out):
    if not os.path.isdir(os.path.dirname(os.path.abspath(out))):
        raise ValueError(f"there is no folder {os.path.dirname(os.path.abspath(out))}")
    if not out.lower().endswith(".md"):
        raise Refused("the page is written only to a file that ends in .md")


def own_page(path, scripts, *records):
    """What the file holds when it is this script's own page as it was written; None when there is no file yet."""
    if not os.path.exists(path):
        return None
    if any(os.path.exists(r) and os.path.samefile(path, r) for r in records):
        raise Refused("that is a record itself; name another file for the page")
    with open(path, "rb") as fh:
        old = fh.read()
    page = old.decode("utf-8", "replace")
    if page not in [signed(page.rpartition("\n<!-- ")[0], script) for script in scripts]:
        raise Refused("that file exists and is not a page of this script as it was written (another file, another case, or changed by hand); name another")
    return old
