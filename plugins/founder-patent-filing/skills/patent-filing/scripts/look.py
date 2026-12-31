#!/usr/bin/env python3
"""look.py: one look for every page the Missing Links plugins draw.

    python look.py page.json --agreed [--tokens their.css]

page.json holds words in quotes and whole numbers, and true or false for missing. Of the keys below only title has to be there. What a
part itself needs, a refusal says: it names the keys of that part, with a ? on those that may be left out. The examples are made up.
  tool      the name in the top band                  meta  the date or version beside it
  title     the answer, in one sentence               lede  one or two lines under it
  chain     {"links": [{"t": "Rent and payroll", "s": "confirmed"},
                       {"t": "The client contract", "s": "not signed yet", "missing": true}],
             "say": "A signed contract would settle the date."}
            two to seven links in order: what the answer rests on. At most one is missing: it is drawn broken, in the colour seal,
            which is our red. "c" picks the colour of any other link: c0 to c6, or ink.
  tiles     [{"k": "Runs short", "v": "February 2028", "d": "even odds"}]
  sections  [{"t": "Next 13 weeks", "p": "...", "list": ["..."], "table": {"head": ["Week"], "rows": [["1"]]}}]
  sure      {"level": "high, medium or low", "why": "..."}
  real      [{"what": "...", "paper": "...", "how": "...", "moves": "..."}]  what would make this real, largest first
  note      the small print

Anything else in it is refused: a field that is not named here, even an empty one, a field that stands twice, a word where a list
belongs, a table without rows.
The page goes beside page.json, as a new file under the next free name (page-1.html, page-2.html): nothing is written over. Whoever
can open that folder can open the page, also somebody that a synced or a shared folder lets in. So before each page look who can, tell
the person who that is, or that it cannot be told, and wait for their yes. --agreed says that they were told and said yes to this page,
and without it none is made. A path that leads through a link is refused: the file lies somewhere else then than it seems. What is
printed is the page's number and nothing else, because others may read along, and no refusal says what was typed or where a file lies.
On Windows no page is made: a new file there is open to everybody the folder lets in, also where page.json is not. What is refused
leaves no page.
The page is one file: its colours are inside it, it has no script and it fetches nothing.
That holds for a script that calls page() as well: page() takes what page.json may hold and a file of colours, never markup or styles.
A script that writes its own page can use band() and chain(): words and numbers go through the same check there.
Their own colours win on a screen: --tokens names a file that sets colours and nothing else, :root{--bg:#ffffff;--ink:#101010},
and for a page that is dark at night the same once more inside @media (prefers-color-scheme:dark){...}. Such a page leaves out what
stands for Missing Links: the mark, the line at the foot, and our name in the top band when "tool" gives none. On paper every page
is dark letters on white, whatever their colours are.
Exit codes: 0 ok, 2 bad input. Standard library only.

The original is tools/carry/look.py in the workshop, and tools/carry_look.py makes the plugins' copies of it: change the
original, never a copy.
"""
import argparse
import datetime
import html
import json
import os
import re
import sys
from pathlib import Path

# The colours of the Missing Links design system, by day and by night. The workshop's tests hold them to its tokens.json.
LIGHT = {"bg": "#f3ecdc", "card": "#fbf6ea", "wash": "#e7dcc3", "ink": "#1f2a44", "ink2": "#5b6478", "rule": "#d9cfb8",
         "band": "#1f2a44", "band-ink": "#f3ecdc", "band-ink2": "#b8bfd0", "seal": "#c2412d", "ok": "#3f6b4a", "gold": "#a7741a",
         "c0": "#b9791b", "c1": "#2f6fb5", "c2": "#7b4bb3", "c3": "#1f8a80", "c4": "#cf6f22", "c5": "#4b57c2", "c6": "#3a8a46"}
