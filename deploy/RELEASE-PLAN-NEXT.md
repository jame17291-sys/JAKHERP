# Release r2 (21 October 2026, prepared): Brevo mail + compact enquiry screen

Parent: the live r1 ERP (`jakh-maintenance-r1-live`). Only `jakh_branding`
changes (9 files, `deploy/release/expected-delta.json`); the website gets the
one changed server file; the gateway is untouched. Stages as in r1: build →
backup → rehearse → cutover, then `mail` instead of `web`: it asks for the Brevo
API key (hidden), adds the ERP's "Brevo (jakh.net)" mail server and the
jakh.net sender, sends one test email to the owner, and restarts the website
with the key. `mail-rollback` archives the ERP server and restores the r1
website folder. The ERP container can reach api.brevo.com (checked read-only).

---

> **Completed 21 October 2026** — see `CURRENT-RELEASE.md`. PDF sandbox remains a known limitation.

# Next production release — plan (not started)

Source: GitHub `main` at `f0206f8` (CI green: source, website/gateway, native
regression). Follows the safe sequence in `CURRENT-RELEASE.md`. Every server
step is pasted by the owner in Cloud Shell; the agent prepares commands and
reads the output. Nothing here has been run on production yet.

## What ships

| Change | Modules / parts | Database effect |
|---|---|---|
| PDF reports start under Odoo's memory cap on Linux | `jakh_operations` (Python only) | none |
| 4bb0fe6 review fixes (workflow defaults, attachments, permits, dashboard) | `jakh_core`, `jakh_assurance`, `jakh_estimate`, `jakh_operations`, `jakh_workflow` | new field, view updates |
| Sign-in page at every width, Arabic login, language switch | `jakh_branding` | view updates |
| Sign-up by invitation only; opt-in email invitation | `jakh_branding` | one-time setting migration |
| Website enquiries + jakh.net/enquiries + admin notifications | `jakh_branding`, website server, gateway | new table, access rule |

## Phases

1. **Observe (read-only).** Fresh container/image/volume/network identities,
   installed module versions, disk/RAM, gateway config hashes, website
   environment variable names, outgoing mail servers, admin notification
   preferences. No change is made.
2. **Build.** A source-only child of the observed live ERP image with the
   reviewed addons from `f0206f8` (canonical framework rewrite as in
   `scripts/build_framework_fork.py`); verify payload hashes. Website image
   rebuilt from the same commit (server change only; pages unchanged).
3. **Back up.** Short coordinated HTTP/cron stop of the ERP, matched
   database-plus-filestore snapshot of the active working pair, ERP restarted
   unchanged. Record sizes and checksums.
4. **Rehearse on a copy.** Restore the snapshot to a disposable database and
   filestore, run the module upgrade there with the new image, then check:
   upgrade log clean, login (EN/AR), a construction-control PDF, enquiries page,
   invitation setting, record counts unchanged apart from the new table.
5. **Cut over.** Stop the live ERP, upgrade the same modules on the live
   database with the new image through the guarded launcher, start it; set the
   intake key (hash in ERP, key in the website environment), recreate only the
   website container, `nginx -t` then reload the gateway.
6. **Verify.** Public login EN/AR on phone and desktop, owner sign-in by the
   owner, one PDF print, one labelled test enquiry visible at /enquiries with an
   ERP inbox notification (then marked Spam), demo form shows success.
7. **Record.** Update `CURRENT-RELEASE.md` with the new identities, hashes and
   results; commit and push.

## Rollback

The old ERP container and image stay stopped but retained. Before any live
write after cut-over, rollback is: stop new ERP, restore the phase-3 pair,
start the old container. After live writes, reconcile instead of restoring.
Website/gateway rollback: previous website image and previous `nginx.conf`
(hash `1ef425cb…144b`); enquiries then fall back to email.

## Owner decisions before phase 3

- A maintenance window for two short ERP stops (backup, cut-over), each a few
  minutes; the website stays up.
- Admin notification preference: inbox notifications work regardless; email
  copies need a working outgoing mail server (Yahoo currently refuses messages).
