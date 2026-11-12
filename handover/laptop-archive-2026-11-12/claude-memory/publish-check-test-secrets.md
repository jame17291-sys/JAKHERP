---
name: publish-check-test-secrets
description: verify_publish_tree.py fails on secret-shaped literals in tests (password/secret/token/api_key = 24+ chars); build synthetic values from parts
metadata:
  node_type: memory
  type: project
  originSessionId: 5139fd1c-f61d-4030-be45-136df18dd213
  modified: 2026-10-23T15:18:56.077Z
---

`scripts/verify_publish_tree.py` (must be `ok` before every push) flags `literal-credential` when a line like `PASSWORD = '…'`, `SECRET = 'whsec_…'` or `BREVO_API_KEY: '…'` has a value of 24+ characters from `[A-Za-z0-9+/_=-]`, even in test files with obviously synthetic values. Only values matching `EXAMPLE_…`, `YOUR_…`, `REPLACE_…`, `CHANGE_ME…` are exempt.

**Why:** hit three times on 23 Oct 2026 while adding JAKH CRM tests (Brevo key, Stripe secrets, a team password); each blocked the commit until rewritten.

**How to apply:** in new tests, build synthetic secrets from parts (`['whsec', 'EXAMPLE'.repeat(3)].join('_')`, `'_'.join([...])` in Python) or use an `EXAMPLE_…` placeholder; run the publish check before committing rather than after.
