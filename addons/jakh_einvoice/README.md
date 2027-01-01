# JAKH E-Invoicing

Sends a posted customer invoice or credit note to an accredited UAE provider (Wafeq) and shows what became of it.
**It connects to the provider's test system only.** A live key is refused when it is entered and again before any
connection is opened. Nothing reaches a customer or the Federal Tax Authority, and this is not evidence of compliance.

## What it does

1. **Connection** (Settings & administration → E-invoicing connection): one per company, with the taxpayer and grant
   IDs the provider shows and its test key. Without a connection nothing appears on invoices and nothing is sent.
2. **Check with the provider** (E-invoice tab of a posted invoice): JAKH checks the invoice, then the test system does.
   Nothing is kept.
3. **Send to the test system:** the exact bytes and a sending key are kept, and a scheduled job sends them. A lost
   answer is repeated with the same bytes and key, which the provider recognises, so there is never a second document.
4. **Follow:** delivery and tax authority status are read every 30 minutes for seven days. The test system never
   reports to the authority.

## The key

Keep it in a file on the server and name that file in `JAKH_EINVOICE_KEY_FILE`, or let a system administrator type it
into the connection. It goes to a table nobody can read through the screen or the API. Never put a key in this
repository, a ticket or a chat.

## What is refused, on purpose

- A minus line on an ordinary invoice, and a live key or any system but the test one.
- A certificate whose retention or advance line has another VAT than the work, one with a taxed deduction, and a retention
  release whose VAT was charged with the work (that one needs no e-invoice).
- A customer outside the UAE, a private individual, and a VAT rate without a clear category.
- Totals that differ from the posted ones by even one fils.

## Payment certificates

One line goes out with the amount payable now: the work less retention and the advance recovered, as a continuous supply,
naming the contract and the advance invoices (Ministry of Finance guidelines version 2.1, 10.4 scenario 5, 17.1.1, 17.2).
The advance and each retention release are their own invoices. A deduction without VAT, such as delay damages, stays off the
e-invoice and only lowers the payment. A certificate that goes down credits the contract's latest invoice that covers it. The
posted invoice and the accounts stay as they are. This is JAKH's reading of the published rules, not tax advice: a registered
tax agent confirms it before live use.

## Before live use

A live mode, a tax agent's confirmation of the above, receiving supplier invoices, exports, locking a sent invoice against
reset to draft, and a guard for restored copies: a copy of a live database must never send.

Retention still held a year after the work can owe its VAT: `jakh_operations` reminds finance 30 days before, and shows the
date on the contract (`models/retention_vat.py`).

## Tests

`tests/test_lib_standalone.py` needs no Odoo: a made-up provider answers on this computer over HTTP, including lost
answers, refusals and every documented error. `tests/test_einvoice.py` covers the records, access and sending inside
Odoo with a made-up provider.
Built from the provider's public developer guide as read on 1 January 2027.
