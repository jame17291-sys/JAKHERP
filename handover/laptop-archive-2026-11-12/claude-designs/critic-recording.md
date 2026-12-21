**Critique of the meeting-recording design for JAKH ERP**

The design's main approach holds up: reuse the native SFU recording, and add an upload destination, a policy, consent and retention. I checked this against the code. Two of the design's claims are wrong, and several other points are wrong, insecure or duplicate existing controls. Nothing was edited, and Odoo was not run.

**A. Wrong about existing code**

1. **SFU version.** The snapshot bundles odoo/sfu client v1.3.3 (built 2026-09-09, hash 120df21; `framework/jakh_erp/addons/mail/static/lib/odoo_sfu/odoo_sfu.js:13876-13880`). The design says server "v1.4.0 or later" and plans an S7 check against v1.4.0.
   - Correction: pin the SFU server to the exact release that matches the bundled client.
   - A newer server needs the client rebuilt through `scripts/build_framework_fork.py`, not through the "Custom SFU Bundle" setting.
   - The "at least 2 participants" limit conflicts with `test_07_force_sfu_for_solo_recording` (`mail/tests/discuss/test_rtc.py:418`). Verify it against the pinned release.

2. **The access group list is already extended elsewhere.** `jakh_resources/models/access.py:28-43` replaces `access_setup._allowed_groups` with a wrapper around `jakh_core_original`.
   - If a second addon copies that pattern, the two wrappers overwrite each other and one addon's groups disappear.
   - A hook is the right fix, but put it on `jakh.access.preset`, where `_jakh_resource_groups` already lives, not on `res.users`.
   - Move jakh_resources onto the same hook in the same change, with version bumps for both addons and `jakh_resources/tests/test_resources.py` updated.

3. **The gateway server blocks are generated.** The demo and every customer block in `gateway/nginx.conf` are produced by `deploy/release/gateway_config.py` from `deploy/tenants/*.json`, between marker lines that are "never edited by hand".
   - Customer hosts use `gateway/customer-host.nginx.conf` plus generated entries. jakh.net's own server is website-only.
   - S6 must change `gateway_config.py`: the SERVER template, plus an internal listener per system modelled on `enquiry_listener`. Regenerate with `--write`/`--check` and update `tests/test_host_tool.py` and `tests/test_tenant_tool.py`.
   - The gateway is published only on 127.0.0.1 (`deploy/release/host.py:275`). Reaching it from a separate SFU VM needs a new port binding on the VPC interface, which is new exposure.

4. **There is no "private env file" for the ERP container.** `release.py run_app` (lines 877-897) passes no env file. Secrets are mounted files, following the `JAKH_PDF_SERVICE_TOKEN_FILE` pattern. `mail/tools/discuss.py:155-159` reads `mail.sfu_server_key` from the database before the environment, whatever the SFU toggle says. So a key typed into Settings silently overrides the env key and ends up in database backups and the demo golden copy.
   - Correction: mount an `sfu-key` file and have `promoted_launcher` export it for the serving process.
   - Require the database key parameter to be empty, and fail readiness if it is set.
   - Update `release.py`, `host.py` and the tenant tooling.

5. **A new addon touches more registries than the design lists.**
   - `.github/workflows/quality.yml:285-286` (install and test module lists).
   - `deploy/release/release.py:107` and `promoted_launcher.py:64-67` (versions and `REQUIRED_MODULES`). The release must install the new module, not only upgrade existing ones.
   - `tests/test_arabic_catalogs.py:39-42` (exact addon set) and `tests/test_release_launcher.py`.

6. **The proposed browser tests would never run.** No JAKH addon has `static/tests`, and CI runs no Hoot, tour or `browser_js` tests. Either add a browser test runner to native staging and CI (Chromium is already in CI for PDFs), or keep node static tests plus a recorded manual two-browser check. Do not count tests that never run.

7. **The new menu and message duplicate native features.** The native call message already shows "A recording is being processed and will be available here" (`mail/static/src/core/common/notification_message.js:47-56`, `.xml:17`). Call History, `action_view_recordings` and the Call Debrief player already list and play recordings. Drop the "Meeting Recordings" menu and the extra "Recording available" message; add project and expiry fields and filters to Call History instead.

