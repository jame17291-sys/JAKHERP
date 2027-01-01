# JAKH E-Invoicing

Sends a posted customer invoice or credit note to an accredited UAE provider (Wafeq) and shows what became of it.
**It connects to the provider's test system only.** A live key is refused when it is entered and again before any
connection is opened. Nothing reaches a customer or the Federal Tax Authority, and this is not evidence of compliance.

## What it does

1. **Connection** (Accounting → Configuration → E-invoicing connection): one per company, with the taxpayer and grant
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

- Invoices made from payment certificates, advances and retention releases, and any line that takes money off. How
  JAKH shows retention and advances waits for the accountant. Lift the guard in `_jakh_einvoice_document`
  (`waits_for_method`) and `lib/document.py` (`minus_line`) only with that answer.
- A customer outside the UAE, a private individual, and a VAT rate without a clear category.
- Totals that differ from the posted ones by even one fils.

## Before live use

A live mode, the accountant's method, receiving supplier invoices, exports, locking a sent invoice against reset to
draft, and a guard for restored copies: a copy of a live database must never send.

## Tests

`tests/test_lib_standalone.py` needs no Odoo: a made-up provider answers on this computer over HTTP, including lost
answers, refusals and every documented error. `tests/test_einvoice.py` covers the records, access and sending inside
Odoo with a made-up provider.
Built from the provider's public developer guide as read on 1 January 2027.
