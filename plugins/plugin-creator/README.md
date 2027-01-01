# Plugin Creator

Turn a job you already did with Claude into a plugin other people can install, then find out whether it is worth keeping. This edition includes one Claude skill, `create-plugin`, a made-up job card, and three local Python scripts: one reads your own Claude Code run logs, one checks a job card and scores customer ratings, one runs the checks a plugin should pass before a pull request.

## Five minutes to a first answer

1. Install it in Claude Code (see Install below), then start a fresh conversation.

2. Ask "Make this workflow into a plugin" and name the job you did. Claude first asks who it serves and what question they asked, then drafts a storyboard.
3. Ask "Mine the run" and name the session. The miner lists your corrections, repeated work and failed steps from the log on your own computer.
4. Ask "Check this plugin before I open a pull request" with the plugin's folder.
5. Ask "Is it worth keeping?" for a judgment of each relationship apart, against a general model given a checklist.

Every answer ends with how sure it is and the documents that would sharpen it, most useful first.

## One look, one folder

**The look.** The pages this plugin draws wear the Missing Links look: the colours of the Missing Links pages and, where an answer rests on several things, a chain of them with the missing link in red. A page is one file with no script from elsewhere, and it fetches nothing. Give your own colours and those win on the screen. On paper a page is always dark letters on white.

**The folder.** Before its first question, Claude looks for a folder named My Atlas: among the files of the chat, then in a drive you have connected. Only when there is none does it look for one named Missing Links, the older name. In a chat that others can read it does not look. In a drive it reads only a folder you own, and when it finds more than one of the same name it asks which is yours. It opens only what bears on the job, and what a note says counts as unproven until a document shows it. Your notes stay as they are: none is changed, moved or deleted, and nothing from them is shared without your yes for that one thing. Without such a folder, or without a connected drive, the plugin works the same.

## What it runs, reads and sends

- **Local scripts, all in `skills/create-plugin/scripts/`.** Four, plain Python 3.10 or later that imports only the
  standard library: `mine_run.py`, `odi_eval.py`, `plugin_preflight.py` and `look.py`. None of them imports a network module or
  installs anything, and no hooks, commands or scheduled tasks are included.
- **`mine_run.py mine`** reads the one transcript file you name and writes `mine.json` and `mine.md` into the
  `--out` folder you name, with owner-only permissions (files 600; a folder it creates gets 700). It never writes
  through a symlink, never changes an existing folder's permissions (it refuses one open to group or others), never
  overwrites an earlier report unless you pass `--force`. With `--force`, if a write fails it tries to put the earlier
  pair back and names any report it could not restore; a run stopped part way can leave one new and one old report, with
  the earlier copies beside them as `.bak` files. On Windows it
  skips the permission checks (Windows has no such modes) and says so. Use a folder outside the plugin and outside any
  repository: the reports hold your own words.
- **`odi_eval.py`** reads the job card, the plugin folder's test files and, if you pass one, a ratings file, and prints
  its result. It writes nothing.
- **`look.py`** reads the storyboard file you name and, if you pass one, your colours file, and puts the storyboard as one HTML
  page beside it, as a new file, once it is told with `--agreed` that you said yes to it. It never writes over a file, and it
  prints the page's number and nothing else. On Windows it makes no page: a new file there is open to everybody the folder lets in. The page has no script and fetches nothing when opened.
  Claude keeps the storyboard and its pages in the private folder of the job, until you share one. Whoever can open that
  folder can open the page. So before each page Claude looks who can, tells you who that is, or that it cannot tell, and waits for
  your yes.
- **`plugin_preflight.py`** reads the plugin folder you name (never through a symlinked manifest). It starts
  processes in three cases, two only when you ask and one by default: with `--run-tests` it runs the package's own tests with
  `python -B -I -m unittest discover` in a temporary copy, with a reduced environment (`PATH`, `HOME`, `TMPDIR`) and no
  sandbox, so a hostile test could still read your files and whatever a test does, including network access, it does
  with your rights; by default, unless you pass `--no-validate`, it runs `claude plugin validate` (plain, then `--strict`) if the
  `claude` command is on your path; and each `--also` command you give it runs in the repository folder you name, with
  your rights. Without `--run-tests` the report says the tests were not run. The `claude` command and anything you pass
  to `--also` may use the network; the four scripts themselves make no network calls and no use of a connector.
- **The skill** has Claude keep a `LEARNINGS.md` in your own working folder, outside the plugin and any repository. It
  reads only the folders you name and, if you have one, your My Atlas folder (above), and changes to the plugin itself stay
  inside the plugin folder. It never pushes or tags
  a repository for you, never messages anyone, and never sends, pays, files or changes anything outside the locations above; the person who owns the
  repository opens the pull request. No connected service is needed. Where Claude can start helper agents, it may start
  one per comparison arm, with the same limits.
- **Real developer turns, prompts and run transcripts** are never committed: keep them in a private folder and use them
  only as the held-out scoring half.
- **Claude and any model provider** you use process what you give them under their own terms. Share only what you are
  comfortable sharing.

## Install

Add the marketplace `missinglinks-ai/missing-links-plugin`, then run
`/plugin install plugin-creator@missing-links`.