DARK = {"bg": "#14171f", "card": "#1c2130", "wash": "#272d3d", "ink": "#ece4d1", "ink2": "#a9a493", "rule": "#343a4c", "band": "#0b1120",
        "band-ink": "#f3ecdc", "band-ink2": "#b8bfd0", "seal": "#ef7a62", "ok": "#8cc79a", "gold": "#e0b15a", "c0": "#e6b055",
        "c1": "#79abe8", "c2": "#b693e6", "c3": "#5ccabe", "c4": "#f0a05e", "c5": "#949cf0", "c6": "#86cf8f"}

# Parts every page shares: the top band, the chain, the chips, a table that turns into cards on a phone.
PARTS = """
*,*::before,*::after{box-sizing:border-box}
.ml-band{display:flex;align-items:center;gap:12px;min-height:48px;padding:8px 16px;background:var(--band);color:var(--band-ink)}
.ml-band svg{width:44px;height:22px;flex:none}
.ml-band b,.ml-band span,.ml-chain li{overflow-wrap:anywhere}
.ml-band b{font:400 19px/1.1 var(--font-display)}
.ml-band span{margin-left:auto;font:400 14px/1.3 var(--font-text);color:var(--band-ink2);text-align:right}
.ml-chain{margin:24px 0;break-inside:avoid}
.ml-chain ol{list-style:none;margin:0;padding:9px 0;display:grid}
.ml-chain li{--k:var(--ink);position:relative;display:grid;align-content:center;min-height:66px;margin:0;padding:10px 0 10px 66px;font:400 16px/1.35 var(--font-text);color:var(--ink)}
.ml-chain li:nth-child(5n+2){--k:var(--c1)}.ml-chain li:nth-child(5n+3){--k:var(--c3)}
.ml-chain li:nth-child(5n+4){--k:var(--c0)}.ml-chain li:nth-child(5n){--k:var(--c2)}
.ml-chain li::before,.ml-chain li::after{content:"";position:absolute;left:3px;top:-9px;bottom:-9px;width:44px;border:6px solid var(--k);border-radius:22px;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.ml-chain li::before{background:color-mix(in srgb,var(--k) 13%,transparent)}
.ml-chain li::after{z-index:1;clip-path:inset(calc(100% - 22px) 0 0 50%)}
.ml-chain li.miss{--k:var(--seal)}.ml-chain li.miss::before{border-style:dashed;background:none}
.ml-chain li.miss::after,.ml-chain li:last-child::after{display:none}
.ml-chain small{font-size:14px;color:var(--ink2)}
.ml-chain figcaption{margin:14px 0 0;font:400 20px/1.3 var(--font-display);color:var(--ink);text-wrap:balance}
.ml-chip{display:inline-block;padding:1px 9px;border:1.5px solid var(--k,var(--rule));border-radius:999px;font:700 13px/1.5 var(--font-text);color:var(--ink);white-space:nowrap}
.ml-chip.ok{--k:var(--ok)}.ml-chip.warn{--k:var(--gold)}.ml-chip.open{--k:var(--ink2);border-style:dashed}
.ml-foot{margin:40px 0 0;padding:14px 0 0;border-top:1px solid var(--rule);font:400 14px/1.4 var(--font-text);color:var(--ink2)}
@media (min-width:720px){
 .ml-chain ol{grid-template-columns:repeat(var(--n),minmax(0,1fr));padding:0 10px}
 .ml-chain li{align-content:start;min-height:0;padding:76px 12px 0;text-align:center}
 .ml-chain li::before,.ml-chain li::after{left:-10px;right:-10px;top:3px;bottom:auto;width:auto;height:56px;border-width:7px;border-radius:28px}
 .ml-chain li::after{clip-path:inset(50% 0 0 calc(100% - 26px))}
 .ml-chain figcaption{margin-top:22px;text-align:center;font-size:22px}
}
.ml-scroll{overflow-x:auto}
.ml-cards .n{white-space:nowrap}
@media (max-width:640px){
 table.ml-cards,.ml-cards tbody{display:block}
 .ml-cards thead{display:none}
 .ml-cards tr{display:flex;flex-wrap:wrap;gap:4px 18px;margin:0 0 10px;padding:12px 14px;border:1px solid var(--rule);border-radius:14px;background:var(--card)}
 .ml-cards td{display:block;padding:0;border:0;text-align:left;overflow-wrap:anywhere}
 .ml-cards td.w{flex:1 1 100%}
 .ml-cards td[data-k]::before{content:attr(data-k) ": ";font-weight:700;color:var(--ink2);white-space:normal}
 .ml-cards td>div{display:inline}
}
@media print{.ml-band,.ml-foot{display:none}}
"""
# A whole page made from page.json.
PAGE = """
html{background:var(--bg);-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:400 17px/1.55 var(--font-text);overflow-wrap:break-word}
main{max-width:860px;margin:0 auto;padding:28px 16px 48px}
h1,h2{font-family:var(--font-display);font-weight:400;letter-spacing:-.015em;text-wrap:balance}
h1{margin:0;font-size:clamp(28px,5.5vw,42px);line-height:1.14}
h2{margin:40px 0 10px;font-size:24px;line-height:1.2;break-after:avoid}
p{margin:0 0 12px}main ul{margin:0;padding-left:22px}main ul li{margin:0 0 7px}.lede{margin:12px 0 0;font-size:19px;color:var(--ink2);max-width:36em}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:24px 0}
.tiles div{padding:14px 16px;border:1px solid var(--rule);border-radius:16px;background:var(--card)}
.tiles span,.tiles small{display:block;font-size:14px;line-height:1.4;color:var(--ink2)}
.tiles b{display:block;margin:4px 0;font:400 clamp(21px,5.4vw,25px)/1.15 var(--font-display)}
@media (max-width:501px){.tiles div:last-child:nth-child(odd){grid-column:1/-1}}
table{width:100%;border-collapse:collapse;font-size:15px;line-height:1.45}
th{padding:8px 10px 8px 0;border-bottom:2px solid var(--ink);text-align:left;font-size:14px;vertical-align:bottom}
td{padding:9px 10px 9px 0;border-bottom:1px solid var(--rule);vertical-align:top}
.num{text-align:right;font-variant-numeric:tabular-nums}
ol.real{margin:0;padding:0;list-style:none;counter-reset:r}
ol.real li{counter-increment:r;position:relative;padding:12px 0 12px 40px;border-bottom:1px solid var(--rule);break-inside:avoid}
ol.real li::before{content:counter(r);position:absolute;left:0;top:10px;font:400 24px/1.2 var(--font-display);color:var(--ink2)}
ol.real b,ol.real span{display:block}ol.real span{color:var(--ink2);font-size:15px}
.note{margin-top:28px;font-size:14px;color:var(--ink2)}
@media (min-width:720px){main{padding-top:44px}}
"""
MARK = ('<svg viewBox="0 0 64 32" aria-hidden="true"><g fill="none" stroke="var(--band-ink)" stroke-width="4">'
        '<rect x="2" y="8" width="26" height="16" rx="8"/>'
        '<rect x="19" y="8" width="26" height="16" rx="8" stroke="var(--seal)" stroke-dasharray="5 4"/>'
        '<rect x="36" y="8" width="26" height="16" rx="8"/></g></svg>')
