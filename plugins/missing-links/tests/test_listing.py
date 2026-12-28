#!/usr/bin/env python3
"""Directory-listing checks that need no outside tool: every skill says which tools it relies on,
and the README names every host that the host reader below finds in the plugin's manifest or server file.

  python3 plugins/missing-links/tests/test_listing.py
"""
import json
import re
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
ROOT = PLUGIN.parents[1]
DECLARED = PLUGIN / "skills" / "missing-links-reconcile" / "references" / "declared.json"
MIRROR_LIST = ROOT / "tools" / "public-mirror-paths.txt"
# The Directory edition: chat-only, with no code, no connector, no page kit, no report rule and no record.
DIRECTORY = ROOT / "directory" / "missing-links"
DIRECTORY_KIT = DIRECTORY / "skills/missing-links-pages"

BUILTIN = re.compile(r"Bash|Read|Write|Edit|MultiEdit|Grep|Glob|WebFetch|WebSearch|AskUserQuestion|TodoWrite|Task|NotebookEdit")
LABEL = re.compile(r"(?:\*\*Tools:\*\*|Tools:)(.*)")
# A label line: its first letters (A to Z, in any case) are 'tools', written together, and a colon comes before any
# other letter A to Z, whatever other characters stand around the word. Case is folded in ASCII only (re.A), so no
# character outside A to Z stands in for a letter of 'tools'.
ANY_LABEL = re.compile(r"[^A-Za-z]*tools[^A-Za-z]*:", re.I | re.A)
# A title line: one hash, one space, then a letter or a digit, with no backtick and no '<' on the line. So it
# cannot start a code span or a comment, and it is never an empty heading.
TITLE = re.compile(r"# [A-Za-z0-9][^`<]*")
ITEM = r"`[^`\s]+`(?: connector)?"
TOOLS_LIST = re.compile(r" %s(?:(?:, and |, | and )%s)*\.?" % (ITEM, ITEM))
ITEM_PARTS = re.compile(r"`([^`\s]+)`( connector)?")
# An address, read from its '://': the last character of a scheme (a letter, a digit, '+', '.' or '-') right before
# it, then a user part ending in '@' if there is one, then the host. Neither part can hold a '/', so a match never
# reaches the '://' of a later address.
URL = re.compile(r"(?<=[A-Za-z0-9+.\-])://(?:[A-Za-z0-9._~%:\-]*@)?([A-Za-z0-9.\-]*)")


def split(text):
    m = re.match(r"---\r?\n(.*?)\r?\n---\r?\n(.*)", text, re.S)
    return (m.group(1), m.group(2)) if m else ("", text)


def declared_connectors():
    """The connectors this plugin uses and the tools each one gives, as its own declared state lists them."""
    connectors = json.loads(DECLARED.read_text(encoding="utf-8"))["connectors"]
    return sorted(connectors), sorted({t for c in connectors.values() for t in c.get("tools") or []})


def bundled_files():
    """The files that are third-party copies pinned by their sha256 in tests/bundled.json, for the onboarding.
    test_one_onboarding.py proves each against its upstream file, so no line of ours can be added to one."""
    sources = json.loads((PLUGIN / "tests" / "bundled.json").read_text(encoding="utf-8"))["sources"]
    return {rel for s in sources for rel in s.get("files", {})}


def unchanged_bundled_files():
    """The bundled copies that keep their upstream bytes: no line of them is ours, so a finding in one is listed, not fixed."""
    sources = json.loads((PLUGIN / "tests" / "bundled.json").read_text(encoding="utf-8"))["sources"]
    return {rel for s in sources for rel, pin in s.get("files", {}).items() if "changed" not in pin}


def shipped_files():
    """Every file the public mirror ships (tools/public-mirror-paths.txt), and every file either edition holds on disk,
    so a file that is not on the list yet is read too. Paths are from the repository root."""
    listed = set(MIRROR_LIST.read_text(encoding="utf-8").split())
    on_disk = {path.relative_to(ROOT).as_posix() for edition in (PLUGIN, ROOT / "directory" / "missing-links")
               for path in edition.rglob("*") if path.is_file() and "__pycache__" not in path.parts}
    return sorted(listed | on_disk)


def bundled_copies():
    """The skills whose SKILL.md is a bundled copy."""
    return sorted(rel.split("/")[1] for rel in bundled_files() if re.fullmatch(r"skills/[^/]+/SKILL\.md", rel))


def body_lines(body):
    """The lines of a skill body as Markdown counts them: only a line feed or a carriage return ends a line."""
    return re.split(r"\r\n|\n|\r", body)


def tools_line(body):
    """What follows the label on the skill's tools line, or None when the skill has no tools line where one counts.
    It counts in one place only. The body opens with empty lines at most, then a '# ' title line, then one
    empty line, then the tools line starting in the first column, then an empty line or the end of the file. Nothing
    can stand before it there that would make it a code example, a comment or a quotation, and no line can run on
    from it, so this check never has to read Markdown. A skill with another line that is a label line (its
    first letters A to Z are 'tools' written together, in any case, and a colon comes before any other letter A to
    Z) has no tools line either. The check does not count the skill's headings and reads nothing else in the skill:
    a tools list worded another way further down is for the person who reviews the change."""
    lines = body_lines(body)
    top = next((i for i, line in enumerate(lines) if line != ""), None)
    if top is None or not TITLE.fullmatch(lines[top]) or lines[top + 1:top + 2] != [""]:
        return None
    at = top + 2
    m = LABEL.fullmatch(lines[at]) if at < len(lines) else None
    if not m or lines[at + 1:at + 2] not in ([], [""]):
        return None
    if any(ANY_LABEL.match(line) for i, line in enumerate(lines) if i != at):
        return None
    return m.group(1)


def tools_named(value, connectors, tools):
    """The names a tools line lists, or none when the line is not the fixed list or lists a name the plugin does
    not have. The fixed list is names in backticks joined by commas or 'and', with one full stop at most. A tool is
    `Name`: a built-in tool or a tool a declared connector gives, under the name the connector declares. A connector is its declared
    `name` followed by the word connector. No other word fits on the line, so the line has no room to say that a
    tool goes unused; what each tool is for is written in the lines below it. The check reads the shape of the
    line. It cannot know whether the skill really uses what the line lists."""
    if value is None or not TOOLS_LIST.fullmatch(value):
        return []
    names = []
    for name, connector in ITEM_PARTS.findall(value):
        if connector:
            known = name in connectors
        else:
            known = bool(BUILTIN.fullmatch(name)) or name in tools
        if not known:
            return []
        names.append(name)
    return names


def names_tools(body, connectors, tools):
    return bool(tools_named(tools_line(body), connectors, tools))


def name_part(ch):
    """A character that may belong to a host name: a letter A to Z, a digit, '-', '_', or any character outside ASCII
    (a letter of another alphabet, or a full stop of another script that a browser reads as a dot)."""
    return not ch.isascii() or ch.isalnum() or ch in "-_"


def names_host(text, host):
    """The host is in the text as a whole name: not as part of a longer one, and not another name on the same domain.
    Case is folded in ASCII only (re.A), so no character outside A to Z stands in for a letter of the host. Each place
    the host stands is read on its own. It is part of a longer name when the character before it is a name character
    or a '.', or the character after it is a name character, or a '.' with a name character after that. A '.' with
    anything else after it is the full stop of a sentence."""
    for m in re.finditer("(?=" + re.escape(host) + ")", text, re.I | re.A):
        before, after = text[m.start() - 1:m.start()], text[m.start() + len(host):m.start() + len(host) + 2]
        if before and (name_part(before) or before == "."):
            continue
        if after[:1] and (name_part(after[:1]) or (after[:1] == "." and after[1:] != "" and name_part(after[1:]))):
            continue
        return True
    return False


