<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are removed (upstream lines 18-19, 50-51) or edited to read without them (lines 32, 34, 36), and lines are edited so that the check for recent payments covers 14 days in every source and the owner is asked who has paid before anything is drafted (lines 36, 38, 42), and so that an invoice is matched by its number first, and one without a number in its own currency, and a pay link goes in only where the approval gates allow it (lines 20, 22), and lines on how far back MYOB reports are edited (upstream lines 13); see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->
# More sources

More invoices in scope. Same tone-matching, same approval gates.

---

## AR sources

Ledgers are peers (`../../../shared/connector-neutrality.md`): whichever is connected is the AR source. If two are connected, ask which holds the invoices and name it.

| Source | Notes |
|---|---|
| MYOB | Per-customer outstanding balances with at-risk flags, plus standard payment terms. Read-only, about three financial years of history |
| NetSuite | AR aging via reports and SuiteQL |
| QuickBooks | AR aging report with invoice dates, due dates, and days outstanding |
| Xero | Aged receivables by contact (`get_aged_receivables`) with invoice detail |
| Zoho Books | `list_invoices` with `status=overdue` (sort by `due_date`): each row carries `due_days`, `balance`, `customer_name`, `email`, `reminders_sent`, `last_reminder_sent_date`, and the hosted `invoice_url` to put in the reminder. `list_contacts` with `filter_by=Invoice.OverDue` gives the per-customer total. No send-reminder tool: reminders route to the mail connector or come back as copy, as for MYOB |
| Airwallex | `list_billing_invoices` with `status: FINALIZED` and `payment_status: UNPAID`. Each row carries `amount_due`, `currency`, `due_at`, `days_until_due`, `billing_customer_id`, and the `hosted_url` pay page to put in the reminder, where the approval gates of `SKILL.md` allow it. Airwallex assigns its own `number` (`INV-XXXX-0002`) that matches nothing in the ledger — match by the ledger invoice number in `metadata` where both sides have it, else by customer (`retrieve_billing_customer` on `billing_customer_id` for the name and email) plus amount, in the same currency, plus due date. `VOIDED` invoices still report `UNPAID`; the status filter drops them. `hosted_url` is present only for `CHARGE_ON_CHECKOUT` invoices; an `OUT_OF_BAND` (bank transfer) invoice may carry only `pdf_url`. No send-reminder tool: reminders route to the mail connector with the pay link in the body |

**Pull from every connected source, then deduplicate.** The same invoice can appear in both the ledger and the processor. Match on the ledger's invoice number, and where one side carries none on customer plus amount, in the same currency, plus due date, and prefer the ledger's version — it is what the owner's books say. The approval gates of `SKILL.md` hold for a pay link from any of these sources.

**MYOB gives you the balance and not the person.** It returns customer names and what they owe, with no email address or phone number attached. Match each name to a contact in Gmail, Microsoft 365, or the CRM before drafting, and when no match exists say so by name — "three customers on the list have no email on file" — rather than dropping them out of the run quietly.

MYOB is also the one AR source that cannot send. Every MYOB-sourced reminder routes to the mail connector or comes back as copy.

---

## The paid-in-the-last-14-days check

This check runs across every connected processor and storefront, not just one.

A customer who paid through a processor on Friday and gets a QuickBooks-driven reminder on Monday is the single most damaging failure in this skill. It is embarrassing, it looks careless, and it lands on the customers who pay reliably.

Check Square, Shopify and every other connected processor, and the payments in the ledger, before drafting anything. If any of them shows a settled payment in the last 14 days, flag as "possibly paid — verify" rather than drafting. A pending or denied one keeps no reminder back; one that was refunded since does.

Window: 14 days for every source but two, and in it every payment, whoever it is from. Airwallex's invoices are all read, paid or not: the `paid_at` of a paid one says since when it reads `PAID`, and nothing on an unpaid one says when a part of it was paid. So are an overdue customer's shop orders: they are listed by the day they were placed, not by that of their payment. Of all other shop orders, a guest's too, read those placed or changed in the 14 days. Where the list cannot be asked for the changed ones, an older one that was paid in those days does not show: name that in the question to the owner. Say in the summary when a source was read for less.

**The check alone is not enough.** It can miss a payment: Square lists one location unless it is asked for each, Shopify hides orders older than 60 days unless the connection was allowed to see them, and a payment through an Airwallex pay link stands on no invoice. So the owner is asked too, every time (step 2 of `SKILL.md`).

Matching key: email where both the ledger and the processor or storefront expose one; otherwise name, marked "name match only — verify" in the table. A processor's customer record and a ledger's customer record for the same person routinely differ in name form; the email is the stable key.

Airwallex's check is the invoice itself: one that reads `PAID` while the ledger still carries the balance is "possibly paid — verify," whenever it was paid. Read that list to its last page: one with a `paid_at` in the last 14 days goes in the question to the owner, also where the ledger has closed that invoice, and so does an unpaid one with an `amount_due` below its `total_amount`, unless the ledger shows that payment and its day (step 2 of `SKILL.md`).

---

## Sending

| Route | When |
|---|---|
| Airwallex | No send tool (Airwallex Billing has no API to email an invoice). The reminder goes out through the mail connector (or as copy) with the invoice's `hosted_url` as the pay link, or `pdf_url` when there is no hosted page. For a ledger-only invoice the owner can ask for a link: `create_payment_link` with `title`, `amount`, `currency`, `reference` and `metadata` set to the ledger invoice number, no `shopper_email`. Minted inside the batch approval, never on its own |
| Gmail or Microsoft 365 | Everything else — queues a real draft in the owner's mailbox |
| Draft only | No mail connector. Copy formatted to paste |

Queuing into the owner's actual mail client is a meaningful improvement over handing back text. It lands in their drafts folder where they already work, and it keeps the thread history intact.

---

## Voice

Reminders go out under the owner's name. Read [the shared voice profile](../../../shared/voice-profile.md) before drafting.

Two separate things are at work and both matter:

- `tone-matching.md` decides **how firm** the message is, from payment history
- The voice profile decides **how it sounds**

A correctly firm reminder that doesn't sound like the owner still gets rewritten by hand, which is the outcome the skill exists to prevent.

---

## What doesn't change

- Nothing sends without explicit approval, one batch at a time
- No reminder to anyone not in an AR report. Never from memory
- Good payers get gentle, repeat-late payers get firm, and the scoring is unchanged
- No connector at all still works: an AR CSV in, drafted reminders out
