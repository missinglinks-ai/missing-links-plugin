#!/usr/bin/env python3
"""Directory-listing checks that need no outside tool: every skill says which tools it relies on,
and the README names every host that the host reader below finds in the plugin's manifest or server file.

  python3 plugins/missing-links/tests/test_listing.py
"""
import json
import re
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
DECLARED = PLUGIN / "skills" / "missing-links-reconcile" / "references" / "declared.json"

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
        connectors, tools = declared_connectors()
        self.assertTrue(connectors and tools, "the declared state lists no connector or no connector tool")
        skills = sorted(PLUGIN.glob("skills/*/SKILL.md"))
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
        root = PLUGIN.parents[1] / "directory" / "missing-links"
        for edition in (PLUGIN, root):
            skills = edition / "skills"
            method = (skills / "missing-links/SKILL.md").read_text()
            self.assertIn("Wait for a yes for this request", method)
            self.assertIn("offline execution", method)
            self.assertIn("No reports folder", (skills / "missing-links/references/report.md").read_text())
            self.assertIn("No unattended searches", (skills / "missing-links-reconcile/references/declared.json").read_text())
            self.assertIn("Stop here for report-only checks", (skills / "missing-links-reconcile/SKILL.md").read_text())
            self.assertIn("Never execute generated commands", (skills / "kdd-bisociation/SKILL.md").read_text())
            self.assertIn("Microsoft Azure in Singapore", (edition / "README.md").read_text())
        self.assertEqual(set(json.loads((root / ".mcp.json").read_text())["mcpServers"]),
                         {"missing-links", "notion", "asana", "hubspot"})

    def test_release_inventory(self):
        import hashlib
        for edition in (PLUGIN, PLUGIN.parents[1] / "directory" / "missing-links"):
            declared = edition / DECLARED.relative_to(PLUGIN)
            facts = json.loads(declared.read_text())
            self.assertEqual(facts["version"], json.loads((edition / ".claude-plugin/plugin.json").read_text())["version"])
            for path, expected in facts["files_sha256"].items():
                self.assertEqual(hashlib.sha256((edition / path).read_bytes()).hexdigest(), expected, path)


class NoPrivateDataInThePackage(unittest.TestCase):
    """Both editions are public. Pages, scheduled tasks and answers of the people who built the kit stay out of them."""

    PUBLIC_START_PAGE = "skills/missing-links-pages/assets/design-system/assets/StartHere/start-here.json"
    UPDATE_URL = "https://claude.ai/artifact/RTK5bMPY3Lr4cnLXLHkE1t"
    PRIVATE_REFERENCES = {
        "link to a published page": re.compile(r"claude\.ai/artifact/(?=[A-Za-z]*[0-9])[A-Za-z0-9]{12,}"),
        "link to a Claude session": re.compile(r"claude\.ai/(?:code/session_|chat/|share/)[A-Za-z0-9-]{8,}"),
        "fixed scheduled task": re.compile(r"trig_[A-Za-z0-9]{8,}"),
        "message to a fixed chat": re.compile(r"a2a_send"),
    }
    DATED_RECORD = re.compile(r"\b\d{1,2}:\d{2}|\b(?:19|20)\d{2}\b|\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b")

    def private_references(self, text, rel=None):
        if rel == self.PUBLIC_START_PAGE:
            text = re.sub(re.escape(self.UPDATE_URL) + r"(?![A-Za-z0-9_-])", "", text, count=1)
        return sorted(kind for kind, pattern in self.PRIVATE_REFERENCES.items() if pattern.search(text))

    def test_no_file_points_at_a_private_page_task_or_chat(self):
        found = []
        for edition in (PLUGIN, PLUGIN.parents[1] / "directory" / "missing-links"):
            for path in sorted(edition.rglob("*")):
                rel = path.relative_to(edition).as_posix()
                if not path.is_file() or path.suffix in (".png", ".pyc") or rel == "tests/test_listing.py":
                    continue
                found += ["%s: %s" % (path.relative_to(PLUGIN.parents[1]), kind)
                          for kind in self.private_references(path.read_text(encoding="utf-8"), rel)]
        self.assertEqual(found, [])

    def test_only_the_update_link_is_allowed_on_the_start_page(self):
        text = self.UPDATE_URL + " https://claude.ai/artifact/" + "Ab3" * 7
        self.assertEqual(self.private_references(text, self.PUBLIC_START_PAGE), ["link to a published page"])

    def test_the_reference_patterns_tell_real_ids_from_placeholders(self):
        for text in ["https://claude.ai/artifact/" + "Ab3" * 7, "claude.ai/code/session_" + "Ab3" * 7,
                     "trigger:'trig_" + "Ab3" * 7 + "'", "a2a_send to a chat"]:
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
        dated = {part: self.DATED_RECORD.findall(text) for part, text in sample.items() if self.DATED_RECORD.search(text)}
        self.assertEqual(dated, {}, "dates in the template's sample come from a real page: %s" % dated)


if __name__ == "__main__":
    unittest.main()