8. **Recurring meetings share one channel** (`calendar_event.py:1398-1425`). The channel can also be created under sudo from the public join route (`calendar/controllers/main.py:124-132`). Overriding `_create_videocall_channel` and `write` misses the reuse path.
   - Compute the stored channel fields from `calendar_event_ids` (`calendar/models/discuss_channel.py:13`), as `_sync_videocall_channels` does.
   - Define series rules: the recording flag and project belong to the whole series.

9. **Database cascades bypass legal hold.** `discuss.call.history.channel_id` and the artifact's `discuss_call_history_id` are PostgreSQL ON DELETE CASCADE, so the artifact's `@api.ondelete` never runs.
   - Deleting a channel bypasses legal hold and leaves the attachment row orphaned, so the file is kept forever.
   - Add `@api.ondelete` on `discuss.channel` and `discuss.call.history` that refuses while any artifact is on hold, then unlinks the artifacts.
   - Consent `call_history_id` with cascade would erase the consent log; use restrict.

10. **Large uploads will exhaust memory and temp space.** The ERP container is `--read-only` with a 128 MB `/tmp` (`release.py:176`) and runs single-process (`workers=0`). Passing the file as `raw=` loads 0.3–1 GB into one worker.
    - Stream to the data volume, hash while streaming, and create the attachment from the stored file. Never use the system temp directory.
    - The `max_content_length` callable receives the controller instance (`http/dispatcher.py:196-200`); read the setting through `request.env` inside it.

11. **Arabic catalogue.** "84 empty msgids" is not reproducible: mail's `ar.po` has 826 empty entries, about 162 of them on call/recording paths. No JAKH catalogue carries upstream msgids today, so this is a new pattern.
    - It relies on the `translatedTermsGlobal` fallback, which exists for JavaScript only. Python strings have no global fallback.
    - Generate the list in the test instead of hard-coding a count, and confirm `test_arabic_catalogs` accepts foreign references.

**B. Security and privacy**

12. **Late consent grants access to earlier recordings.** `/consent` "updates viewers of existing artifacts", so a late joiner who agrees can watch segments recorded before they arrived. This contradicts decision 4. Make someone a viewer of an artifact only when their consent time is no later than that artifact's end. Never add viewers retroactively, and apply the same rule at `/complete`.

13. **Audio leaks before the consent dialog opens.** `sfuClient.recordingState` is set when the SFU authenticates the client (`odoo_sfu.js:13684-13686`), before the CONNECTED handler uploads tracks (`rtc_service.js:1843-1847`). The design's block flag is set later, and `/state` is reported by clients.
    - Gate the upload in the CONNECTED handler, before calling the original, on `this.sfuClient.recordingState` plus the user's own consent. Deny by default while consent is unknown.
    - This affects every participant during the P2P→SFU upgrade that a recording triggers, not only late joiners.
    - Handle calls hosted in another tab (`_remotelyHostedChannelId`, `_remoteAction`, `isHost`).
    - Put the pre-join check in `joinCall`, which every entry point reaches.

14. **`/observed` is client-reported.** Any participant, including a guest, can trigger false "started (not announced)" or "stopped" channel posts. Also, counting `start_observed` as an announcement makes the unannounced flag almost always false, because clients report before the SFU calls `/routing` at upload time.
    - Correction: "unannounced" means no `start_announced` from the starter identity the SFU signed.
    - `/observed` writes to the log only, with the reporter's name.
    - Channel posts come only from `/announce` and from the server-side `/routing` and `/complete` routes.

15. **Revoked permission keeps working mid-call.** Call tokens live 8 hours (`discuss_channel_member.py:631-638`). Disabling recording, editing the notice, removing the group or changing scope does not stop someone already in the call. Re-run readiness and `_jakh_recording_allowed_for(starter)` in `_get_recording_destination`, refuse if it fails, and log the refusal.

16. **Read-only managed users are not handled.** Follow the existing pattern: refuse to start a recording when `jakh_access_readonly` is set, and add the `managed_readonly_*` restriction rows (`jakh_core/security/ir.access.csv:18-41`) to the new models.

17. **Admins can re-share or move recordings.** The recording admin `rud` grant plus upstream `base.group_erp_manager` crud (`mail/security/ir.access.csv:177`) allow writing viewers, company, project, expiry and starter.
    - Block those fields in a `write` override so only server methods change them.
    - Give the recording admin read and delete only.
    - Set and clear legal hold through logged methods.

