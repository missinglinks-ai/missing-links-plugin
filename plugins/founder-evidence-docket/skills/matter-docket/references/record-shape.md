# The docket record (docket.json)

One JSON file in the user's working folder. `build_docket.py` turns it into the dated page; 
`hearing_log.py` appends to it. A full made-up example: `../assets/docket.example.json`.

| Key | Holds |
|---|---|
| `meta` | title, matter, prepared_for, as_of, last_swept, next_check_by, canonical_copy, reading_copy |
| `summary` | three to five short lines |
| `cast` | role, name, firm (the firm or office), aliases (other names the user calls them by, and other spellings seen in chats and papers; one spelling under two roles shows a banner), acts_for (lawyers: whom they act for, case by case; it can change), channels[{channel, number_last4, last_swept}]. The user is a row too, with every number and phone they used |
| `rulings` | id, ruling, date |
| `goals` | list of goals the gaps are tested against |
| `documents` | id, file (path relative to the evidence folder), basis (`record` for an official paper such as an order or cause list; only such a paper confirms a law claim or a hearing), record_kind (`order` or `cause-list` on a `record` paper; a hearing is confirmed only by one of these), title, date (as printed on the paper), received_on (the day it reached the user; a paper dated after it was received, or after today, shows a banner), received_from, read_on, pages, sha, language, original, translation, translation_grade, translation_checked_by, meaning (what the paper states, never what it means in law), key_facts[{fact, where, grade}], corrections[{field, was, now, why, by, status applied/rejected}], uncertain[], image (optional local path). Identity papers: restricted true, id_last4, held_at, and no original, translation or image |
| `voice` | id, time, speaker, chat, read_on, sha, transcript, translation, summary, grade, checked_by, corrections[] |
| `chats` | id (C1..), title, received_from, number_last4, date, file, read_on |
| `chronology` | id (E01..), date, who, what, evidence[], grade, basis, matter |
| `decisions` | id (ADR-001..), date, title, status, context, decision, alternatives, consequences, decided_by, evidence[], grade, basis, open_questions, skeptic, matter |
| `gaps` | id (G01.., given by `hearing_log.py`), item, why, settled_by, who, handover, moves[] (line or evidence IDs), changes, priority, grade, closed_on, closed_by[] (the read D, C or V ids that settle it), closed_words (what a message said, when no paper settles it; written by `close-gap`), not_needed (true when that message says the paper is not needed any more), taken_back[] (earlier closings that were undone: on, why and what they said). A closed gap leaves the missing list and raises no grade |
| `drafts` | to, channel, text (never sent by the plugin; never states a legal period: the build refuses one), status (waiting, unsent, given or sent-seen; the first three count as waiting, sent-seen does not; no status counts as unsent), given_on, sent_on, rests_on (IDs of the standing rulings or accepted decisions it assumes; never an unanswered proposal: the build refuses one) |
| `hearings` | case, court, event_date, event, next_date, owed, source (cite D, C or V ids; the page shows only the ids), grade, basis, entered_on |
| `counsel_dates` | what, event, event_date, period, period_given_by (lawyer or court), period_source (cites a written D or C id in the record), computed, grade, confirmed_by |
| `asks` | ask, to (role), channel, sent_on, follow_up_by, gaps[] (the G ids it is meant to fill), answered_on, answer, about[] (the gaps of this ask the answer is about; none means all), source[] (the D, C or V ids that carry it), left (what is still open), left_with (who has it, when it is not the person who answered), left_by (the day it should be there), nothing_more (true when this person does not have it or their part has come another way), not_with (somebody else who turned out not to have it), later[] (what came in after the first answer: the same fields), unasked (true for the words of somebody who was not asked: no ask, no sent_on), taken_back (on, why: it was never sent). The user sends the ask; the plugin only logs it. `follow_up_by` passed with no answer from that person since, for the same gap, shows a banner |
| `law_claims` | id, instrument, provision, quote, source (a D id), version, kind (text or practice), grade. See `law-claims.md` |
| `updates` | date, what, evidence[] |
| `versions` | date, file |

The people file (`people.json`, private, a file of its own that only `people_papers.py` writes and reads) has two lists:

| Key | What it holds |
|---|---|
| `people` | role, name, lives_in (two letters of a country), must_sign, died, needed[] (paper names), papers[{kind, country (whose passport or card it is), doc (a D id), opened_on, valid_to or no_end_date true, name_as_printed, address_is (current, old or unknown: is it where the person lives now; the address itself is never written), held_by (who has it or promised to send it, as named in `people`), still_to_come, promised_on, replaced_by (the D id of the newer paper, once opened)}]. `needed` is met by a paper of the same kind, with or without its country: "passport" by any passport, "Norland passport" by one whose `country` is Norland; an application for a passport is not a passport. Each person needs a name of their own. |
| `searches` | person (as named in `people`), for (the paper, by its full name), where[] (each chat ID alone, each mailbox and folder looked through), from, to, from_first_message (true only when it began at the first message), everywhere (true only when somebody said that no chat, mailbox or folder is left). A paper is "not found" only when both are true, every chat in the register is covered and the search is 14 days old or less |

With made-up rows:

```json
{"people": [{"role": "sister", "name": "Hilde Quill", "lives_in": "NO", "must_sign": true,
             "needed": ["passport", "birth certificate"],
             "papers": [{"kind": "passport", "country": "Norland", "doc": "D007", "opened_on": "2033-05-01", "valid_to": "2033-09-03",
                         "name_as_printed": "QUILL, Hilde Anna", "address_is": "current", "held_by": "Hilde Quill"}]}],
 "searches": [{"person": "sister", "for": "birth certificate", "where": ["C1", "family mail"],
               "from": "2019-01-01", "to": "2033-05-04", "from_first_message": true, "everywhere": true}]}
```

`basis`, in order of trust: `record` (official record or court paper), `document`, `message` (chat,
photo, voice note), `user-stated`, `estimate`. `confirmed` needs record, document or message (a
hearing needs record); user-stated and estimate are always `inferred`. The build refuses (exit 3)
anything else, and a period not given in writing by a lawyer or court.

Grades are `confirmed`, `inferred` or `open`, nothing else. Older material may say measured,
declared or unknown: map them in that order.

Dates: a paper's `original` and `translation` keep its own writing (30.03.2033). In every other field write 2033-03-30:
30.03.2033 reads like a phone number there, and the page then withholds the whole text, or, with the optional
detection engine, may mask the date alone.

A court's own number (CS-2033-044) goes in the `case` of a hearing as the court writes it, and stays as it is in a
paper's `original` and `translation`. In every other field write case no. 44 of 2033: with seven figures or more it
reads like a phone number there.

IDs: `D` papers and files, `V` voice notes, `E` chronology lines, `ADR-` decisions. Append-only:
an ID once given is never reused or renumbered.