def strings_in(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from strings_in(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings_in(value)


def hosts_in(json_text):
    """The hosts a JSON file points at. The file is parsed first, so an address written with escaped slashes or
    escaped characters is read like any other. Each '://' with a letter, a digit, '+', '.' or '-' right before it
    starts an address, read on its own. A user part (letters A to Z, digits and '.', '_', '~', '%', ':' or '-', then
    '@') is skipped. The host is the run of letters A to Z, digits, '.' and '-' that follows, in small letters, with the
    dots at its end taken off (the full stop of a sentence). Any other character ends the host: a ':' before a port,
    a '/', a bracket, a comma, a space. The path is not read, so two addresses written together are read as two.
    The reader does not:
    - find an address with no '://' (a bare domain, a 'mailto:' address): it gives no host for it;
    - read a host in square brackets (an IPv6 address): it gives no host for it;
    - read a host past a '_' or a letter outside A to Z: the host it gives ends there;
    - skip a user part that holds any other character (such as ';'): the host is then read from the start of that
      user part, by the rule above;
    - part a host from a scheme written straight after it with nothing between ('one.example.comhttps://...'): the
      first host it gives then ends with that scheme's letters, and the second address is still read."""
    hosts = set()
    for text in strings_in(json.loads(json_text)):
        for host in URL.findall(text):
            host = host.rstrip(".").lower()
            if host:
                hosts.add(host)
    return hosts


def declared_hosts():
    hosts = set()
    for rel in (".claude-plugin/plugin.json", ".mcp.json"):
        hosts |= hosts_in((PLUGIN / rel).read_text(encoding="utf-8"))
    return hosts


PLANTED = (["atlas", "missing-links", "exa-decisions", "storage"], ["web_search_advanced_exa"])


class Listing(unittest.TestCase):
    def test_every_skill_opens_with_a_tools_line_in_the_fixed_shape(self):
        """Every skill of ours opens with a tools line. A bundled copy (bundled_copies) keeps its upstream bytes, so it
        has none; it ships in the marketplace edition only, and the directory edition, the one the directory lists,
        carries none of them."""
        connectors, tools = declared_connectors()
        self.assertTrue(connectors and tools, "the declared state lists no connector or no connector tool")
        copies = bundled_copies()
        listed = {s.parent.name for s in (PLUGIN.parents[1] / "directory" / "missing-links").glob("skills/*/SKILL.md")}
        self.assertEqual(sorted(listed & set(copies)), [], "bundled copies in the directory edition")
        skills = sorted(s for s in PLUGIN.glob("skills/*/SKILL.md") if s.parent.name not in copies)
        self.assertTrue(skills, "no skill found to check")
        bare = [s.parent.name for s in skills
                if not names_tools(split(s.read_text(encoding="utf-8"))[1], connectors, tools)]
        self.assertEqual(bare, [], "skills whose first line under the title is not a tools line in the fixed shape "
                                   "(**Tools:** `Read`, `Glob` and `storage` connector.): %s" % bare)

    def test_the_tools_line_is_a_fixed_list_and_nothing_else(self):
        for value in [
            None, "", " ", " Read the next section.", " whatever is to hand.", " no connector is used",
            " a connector.", " the `storage` connector.", " the person's storage connector.",
            " `Read` is not used here.", " none of the following tools are used: `Read`, `Write`",
            " use `Read` without a connector.", " `Read`. Not used.", " `Read` (never).", " `Read`, never `Write`.",
            " not `Read`.", " `Read` or `Glob`.", " `Read`, .", " `Read` and.", " `Read`..", " `Read`. ",
            "`Read`.", "  `Read`.", " `Read`,`Glob`.", " `Read` `Glob`.", " `Read`\tand `Glob`.", " ``Read``.",
            " `read`", " `run_file`", " `Read`, `run_file`.", " `Read` connector.", " `Read`, `Glob` connector.",
            " `storage`.", " `web_search_advanced_exa` connector.", " `Storage` connector.", " `storage` connectors.",
            " `storage`  connector.", " `exa decisions` connector.", " `Read`\nand `Glob`.",
            " `mcp__exa__search` and `Bash`.", " `mcp__storage__read`.", " `mcp__exa-decisions__web_search_advanced_exa`.",
        ]:
            self.assertEqual(tools_named(value, *PLANTED), [], value)
        for value, names in [
            (" `Read`.", ["Read"]),
            (" `Read`", ["Read"]),
            (" `Read`, `Glob` and `Grep`.", ["Read", "Glob", "Grep"]),
            (" `Read`, `Glob`, and `Grep`", ["Read", "Glob", "Grep"]),
            (" `storage` connector.", ["storage"]),
            (" `web_search_advanced_exa` and `Bash`.", ["web_search_advanced_exa", "Bash"]),
            (" `atlas` connector, `missing-links` connector.", ["atlas", "missing-links"]),
            (" `web_search_advanced_exa`, `exa-decisions` connector and `storage` connector.",
             ["web_search_advanced_exa", "exa-decisions", "storage"]),
        ]:
            self.assertEqual(tools_named(value, *PLANTED), names, value)

    def test_the_tools_line_counts_only_at_the_top_of_the_skill(self):
        for body in [
            "", "\n\n", "# Title\n", "Read the next section.", "Use the Read tool and the storage connector.",
            "# Title\n\nSome words first.\n\nTools: `Read`.\n",
            "# Title\n\n- Tools: `Read`.\n",
            "# Title\n\n Tools: `Read`.\n",
            "# Title\n\n    Tools: `Read`.\n",
            "# Title\n\n\tTools: `Read`.\n",
            "# Title\n\n> Tools: `Read`.\n",
            "# Title\n\n`Tools: `Read`.`\n",
            "# Title\n\n```\nTools: `Read`.\n```\n",
            "# Title\n\n````\nTools: `Read`.\n````\n",
            "# Title\n\n````\n```\nTools: `Read`.\n```\n````\n",
            "# Title\n\n~~~\nTools: `Read`.\n~~~\n",
            "```\n# Title\nTools: `Read`.\n```\n",
            "Example:\n\n    # Title\n    Tools: `Read`.\n",
            "<!--\nTools: `Read`.\n-->\n",
            "# Title <!--\nTools: `Read`.\n-->\n",
            "# Title ``\nTools: `Read`.\n``\n",
            "<pre>\nTools: `Read`.\n</pre>\n",
            "<details>\n\nTools: `Read`.\n",
            "#Title\nTools: `Read`.\n",
            "# Title\n\nTools: `Read`.\n\nTools: none.\n",
            "# Title\n\nTools: `Read`.\n\n- tools: whatever is to hand\n",
            "# Title\n\n**Tools:** `Read`.\n\n> **Tools:** none\n",
            "# Title\n\nTools: `Read`.\n\n```\nTools: `Write`.\n```\n",
            "# Title\n\nTools: `Read`. Not used.\n",
            "# Title\n\nTools: none of the following tools are used: `Read`, `Write`\n",
            "# Title\n\nTools: use `Read` without a connector.\n",
            "# Title\n\ntools: `Read`.\n",
            "# Title\n\nTools: `Read`.\n\n**Tools**: none\n",
            "# Title\n\nTools: `Read`.\n\n__TOOLS__ : none\n",
            "# Title\n\nTools: `Read`.\n\nTools : none\n",
            "# Title\n\nTools: `Read`.\n\nTools" + chr(0x17F) + ": none\n",
            "# Title\n\n**Tools:** `Read`.\n\n1. *tools* (2): none\n",
            "# ###\n\nTools: `Read`.\n",
            "# #\n\nTools: `Read`.\n",
            "# -\n\nTools: `Read`.\n",
            "#\tTitle\n\nTools: `Read`.\n",
            "#  Title\n\nTools: `Read`.\n",
            "# Title\n" + chr(12) + "\nTools: `Read`.\n",
            "# Title" + chr(12) + "Tools: `Read`.\n",
            "# Title" + chr(0x2028) + "Tools: `Read`.\n",
            "# Title\n\nTools: `Read`." + chr(0x2028) + "none of these\n",
            "Tools: `Read`.", "Tools: `Read`.\n", "Some words first.\n\nTools: `Read`.\n",
            "## Title\n\nTools: `Read`.\n",
            "# Title\n## Part\nTools: `storage` connector.\nIt keeps the record.\n",
            "# Title\n\n## Part\n\nTools: `Read`.\n",
            "# One\n# Two\n\nTools: `Read`.\n",
            "Words.\n\n# Title\n\nTools: `Read`.\n",
            "# Title\nTools: `Read`.\n",
            "# Title\n\n\nTools: `Read`.\n",
            "# Title\n \nTools: `Read`.\n",
            " \n# Title\n\nTools: `Read`.\n",
            "\t\n# Title\n\nTools: `Read`.\n",
            "# Title\n\nTools: `Read`.\nNot one of these is used.\n",
            "# Title\n\nTools: `Read`.\n===\n",
            "# Title\n\nTools: `Read`.\n \nWords.\n",
            "#Title\n\nTools: `Read`.\n",
            "# Title <!--\n\nTools: `Read`.\n\n-->\n",
            "# Title ``\n\nTools: `Read`.\n\n``\n",
            "# `\n\nTools: `Read`.\n\n`\n",
            "# Title\n\nTools: `Read`." + chr(0x2028) + "\n",
            "# Title\n\nTools: `Read`." + chr(12) + "\n",
            chr(12) + "\n# Title\n\nTools: `Read`.\n",
        ]:
            self.assertFalse(names_tools(body, *PLANTED), body)
        for body in [
            "# Title\n\nTools: `Read`.",
            "# Title\n\nTools: `Read`.\n",
            "\n\n# Title\n\nTools: `Read`.\n\n## Part\n\nWords.\n",
            "\n# Title\n\n**Tools:** `Read`, `Glob` and `Grep`.\n\nWords.\n",
            "# Title\r\n\r\n**Tools:** `Bash`.\r\n\r\n```\nan example\n```\n",
            "# Title\r\rTools: `Bash`.\r",
            "# Title\n\nTools: `Read`.\n\nThe tools above are all it needs: nothing else.\n",
            "# Title\n\nTools: `Read`.\n\nTools and connectors: see the list above.\n",
            "# 1 Title ##\n\nTools: `Read`.\n\n# Another part\n\nWords.\n",
            "# Title\n\nTools: `Read`.\n\nTool" + chr(0x17F) + ": none\n",
            "# Title\n\nTools: `Read`.\n\nTool-s: none\n",
        ]:
            self.assertTrue(names_tools(body, *PLANTED), body)

    def test_a_name_counts_only_when_the_plugin_has_it(self):
        self.assertFalse(names_tools("# T\n\nTools: `storage` connector.", [], []))
        self.assertFalse(names_tools("# T\n\nTools: `web_search_advanced_exa`.", [], []))
        self.assertFalse(names_tools("# T\n\nTools: `Read` and `storage` connector.", [], []))
        self.assertFalse(names_tools("# T\n\nTools: `mcp__exa__search`.", ["exa"], ["search"]))
        self.assertTrue(names_tools("# T\n\nTools: `search` and `exa` connector.", ["exa"], ["search"]))
        self.assertTrue(names_tools("# T\n\nTools: `Read`.", [], []))

    def test_readme_names_every_host_the_manifest_and_servers_point_at(self):
        readme = (PLUGIN / "README.md").read_text(encoding="utf-8")
        hosts = declared_hosts()
        self.assertTrue(hosts)
        missing = sorted(h for h in hosts if not names_host(readme, h))
        self.assertEqual(missing, [], "hosts not named in the README: %s" % missing)

    def test_the_host_check_wants_the_exact_host(self):
        self.assertFalse(names_host("search goes to api.exa.ai", "mcp.exa.ai"))
        self.assertFalse(names_host("the connector is at mcp.missinglinks.ai.", "missinglinks.ai"))
        self.assertFalse(names_host("see notmissinglinks.ai and missinglinks.ai.example", "missinglinks.ai"))
        self.assertTrue(names_host("The website is `missinglinks.ai`.", "missinglinks.ai"))
        self.assertTrue(names_host("https://MCP.exa.ai/mcp", "mcp.exa.ai"))
        self.assertFalse(names_host("the kit is at " + chr(0x212A) + "it.example.com", "kit.example.com"))
        # A longer name that only shares the host's letters with a name character outside ASCII, '-' or '_' next to
        # them, and a dot of another script, all fail.
        self.assertFalse(names_host("see one.example.com." + chr(0xE9) + "cole.example.org", "one.example.com"))
        self.assertFalse(names_host("see " + chr(0xE9) + "one.example.com", "one.example.com"))
        self.assertFalse(names_host("see one.example.com" + chr(0x3002) + "example.org", "one.example.com"))
        self.assertFalse(names_host("see one.example.com_staging and my_one.example.com", "one.example.com"))
        self.assertFalse(names_host("see one.example.com-staging and my-one.example.com", "one.example.com"))
        self.assertFalse(names_host("see one.example.com-staging", "one.example.com"))
        self.assertFalse(names_host("see my_one.example.com", "one.example.com"))
        # The host itself, with a sentence's full stop, brackets or a later mention after a longer name, passes.
        self.assertTrue(names_host("See one.example.com. Then go on.", "one.example.com"))
        self.assertTrue(names_host("See one.example.com.", "one.example.com"))
        self.assertTrue(names_host("(one.example.com)", "one.example.com"))
        self.assertTrue(names_host("not x.one.example.com, but one.example.com", "one.example.com"))
        self.assertTrue(names_host("not one.example.com.org, but one.example.com", "one.example.com"))

    def test_the_host_reader_parses_the_file_before_looking(self):
        self.assertEqual(hosts_in('{"url": "https:\\/\\/mcp.example.com\\/mcp"}'), {"mcp.example.com"})
        self.assertEqual(hosts_in('{"url": "https:\\u002f\\u002fa.example.org/x"}'), {"a.example.org"})
        self.assertEqual(hosts_in('{"servers": [{"args": ["mcp-remote", "wss://B.Example.net:8443/s"]}]}'), {"b.example.net"})
        self.assertEqual(hosts_in('{"https://key.example.com/": {"homepage": "see http://one.example.com and https://two.example.com/p"}}'),
                         {"key.example.com", "one.example.com", "two.example.com"})
        self.assertEqual(hosts_in('{"note": "no address here", "n": 1, "on": true}'), set())

    def test_two_links_written_together_need_both_hosts_in_the_readme(self):
        manifest = json.dumps({"description": "[primary](https://one.example.com/a),[backup](https://two.example.com/b)"})
        readme = "The connector is at one.example.com."
        self.assertEqual(sorted(h for h in hosts_in(manifest) if not names_host(readme, h)), ["two.example.com"])

    def test_the_host_reader_reads_each_address_on_its_own(self):
        for text, hosts in [
            ("[primary](https://one.example.com/a),[backup](https://two.example.com/b)", {"one.example.com", "two.example.com"}),
            ("(https://one.example.com/a)(https://two.example.com/b)", {"one.example.com", "two.example.com"}),
            ("[a](https://one.example.com/a),[b](https://user@two.example.com/b)", {"one.example.com", "two.example.com"}),
            ("[https://one.example.com][https://two.example.com]", {"one.example.com", "two.example.com"}),
            ("https://one.example.com,https://two.example.com", {"one.example.com", "two.example.com"}),
            ("(see https://one.example.com)", {"one.example.com"}),
            ("see https://one.example.com.", {"one.example.com"}),
            ("see https://one.example.com/.", {"one.example.com"}),
            ("https://ONE.Example.COM/x", {"one.example.com"}),
            ("http://HOST.example.org:8080/x", {"host.example.org"}),
            ("https://user@host.example.net/", {"host.example.net"}),
            ("https://user:secret@host.example.net:8443/p", {"host.example.net"}),
            ("ftp://a.example.org and git+ssh://b.example.org/r", {"a.example.org", "b.example.org"}),
            ("://one.example.com and https:// and https://.", set()),
        ]:
            self.assertEqual(hosts_in(json.dumps({"t": text})), hosts, text)

    def test_the_host_reader_limits_are_as_stated(self):
        for text, hosts in [
            ("mailto:a@one.example.com and two.example.com", set()),
            ("http://[::1]:8080/x", set()),
            ("https://my_host.example.com/", {"my"}),
            ("https://b" + chr(0xFC) + "cher.example.com/", {"b"}),
            ("https://a;b@host.example.com/", {"a"}),
            ("https://one.example.comhttps://two.example.com", {"one.example.comhttps", "two.example.com"}),
        ]:
            self.assertEqual(hosts_in(json.dumps({"t": text})), hosts, text)


class ReleaseBoundaries(unittest.TestCase):
    def test_packaged_consent_and_storage(self):
        skills = PLUGIN / "skills"
        method = (skills / "missing-links/SKILL.md").read_text()
        self.assertIn("Wait for a yes for this request", method)
        self.assertIn("offline execution", method)
        self.assertIn("No reports folder", (skills / "missing-links/references/report.md").read_text())
        self.assertIn("No unattended searches", (skills / "missing-links-reconcile/references/declared.json").read_text())
        self.assertIn("Stop here for report-only checks", (skills / "missing-links-reconcile/SKILL.md").read_text())
        self.assertIn("Never execute generated commands", (skills / "kdd-bisociation/SKILL.md").read_text())
        self.assertIn("Microsoft Azure in Singapore", (PLUGIN / "README.md").read_text())
        # The Directory edition connects to nothing and stores nothing: no server file, no report rule, no record.
        self.assertFalse((DIRECTORY / ".mcp.json").exists(), "the directory edition ships a server file")
        self.assertNotIn("mcpServers", json.loads((DIRECTORY / ".claude-plugin/plugin.json").read_text()))
        for rel in ("missing-links/references/report.md", "missing-links-reconcile", "kdd-bisociation"):
            self.assertFalse((DIRECTORY / "skills" / rel).exists(), "the directory edition ships %s" % rel)

    def test_release_inventory(self):
        import hashlib
        facts = json.loads(DECLARED.read_text())
        version = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())["version"]
        self.assertEqual(facts["version"], version)
        for path, expected in facts["files_sha256"].items():
            self.assertEqual(hashlib.sha256((PLUGIN / path).read_bytes()).hexdigest(), expected, path)
        # The Directory edition carries no declared state of its own, and the full edition's version.
        self.assertFalse((DIRECTORY / DECLARED.relative_to(PLUGIN)).exists(), "the directory edition ships declared.json")
        self.assertEqual(json.loads((DIRECTORY / ".claude-plugin/plugin.json").read_text())["version"], version)

    def test_the_publish_capability_set_is_the_same_wherever_it_is_written(self):
        """START-PACK step 3 and SEND.md step 3 carry one capability set, so voice (tts) and
        screenshot (assets) attachments keep their declared capabilities wherever the builder reads the set. The
        Directory edition ships no page kit."""
        self.assertFalse(DIRECTORY_KIT.exists(), "the directory edition ships the page kit")
        for edition in (PLUGIN,):
            where = "/".join(edition.parts[-2:])
            kit = edition / "skills/missing-links-pages/assets/kit"
            pack = re.search(r"Publish with capabilities `([^`]*)`", (kit / "START-PACK.md").read_text(encoding="utf-8"))
            self.assertIsNotNone(pack, "START-PACK names no capability set in %s" % where)
            send = (kit / "house-kit/SEND.md").read_text(encoding="utf-8").split("```json", 1)
            self.assertTrue(len(send) > 1, "SEND.md names no capability set in %s" % where)
            self.assertEqual(json.loads(pack.group(1)), json.loads(send[1].split("```", 1)[0].strip()),
                             "START-PACK and SEND.md disagree on the publish capability set in %s" % where)

    def test_the_declared_made_date_is_the_readme_release_date(self):
        """declared.json's made date is the day the README's changelog heading gives for the version, so a
        manifest cannot move a version's creation date backwards."""
        months = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
                  "sep": 9, "oct": 10, "nov": 11, "dec": 12}
        self.assertFalse((DIRECTORY / DECLARED.relative_to(PLUGIN)).exists(), "the directory edition ships declared.json")
        for edition in (PLUGIN,):
            where = "/".join(edition.parts[-2:])
            declared = json.loads((edition / DECLARED.relative_to(PLUGIN)).read_text())
            m = re.search(r"## What changed in %s \((\d{1,2}) ([A-Za-z]{3}) (\d{4})\)"
                          % re.escape(declared["version"]), (edition / "README.md").read_text(encoding="utf-8"))
            self.assertIsNotNone(m, "the README names no release date for %s in %s" % (declared["version"], where))
            made = "%04d-%02d-%02d" % (int(m.group(3)), months[m.group(2).lower()], int(m.group(1)))
            self.assertEqual(declared["made"], made,
                             "declared.json dates %s %s, the README's changelog says %s"
                             % (declared["version"], declared["made"], made))

    def test_the_marketplace_exemplars_is_the_public_mains_copy(self):
        """The marketplace edition's kit/house-kit/EXEMPLARS.md is byte-equal to the copy public main
        carries at 50b7aa1 (pull 10, merged by the owner on 16 Dec 2026), the approved wording this
        release carries into develop. Its sha256 is recorded in declared.json, the one file the gate's
        key scan exempts for sha256 fingerprints, so no hash is written out in a test line; the test
        reads the pin from there and holds the file to it."""
        import hashlib
        where = "skills/missing-links-pages/assets/kit/house-kit/EXEMPLARS.md"
        recorded = json.loads(DECLARED.read_text(encoding="utf-8"))["public_copies"]["files_sha256"]
        self.assertIn(where, recorded, "declared.json records no sha256 for the public main copy")
        self.assertEqual(recorded[where], hashlib.sha256((PLUGIN / where).read_bytes()).hexdigest(),
                         "the marketplace EXEMPLARS.md is not byte-equal to public main 50b7aa1's copy")

    def test_only_matters_slides_hide_our_pick(self):
        """START-PACK item 18 follows DECISION-CARD v1.8 (the author's ruling, "For a low-stakes thing
        I think "recommended" is okay"): only slides marked matters:true hide "our pick" until the tap;
        a DECIDE card without it shows the pick openly. The Directory edition ships no page kit."""
        self.assertFalse(DIRECTORY_KIT.exists(), "the directory edition ships the page kit")
        for edition in (PLUGIN,):
            where = "/".join(edition.parts[-2:])
            pack = (edition / "skills/missing-links-pages/assets/kit/START-PACK.md").read_text(encoding="utf-8")
            self.assertIn("Only slides marked `matters:true` hide", pack,
                          "START-PACK item 18 does not follow DECISION-CARD v1.8 in %s" % where)
            self.assertNotIn("DECIDE cards (and any slide with `matters:true`)", pack,
                             "START-PACK item 18 still hides the pick on every DECIDE card in %s" % where)

    def test_the_fingerprint_is_kept_where_the_person_chose(self):
        """The sealed guess's fingerprint is kept where the person chose to keep their record, not always on
        Drive: START-PACK item 34 and DECISION-CARD say so, and neither they nor the builder's message send it
        to Drive regardless. The Directory edition ships no page kit."""
        old, only, elsewhere = "uploaded to Drive working/lattice", "only when they keep no saved record", "another place"
        build = (PLUGIN / "skills/missing-links-pages/assets/kit/storyboard/build.js").read_text(encoding="utf-8")
        self.assertFalse(old in build, "build.js still says the fingerprint always goes to Drive")
        self.assertIn(only, build, "build.js does not say the chat or the page keeps the fingerprint only for a "
                                   "person who keeps no saved record")
        self.assertNotIn(elsewhere, build, "build.js keeps the fingerprint in the chat or on the page for a person "
                                           "who chose another place")
        self.assertFalse(DIRECTORY_KIT.exists(), "the directory edition ships the page kit")
        for edition in (PLUGIN,):
            where = "/".join(edition.parts[-2:])
            kit = edition / "skills/missing-links-pages/assets/kit"
            step34 = next((line for line in (kit / "START-PACK.md").read_text(encoding="utf-8").splitlines()
                           if line.startswith("34. ")), "")
            self.assertTrue(step34, "START-PACK has no item 34 in %s" % where)
            self.assertIn(only, step34, "START-PACK item 34 in %s does not say the chat or the page keeps the "
                                        "fingerprint only for a person who keeps no saved record" % where)
            self.assertNotIn(old, step34, "START-PACK item 34 in %s still sends the fingerprint to Drive" % where)
            card = (kit / "house-kit/DECISION-CARD.md").read_text(encoding="utf-8")
            self.assertIn(only, card, "DECISION-CARD in %s does not say where the fingerprint goes" % where)
            for name, text in (("START-PACK item 34", step34), ("DECISION-CARD", card)):
                self.assertNotIn(elsewhere, text, "%s in %s keeps the fingerprint in the chat or on the page for a "
                                                  "person who chose another place" % (name, where))