# Their colours file, whole: one block for the day and, if they have one, one for the night. Each line in it sets one colour.
THEIRS = re.compile(r"\s*:root\s*\{([^{}]*)\}\s*(?:@media\s*\(\s*prefers-color-scheme\s*:\s*dark\s*\)\s*\{\s*:root\s*\{([^{}]*)\}\s*\}\s*)?")
COLOUR = re.compile(r"--([a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?)")
LINKS = ("ink", "c0", "c1", "c2", "c3", "c4", "c5", "c6")
# What page.json may hold. "" is words or a whole number, True is true or false, [x] is a list of x. A field with ? may be left out.
SHAPE = {
    "title": "", "tool?": "", "meta?": "", "lede?": "", "note?": "",
    "chain?": {"links": [{"t": "", "s?": "", "c?": "", "missing?": True}], "say?": ""},
    "tiles?": [{"k": "", "v": "", "d?": ""}],
    "sections?": [{"t": "", "p?": "", "list?": [""], "table?": {"head": [""], "rows": [[""]]}}],
    "sure?": {"level": "", "why?": ""},
    "real?": [{"what": "", "paper?": "", "how?": "", "moves?": ""}],
}
# Every word on a page is in one of these inks and stands on one of these three grounds, never on a tint: so these pairs are all.
WORDS_ON = (("ink", "bg"), ("ink", "card"), ("ink2", "bg"), ("ink2", "card"), ("band-ink", "band"), ("band-ink2", "band"))
WINDOWS = os.name == "nt"  # where no page is made: see place()
DATE = re.compile(r"\d{1,2} [A-Z][a-z]+ \d{4}")
NUMBER = re.compile(r"[-+\u2212]?(?:[A-Z]{3} |[^\w\s.,-])?[-+\u2212]?\d[\d,.]*(?: ?(?:%|[A-Z]{3}))?")