18. **An immutable audit model already exists.** `jakh.audit.event` with `_append()` (`jakh_core/models/foundation.py:136-165`) cannot be written or deleted. Use it for hold, delete, expiry, notice approval, start and upload events instead of a new log model. Make consent immutable the same way (write and unlink raise), not just "no access rule".

19. **Consent does not prove what was shown.** Consents store only a notice version, but editing the notice overwrites its text.
    - Snapshot each approved version (English and Arabic text plus a hash) so it cannot change.
    - Separate editing from approval, so the editor cannot approve their own notice.
    - Set retention for consent and log rows too.

20. **Demo site: keep recording off.** On demo.jakh.net, View-as means prospects share demonstration users (`jakh_branding/models/view_as.py`, `deploy/SALES-DEMO.md`). Consent and viewing would happen through shared accounts of real prospects.
    - Drop the 1-day-retention option.
    - Refuse recording and consent for `jakh_view_as_demo` users and View-as sessions.

21. **Backups keep deleted recordings.** Daily offsite filestore archives are append-only and expire only by bucket lifecycle (`deploy/offsite/jakh_backup.py`). A deleted or expired recording survives in backups.
    - The notice must say this, or the owner decides to keep recordings outside the backed-up filestore.
    - Size the backup bucket for recording growth.

22. **SFU sharing and disk.** One SFU key shared by demo and customers conflicts with "one runtime per customer". Use one SFU per customer unless the owner approves sharing. In S7, check that the SFU deletes its local copies after upload or failure.

23. **The internal listener's IP allow-list will not work.** At the http level, nginx trusts `CF-Connecting-IP` from the Docker gateway IPs (`gateway/nginx.conf:61-64`, and `<private-ip>` on customer hosts). Traffic through a published port arrives from those IPs, so `allow <SFU IP>` never matches, and allowing the gateway IP admits anyone who can reach the port.
    - Treat the upload token as the real control and override the real-IP setting in that server.
    - Preferably run the SFU container on the private Docker network and use the existing 8081 pattern (`allow <container IP>`).

24. **Upload replay.** Lock the artifact row (`FOR UPDATE NOWAIT`) before accepting the body, so two parallel uploads with the same token cannot both succeed.

25. **AI and MCP.** State that `mail.call.artifact`, consent, notice and audit rows stay out of `jakh_mcp` MODELS (`models/tools.py:28`). The page AI must receive no recording media or consent data.

**C. Conflicts and over-building**

26. **`'excludes': ['cloud_storage']` contradicts decision 6.** If the owner chooses cloud_storage, the module holding the policy and consent could not be installed. Drop that alternative or split the destination into its own module. Also, cloud_storage exists only in `engine-source`, not in the framework snapshot, so that path is a framework build change too.

27. **Simplify the SFU callbacks.** Override `discuss.channel._get_recording_address()` (`discuss_channel.py:1154-1172`) to return the internal base URL.
    - `/routing` and `/complete` then never pass through Cloudflare, so public hosts can return 404 for all of `/mail/rtc/recording/`.
    - The WAF skip rule, the rate limit and the `web.base.url` requirement all go away.

28. **Scope does not match the request.** Requiring `video_full_screen` plus an event flag by default blocks ad-hoc "Start Now" meetings and video calls in groups. The user asked to "enable meeting recording in video mode". Set the default to match the request, keep the event flag optional, and let the owner decide.

29. **Small items.**
    - `portal_discuss` is an unneeded dependency; mail already provides `mail.assets_public`.
    - `_broadcast_recording_availability` runs under sudo and tells the whole channel a recording exists, including guests and decliners. Document it or broadcast per viewer.
    - The expected failure of upstream `test_02` never surfaces, because JAKH CI does not run upstream mail tests.

Key files:
- /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/addons/jakh_resources/models/access.py
- /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/deploy/release/gateway_config.py
- /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/deploy/release/release.py
- /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/deploy/release/host.py
- /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/addons/jakh_core/models/foundation.py
- /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/mail/tools/discuss.py
- /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/mail/static/lib/odoo_sfu/odoo_sfu.js
- /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/mail/static/src/discuss/call/common/rtc_service.js
- /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/mail/models/discuss/discuss_channel.py
- /Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/calendar/models/calendar_event.py