class NoPrivateDataInThePackage(unittest.TestCase):
    """Both editions are public. Pages, scheduled tasks and answers of the people who built the kit stay out of them."""

    PUBLIC_START_PAGE = "skills/missing-links-pages/assets/design-system/assets/StartHere/start-here.json"
    UPDATE_URL = "https://claude.ai/artifact/RTK5bMPY3Lr4cnLXLHkE1t"  # listing-scan: sample
    PRIVATE_REFERENCES = {
        "link to a published page": re.compile(r"claude\.ai/artifact/[A-Za-z0-9]{12,}"),
        "link to a Claude session": re.compile(r"claude\.ai/(?:code/session_|chat/|share/)[A-Za-z0-9-]{8,}"),
        "fixed scheduled task": re.compile(r"trig_[A-Za-z0-9]{8,}"),
        "message to a fixed chat": re.compile(r"a2a_send"),  # listing-scan: sample
    }
    DATED_RECORD = re.compile(r"\b\d{1,2}:\d{2}|\b(?:19|20)\d{2}\b|\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b")
    SAMPLE_MARK = "# listing-scan: sample"

    def private_references(self, text, rel=None):
        if rel == self.PUBLIC_START_PAGE:
            text = re.sub(re.escape(self.UPDATE_URL) + r"(?![A-Za-z0-9_-])", "", text, count=1)
        return sorted(kind for kind, pattern in self.PRIVATE_REFERENCES.items() if pattern.search(text))

    def private_lines(self, text):
        """(line number, problem) for every private reference on an unmarked line of the text, and for
        every line marked `# listing-scan: sample` that is not the scan's own pattern or a built-up
        sample string: this is how the scan reads its own file, which is a shipped file like any other.
        A marked line may hold only the scan's own machinery - a private reference inside the
        re.compile(...) of one of its own patterns, or the UPDATE_URL constant the scan allows - and must hold one
        of those or a string built up from pieces, so a marker cannot shield anything else."""
        found = []
        for n, line in enumerate(text.splitlines(), 1):
            at = line.find(self.SAMPLE_MARK)
            if at < 0 or line[at + len(self.SAMPLE_MARK):].strip():
                found += [(n, kind) for kind, pattern in self.PRIVATE_REFERENCES.items() if pattern.search(line)]
                continue
            found += self.marked_line_problems(n, line[:at])
        return found

    def marked_line_problems(self, n, body):
        """What the scan rejects in a line marked as its own: a private reference that is not inside the
        re.compile(...) of one of PRIVATE_REFERENCES, spelled as this file writes it, and is not the
        UPDATE_URL constant, or a marked line holding no pattern and no sample built up from string pieces."""
        hits = [(kind, m) for kind, pattern in self.PRIVATE_REFERENCES.items() for m in pattern.finditer(body)]
        own = [(m.start(), m.end()) for pattern in self.PRIVATE_REFERENCES.values()
               for m in re.finditer(re.escape('re.compile(r"%s")' % pattern.pattern), body)]
        problems = []
        if not hits and not re.search(r'"\s*[+*]', body):
            problems.append((n, "marked as the scan's own but holds no pattern and no built-up sample string"))
        for kind, m in hits:
            if self.UPDATE_URL.endswith(m.group(0)):
                continue
            if not any(start <= m.start() and m.end() <= end for start, end in own):
                problems.append((n, "marked as the scan's own but holds %s: %s" % (kind, m.group(0))))
        return problems

    def test_no_file_points_at_a_private_page_task_or_chat(self):
        """Every shipped file is read: both editions, small-business/, shared/, the bundled skills and the build tool
        the public mirror carries (shipped_files)."""
        found = []
        own = (PLUGIN / "tests/test_listing.py").relative_to(ROOT).as_posix()
        for rel in shipped_files():
            if rel.endswith(".png"):
                continue
            text = (ROOT / rel).read_text(encoding="utf-8")
            if rel == own:
                found += ["%s:%s" % (rel, problem) for problem in self.private_lines(text)]
                continue
            in_edition = rel.split("/", 2)[2] if rel.startswith(("plugins/missing-links/", "directory/missing-links/")) else rel
            found += ["%s: %s" % (rel, kind) for kind in self.private_references(text, in_edition)]
        self.assertEqual(found, [])

    def test_the_scan_reads_every_file_the_mirror_ships(self):
        """The walk covers the whole mirror list, the parts outside the method's own skills included."""
        files = shipped_files()
        listed = MIRROR_LIST.read_text(encoding="utf-8").split()
        self.assertEqual(sorted(set(listed) - set(files)), [])
        for part in ("plugins/missing-links/small-business/", "plugins/missing-links/shared/",
                     "plugins/missing-links/skills/one-onboarding/", "tools/build-directory.py"):
            self.assertTrue(any(rel.startswith(part) for rel in files), part)

    def test_the_scan_of_this_file_fails_on_an_unmarked_planted_line(self):
        """The scan reads this file like any other shipped file: a private page link and a fixed
        trigger planted on an unmarked line of a copy fail it, so the scan's own file is not the one
        place a private reference can hide."""
        text = (PLUGIN / "tests/test_listing.py").read_text(encoding="utf-8")
        planted = "planted = %r\n" % (self.UPDATE_URL + " https://claude.ai/artifact/" + "Ab3" * 7
                                      + " trigger:'trig_" + "Ab3" * 7 + "'")
        problems = [problem for _, problem in self.private_lines(text + "\n" + planted)]
        self.assertIn("link to a published page", problems)
        self.assertIn("fixed scheduled task", problems)

    def test_a_marker_shields_only_the_scans_own_lines(self):
        """A `# listing-scan: sample` marker cannot shield anything else: a marked line holding a
        complete private reference fails, and so does a marked line that holds no pattern and no
        sample built up from pieces."""
        link = "x = %r" % (self.UPDATE_URL + " https://claude.ai/artifact/" + "Ab3" * 7)
        text = "%s  %s\nx = 1  %s\n" % (link, self.SAMPLE_MARK, self.SAMPLE_MARK)
        problems = [problem for _, problem in self.private_lines(text)]
        self.assertTrue(any("link to a published page" in problem for problem in problems), problems)
        self.assertTrue(any("no pattern" in problem for problem in problems), problems)

    def test_a_marker_does_not_shield_a_private_reference_in_an_unrelated_regular_expression(self):
        """A marked line may hold a private reference only inside the re.compile(...) of one of the scan's
        own patterns: a fixed trigger written out inside any other re.compile(...) still fails."""
        text = 'x = re.compile(r"%s")  %s\n' % ("trig_" + "Ab3" * 7, self.SAMPLE_MARK)
        problems = [problem for _, problem in self.private_lines(text)]
        self.assertTrue(any("fixed scheduled task" in problem for problem in problems), problems)

    def test_only_the_update_link_is_allowed_on_the_start_page(self):
        text = self.UPDATE_URL + " https://claude.ai/artifact/" + "Ab3" * 7
        self.assertEqual(self.private_references(text, self.PUBLIC_START_PAGE), ["link to a published page"])

    def test_the_reference_patterns_tell_real_ids_from_placeholders(self):
        for text in ["https://claude.ai/artifact/" + "Ab3" * 7, "https://claude.ai/artifact/" + "Abc" * 7,
                     "claude.ai/code/session_" + "Ab3" * 7, "trigger:'trig_" + "Ab3" * 7 + "'",
                     "a2a_" + "send to a chat"]:
            self.assertEqual(len(self.private_references(text)), 1, text)
        for text in ["https://claude.ai/artifact/REPLACE#the-passage", "https://claude.ai/artifact/...",
                     "trigger:'trig_...'", "trigger:'trig_<yours>'"]:
            self.assertEqual(self.private_references(text), [], text)

    def test_the_page_template_carries_only_a_labelled_sample(self):
        template = (PLUGIN / "skills/missing-links-pages/assets/kit/storyboard/template.html").read_text(encoding="utf-8")
        sample = {}
        for part, pattern in {
            "title": r"<title>(.*?)</title>",
            "article": r'<article id="plain-text"[^>]*>(.*?)</article>',
            "send": r"\nAtlasRing\.config\((\{[^}]*\})\);",
            "slides": r"\nconst SLIDES=\[(.*?)\n\];\n",
            "round": r"\nconst ROUND_FROM=([^;]*);",
            "redone": r"\nconst REDONE=([^;]*);",
            "place": r"\nAtlasPlace\.init\((.*?)\);\n",
        }.items():
            match = re.search(pattern, template, re.S)
            self.assertIsNotNone(match, "the template has no %s" % part)
            sample[part] = match.group(1)
        for part in ("title", "article", "send", "slides", "place"):
            self.assertIn("sample", sample[part].lower(), "the template's %s is not labelled as a sample" % part)
        self.assertIn("trigger:null", sample["send"])
        dated = self.DATED_RECORD.findall(template)
        self.assertEqual(dated, [], "a dated record anywhere in the template, comments included, comes from a real page: %s" % dated[:5])

    def test_the_template_sample_keeps_its_review_rounds(self):
        """The template's fictional sample stores and sends its taps at round 4 and its one declared answer at
        round 2; those numbers are part of the sample's own record, so changing them changes what a built page
        stores and sends, and is not part of refreshing the shell."""
        template = (PLUGIN / "skills/missing-links-pages/assets/kit/storyboard/template.html").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"round:(\d+)", template), ["4", "4", "2", "4", "4"],
                         "the template's sample review data changed its rounds: taps at round 4, the declared "
                         "answer at round 2")


