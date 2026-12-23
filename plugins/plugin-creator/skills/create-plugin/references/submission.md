# Checks before a pull request

`scripts/plugin_preflight.py` runs the generic checks locally. It is a preflight, not the repository's gate: read that repository's own contributing notes and check workflow at its current tip, because they change.

Run `plugin_preflight.py <plugin dir>` (path in SKILL.md) with any of `--base-version X.Y.Z`, `--rules rules.json`, `--private-list-env NAME`, `--also "<repo check command>"`, `--repo <repo root>`, `--run-tests`. Exit 1 on any FAIL, 2 on bad input. Each line is PASS, FAIL, WARN or UNRUN; a check that could not run says so and is never shown as a pass.

| Family | What it checks |
|---|---|
| layout | manifest (never read through a symlink) parses with name, version, description; version is X.Y.Z and differs from the base; README present and says what the plugin runs, sends or fetches; at least one skill or command; a `tests/` folder |
| skills | each `skills/<name>/SKILL.md` has frontmatter whose `name` matches its folder (lowercase, digits, hyphens, at most 64) and a `description` that is non-empty and at most 1024 characters |
| junk | no `__pycache__`, `.pyc`, `.DS_Store`, `.env`, test caches |
| shape | every file that decodes as UTF-8 text (including `.jsonl`, `.csv`, `.json`, `.txt`, `.yaml`, `.html`; binaries are skipped) is scanned. No email address (except `example.*` and `noreply@`), phone number, key or token, or home-folder path |
| private | no link to a privately published page or a chat or session, no fixed task or session id, no instruction to message a fixed recipient, no trace of who approved something, no quotation next to a date or time unless the file says it is made up, and no script that reaches the network (http, sockets, mail and the like) unless the README names that use (a "no network" claim fails) |
| names | every line of your private word list (see below) |
| size | one pull request stays under about 1,500 changed lines and 40 files |
| tests | only with `--run-tests`: the plugin's tests run in a temporary copy, `python3 -B -I`, environment reduced to PATH, HOME and TMPDIR, with your rights and no sandbox. Without it the line reads UNRUN, "not run" |
| validate | `claude plugin validate <dir>` plain, then `--strict` (strict is a WARN) |
| also | each `--also` command, run in `--repo`, must exit 0 |

## Private word list

Names a package must not contain (people, companies, machines, internal tools) stay outside the package. Put one pattern per line in a file kept elsewhere and point an environment variable at it (`--private-list-env NAME`). A line with regular-expression syntax is read as a pattern, a plain word is matched whole in any case. Output prints counts and `file:line` only, never the word. Without a list the check prints UNRUN; a list you named that cannot be read, or is empty, is a FAIL.

## Optional repo rules

`--rules` takes a JSON file for one repository: `allowed_top` (allowed top-level entries), `repo_hygiene` (a list of `{"name", "pattern"}` words that fail in any shipped file), `size` (`warn_lines`, `warn_files`, `fail_lines`), `fixed_recipient` (`{"pattern"}`) and `email_allow` (a pattern). Without it, the repo-specific checks print UNRUN.

## Lessons from submitting

- Read every WARN. A worked example copied from the real run is a leak even with no name in it.
- Keep test-run material (cold-run transcripts, comparison answers) in your private working folder, outside the plugin and any repository.
- Scripts take paths as arguments and exit 2 with one line on bad input, never a traceback. Call them by path: `python -I` breaks sibling imports.
- A repository may list new plugins in a development catalog rather than its root listing; ask before adding a root entry. Size the pull request before opening it.
