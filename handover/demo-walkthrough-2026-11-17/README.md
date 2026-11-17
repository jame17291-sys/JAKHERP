# Demo walkthrough — 17 November 2026 (R42 live)

Signed-in browser walkthrough of demo.jakh.net on R42 (in-app browser, administrator; Arabic through the
"Construction Director" View-as persona switched to Arabic and back; the consultant portal through View as).
Look only: nothing confirmed, posted, sent or deleted; no account setting of the owner changed. About
09:00–09:50 UTC. Findings are ranked by what a prospect would notice first. Details: `findings.json`.

## Worked

- No visible "Odoo" on any screen checked. `<html lang>` is `en-US` / `ar-001`.
- English dates day first in lists, forms, project cards ("3 Mar"), portal (17/11/2026) and invoice
  ("Paid on 27/03/2026").
- Consultant portal counts correct in English ("2 RFIs · 1 submittal · 1 NCR to verify · 1 inspection") and
  Arabic, including the dual ("طلبا استيضاح · طلب اعتماد واحد · …").
- Arabic: stage names (جديد · قيد التنفيذ · منجز · تم الإلغاء), task label "مهام", Latin project names kept whole
  on cards; no English label left on the estimate, payment certificate, invoice or reports hub (only "XLSX").
- Flow: tender register → tender (bid decision, clarifications) → 8 BOQ estimates → project → 52 purchase
  orders → subcontractor payment application → 41 payment certificates → invoice INV/2026/00001 posted and
  paid with 5% VAT, retention and advance recovery → reports hub (78 reports in 13 groups).
- Lists open in about 1–3 s; forms about 1–4 s.

## Findings

| # | Severity | Where | What |
|---|---|---|---|
| 1 | High | Tender → Tender tab → Clarifications | The Question column shows raw HTML: `<p>Confirm the air/water-test standard…</p>` |
| 2 | High | Commercial → Payment certificates | 39 of 41 certificates say "Draft invoice created" although their invoices are posted and paid (January 2026 → INV/2026/00001 paid 27/03/2026). The status does not follow the invoice. |
| 3 | High | Reports → C01 Project cost & forecast (CVR) | Opens as an empty new form (no project, CPI/SPI "Undefined", title "Project cost & forecast ·") after about 7 s; nothing to show until Generate. |
| 4 | High | Demo data, all projects | Dates do not move: Marina Gate task deadlines 12–18 Nov are already past (all still "In Progress"); the nightly reset restores fixed dates, so the demo looks more overdue every day. Date-times on date-only facts show "4:00 AM". |
| 5 | Medium | BOQ estimate lines, payment certificate lines | Quantities and unit costs with six decimals (0.213600, 1.000000, 0.000000); lump-sum BOQ lines show a direct unit cost of 0.000000 under a 26.65M direct cost. |
| 6 | Medium | Estimate EST/2025/00011, Marina Gate tasks | The View-as account "Demo · Project Manager" appears as the estimate's project manager and as task assignee in business data. |
| 7 | Medium | Invoice form (any language) | Switching browser tab while an invoice is opening crashes the screen (`AccountMoveFormController.beforeVisibilityChange`: reading `activeFields` of undefined) and shows "Something went wrong"; in Arabic that box's body is still English. |
| 8 | Medium | Message history (chatter) on every record | Message times still month first ("Nov 14, 4:07 PM") although the page's own date setting gives "14 Nov, 4:07 PM" (R42 gap). |
| 9 | Medium | Project cards EN/AR | "1 Tasks" / "1 مهام": the per-project label has no singular. |
| 10 | Medium | Purchase order P00057 | No VAT (total = untaxed 8,400 AED) while customer invoices carry 5% VAT; Gulf Readymix Concrete supplies double-glazed windows; internal product code "[SHOW-W01]" visible. |
| 11 | Low | Payment certificate, reports hub | Developer wording: button "Acknowledge native credit", help "native accounting permissions", report text "Native employee claims…". |
| 12 | Low | Area pages (e.g. Sales & tenders) | Flattened sub-headings give duplicate links: "Customers" and "Products" twice under Sales & Quotations; "Settings", "Teams" repeated. |
| 13 | Low | Subcontracts area | No entry for the subcontract agreements themselves (they are purchase orders); only applications, amendments, entries, corrections, finance. |
| 14 | Low | Tender form | Pipeline stage "New" while the tender status is "Estimating" and the bid decision "Will bid": two statuses disagree. |
| 15 | Low | Purchase dashboard | KPI "-155.66 Days to Order" (negative, from demo dates). |
| 16 | Low | Customers/vendors | Some names end "(Demo)" (Silver Palm Investments (Demo), Titan Piling & Shoring (Demo)) and others do not. |
| 17 | Low | Reports hub | Numbering gaps (K04, F04, P03); card D1's "Who uses it" repeats its own name. |
| 18 | Low | Tender register at about 1,000 px | The table needs horizontal scrolling beside the status panel. |

## Not checked

PDFs by eye (no download; R42's own acceptance rendered a governed PDF with day-first dates), the date picker,
the client, supplier and subcontractor portals today (checked 16 November), the AI review panel (needs a demo
visitor account), phone layout of staff screens, and anything that creates, confirms or posts records.

## Suggested next release (R43)

Fix 1, 2, 3, 5, 7 (guard), 8, 9, 11 in source; fix 6 and 10 in the demo data; for 4, make the demo's dates
relative to the reset day (or roll them forward in the nightly reset) so tasks and deadlines stay current.
