# JAKH ERP | UAE electronic invoicing readiness

17 December 2026 · Local engineering preparation · No transmissions

## Decision for each legal entity

Confirm the revenue band, VAT registration, tax-group membership and in-scope transactions with the entity’s tax adviser. The demonstration sales ledger cannot establish JAKH’s own revenue band. The [Ministry of Finance guidelines, section 8](https://mof.gov.ae/wp-content/uploads/2026/10/UAE-Electronic-Invoicing-Guidelines_En.pdf#page=20) give the following dates for in-scope persons.

| Revenue | Appoint accredited provider by | Implement by |
|---|---|---|
| AED 50 million or more | 31 October 2026 | 1 January 2027 |
| Below AED 50 million | 31 March 2027 | 1 July 2027 |

For an entity in the upper band, escalate any missing appointment immediately. Check the current [Ministry provider list and decisions](https://mof.gov.ae/en/about-us/initiatives/einvoicing/). [Decision 197](https://mof.gov.ae/en/news/ministry-of-finance-amends-electronic-invoicing-regulations-to-ease-the-burden-on-businesses/) temporarily excludes transactions between members of the same tax group for 24 months from 1 January 2027. A shared ERP database or common ownership alone does not establish eligibility. Record evidence and an expiry for any exclusion.

## What works locally

The offline Python checker in scripts/uae_invoice_readiness.py accepts a normalized example expressed in decimal strings. Its scope is domestic, standard-rated, undiscounted, fully outstanding AED examples with one VAT category. It checks field presence, eight standard zero flags, simple tax identifiers, positive quantities, unit prices and the arithmetic from each line to the invoice. It checks credit references and reasons and distinguishes an exact replay from a changed payload under the same seller, type and number. The caller supplies prior fingerprints. There is no queue, durable replay protection, company setup, XML generator, provider account or network access.

The four tests in tests/test_uae_invoice_readiness.py include a half-fils rounding case. Three units at AED 125.50 give AED 376.50 net, 18.83 VAT and 395.33 due. A different currency, a nonstandard flag, an unhandled rounding difference or an absent endpoint stops the example. Synthetic identifiers deliberately do not prove registration or delivery. The checker cannot establish legal compliance.

## Mapping for the next implementation

Use the [Ministry mandatory fields, version 1.1, section 4.1](https://mof.gov.ae/wp-content/uploads/2026/10/UAE-Electronic-Invoice-Mandatory-Field-Requirements.pdf) as a starting point. The internal keys below are project names, not interchange codes.

| Field group | ERP source | Remaining work |
|---|---|---|
| 1–9 | Posted account.move number, invoice date, currency, maturity and payment terms | Classify invoice type and transaction flags explicitly. Obtain process, specification, payment codes and versions from the provider. Handle installments. |
| 10–20 | Issuing company’s legal partner, address, registration and VAT data | Verify licence type, tax scheme, endpoint and scheme separately for each entity. Freeze the legal snapshot at issue. |
| 21–29 | Sold-to legal partner and invoice address | Verify buyer endpoint, scheme, subdivision and registration. Never use an email as an inferred endpoint. |
| 30–38 | Posted untaxed amount, tax groups, totals and payment basis | Reconcile tax categories, prepayments, rounding and allowances with the original transaction. A later payment must not alter an issued payload. |
| 39–51 | Commercial invoice lines, unit of measure, product, tax and price | Map units and categories to approved lists. Test credit signs, FX conversion, line discounts, mixed rates and AED amounts. Exclude headings and notes from monetary lines. |
| Credits and construction | Reversal link, contract, approved certificate, advance recovery, retention and variation | Exercise partial credits, corrected invoices, deductions and staged billing with the accountant and provider. Never auto-classify retention as exempt. |

## Evidence from the private rehearsal

The 46 posted customer invoices in the Contracting company had a due date and a nonempty partner VAT value. Presence does not prove validity. All 81 posted supplier bills had zero recorded VAT. The input VAT came from receipts and journal entries. One line on each of S00010 and P00019 had no tax. Review tax treatment with supporting documents before issuing real invoices. Do not infer a rate from the five-percent example.

## Release gates

1. Confirm entity scope and select an accredited service provider. Obtain a test environment, versioned PINT-AE rules, code lists, response examples and service obligations.
2. Validate a provider-ready document against applicable XML schemas and business rules. Include VAT-registered and unregistered parties, credits, commercial invoices, exports and continuous supply where in scope.
3. Add an immutable outbox per issuer and document version. Enforce atomic uniqueness, signed callback verification and separate submission, delivery, rejection and tax reporting states. Reconcile acknowledgments after timeouts before retrying.
4. Keep credentials and payloads out of logs. Restrict access by company and duty. Test replay, provider outage, corrections, inbound duplicate detection and audit retention with synthetic data.
5. Obtain finance and technical sign-off before activating any connection. Keep demos disconnected. A printable PDF alone does not provide structured submission or a receipt.
