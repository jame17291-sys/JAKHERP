## Change and verification

Describe the change, tests run, skipped checks and remaining risks. Keep credentials, deployment receipts and private infrastructure details out of GitHub.

## JAKH Assistant regression checks

For changes affecting the Assistant, its dependencies or demo releases, record pass, fail or skipped with a reason for each item. Use isolated fictional data for changes to records.

- [ ] Verify administrator and restricted visitor access in English and Arabic. Check home tiles, RTL, console errors and network failures. Revoke temporary accounts.
- [ ] Test the guided invoice in both languages with the real provider in an approved networked environment. AED 80,000 at 5% retention gives AED 4,000 retained and AED 76,000 payable before tax. Record provider results separately from isolated preview checks.
- [ ] Verify that only predefined fictional questions leave the free demo. Reject arbitrary text and ERP records. Keep credentials and provider payloads out of logs.
- [ ] Simulate six failures and confirm zero usage. Check that pending requests reserve slots, failures release them, five completed answers exhaust the allowance, and the sixth is blocked. Verify per-user isolation and Dubai midnight rollover.
- [ ] Check subscriber credentials and Claude separately. Verify AI Review, Jobs, Watches and Site Notes in both languages and confirm the Assistant cannot independently approve, post or pay.