class BadInput(ValueError):
    pass


def esc(s):
    return html.escape("" if s is None else str(s), quote=True)


def checked(x, shape, where="page"):
    """x with every word and number in it as text, or refused when it has another shape. Without this a word could be cut up into the
    cells of a row, and a misspelt field would be left out unseen. The message says where and what belongs there, not what stands there."""
    if isinstance(shape, dict):
        known = {k.rstrip("?"): v for k, v in shape.items()}
        filled = {k for k in x if x[k] is not None} if isinstance(x, dict) else set()  # null: left out
        if not {k for k in shape if k[-1] != "?"} <= filled or not set(x) <= set(known):
            raise BadInput(f"{where}: here belong these fields and no others: {', '.join(shape)} (? may be left out)")
        return {k: checked(x[k], known[k], f"{where} > {k}") for k in known if k in filled}
    if isinstance(shape, list):
        if not isinstance(x, (list, tuple)):
            raise BadInput(f"{where}: here belongs a list")
        return [checked(v, shape[0], f"{where} {n}") for n, v in enumerate(x, 1)]
    if type(x) not in ((bool,) if shape is True else (str, int)):
        raise BadInput(f"{where}: here belongs " + ("true or false" if shape is True else "text in quotes, or a whole number"))
    return x if shape is True else str(x)


def once(pairs):
    """A group of fields as the file has it. A field that stands there twice is refused: the first would be lost unseen."""
    if len(dict(pairs)) < len(pairs):
        raise BadInput("one group of fields in the page file has the same field twice")
    return dict(pairs)


def whole(s):
    """Text for a heading, where a date and a word with a hyphen (1 March 2027, year-end, 2025-11) stay on one line."""
    keep = lambda m: f'<span style="white-space:nowrap">{m[0]}</span>' if len(m[0]) < 20 else m[0]  # noqa: E731
    return re.sub(r"\b(?:(?:\d{1,2} )?[A-Z][a-z]+ \d{4}|\w+(?:-\w+)+)", keep, esc(s))


def day(d):
    """A date as people write it: 4 January 2027, or January 2027 when only the month is known. It reads 2027-01-04 and 2027-01 and no other
    form, because which others count as a date differs from one Python to the next."""
    if isinstance(d, datetime.date):
        return f"{d.day} {d:%B %Y}"
    if not re.fullmatch("[0-9]{4}-[0-9]{2}(-[0-9]{2})?", d):
        raise ValueError(f"not a date: {d}")
    first = datetime.date.fromisoformat((d + "-01")[:10])
    return f"{first:%B %Y}" if len(d) == 7 else day(first)


