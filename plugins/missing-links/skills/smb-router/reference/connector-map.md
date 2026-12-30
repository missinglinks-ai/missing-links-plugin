<!-- Changed by Missing Links: lines that named two payment services this plugin leaves out are removed (upstream lines 34, 60, 64, 90-91) or edited to read without them (lines 13, 21-25, 33, 61), and lines that named skills this plugin leaves out, or that counted or numbered them, are removed (upstream lines 27-28, 30-31, 54-57, 59, 65-66, 88-89, 92, 96) or edited to read without them (lines 78, 80), and a line is edited to open the cash forecast on Shopify alone, as that skill does, and to say what the owner is then asked for (lines 23), and two to say what the year-end 1099 list of a US business needs beside MYOB (lines 33, 94); see NOTICES.md. Where a remaining step names payment sources, apply it to every connected payment connector. -->
# Connector Map

Required and optional connectors per skill, plus each skill's zero-connector fallback. The router uses this to avoid recommending something that will partially fail, and to offer the fallback path instead.

**The lists below are the tested paths, not a wall.** When the owner wants a skill to use a tool that is not listed for it, route to `build-connector` first — it checks the connector directory, then connects through Zapier. Once the connection exists, the tool joins that skill like any other optional connector, with the same approval gates.

Every skill works with zero connectors. "Required" below means required for the *connected* path — the fallback column is always available.

**Call shapes.** Parameter shapes that connectors require and tool descriptions do not make obvious are collected in [`../../../shared/connector-call-shapes.md`](../../../shared/connector-call-shapes.md); a skill reads the row for a connector before its first call to it.

**One product, possibly two entries.** The owner's own connector and the plugin's manifest registration of it (`small-business:<name>`) count as one; a gate opens if either is authorized (`../../../shared/connector-neutrality.md`, "One connector, two registrations").

**Gates are categories, not vendors.** Where a row says "a ledger," any of MYOB, NetSuite, QuickBooks, Xero, or Zoho Books opens the gate; "a payments connector" is Square or any other payment processor the owner has connected; "a CRM" is any of HubSpot, Monday.com, Salesforce, or Zoho CRM (Salesforce is owner-added as a custom connector, not in the manifest); "a storefront" is either of Shopify or Square (the connectors that hold orders and stock); "Mail" is either of Gmail or Microsoft 365; "a file store" is either of Google Drive or Microsoft 365 (Microsoft 365 is one connector covering both of those categories, and is owner-added as a custom connector, not in the manifest); and none ranks above another (`../../../shared/connector-neutrality.md`). Vendor lists are alphabetical. Capability limits that matter to a gate are in the footnotes under each table, stated as what the connector holds, not as a ranking.

---

## Run the business

| Skill | Required | Optional | Zero-connector fallback |
|---|---|---|---|
| `report-builder` | any one data source | Expensify, HubSpot, MYOB, NetSuite, QuickBooks, Ramp, Shopify, Square, Xero, Zoho Books | CSV/XLSX upload — fully functional |
| `business-pulse` | none | Calendar, DocuSign, Expensify, Gmail or M365, Gusto, HubSpot, MYOB, NetSuite, QuickBooks, Ramp, RingEx Chat, Shopify, Slack, Square, TikTok Ads, Xero, Zoho Books, Zoho Desk | builds from whatever exists, or pasted data |
| `cash-flow-snapshot` | a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books), a payments connector, or Shopify on its own; the owner is asked for the bills and fixed costs that none of them holds, and about the sales still to come, where customers pay without an invoice or none is open and no file gives them | Gusto, Ramp, Shopify | CSV upload |
| `month-end-prep` | a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books) | Expensify, Gusto, Ramp, Shopify, Square | statement/CSV uploads |
| `invoice-chase` | a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books) | Airwallex, Gmail, Microsoft 365, Shopify, Square | AR CSV in, drafted reminders out |
| `ap-processor` | a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books) + Mail (Gmail or M365) | Expensify, Ramp | PDF/photo bill upload, entries exported |
| `inbox-manager` | Gmail or M365 | Slack | pasted/forwarded email text |
| `contract-review` | none (file upload) | DocuSign, Drive or M365, Gmail or M365 | file upload is the primary mode |
| `tax-season-organizer` | a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books); MYOB names no payee, so for the year-end 1099 list of a US business, where it is the only one, ask at once for a payment export or another source | Expensify, Gusto, Ramp, Square | CSV/document upload; the tax math is US-only (`../../../shared/currency-and-locale.md`) |