class KitFilesNamedInText(unittest.TestCase):
    """A kit path written as `kit/<path>` names a file under skills/missing-links-pages/assets, and a text file of an
    edition may only name files that edition ships. Text files are the types the directory edition carries
    (Markdown, text, JSON, YAML); the kit's own code names its files relative to the kit root instead. A bare
    file name - a word ending in .js, .html, .css, .md, .json or .py, not part of a longer path - is held to
    the same rule, with the shipped Python files scanned too: the directory edition ships no code, so its rules
    name a code file in words, not by its name."""

    KIT_PATH = re.compile(r"kit/[A-Za-z0-9_./-]+")
    BARE_NAME = re.compile(r"(?<![A-Za-z0-9_.\-/])([A-Za-z0-9_.\-]+\.(?:js|html|css|md|json|py))(?![A-Za-z0-9_.\-])")
    # File names a shipped file may write although the edition does not carry the file, because somebody
    # on the person's side creates it: their own record, files of their own project, the working files a
    # page's builder and the kit's helpers write, and files that were never this plugin's to ship. Each
    # entry says who creates the name; anything else a file names must be shipped in that edition.
    CREATED = {
        "manifest.json": "the person's own record, kept where they chose",
        "register.md": "the person's own record, kept where they chose",
        "sources.md": "the person's own record, kept where they chose",
        "me.md": "the person's own record, kept where they chose",
        "voices.md": "the person's own record, kept where they chose",
        "coming.md": "the person's own record, kept where they chose",
        "look.md": "the person's own record, kept where they chose",
        "watch.md": "the person's own record, kept where they chose",
        "seed.md": "the person's own record, kept where they chose",
        "index.md": "the person's own seed, which the onboarding saves on their yes",
        "missing-links.md": "the person's own seed, which the onboarding saves on their yes",
        "brand.md": "the person's own seed, which the onboarding saves on their yes",
        "lattice.md": "the person's own seed, which the onboarding saves on their yes",
        "taps.json": "the person's own record, kept where they chose",
        "links.json": "the person's own record, kept where they chose",
        "tuning-log.md": "the person's own record, kept where they chose",
        ".receipt.json": "the person's own record, kept where they chose",
        ".follow-up.md": "the person's own record, kept where they chose",
        ".built.json": "the person's own record, kept where they chose",
        "run-YYYY-MM-DD.json": "the radar run record, in the person's own storage",
        "2026-12-DD-HHMM.md": "the person's own log part, read into the builder's scratch folder",
        "AGENTS.md": "a file of the person's own project",
        "CLAUDE.md": "a file of the person's own project",
        "FILING-RULES.md": "a file of the person's own project",
        "content.js": "the working file a page's builder writes",
        "out.html": "the page a page's builder builds",
        "page.html": "the page being built or checked",
        "c.js": "the working file the kit's refresh check writes",
        "rt.html": "the page the kit's refresh check builds",
        "sample.html": "the sample page the kit's check runs on",
        "bayes-candidate.py": "the candidate a probability change is checked with",
        "slides.raw.js": "the working file the kit's content helper writes",
        "article.raw.html": "the working file the kit's content helper writes",
        "atlas_bayes.py": "the author's own Lattice file, never shipped",
        "project_start.py": "the design system's own start-here script, not carried by this plugin",
        "bands.css": "the design system's own stylesheet part, not carried by this plugin",
        "components.css": "the design system's own source file, not carried by this plugin",
        "colors_and_type.css": "the design system's own source file, not carried by this plugin",
    }
    EXEMPLARS_MD = "skills/missing-links-pages/assets/kit/house-kit/EXEMPLARS.md"
    EXEMPLARS_MAP = "Where another kit file names `exemplars/<name>.html`, use the pattern with that name here."

    def test_every_kit_path_a_text_file_names_is_shipped_in_that_edition(self):
        for edition in (PLUGIN, PLUGIN.parents[1] / "directory" / "missing-links"):
            assets = edition / "skills/missing-links-pages/assets"
            missing = []
            for path in sorted(edition.rglob("*")):
                if not path.is_file() or path.suffix not in (".md", ".txt", ".json", ".yaml", ".yml"):
                    continue
                text = path.read_text(encoding="utf-8")
                for match in self.KIT_PATH.finditer(text):
                    named = match.group(0).rstrip("./")
                    if named and not (assets / named).exists():
                        missing.append("%s: %s" % (path.relative_to(edition), match.group(0)))
            self.assertEqual(missing, [], "kit paths named in text files but not shipped in %s: %s"
                             % ("/".join(edition.parts[-2:]), missing))

    def test_every_bare_file_name_a_text_file_names_is_shipped_in_that_edition(self):
        """A bare file name a text file (or a shipped Python file) names must be a file that edition
        ships, or a name somebody on the person's side creates (CREATED, each with its reason). The
        directory edition ships no code, so this is what keeps its rules to naming code files in
        words: a kit code file's bare name fails the test in that edition. A bundled copy (bundled_files)
        keeps its upstream bytes and ships in the marketplace edition only, so it is not read here."""
        copies = bundled_files()
        for edition in (PLUGIN, PLUGIN.parents[1] / "directory" / "missing-links"):
            where = "/".join(edition.parts[-2:])
            shipped = {p.name for p in edition.rglob("*") if p.is_file()}
            missing = []
            for path in sorted(edition.rglob("*")):
                if not path.is_file() or path.suffix not in (".md", ".txt", ".json", ".yaml", ".yml", ".py"):
                    continue
                if edition == PLUGIN and path.relative_to(PLUGIN).as_posix() in copies:
                    continue
                text = path.read_text(encoding="utf-8")
                for name in self.BARE_NAME.findall(text):
                    if name not in shipped and name not in self.CREATED:
                        missing.append("%s: %s" % (path.relative_to(edition), name))
            self.assertEqual(missing, [], "file names written in %s that the edition does not ship and nobody on "
                                           "the person's side creates: %s" % (where, missing))

    def test_no_shipped_text_file_names_a_path_under_exemplars(self):
        """The exemplar pages ship in neither edition, so no shipped text file may name a path under exemplars/;
        EXEMPLARS.md's one mapping sentence, which points a kit file at the pattern that replaced its page, is
        the exception."""
        for edition in (PLUGIN, PLUGIN.parents[1] / "directory" / "missing-links"):
            found = []
            for path in sorted(edition.rglob("*")):
                rel = path.relative_to(edition).as_posix()
                if not path.is_file() or path.suffix in (".png", ".pyc") or rel == "tests/test_listing.py":
                    continue
                text = path.read_text(encoding="utf-8")
                count = text.count("exemplars/")
                if not count:
                    continue
                if rel == self.EXEMPLARS_MD and count == 1 and self.EXEMPLARS_MAP in text:
                    continue
                found.append("%s: %d" % (path.relative_to(PLUGIN.parents[1]), count))
            self.assertEqual(found, [], "shipped files that name a path under exemplars/ (the pages are not "
                                         "shipped; EXEMPLARS.md's one mapping sentence is the exception): %s" % found)