def shine(colour):
    """How much light a colour gives, 0 to 1 (the relative luminance of the W3C)."""
    c = colour[1:] if len(colour) == 7 else "".join(2 * x for x in colour[1:])
    r, g, b = (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in (int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)))
    return .2126 * r + .7152 * g + .0722 * b


def readable(worn):
    """Stops when a word of the page would be too faint to read in these colours."""
    for words, ground in WORDS_ON:
        faint, bright = sorted((shine(worn[words]), shine(worn[ground])))
        if (bright + .05) / (faint + .05) < 4.5:
            raise BadInput(f"with these colours --{words} is too faint to read on --{ground}: it needs 4.5 to 1")


def their_colours(css):
    """Their own colours, as CSS written anew from the names and values in their file, so nothing else in it reaches a page.
    A file that holds anything but colours and comments is refused, and so are colours that would make words on the page too faint to read."""
    may_set = f"may only set {', '.join('--' + k for k in LIGHT)}, each as #rgb or #rrggbb"
    found = THEIRS.fullmatch(re.sub(r"/\*.*?(?:\*/|\Z)", " ", css, flags=re.S))
    if not found:
        raise BadInput("the tokens file may hold only colours: :root{--ink:#101010}, then @media (prefers-color-scheme:dark){:root{...}}. "
                       f"It {may_set}")
    light, dark = {}, {}
    for block, own in zip(found.groups(), (light, dark)):
        for n, line in enumerate(filter(None, map(str.strip, (block or "").split(";"))), 1):
            m = COLOUR.fullmatch(line)
            if not m or m[1] not in LIGHT:  # says where, never what: it may be the wrong file, with something private in it
                raise BadInput(f"entry {n} of the {'night' if own is dark else 'day'} colours in the tokens file is not a colour of the page: it {may_set}")
            own[m[1]] = m[2]
    for worn in [{**LIGHT, **light}] + ([{**DARK, **light, **dark}] if dark else []):  # what a page wears by day, and by night
        readable(worn)
    light, dark = ("".join(f"--{k}:{v};" for k, v in own.items()) for own in (light, dark))
    return f"@media screen{{:root{{{light}}}}}" + (  # never on paper, which has no ground of its own: light letters would vanish there
        f'@media screen and (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{{dark}}}}}'
        f'@media screen{{:root[data-theme="dark"]{{{dark}}}}}' if dark else "")


def tokens(theirs=None):
    """The letters, the colours in light and dark, then the colours in the file named `theirs`, if they gave one.
    :where() gives our colours no weight, so theirs always win; theirs without dark colours give a page that stays light."""
    own = their_colours(Path(theirs).read_text(encoding="utf-8-sig")) if theirs is not None else ""
    paper = dict(LIGHT, bg="#ffffff", card="#ffffff")
    for worn in (LIGHT, DARK, paper):  # ours are held to the same as theirs
        readable(worn)
    block = lambda d: "".join(f"--{k}:{v};" for k, v in d.items())  # noqa: E731
    out = (':where(:root){color-scheme:light;--font-display:"Young Serif",Georgia,"Times New Roman",serif;'
           '--font-text:"Atkinson Hyperlegible",system-ui,-apple-system,"Segoe UI",sans-serif;' + block(LIGHT) + "}\n")
    if not own or "dark" in own:
        dark = f"{{color-scheme:dark;{block(DARK)}}}"
        out += (f'@media (prefers-color-scheme:dark){{:where(:root:not([data-theme="light"])){dark}}}\n'
                f':where(:root[data-theme="dark"]){dark}\n')
    return out + f"@media print{{:where(:root){{color-scheme:light;{block(paper)}}}}}\n{own}\n"


def band(tool, meta=None, mark=True):
    """The top band: the mark, the plugin's name, the date or version. It stays off paper."""
    given = checked({"tool": tool, "meta": meta}, {"tool": "", "meta?": ""}, "band")
    tool, meta = given["tool"], given.get("meta", "")
    try:
        meta = day(meta)
    except ValueError:
        pass  # not a date and nothing else: shown as given
    return f'<header class="ml-band">{MARK if mark else ""}<b>{esc(tool)}</b><span>{esc(meta)}</span></header>'


