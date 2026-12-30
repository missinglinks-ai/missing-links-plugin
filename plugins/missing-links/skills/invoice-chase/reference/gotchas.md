<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are removed (upstream lines 25-30) or edited to read without them (lines 7, 9, 31, 33, 37, 39), and lines are edited so that the check for recent payments covers 14 days in every source and the owner is asked who has paid before anything is drafted (lines 9, 41, 43, 45), and so that one invoice in two systems is matched with its customer and its currency, and a doubtful match waits for the owner (lines 33, 51); see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->
# Gotchas

Known failure modes for invoice-chase.

---

**Customer paid via check or bank transfer — not visible in a payment processor.**

The cross-reference only catches payments that went through a connected processor or storefront, or that somebody has entered in the ledger. A customer who paid by check or ACH may still appear as overdue in AR. Note this in the summary: "Connected sources and the ledger only — check/ACH payments not entered yet are not verified." Let the owner confirm before drafting (step 2 of `SKILL.md`).

---

**QuickBooks AR includes internal or test accounts.**

Some setups include internal billing accounts or test records in AR. Before drafting, filter out customers whose email domain matches the owner's domain, and flag any customer name containing "Test," "Internal," or "Demo."

---

**Multiple overdue invoices from the same customer — send one email only.**

Never draft two separate reminders to the same customer in one batch. Consolidate all overdue invoices into one email with a total amount and a list of invoice numbers. Two emails to the same person in one batch looks disorganized and may trigger a spam filter.

---

**A payment processor and QuickBooks may both carry the same invoice.**

If a customer appears in both QuickBooks AR and a processor's overdue invoices, it may be the same invoice in two systems. Match on the ledger's invoice number first; where one side carries none, match on customer + amount, in the same currency, + due date. When uncertain, ask the owner which one is open (step 2 of `SKILL.md`), and draft for neither until then.

---

**A payment processor returns 429 rate limit errors.**

A processor's connector can rate-limit when the requested date window is wide.

*Fix:* Query a **14-day window** ending today, and no wider. This is the default in the workflow. A customer's shop orders and Airwallex's invoices are read without a window, to the last page, and so is a page of them that has to be asked for again (step 2 of `SKILL.md`).

*Retry pattern:* If a 14-day query returns 429, retry immediately with a **3-day window**. A narrower window reduces the response payload and usually succeeds.

*Fallback:* Name the source and the days that stay unread in the question to the owner, and in the summary table: "not read — verify manually." Do not silently drop the caveat — the owner needs to know the cross-reference was cut short before approving any sends.

---

**Airwallex invoice numbers match nothing in the ledger.**

Airwallex numbers its invoices itself (`INV-XXXX-0002` style). Its numbers do not match a ledger invoice, while the ledger invoice number stored in each invoice's `metadata` does. Match on `metadata` first. When either side lacks it (subscription-generated invoices often have no `metadata`), resolve `billing_customer_id` with `retrieve_billing_customer` and match on customer plus amount, in the same currency, plus due date. Never put Airwallex's own number in a reminder as the invoice number; the customer's copy carries the ledger number.

---

**Airwallex voided invoices still report `payment_status: UNPAID`.**

A voided invoice keeps `payment_status: UNPAID`, so a list filtered on payment status alone includes invoices nobody owes. Always pass `status: FINALIZED` too (or drop any row whose `status` is `VOIDED`).

---

**Airwallex account name may not match the business name.**

`get_account_details` can return a legal name that does not match the owner's business while the account nickname does. Confirm the account by the nickname or identifiers before treating it as the wrong account; do not stop the run on the legal name alone.

---

**Airwallex cannot send a reminder.**

There is no send-reminder or notify tool on an invoice; Airwallex's own billing skill says the same ("no API to email invoices directly"). Every Airwallex-sourced reminder goes out through the owner's mail connector, or comes back as copy, with the invoice's `hosted_url` as the pay link. `hosted_url` only exists when `collection_method` is `CHARGE_ON_CHECKOUT`; an `OUT_OF_BAND` invoice may have only `pdf_url` — link that and tell the owner the customer will pay by bank transfer. `create_payment_link` does take a `shopper_email` that emails the link from Airwallex — do not use it here; the reminder is the owner's message, in the owner's voice, from the owner's mailbox.

---

**Two Airwallex connectors exist; the owner wants the production one.**

There are two: **airwallex** (production account, `mcp.airwallex.com/mcp`) and **airwallex-developer** (sandbox plus docs). The plugin declares the production one. Airwallex's own guidance is to take tool names from the connected server's tool list rather than assume them, so on first use confirm `list_billing_invoices`, `retrieve_billing_customer`, and `create_payment_link` exist by name and adapt if the production server names them differently. If the owner connected the developer connector by mistake, every figure is sandbox data: say so and stop.