Ledger capability notes (what each holds, per its own reference files):
- **MYOB** — P&L, AR and AP balances, sales totals, payment terms. No bank or cash balances, no vendor or payee detail, no customer email addresses. A skill that needs those asks the owner or uses another source, and says so.
- **Xero** — P&L, bank transactions, bills, invoices, aged receivables, organisation record. Bill and invoice attachments are visible. See `../../month-end-prep/reference/xero-reconcile.md`.
- **NetSuite** — full ledger via reports and SuiteQL. Common at the larger end of the segment.
- **QuickBooks** — full ledger, with the report traps in `../../../shared/quickbooks-report-traps.md`.
- **Zoho Books** — invoices, estimates, sales orders, expenses, purchase orders, customer payments, bank and cash account balances, contacts with a 1099 flag, organisation record. No bill object, no bank-transaction feed, no journals, no report endpoints (P&L, cash flow, aging). A skill that needs those asks for the export and says so; see `../../month-end-prep/reference/zoho-books-reconcile.md`.
- Two ledgers connected: read both, one named as the source of record for totals, never summed.

Storefront and point-of-sale capability notes (what each holds, per its own reference files; the category is defined in `../../../shared/connector-neutrality.md`):
- **Shopify** — orders, customers, products with images, stock levels, and ShopifyQL analytics; shop record carries country and currency. No payouts: the connector's scopes exclude Shopify Payments, so settlement timing is asked of the owner, never inferred (`../../cash-flow-snapshot/reference/v2_sources.md`). One `productId` per inventory read (`../../../shared/connector-call-shapes.md`).
- **Square** — orders with line items, catalog with images, inventory counts, payments, and payouts; merchant record carries country and currency. Payments list one location per call, so skills iterate locations. Payouts can be structurally absent on a production account.
- A storefront alone satisfies any gate written as "a CRM, a payments connector, or a storefront": order history is who bought what and when.
- Storefront and payments connectors both connected: an order and its settlement are one sale. Revenue comes from the one the owner names as source of record; the other supplies timing, fees, or stock.

## Grow the business

| Skill | Required | Optional | Zero-connector fallback |
|---|---|---|---|
| `proposal-builder` | Drive or M365 | Apollo, Atlassian, Canva, DocuSign, Notion, Trello, Zoom; a ledger or a payments connector for pricing history and the deposit invoice | uploads in, DOCX/PDF out |
| `content-strategy` | QuickBooks, Square, or another payments connector whose transactions name the items sold; with totals only, offer the fallback at once | Shopify | sales CSV with item names, or a pasted list |
| `social-content-engine` | Canva | HubSpot, Mailchimp, Notion, Shopify, Trello | calendar + copy + briefs for manual posting |
| `canva-creator` | Canva, HubSpot | Shopify, Square — product photos and prices read from the store before the owner is asked for them | brief in; calendar, copy, and asset briefs out for manual design and posting |
| `grant-rfp-writer` | Drive or M365 | DocuSign, Calendar, Trello | document upload + web search |

## Build & meta

| Skill | Required | Optional | Fallback |
|---|---|---|---|
| `build-agent` | none | whatever it builds against | native |
| `build-connector` | none | Emergent, Zapier | it builds the fallback |
| `smb-onboard` | none | all | interview-based, recommends what to connect |
| `brand-style` | none | website via WebFetch | plain-words brand description; house default on skip |

## Commands (5 folders)

The five command folders are listed below.

Commands inherit the requirements of the skills they chain. The lead skill's requirement decides whether the command can start; optional legs degrade per skill.

| Command | Gate to start |
|---|---|
| `/report-pack` | any one data connector, or CSV |
| `/pay-the-bills` | a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books) + Mail (Gmail or M365) |
| `/close-month` | a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books) |
| `/tax-prep` | a ledger (MYOB, NetSuite, QuickBooks, Xero, or Zoho Books), and where MYOB is the only one, what the row of `tax-season-organizer` asks for; the tax math runs only for a US business |
| `/monday-brief` | none — degrades gracefully |