def chain(links, say=None):
    """What the answer rests on, one link each, with the missing one broken. links: [{"t", "s", "c", "missing"}]."""
    given = checked({"links": links, "say": say}, SHAPE["chain?"], "chain")
    links, say = given["links"], given.get("say")
    if not 2 <= len(links) <= 7:
        raise BadInput("a chain has two to seven links")
    if sum(bool(x.get("missing")) for x in links) > 1:
        raise BadInput("only one link can be the missing one: the one that would settle most")
    if any(x.get("c") not in (None, *LINKS) for x in links):
        raise BadInput("a link's colour must be one of " + ", ".join(LINKS))
    dress = lambda x: " class=miss" if x.get("missing") else f' style="--k:var(--{x["c"]})"' if x.get("c") else ""  # noqa: E731
    rows = "".join(f'<li{dress(x)}><span>{esc(x["t"])}</span>'
                   f'<small>{esc(x.get("s") or ("missing" if x.get("missing") else ""))}</small></li>' for x in links)
    return (f'<figure class="ml-chain" style="--n:{len(links)}"><ol>{rows}</ol>'
            + (f"<figcaption>{whole(say)}</figcaption>" if say else "") + "</figure>")


def fit(text):
    """How a cell sits: a long one takes a whole line of its phone card, a short word or a date never breaks."""
    return "w" if len(text) > 26 else "n" if len(text) < 13 and " " not in text or DATE.fullmatch(text) else ""


def _table(head, rows):
    """A table of plain text, for page(), which has checked it. On a phone each row becomes a card, so nothing slides sideways."""
    if not head or not rows or any(len(r) != len(head) for r in rows):
        raise BadInput("a table has a heading for each column, at least one row, and in each row as many cells as there are headings")
    right = [all(NUMBER.fullmatch(r[i]) or not r[i] for r in rows) for i in range(len(head))]
    cls = lambda i, c="": f'class="{"num" if right[i] else ""} {fit(c)}"'  # noqa: E731
    return ('<div class="ml-scroll"><table class="ml-cards"><thead><tr>' + "".join(f"<th {cls(i)}>{esc(h)}</th>" for i, h in enumerate(head))
            + "</tr></thead><tbody>" + "".join("<tr>" + "".join(
                f'<td {cls(i, c)} data-k="{esc(head[i])}">{esc(c)}</td>' for i, c in enumerate(r)) + "</tr>" for r in rows)
            + "</tbody></table></div>")


def _section(s):
    """A part of the page with a heading, for page(), which has checked it."""
    out = f"<h2>{esc(s['t'])}</h2>" + (f"<p>{esc(s['p'])}</p>" if s.get("p") else "")
    if s.get("table"):
        out += _table(s["table"]["head"], s["table"]["rows"])
    if s.get("list"):
        out += "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in s["list"]) + "</ul>"
    return out