BROWSER_ABSENT = "Error: Cannot find module 'playwright'"
# build.js ends its checks with process.exit(ok?0:1) and this closing line when one of them failed
BROWSER_ABSENT_EXIT = 1
BUILD_STOPPED = "BUILD FAIL: fix the content (or the kit, if every page would fail) and build again."
# what a build of the classic two-card sample printed where the browser library is not installed, with its
# paths cut to the kit's own and node's closing version line, which differs from machine to machine, left out
BROWSER_ABSENT_STDOUT = (
    'built rt.html\n'
    '== polish check (check.js deck)\n'
    '    at wrapModuleLoad (node:internal/modules/cjs/loader:255:19)\n'
    '    at Module.require (node:internal/modules/cjs/loader:1602:12)\n'
    '    at require (node:internal/modules/helpers:191:16)\n'
    '    at kit/house-kit/check.js:129:163\n'
    '    at Object.<anonymous> (kit/house-kit/check.js:162:3) {\n'
    "  code: 'MODULE_NOT_FOUND',\n"
    '  requireStack: [\n'
    "    'kit/house-kit/check.js'\n"
    '  ]\n'
    '}\n'
    '\n'
    '== fit check (folded, open, laptop)\n'
    '    at wrapModuleLoad (node:internal/modules/cjs/loader:255:19)\n'
    '    at Module.require (node:internal/modules/cjs/loader:1602:12)\n'
    '    at require (node:internal/modules/helpers:191:16)\n'
    '    at Object.<anonymous> (kit/atlas-fit/fit-check.js:5:18)\n'
    '    at Module._compile (node:internal/modules/cjs/loader:1856:14) {\n'
    "  code: 'MODULE_NOT_FOUND',\n"
    '  requireStack: [\n'
    "    'kit/atlas-fit/fit-check.js'\n"
    '  ]\n'
    '}\n'
    '\n'
    'BUILD FAIL: fix the content (or the kit, if every page would fail) and build again.\n'
)
BROWSER_ABSENT_STDERR = (
    'node:internal/modules/cjs/loader:1502\n'
    '  const err = new Error(message);\n'
    '              ^\n'
    '\n'
    "Error: Cannot find module 'playwright'\n"
    'Require stack:\n'
    '- kit/house-kit/check.js\n'
    '    at Module._resolveFilename (node:internal/modules/cjs/loader:1502:15)\n'
    '    at wrapResolveFilename (node:internal/modules/cjs/loader:1073:27)\n'
    '    at defaultResolveImplForCJSLoading (node:internal/modules/cjs/loader:1097:10)\n'
    '    at resolveForCJSWithHooks (node:internal/modules/cjs/loader:1118:12)\n'
    '    at Module._load (node:internal/modules/cjs/loader:1287:25)\n'
    '    at wrapModuleLoad (node:internal/modules/cjs/loader:255:19)\n'
    '    at Module.require (node:internal/modules/cjs/loader:1602:12)\n'
    '    at require (node:internal/modules/helpers:191:16)\n'
    '    at kit/house-kit/check.js:129:163\n'
    '    at Object.<anonymous> (kit/house-kit/check.js:162:3) {\n'
    "  code: 'MODULE_NOT_FOUND',\n"
    '  requireStack: [\n'
    "    'kit/house-kit/check.js'\n"
    '  ]\n'
    '}\n'
    '\n'
    'node:internal/modules/cjs/loader:1505\n'
    '  throw err;\n'
    '  ^\n'
    '\n'
    "Error: Cannot find module 'playwright'\n"
    'Require stack:\n'
    '- kit/atlas-fit/fit-check.js\n'
    '    at Module._resolveFilename (node:internal/modules/cjs/loader:1502:15)\n'
    '    at wrapResolveFilename (node:internal/modules/cjs/loader:1073:27)\n'
    '    at defaultResolveImplForCJSLoading (node:internal/modules/cjs/loader:1097:10)\n'
    '    at resolveForCJSWithHooks (node:internal/modules/cjs/loader:1118:12)\n'
    '    at Module._load (node:internal/modules/cjs/loader:1287:25)\n'
    '    at wrapModuleLoad (node:internal/modules/cjs/loader:255:19)\n'
    '    at Module.require (node:internal/modules/cjs/loader:1602:12)\n'
    '    at require (node:internal/modules/helpers:191:16)\n'
    '    at Object.<anonymous> (kit/atlas-fit/fit-check.js:5:18)\n'
    '    at Module._compile (node:internal/modules/cjs/loader:1856:14) {\n'
    "  code: 'MODULE_NOT_FOUND',\n"
    '  requireStack: [\n'
    "    'kit/atlas-fit/fit-check.js'\n"
    '  ]\n'
    '}\n'
    '\n'
)


