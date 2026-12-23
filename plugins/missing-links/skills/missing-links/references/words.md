# Your words for Missing Links

What you can say, and what Claude does. Say it in your own words: these are examples, not commands to type exactly.

| You say | Claude does | Skill |
| :- | :- | :- |
| "set up Missing Links" (or start, install) | Runs the setup: one card of what it will set up, then waits for your yes | missing-links |
| "find the missing links" / "fill in the gaps" | Looks at where you are and your goal, and names the one link missing between them, on a card | missing-links |
| "show me the decision card" | Brings the open choice as a decide card: your principle, every option backed, a sealed guess, and the link it closes with a done-when | missing-links, missing-links-pages |
| "teach me" (about a card or a step) | Explains the card or step in plain words before asking you anything | missing-links |
| "run radar" / "what did the radar find" | Searches, after your yes to each search, for what would close each open missing link, scores each find with Exa Decisions when it is connected (otherwise a text check, unscored), and shows at most three | atlas-radar |
| "what connections are we missing" | Finds links between two areas nobody has connected yet, and tests each one | kdd-bisociation |
| "is my Missing Links up to date" / "check my setup" | Compares your setup with this version and fixes each difference on your yes | missing-links-reconcile |
| "something broke" / "send feedback" | Drafts a report in chat, without your notes or other people's names, and shows its words and where it would go; only on your yes to those exact words and that route does it go (rule: `report.md`) | missing-links |

Not yet a phrase: "design a missing link". Nobody has used it yet, so it does nothing special; say what you want designed and Claude treats it as a decision.

How these words were chosen (11 Dec 2026): from the phrases actually used while the method was built. A phrase becomes a trigger in a skill's description only after the skill-description test shows it loads the right skill at least as often as the current description.