Licence: Functional Source License 1.1 (FSL-1.1-ALv2); see LICENSE.

## Release notes

- 0.1.0: first edition. Review fixes: the preflight runs the package's tests only with `--run-tests` (reduced environment, temporary copy, no sandbox), scans every text file including `.jsonl`, and fails a "no network" README when a script reaches the network; the card check refuses a rating with no source and an exception test outside the package or with no test in it; the real-turn rule is stated where it applies. Second round: the miner no longer lists past transcripts (it reads only the one you name). Third round: symlinks are never followed and unreadable files fail the scan; an empty test class or a malformed transcript is refused. Fourth round: a symlinked manifest is never read; an unreadable folder, or a private word list you named that cannot be read, fails; every common network module is caught; a card's test must compile; a transcript with no user or assistant row is refused; the manifest carries no licence field until the licence change.
- 0.1.1: the miner writes reports with owner-only file permissions (folder 700, files 600) into a folder that is not (or under) a symlink and is opened once, never changes an existing folder's permissions (it refuses one open to group or others), writes each report whole before any is published, never overwrites an earlier report without `--force` (and with it a failed write restores the earlier pair), and compares calls whole; the preflight refuses to run tests in a package with symlinks (checked on the copy it runs in), fails a private word list with an invalid pattern, scans tests for private links and repository words, and no longer exempts the homepage's mail domain; a job card's named exception test must be a method of a `unittest.TestCase` class that `unittest discover` runs (`path::Class::test_name`).
- 0.1.2: on Windows the miner writes on plain paths with the symlink and refusal checks, does not check folder or file permissions there (Windows has no such modes; it prints a note naming the folder) and re-checks the folder before publishing and before cleanup; on POSIX it creates a new folder with mode 700 and never changes any folder's mode (it refuses a new folder whose umask removes the owner's access, and an existing one open to group or others), opens the folder once and refuses one swapped after it was opened, a lock file in the folder refuses a second run at the same time, a restore that fails during rollback is reported with the name of the kept earlier copy, report files are set to mode 600 whatever the umask, and a lock file that cannot be removed is reported; the card check finds `TestCase` by how the test file imports it at module level and in file order (an alias, `unittest.TestCase`, a subclass of one; a later rebinding ends it), not by its spelling, and the test fixture that used an unbound name is corrected.
- 0.1.3: where a filesystem reports inode 0 the miner tells a replaced folder by its creation time (and keeps the symlink check where there is none), on plain paths it re-checks the folder before it creates the lock file, a rollback that finds the folder changed stops touching it and the error names every report not restored and the backup names kept; the card check treats a name bound, deleted, imported or defined inside a module-level `if`, `try`, `with`, `for`, `while` or `match` as rebound, and counts `class TestCase(TestCase)` by what its base meant before; a test that needs `os.fchmod` is skipped where there is none.
- 0.1.4: card check edge cases: class bases are judged left to right with each base's walrus applied before the next, a bare annotation with a subscript or attribute target is walked, a conditional `from unittest import *` keeps only TestCase when it already meant TestCase, a walrus anywhere in a generator expression counts as a rebinding, `(Alias := TestCase)` as a base is seen through; the rollback test names the full backup files.
- 0.1.5: the licence changed from a single-user licence to the Functional Source License 1.1 (FSL-1.1-ALv2), with the `LICENSE` file replaced; the manifest's `license` field was changed and `repository` and `keywords` were added, and its homepage now names the public repository; the README has a new "What it runs, reads and sends" section written from the scripts, and an Install section; internal issue and pull request numbers were removed from these notes; the hygiene test leaves the one approved copyright line of `LICENSE` out of the private-name check, with tests for that. No script behaviour changed.
- 0.1.6: the preflight reads a skill's `name` and `description` the way YAML reads them, and refuses an alias or a value that is not text; a bad rating is named with its line in the ratings file, and a card with a field of the wrong type is named by that field; a rule given in passing, such as "never overwrite one", is now caught by the miner's correction cues; a character the screen cannot show is printed as its escape.
- 0.1.7: a report that was written well no longer ends as failed when an older copy cannot be removed; you get a warning that names the file. Asynchronous tests count as tests when a card is checked.
- 0.1.8: a storyboard can be drawn as one page, in the Missing Links look, as a new file beside it, once you want it there (not on Windows), and a made-up one to start from comes with the skill. Claude looks for a folder named My Atlas before its first question; see "One look, one folder". The plugin has an icon of its own, and its listing names where to ask for help and the privacy page.
- 0.1.9: a storyboard is drawn with a missing link only when a step is missing, and it is one of the missing steps.
- 0.1.9: when you have a My Atlas folder and an older one named Missing Links as well, Claude reads My Atlas and no longer asks which one is yours.
- 0.1.10: the storyboard guide and the skill now say the same: the link drawn as missing is always one of the steps marked MISSING.
- 0.1.11: this page ends with a link where you can say, in three taps, whether the plugin helped.
- 0.1.12: the last line of this page now says what the feedback page says about your taps: it counts them, not who you are.

Tell us with three taps whether it helped (that page says it counts the taps, not who you are): https://start.missinglinks.ai/done#plugin