def usable_build_problems(result, page):
    """What is wrong with a build that should have written a usable page: no page, or a build that did not
    exit 0 with BUILD PASS and no error. The one exit that is not a defect is where the browser library is
    not installed: the build writes the page, the checks pass G0 and then stop at loading the browser, so
    the build exits 1 with its closing BUILD FAIL line as the last non-empty line of stdout, every error names
    that missing module and nothing else, and no other line on stdout or stderr carries FAIL (a failed gate
    prints one: FAIL: G0, FAIL: n issue(s), FIT FAIL)."""
    problems = [] if page.exists() else ["the build wrote no page"]
    errors = re.findall(r"^\w*Error\b.*$", result.stderr, re.M)
    printed = [line for line in result.stdout.splitlines() if line.strip()]
    if result.returncode == 0:
        if "BUILD PASS" not in result.stdout:
            problems.append("the build exited 0 without BUILD PASS: %s" % result.stdout[-200:])
        if "Error" in result.stderr:
            problems.append("the build exited 0 with an error: %s" % result.stderr[-200:])
    elif (result.returncode != BROWSER_ABSENT_EXIT or not errors
          or any(error.strip() != BROWSER_ABSENT for error in errors)):
        problems.append("the build exited %d: %s" % (result.returncode, (result.stderr or result.stdout)[-200:]))
    elif printed[-1:] != [BUILD_STOPPED]:
        problems.append("the build stopped at the browser without BUILD FAIL as its last line: %s"
                        % result.stdout[-200:])
    else:
        gates = [line for line in printed[:-1] + result.stderr.splitlines() if re.search(r"\bFAIL\b", line)]
        if gates:
            problems.append("the build failed a gate besides loading the browser: %s" % "; ".join(gates)[-200:])
    return problems


