# Website enquiries in JAKH ERP

Every form on jakh.net (demo request, contact) is saved in JAKH ERP and handled
at **https://jakh.net/enquiries** (administrators only, outside the ERP app).

## How it works

1. The website server validates the form, then posts it to the gateway's
   internal listener `http://<private-ip>:8081/jakh-intake/enquiry` with a bearer
   key. Docker does not publish port 8081 and only the website container
   (`<private-ip>`) may use it; the public path `/jakh-intake/` returns 404.
2. JAKH ERP re-validates, stores the enquiry once (a submission ID makes the
   website's single retry idempotent) and notifies every system administrator
   in the ERP inbox, which also drives browser/phone push. This does not depend
   on email.
3. If JAKH ERP cannot be reached after one retry, the website falls back to the
   existing SMTP email so the enquiry is not lost; the log records only
   `enquiry_erp_intake_failure`.

## Production setup (part of the reviewed release, not automatic)

1. Generate a random key (at least 32 characters) privately on the VM, never
   in chat or Git, e.g. `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
2. Store only its SHA-256 in JAKH ERP as the system parameter
   `jakh_branding.enquiry_intake_key_sha256` (Odoo shell:
   `env['ir.config_parameter'].set_str(key, sha256_hex)`).
3. Add `ENQUIRY_INTAKE_URL` and `ENQUIRY_INTAKE_KEY` to the website's private
   environment file and recreate only the website container.
4. Validate `gateway/nginx.conf` with `nginx -t` in the running gateway image,
   then reload the gateway.
5. Submit one clearly labelled test enquiry and confirm it appears at
   /enquiries and in the administrator's ERP inbox; mark it Spam afterwards.

Rotating the key: repeat steps 1–3. Removing the website variables returns the
form to email-only delivery.