def page(d, theirs=None):
    """The whole page: d holds what page.json may hold, `theirs` is the name of their colours file, if they gave one."""
    d = checked(d, SHAPE)
    sure = d.get("sure")
    if not d["title"].strip():
        raise BadInput("title is empty: say the answer in one sentence")
    if sure and sure["level"] not in ("high", "medium", "low"):
        raise BadInput("sure.level must be high, medium or low")
    body = f"<h1>{whole(d['title'])}</h1>" + (f'<p class="lede">{esc(d["lede"])}</p>' if d.get("lede") else "")
    if d.get("chain"):
        body += chain(d["chain"]["links"], d["chain"].get("say"))
    if d.get("tiles"):
        body += '<div class="tiles">' + "".join(
            f'<div><span>{esc(t["k"])}</span><b>{esc(t["v"])}</b><small>{esc(t.get("d"))}</small></div>' for t in d["tiles"]) + "</div>"
    body += "".join(_section(s) for s in d.get("sections") or [])
    if sure:
        kind = {"high": "ok", "medium": "warn", "low": "open"}[sure["level"]]
        body += f'<h2>How sure this is</h2><p><span class="ml-chip {kind}">{sure["level"]}</span> {esc(sure.get("why"))}</p>'
    if d.get("real"):
        body += '<h2>What would make this real</h2><ol class="real">' + "".join(
            f'<li><b>{esc(r["what"])}</b>' + "".join(f"<span>{esc(r[k])}</span>" for k in ("paper", "how", "moves") if r.get(k))
            + "</li>" for r in d["real"]) + "</ol>"
    if d.get("note"):
        body += f'<p class="note">{esc(d["note"])}</p>'
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{esc(d['title'])}</title><style>{tokens(theirs)}{PARTS}{PAGE}</style></head><body>"
            f'{band(d.get("tool") or ("" if theirs else "Missing Links"), d.get("meta"), mark=not theirs)}<main>{body}'
            + ("" if theirs else '<footer class="ml-foot">Missing Links</footer>') + "</main></body></html>")


def place(source, agreed):
    """The file a page is drawn from, or a refusal when none may go beside it. agreed: the person was told who can open that folder, and so the page,
    or that it cannot be told, and said yes to this page."""
    if WINDOWS:
        raise BadInput("on Windows no page is made: a new file there is open to everybody the folder lets in, and this script cannot see who that is")
    real = os.path.realpath(source)
    if real != os.path.abspath(source):
        raise BadInput("the way to that file leads through a link, so it lies somewhere else than it seems: name it by the place where it really lies")
    if not agreed:
        raise BadInput("a page is a new file beside that one, and whoever can open the folder can open the page: look who can, tell the person, and add --agreed when they say yes")
    return Path(real)


def show(doc, source, agreed):
    """Put the page beside the file it was drawn from, as a new file under the next free name, and print its number: the name can tell whose it is.
    When it cannot be finished, on a full disk say, or its number cannot be printed, the file goes again, and what went wrong is said without the name.
    A letter outside plain ASCII goes in as its number (&#233;), so no program can spoil it."""
    source, n = place(source, agreed), 1
    while True:
        new = source.with_name(f"{source.stem}-{n}.html")
        try:
            made = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # never over a file, and never through a link
            break
        except FileExistsError:
            n += 1
        except OSError:
            raise BadInput("the page could not be written beside that file") from None
    try:
        with os.fdopen(made, "w", encoding="ascii") as f:
            f.write(doc.encode("ascii", "xmlcharrefreplace").decode("ascii") + "\n")
        print(f"page {n}", flush=True)
    except (OSError, ValueError):  # a ValueError when there is nowhere left to print to
        os.unlink(new)  # nobody else's: it was made here, a moment ago
        raise BadInput("the page could not be finished, so there is none") from None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    ap.error = lambda _: ap.exit(2, "Bad input: that is not how this command goes: --help shows it\n")  # argparse would say back what was typed
    ap.add_argument("page_json")
    ap.add_argument("--agreed", action="store_true", help="the person was told who can open the folder of page.json, and so the page, or that it cannot be told, and said yes to this page")
    ap.add_argument("--tokens", help="their own colours: a CSS file that sets colours and nothing else")
    a = ap.parse_args(argv)
    try:
        source = place(a.page_json, a.agreed)  # before a word of it is read
        show(page(json.loads(source.read_text(encoding="utf-8-sig"), object_pairs_hook=once), a.tokens), source, a.agreed)
    except (OSError, ValueError, RecursionError) as e:  # a file that cannot be read: why, without its name
        print("Bad input: " + (str(e) if isinstance(e, BadInput) else f"{type(e).__name__}: {e.strerror if isinstance(e, OSError) else e}"), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