class KitNodeChecks(unittest.TestCase):
    """The kit's own check.js runs its built-from-the-kit gate (G0) under plain Node, so the wrong-thread refusal
    can be tested here without a browser. check.js carries the trigger ids it refuses only as the first 16 hex
    characters of their SHA-256 values; the ids themselves survive only in the repository's history (older
    versions of check.js and of the storyboard template spelled them out), so the tests recover them from there
    at run time and no shipped file carries their characters. The history check skips only where the checkout
    itself cannot be read (git cannot run, the checkout is not a git repository, or it is a shallow clone; the
    reason says which). Where the repository's full history is present, a hash with no id behind it, an id whose
    hash check.js no longer refuses, or a git log that errors or times out, fails the tests instead of skipping
    them, so the release check cannot pass with the protection broken."""

    CHECK = PLUGIN / "skills/missing-links-pages/assets/kit/house-kit/check.js"
    TEMPLATE = PLUGIN / "skills/missing-links-pages/assets/kit/storyboard/template.html"
    TRIG_ID = re.compile(r"trig_[A-Za-z0-9]+")
    REFUSED = re.compile(r"const REFUSED=\[([^\]]*)\]")

    def history(self, root=None, log_command=None, timeout=60):
        """(ids, why): every trigger id the kit's own files carried over the repository's history, and the
        reason this checkout cannot read them. The ids come out of the patches of every commit that
        touched check.js or the storyboard template, so a version that spelled an id out and the change
        that removed it both name it. It skips only where the checkout itself cannot be read: git
        cannot run (so it is not a readable git repository), the checkout is not a git repository, or
        it is a shallow clone; the reason says which. In a readable checkout, a git log that fails or
        times out fails the test with the command and its error rather than skipping it."""
        import subprocess
        root = root or PLUGIN.parents[1]
        try:
            inside = subprocess.run(["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
                                    capture_output=True, text=True, timeout=60)
            if inside.returncode != 0 or inside.stdout.strip() != "true":
                return set(), "the checkout is not a git repository"
            shallow = subprocess.run(["git", "-C", str(root), "rev-parse", "--is-shallow-repository"],
                                     capture_output=True, text=True, timeout=60)
            if shallow.returncode != 0 or shallow.stdout.strip() == "true":
                return set(), "the checkout is a shallow clone"
        except (OSError, subprocess.SubprocessError):
            return set(), "git cannot run, so the checkout is not a readable git repository"
        command = log_command or ["git", "-C", str(root), "log", "--all", "-p", "--format=", "--",
                                  self.CHECK.relative_to(root).as_posix(),
                                  self.TEMPLATE.relative_to(root).as_posix()]
        try:
            log = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        except (subprocess.TimeoutExpired, OSError) as e:
            self.fail("the kit's own file history could not be read: %s timed out or could not run after %ss: %s"
                      % (command, timeout, e))
        if log.returncode != 0:
            self.fail("the kit's own file history could not be read: %s failed with %d: %s"
                      % (command, log.returncode, (log.stderr or log.stdout).strip()))
        return set(self.TRIG_ID.findall(log.stdout)), None

    def refused_hashes(self, check=None):
        """The 16-hex SHA-256 prefixes check.js (or a copy of it) refuses, read from its REFUSED set."""
        m = self.REFUSED.search((check or self.CHECK).read_text(encoding="utf-8"))
        self.assertIsNotNone(m, "check.js no longer refuses trigger ids as a set of SHA-256 prefixes")
        return set(re.findall(r"[0-9a-f]{16}", m.group(1)))

    def assert_refused_matches_history(self, check=None):
        """check.js (or a copy) refuses exactly the trigger ids the kit's own files ever carried: no
        prefix without an id behind it, and no id left unrefused. It skips only where the history
        itself is out of reach."""
        import hashlib
        ids, why = self.history()
        if why:
            self.skipTest("%s, so the ids check.js must refuse cannot be read here" % why)
        hashes = self.refused_hashes(check)
        of_ids = {hashlib.sha256(i.encode()).hexdigest()[:16] for i in ids}
        self.assertEqual(hashes - of_ids, set(),
                         "refused prefixes that no id in the repository's history produces: check.js refuses a "
                         "hash nobody can check against a real id")
        self.assertEqual(of_ids - hashes, set(),
                         "ids in the repository's history whose hash prefix check.js does not refuse: a page "
                         "copied from an old kit file could still ring one")

    def ids_or_skip(self):
        """The trigger ids from the kit's own history, or a skip naming why they cannot be read here."""
        ids, why = self.history()
        if why:
            self.skipTest("%s, so the wrong-thread ids cannot be planted here" % why)
        self.assertTrue(ids, "the repository's history names no trigger id for the kit's own files")
        return ids

    def run_check(self, trigger, title="Sample page", configs=None, check=None):
        """Runs the kit's check (or a copy of it) on a sample page wired with the given trigger, or with
        the given AtlasRing.config call texts (one per line, so a page can wire its ring more than once)."""
        import shutil, subprocess, tempfile
        if not shutil.which("node"):
            self.skipTest("node is absent: the kit's Node checks cannot run here")
        wiring = configs if configs is not None else ["AtlasRing.config({label:'sample', trigger:'%s'});" % trigger]
        page = ("<title>%s</title>\n<script>\nwindow.AtlasRing={send:function(){}};\n%s\n"
                "function fire_trigger(){}\n</script>" % (title, "\n".join(wiring)))
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.html"
            sample.write_text(page, encoding="utf-8")
            return subprocess.run(["node", str(check or self.CHECK), str(sample), "deck"],
                                  capture_output=True, text=True, timeout=60)

    def test_check_js_refuses_every_id_the_kit_ever_carried(self):
        ids = self.ids_or_skip()
        for i, trigger in enumerate(sorted(ids), 1):
            result = self.run_check(trigger)
            self.assertIn("Send rings the wrong thread", result.stdout,
                          "a trigger id from the kit's own history, number %d of %d, was not refused" % (i, len(ids)))
            self.assertNotEqual(result.returncode, 0,
                                "a trigger id from the kit's own history, number %d of %d, did not fail the check"
                                % (i, len(ids)))

    def test_check_js_refuses_a_refused_id_whatever_the_page_title(self):
        """No page title exempts a page from the wrong-thread check: a page named like the ledger still fails."""
        ids = self.ids_or_skip()
        for i, trigger in enumerate(sorted(ids), 1):
            result = self.run_check(trigger, title="The Day's Ledger")
            self.assertIn("Send rings the wrong thread", result.stdout,
                          "a refused id passed on a page titled The Day's Ledger (id number %d of %d)" % (i, len(ids)))
            self.assertNotEqual(result.returncode, 0,
                                "a refused id on a page titled The Day's Ledger (id number %d of %d) did not fail "
                                "the check" % (i, len(ids)))

    def test_check_js_leaves_a_fresh_trigger_id_alone(self):
        ids = self.ids_or_skip()
        base = sorted(ids)[-1]
        fresh = base[:-1] + ("0" if base[-1] != "0" else "1")
        while fresh in ids:
            fresh += "0"
        result = self.run_check(fresh)
        self.assertNotIn("Send rings the wrong thread", result.stdout)

    def test_check_js_refuses_a_refused_id_in_a_later_config_call(self):
        """A page can rewire the ring with a later config call: a refused id in the second call fails
        G0 even though the first call's id is clean (the check once read only the first matching
        call, so a page whose later wiring routed taps to a refused thread passed)."""
        ids = self.ids_or_skip()
        refused = sorted(ids)[0]
        result = self.run_check(None, configs=["AtlasRing.config({label:'first', trigger:'trig_ok'});",
                                               "AtlasRing.config({label:'second', trigger:'%s'});" % refused])
        self.assertIn("Send rings the wrong thread", result.stdout,
                      "a refused id in the second config call was not refused")
        self.assertNotEqual(result.returncode, 0,
                            "a refused id in the second config call did not fail the check")

    def test_check_js_refuses_a_refused_id_as_a_second_trigger_in_one_call(self):
        """One config call can carry a second trigger (the later key is the one that wins when the
        page runs): a refused id there fails G0 even though the call's first trigger is clean."""
        ids = self.ids_or_skip()
        refused = sorted(ids)[-1]
        result = self.run_check(None, configs=["AtlasRing.config({label:'sample', trigger:'trig_ok', "
                                               "trigger:'%s'});" % refused])
        self.assertIn("Send rings the wrong thread", result.stdout,
                      "a refused id as the second trigger in one call was not refused")
        self.assertNotEqual(result.returncode, 0,
                            "a refused id as the second trigger in one call did not fail the check")

    def test_check_js_refuses_a_double_quoted_refused_id_in_a_later_config_call(self):
        """A trigger id written in double quotes is read like one in single quotes. The refused ids live
        only in the history, so a copy of check.js refuses a made-up id here, which needs no history."""
        import hashlib, tempfile
        planted = "trig_" + "PlantedTestId0001"
        prefix = hashlib.sha256(planted.encode()).hexdigest()[:16]
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "check.js"
            copy.write_text(self.REFUSED.sub("const REFUSED=['%s']" % prefix, self.CHECK.read_text(encoding="utf-8"),
                                             count=1), encoding="utf-8")
            self.assertEqual(self.refused_hashes(copy), {prefix})
            result = self.run_check(None, check=copy,
                                    configs=["AtlasRing.config({label:'first', trigger:'trig_ok'});",
                                             'AtlasRing.config({label:"x",trigger:"%s"});' % planted])
        self.assertIn("Send rings the wrong thread", result.stdout,
                      "a refused id in double quotes in a later config call was not refused")
        self.assertNotEqual(result.returncode, 0,
                            "a refused id in double quotes in a later config call did not fail the check")

    def test_check_js_reads_a_trigger_only_when_its_quotes_match(self):
        # A trigger id opened with one kind of quote and closed with the other is not an id: a page whose only
        # config call carries one has no send wired, rather than the id cut short at the wrong quote.
        result = self.run_check(None, configs=["AtlasRing.config({label:'sample', trigger:\"trig_ok'x\"});"])
        self.assertIn("Send not wired", result.stdout,
                      "a trigger with mismatched quotes was read as a wired id")

    def test_check_js_refuses_exactly_the_ids_the_kit_ever_carried(self):
        self.assert_refused_matches_history()

    def test_a_wrong_hash_fails_the_history_check_rather_than_skipping_it(self):
        """A hash planted in check.js with no id behind it must fail the history check, not skip it: a skip here
        once let the release check pass with the protection broken."""
        import tempfile
        self.ids_or_skip()
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "check.js"
            one = sorted(self.refused_hashes())[0]
            copy.write_text(self.CHECK.read_text(encoding="utf-8").replace(one, "0" * 16, 1), encoding="utf-8")
            try:
                self.assert_refused_matches_history(copy)
            except unittest.SkipTest as skip:
                self.fail("the history check skipped on a planted wrong hash instead of failing: %s" % skip)
            except AssertionError:
                pass
            else:
                self.fail("the history check passed with a hash that no id in the history produces")

    def test_a_git_log_failure_fails_the_history_check_rather_than_skipping_it(self):
        """In a readable checkout, a git log that errors or times out fails the history check with the
        command and its error, not a skip: a skip there let the release check pass without verifying
        the refused ids. A checkout whose history cannot be read skips, as the neighbouring tests do."""
        self.ids_or_skip()
        with self.assertRaises(AssertionError) as wrong:
            self.history(log_command=["git", "log", "--no-such-option"])
        self.assertIn("--no-such-option", str(wrong.exception))
        self.assertIn("failed with", str(wrong.exception))
        with self.assertRaises(AssertionError) as slow:
            self.history(log_command=["sleep", "3"], timeout=1)
        self.assertIn("timed out", str(slow.exception))
        self.assertIn("sleep", str(slow.exception))

    def test_the_history_check_names_why_a_checkout_cannot_be_read(self):
        """The skip names which of the three unreadable-checkout cases it is; a directory that is not
        a git repository is one (git absent and a shallow clone are the other two)."""
        import tempfile
        with tempfile.TemporaryDirectory() as empty:
            ids, why = self.history(root=Path(empty))
        self.assertEqual(ids, set())
        self.assertEqual(why, "the checkout is not a git repository")

    def test_the_template_extract_build_fails_the_depth_gate_only(self):
        """The storyboard README's refresh check for the template expects `extract` + `build` of it to fail the
        depth gate only: extract succeeds, and the build stops at depth, not at provenance. The builder must
        also still write a usable page: the same sample, cut to the two cards that carry no depth fields (the
        FYI card and the closing card) and wired classic, builds a page that carries the house-kit marker and
        passes check.js G0."""
        import shutil, subprocess, tempfile
        if not shutil.which("node"):
            self.skipTest("node is absent: the kit's Node checks cannot run here")
        build = self.TEMPLATE.parent / "build.js"
        with tempfile.TemporaryDirectory() as tmp:
            content, page = Path(tmp) / "c.js", Path(tmp) / "rt.html"
            extract = subprocess.run(["node", str(build), "extract", str(self.TEMPLATE), str(content)],
                                     capture_output=True, text=True, timeout=60)
            self.assertEqual(extract.returncode, 0,
                             "extract of the template failed: %s" % ((extract.stderr or extract.stdout)[-200:]))
            built = subprocess.run(["node", str(build), "build", str(content), str(page)],
                                   capture_output=True, text=True, timeout=60)
            self.assertNotEqual(built.returncode, 0,
                                "the template's build passed, so its sample cards now carry the depth fields")
            self.assertIn("BUILD FAIL (depth:", built.stdout)
            self.assertNotIn("BUILD FAIL (one versioned page per topic)", built.stdout)
            facts = json.loads(content.read_text(encoding="utf-8")[len("module.exports="):].rstrip(";\n"))
            slides = facts["slides"]
            where, dayone, signoff = (slides.index("{id:'where'"), slides.index("\n\n{id:'dayone'"),
                                      slides.index("\n\n{id:'signoff'"))
            facts["slides"] = ("\n" + slides[where:dayone].rstrip(",\n") + ",\n"
                               + slides[signoff:].lstrip("\n"))
            facts["classic"] = True
            content.write_text("module.exports=" + json.dumps(facts, indent=1) + ";\n", encoding="utf-8")
            usable = subprocess.run(["node", str(build), "build", str(content), str(page)],
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(usable_build_problems(usable, page), [])
            text = page.read_text(encoding="utf-8")
            self.assertIn('<meta name="atlas-house-kit" content="v1">', text)
            g0 = subprocess.run(["node", str(self.CHECK), str(page), "deck"],
                                capture_output=True, text=True, timeout=60)
            self.assertNotIn("G0 not built", g0.stdout + g0.stderr,
                             "the built page does not pass check.js G0: %s" % ((g0.stdout or g0.stderr)[-200:]))

    def usable_build_problems_with_a_page(self, **result):
        import tempfile, types
        with tempfile.TemporaryDirectory() as tmp:
            page = Path(tmp) / "rt.html"
            page.write_text("<title>Sample page</title>", encoding="utf-8")
            return usable_build_problems(types.SimpleNamespace(**result), page)

    def test_a_crashed_usable_build_is_a_defect(self):
        """A builder that crashes after writing the page fails the usable-page test."""
        self.assertNotEqual(self.usable_build_problems_with_a_page(returncode=2, stdout="", stderr="Error: boom"), [])

    def test_a_clean_usable_build_is_no_defect(self):
        self.assertEqual(self.usable_build_problems_with_a_page(returncode=0, stdout="BUILD PASS", stderr=""), [])

    def test_a_killed_usable_build_is_a_defect(self):
        # A build killed by a signal is no browser-absent stop, whatever it left on stderr.
        self.assertNotEqual(self.usable_build_problems_with_a_page(returncode=-9, stdout=BROWSER_ABSENT_STDOUT,
                                                                   stderr=BROWSER_ABSENT_STDERR), [])

    def test_a_browser_absent_build_without_build_fail_is_a_defect(self):
        self.assertNotEqual(self.usable_build_problems_with_a_page(returncode=BROWSER_ABSENT_EXIT, stdout="",
                                                                   stderr=BROWSER_ABSENT), [])

    def test_a_browser_absent_build_with_another_failure_is_a_defect(self):
        # A page that fails G0 stops check.js before the browser loads, so only the fit check names the missing
        # module: the build's stdout then carries check.js's own G0 failure beside the closing BUILD FAIL line.
        stdout = ("built rt.html\n== polish check (check.js deck)\nG0 not built from the house kit\n"
                  "  page does not remember where he was: paste kit/atlas-place/atlas-place.js and call "
                  "AtlasPlace.init({deck,dots,ids,key})\nFAIL: G0\n"
                  "== fit check (folded, open, laptop)\n" + BUILD_STOPPED + "\n")
        self.assertNotEqual(self.usable_build_problems_with_a_page(returncode=BROWSER_ABSENT_EXIT, stdout=stdout,
                                                                   stderr=BROWSER_ABSENT_STDERR), [])

    def test_a_browser_absent_build_that_stops_only_at_the_browser_is_no_defect(self):
        self.assertEqual(self.usable_build_problems_with_a_page(returncode=BROWSER_ABSENT_EXIT,
                                                                stdout=BROWSER_ABSENT_STDOUT,
                                                                stderr=BROWSER_ABSENT_STDERR), [])

    def test_a_browser_absent_build_whose_closing_line_is_not_last_is_a_defect(self):
        # The closing BUILD FAIL line is what the build prints last; anything after it is a build that went on.
        self.assertNotEqual(self.usable_build_problems_with_a_page(returncode=BROWSER_ABSENT_EXIT,
                                                                   stdout=BROWSER_ABSENT_STDOUT + "built rt.html\n",
                                                                   stderr=BROWSER_ABSENT_STDERR), [])

    def test_a_browser_absent_build_with_a_failed_gate_on_stderr_is_a_defect(self):
        self.assertNotEqual(self.usable_build_problems_with_a_page(returncode=BROWSER_ABSENT_EXIT,
                                                                   stdout=BROWSER_ABSENT_STDOUT,
                                                                   stderr=BROWSER_ABSENT_STDERR + "FAIL: G0\n"), [])


# The Missing Links connector's tools, measured from its tool list on 18 Dec 2026, and show_sample, which came later.
# The directory edition does not carry the connector, so its worked examples name none of them.
CONNECTOR_TOOLS = ("calls_closed", "calls_due", "calls_get", "calls_outcome", "calls_record", "ml_delete", "ml_fetch",
                   "ml_index", "ml_save", "ml_search", "my_space", "my_words", "report_status", "send_report",
                   "show_board", "show_cards", "show_sample", "space_delete", "start_here")


def worked_example_defects(text):
    """One line per defect in a worked-examples text. Empty means it keeps the rule.

    The marketplace form writes through the connector: a write names `calls_record` or `calls_outcome` with `confirm`.
    In it one yes covers one write: the next write needs a new question and a new yes."""
    defects = []
    intro, *parts = re.split(r"(?m)^## ", text)
    if len(parts) != 3:
        defects.append(f"expected 3 examples, found {len(parts)}")
    for number, part in enumerate(parts, 1):
        if "Fictional example." not in part:
            defects.append(f"example {number}: not labelled fictional")
        asked = answered = False
        writes = 0
        for line in part.splitlines():
            is_write = bool(re.search(r"`calls_(?:record|outcome)`", line))
            is_outcome = "`calls_outcome`" in line
            if "Shall I keep this?" in line:
                asked, answered = True, False
            elif asked and re.fullmatch(r'[A-Z][a-z]+: "yes"', line.strip()):
                answered = True
            elif is_write:
                writes += 1
                if not (asked and answered):
                    defects.append(f"example {number}: a write with no question and yes before it")
                if "`confirm`" not in line:
                    defects.append(f"example {number}: a write that does not name confirm")
                if is_outcome:
                    results = re.findall(r"result `(\w+)`", line)
                    if len(results) != 1 or results[0] not in ("held", "not_yet", "own"):
                        defects.append(f"example {number}: an outcome with no single known result")
                    elif results[0] == "own" and "words" not in line:
                        defects.append(f"example {number}: result own without the person's words")
                asked = answered = False
        if writes == 0:
            defects.append(f"example {number}: no write shown")
        if asked:
            defects.append(f"example {number}: a question with no write after it")
    if re.search(r"\b(?:19|20)\d\d\b|\b\d{1,2}:\d{2}\b", text):
        defects.append("a year or a clock time written as digits")
    return defects


def directory_example_defects(text):
    """One line per defect in the Directory edition's worked examples. Empty means it keeps the rule.

    The Directory edition keeps nothing, so its examples write nothing anywhere: three examples, each opening with
    "Fictional example.", and none offers to keep a call, names the record's `calls/` or `register.md`, or names a
    tool of the Missing Links connector."""
    defects = []
    intro, *parts = re.split(r"(?m)^## ", text)
    if len(parts) != 3:
        defects.append(f"expected 3 examples, found {len(parts)}")
    for number, part in enumerate(parts, 1):
        opening = next((line for line in part.splitlines()[1:] if line.strip()), "")
        if not opening.startswith("Fictional example."):
            defects.append(f"example {number}: does not open with Fictional example.")
    for words in ("Shall I keep this?", "calls/", "register.md"):
        if words in text:
            defects.append(f"a write to the person's record: {words}")
    for name in re.findall(r"\b(?:" + "|".join(CONNECTOR_TOOLS) + r")\b", text):
        defects.append(f"names the Missing Links connector tool {name}")
    return defects


def example_files():
    """The shipped files that are examples: a file in an examples/ folder, or one whose name says example."""
    return [rel for rel in shipped_files()
            if "examples" in rel.split("/")[:-1] or "example" in rel.rsplit("/", 1)[-1].lower()]


def unlabelled_examples(rels, root=ROOT):
    """The example files whose text never says it is fictional."""
    return [rel for rel in rels if not re.search(r"\bfictional\b", (root / rel).read_text(encoding="utf-8"), re.I)]


class WorkedExamples(unittest.TestCase):
    DIRECTORY = PLUGIN.parents[1] / "directory" / "missing-links"
    # Examples in bundled copies that keep their upstream bytes and do not say they are fictional. They are not edited
    # (a line of ours in one would break its pin in tests/bundled.json); a copy we change is labelled instead.
    UNLABELLED_UPSTREAM = {
        "plugins/missing-links/shared/reference/artifact-example.html",
        "plugins/missing-links/skills/canva-creator/reference/examples/boutique-brief-campaign.md",
        "plugins/missing-links/skills/content-strategy/reference/examples/retail-boutique-example.md",
        "plugins/missing-links/skills/contract-review/reference/examples/flagged-summary-saas.md",
        "plugins/missing-links/skills/invoice-chase/reference/examples/firm-reminder.md",
        "plugins/missing-links/skills/invoice-chase/reference/examples/gentle-reminder.md",
        "plugins/missing-links/skills/month-end-prep/reference/examples/pl-narrative.md",
        "plugins/missing-links/skills/smb-onboard/reference/examples/happy-path.md",
        "plugins/missing-links/skills/social-content-engine/reference/examples/okonkwo-campaign.md",
        "plugins/missing-links/skills/tax-season-organizer/reference/examples/quarterly-estimate.md",
    }

    def test_every_shipped_example_is_labelled_fictional(self):
        unlabelled = set(unlabelled_examples(example_files()))
        self.assertEqual(sorted(unlabelled - self.UNLABELLED_UPSTREAM), [],
                         "examples of ours, or bundled copies we changed, that do not say they are fictional")
        self.assertEqual(sorted(self.UNLABELLED_UPSTREAM - unlabelled), [],
                         "listed as unlabelled upstream examples but labelled or not shipped: drop them from the list")
        upstream = {"plugins/missing-links/" + rel for rel in unchanged_bundled_files()}
        self.assertEqual(sorted(self.UNLABELLED_UPSTREAM - upstream), [],
                         "only a bundled copy with its upstream bytes may stay unlabelled")

    def test_the_example_rule_finds_an_unlabelled_example(self):
        rels = [rel for rel in example_files() if rel.endswith("worked-examples.md")]
        self.assertEqual(len(rels), 2, rels)
        self.assertEqual(unlabelled_examples(rels), [])
        with tempfile.TemporaryDirectory() as t:
            for name, text in (("examples/a.txt", "# A sale\n\nAcme paid on time.\n"),
                               ("b-example.txt", "# B\n\nFictional example. Acme paid late.\n")):
                (Path(t) / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(t) / name).write_text(text, encoding="utf-8")
            self.assertEqual(unlabelled_examples(["examples/a.txt", "b-example.txt"], Path(t)), ["examples/a.txt"])

    def test_three_labelled_fictional_examples_with_a_yes_before_each_write(self):
        base = PLUGIN / "skills" / "missing-links"
        text = (base / "references" / "worked-examples.md").read_text(encoding="utf-8")
        self.assertEqual(worked_example_defects(text), [], PLUGIN)
        outcomes = [line for line in text.splitlines() if "`calls_outcome`" in line and "result `" in line]
        self.assertIn("result `held`", outcomes[-1], PLUGIN)
        self.assertIn("references/worked-examples.md", (base / "SKILL.md").read_text(encoding="utf-8"))
        base = self.DIRECTORY / "skills" / "missing-links"
        text = (base / "references" / "worked-examples.md").read_text(encoding="utf-8")
        self.assertEqual(directory_example_defects(text), [], self.DIRECTORY)
        self.assertIn("references/worked-examples.md", (base / "SKILL.md").read_text(encoding="utf-8"))

    def test_the_rule_goes_red_on_each_planted_defect(self):
        path = PLUGIN / "skills" / "missing-links" / "references" / "worked-examples.md"
        good = path.read_text(encoding="utf-8")
        self.assertEqual(worked_example_defects(good), [])
        planted = {
            "a write with no yes before it": good.replace('Ines: "yes"\n', "", 1),
            "a write that does not name confirm": good.replace("`calls_record` with `confirm`", "`calls_record`", 1),
            "an outcome with no result": good.replace(" result `not_yet` and", "", 1),
            "a held call closed as own": good.replace("result `held`", "result `own`", 1),
            "a year in digits": good + "\nIn 2031.\n",
            "a fourth example": good + "\n## Example 4: one too many\n\nFictional example.\n",
        }
        for name, text in planted.items():
            self.assertNotEqual(text, good, name)
            self.assertNotEqual(worked_example_defects(text), [], name)

    def test_the_directory_rule_goes_red_on_each_planted_defect(self):
        path = self.DIRECTORY / "skills" / "missing-links" / "references" / "worked-examples.md"
        good = path.read_text(encoding="utf-8")
        self.assertEqual(directory_example_defects(good), [])
        label = "Fictional example. Ines, an invented person"
        self.assertIn(label, good)
        planted = {
            "an example that does not open with its label": good.replace(label, "Ines, an invented person", 1),
            "a fourth example": good + "\n## Example 4: one too many\n\nFictional example.\n",
            "an offer to keep the call": good + "\n> Shall I keep this?\n",
            "a write to calls/": good + "\nThen write the card to `calls/ines.md`.\n",
            "a row in register.md": good + "\nThen add one row to `register.md`.\n",
            "a write through calls_record": good + "\nThen call `calls_record` with `confirm`.\n",
            "an outcome through calls_outcome": good + "\nThen call `calls_outcome` with result `held`.\n",
        }
        for name, text in planted.items():
            with self.subTest(case=name):
                self.assertNotEqual(text, good, name)
                self.assertNotEqual(directory_example_defects(text), [], name)


if __name__ == "__main__":
    unittest.main()
