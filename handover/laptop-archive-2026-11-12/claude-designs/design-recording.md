# Design: meeting recording in video mode for JAKH ERP (Odoo 20 Community fork)

## 0. What this means and the decision

**What "video mode recording" is.** "Video mode" is the Discuss meeting view (`default_display_mode='video_full_screen'`), which calendar meeting links open. Recording a video means the native dialog's "Record video" option, which calls `setRecording({audio:true, video:true})`.

**Approach.** Use the recording that Odoo 20 already has: the Odoo SFU records on the server, then `/routing` asks for an upload slot, the file is uploaded, and `/complete` publishes it. Do not build a browser recorder.

**Why recording is impossible today:**
1. No SFU is deployed, so `canRecord()` is false.
2. `RtcController._get_recording_destination` raises NotFound (`/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/mail/controllers/discuss/rtc.py`). The SFU therefore has nowhere to upload and discards the recording.

**What JAKH adds:**
- an upload destination;
- a least-privilege recording policy;
- explicit consent for each participant;
- start/stop notices;
- project and company scoping;
- retention and legal hold;
- Arabic text.

**Transcription stays off.** `transcription: False` is unchanged. Meeting summaries for the page AI are out of scope for this design.

## 1. Owner decisions needed before enabling (not code)

1. **Consent and notice wording (EN/AR).** UAE counsel must review it; JAKH makes no compliance claim. The feature cannot be enabled until a named admin records "notice reviewed" (section 4).
2. **Who may start a recording.** Recommended: the "Record meetings" group, and the person must also be the meeting organiser, a channel owner/admin, or a recording administrator.
3. **Whether recording needs advance notice in the invitation.** Recommended: yes. The event checkbox "Recording may be requested" adds a sentence to the invitation, and recording is blocked in meetings without it.
4. **Who may watch.** Recommended: the starter, participants who agreed, and recording administrators, within company and project scope. Channel members who were not present and participants who declined cannot watch. Portal users (consultants and owners) cannot watch until the portal work adds explicit sharing.
5. **Retention.** Recommended default: 90 days, configurable 1 to 3650. Legal hold blocks deletion.
6. **Upload destination.** Recommended: the JAKH filestore through an internal-only listener (section 6). The alternative is `cloud_storage` with a bucket, which has these side effects:
   - two upstream addons added to the runtime;
   - `google-auth` added to the lock file;
   - every web upload of 20 MB or more moves to the bucket;
   - deleting a recording does not delete the blob.
   Data residency: the ERP runs in us-central1. Do not claim UAE residency.
7. **SFU placement.** Recommended: a separate small VM in the same VPC, with a static external IP and a UDP/TCP RTC port range. The cheaper option is a container on the ERP VM, but it needs inbound UDP on that VM and competes for CPU with AV1 encoding.
8. **TURN relay.** Options: coturn with static credentials in `mail.ice.server` (these reach every browser), Twilio through the native toggle, or later short-lived credentials (needs a `_get_ice_servers` override).
9. **Demo site.** Either keep recording off on demo.jakh.net, or enable it with 1-day retention for walkthroughs.
10. **Secrets.** The SFU URL and key, TURN credentials and the upload base URL are entered by the owner in the private env file (`ODOO_SFU_URL` / `ODOO_SFU_KEY`) or in Settings. Never in chat or Git.

## 2. New addon `addons/jakh_meeting` ("JAKH Meetings and Recording")

- **Manifest:**
  - `depends`: `['jakh_core','jakh_branding','mail','calendar','portal_discuss','project']`, all already in the snapshot, so there is no lean-runtime or framework change.
  - `'excludes': ['cloud_storage']`, because only one recording destination may exist.
  - licence LGPL-3.
  - Add the module to `deploy/runtime-modules.json`, and to `ADDONS` in `scripts/check_native_test_log.py` (raise `minimum_tests`).
- **Files:**
  - `security/groups.xml`, `security/ir.access.csv`
  - `models/{recording_policy.py, recording_notice.py, recording_consent.py, recording_log.py, call_artifact.py, channel.py, calendar_event.py, res_config_settings.py}`
  - `controllers/recording.py`
  - `data/{notice_default.xml, cron.xml}`
  - `views/{recording_views.xml, calendar_views.xml, settings_views.xml, menus.xml}`
  - `static/src/{consent_dialog.js/.xml, start_dialog.js/.xml, rtc_patch.js, recording_banner.js/.xml/.scss}`
  - `i18n/ar.po`, `tests/`
- **Small change in jakh_core.** `addons/jakh_core/models/access_setup.py::_allowed_groups` reads a fixed tuple, `_BUSINESS_GROUPS`. Replace it with a model hook, `env['res.users']._jakh_business_group_xmlids()`, which returns the tuple. jakh_meeting then adds its two groups, so they can be given as "Additional capabilities" in Users & Access. No preset includes them by default.

## 3. Groups

- `jakh_meeting.group_meeting_recorder`, "Record meetings" (AR: تسجيل الاجتماعات). Implies `base.group_user`.
- `jakh_meeting.group_meeting_recording_admin`, "Meeting recording administrator" (AR: مسؤول تسجيلات الاجتماعات). Implies the recorder group. It may:
  - view every recording within company and project scope;
  - set or clear legal hold;
  - delete recordings;
  - read the consent and event logs;
  - approve the notice.
- Neither group implies system groups (`_validate_groups` already enforces this). Platform Owner does not imply them.

## 4. Data model

**`discuss.channel` (inherit)**
- `jakh_project_id` (m2o project.project, index, ondelete set null)
- `jakh_company_id` (m2o res.company)
- `jakh_recording_allowed` (Boolean)
- `jakh_organizer_id` (m2o res.users)
- Set from the calendar event by overriding `calendar.event._create_videocall_channel` and `write` (when the project or flag changes).

**`calendar.event` (inherit)**
- `jakh_project_id`: default from `res_model`/`res_id` when it is `project.project`, or the task's project when it is `project.task`. Domain: projects the user can read.
- `jakh_recording_allowed`: "Recording may be requested" (AR: قد يُطلب تسجيل الاجتماع).
- Company of the channel = `project.company_id`, else the organiser's `company_id`.

**`mail.call.artifact` (inherit)**

| Field | Type / notes |
|---|---|
| `jakh_company_id`, `jakh_project_id` | plain stored fields, set at allocation |
| `jakh_viewer_partner_ids` | m2m res.partner; starter plus participants who agreed |
| `jakh_expires_on` | Date |
| `jakh_legal_hold` | Boolean, field `groups=` recording admin |
| `jakh_legal_hold_reason` | Char, field `groups=` recording admin |
| `jakh_unannounced` | Boolean |
| `jakh_upload_token_hash` | Char, `groups='base.group_system'`; only its sha256 is stored |
| `jakh_upload_expires_at` | Datetime |
| `jakh_upload_received` | Boolean |
| `jakh_size_bytes` | Integer |

- `@api.ondelete(at_uninstall=False)` raises UserError while a legal hold is set. The upstream hook already removes the attachment, and the native filestore garbage collection removes the blob.
- Override `_send_recording_available_email` so that the subject, the body and "View recording" are JAKH-scoped translatable strings (EN/AR). This also removes the need for the string-equality workaround in `jakh_branding/models/server_identity.py`, which stays harmless.

**`discuss.call.history` (inherit)**
- `jakh_consent_ids` (o2m), `jakh_log_ids` (o2m), `jakh_project_id` (related to channel, stored).

**`jakh.meeting.recording.notice`**
- Fields: `body` (Html, translate=True), `version` (Integer, readonly), `reviewed_by_id`, `reviewed_on`, `active`.
- Only one record may be active.
- Writing `body` increments `version` and clears the review, which disables recording until the button "Approve notice for use" is pressed (recording admin only).
- Default text states only system facts:
  - who started the recording;
  - that video, audio and screen shares are captured;
  - the retention period in days;
  - who can view it;
  - the choices: agree, stay without microphone and camera, or leave.

**`jakh.meeting.recording.consent`** (append-only, no write or unlink for any group)
- Fields: `call_history_id` (cascade, index), `channel_id` (related, stored), `partner_id` or `guest_id` (CHECK num_nonnulls = 1), `user_id`, `decision` (agreed/declined), `decided_at` (server time), `notice_version`, `lang`, `company_id`, `project_id`.

**`jakh.meeting.recording.log`** (append-only)
- Fields: `call_history_id`, `artifact_id`, `user_id`, `at`, `note`, `event`.
- `event` values: `start_announced`, `start_observed`, `stop_observed`, `start_failed`, `upload_allocated`, `upload_received`, `completed`, `discarded`, `hold_set`, `hold_cleared`, `deleted`, `expired`.

**Settings** (`ir.config_parameter` through `res.config.settings`, in the Team Discussions settings block)

| Key | Default / notes |
|---|---|
| `jakh_meeting.recording_enabled` | False |
| `jakh_meeting.retention_days` | 90 |
| `jakh_meeting.require_event_flag` | True |
| `jakh_meeting.upload_base_url` | internal URL; system only |
| `jakh_meeting.max_upload_mb` | 1024 |

- Read-only readiness lines, which never reveal values: SFU configured, upload base set, notice approved.
- `_jakh_recording_ready()` is true only when all of them are true.
- The native "Custom Call Servers / ICE / SFU" settings stay visible.

## 5. Policy (server-enforced)

```python
# jakh_meeting/models/recording_policy.py
class DiscussChannelMember(models.Model):
    _inherit = 'discuss.channel.member'
    def _get_recording_permissions(self, user, sfu_url=True):
        perms = super()._get_recording_permissions(user, sfu_url)
        ok = bool(perms['videoRecording']) and self.channel_id.sudo()._jakh_recording_allowed_for(user)
        return {'audioRecording': ok, 'videoRecording': ok, 'transcription': False}
```

`discuss.channel._jakh_recording_allowed_for(user)` returns true only when all of these hold:
- recording is enabled and `_jakh_recording_ready()` is true;
- `default_display_mode == 'video_full_screen'`;
- `user.has_group('jakh_meeting.group_meeting_recorder')`;
- the event flag is set, when `require_event_flag` is on;
- the user is `jakh_organizer_id`, or a member with `channel_role` owner or admin, or a recording admin;
- `jakh_company_id` is empty or in `user.company_ids`;
- if `user.jakh_access_managed` and `jakh_project_scope == 'assigned'`, the project is empty or in `user.jakh_allowed_project_ids`.

These permissions reach the SFU through the JWT in `_get_rtc_server_info`. Changes take effect at the next join or SFU hot-swap. Portal users and guests stay False, as upstream.

**Blocker gate:** before going live, verify on a synthetic target that SFU v1.4.0 derives `availableFeatures.recording` and SET_RECORDING acceptance from the JWT `permissions`. If it does not, do not enable.

## 6. Routes (`controllers/recording.py`)

**Recording destination: `class JakhRecordingRtcController(RtcController)`** (same pattern as upstream `cloud_storage/controllers/rtc.py`).

`_get_recording_destination(call_history, start_ms, end_ms, mimetype, user_id)`:
1. Raise NotFound if not ready. Raise BadRequest unless the mimetype is `audio/*` or `video/*`. Compute offsets with `_get_recording_offsets`.
2. Create the artifact with sudo:
   - `recording_upload_pending=True`, starter = `user_id`, company and project from the channel (company falls back to the starter's company);
   - `jakh_unannounced` = no `start_announced` or `start_observed` log entry for this call at or before start;
   - token = `secrets.token_urlsafe(32)`; store only its hash; expiry = now + 2 h.
3. Log `upload_allocated`.
4. Return:
   ```
   {"destination": f"{upload_base}/jakh/meeting/recording/upload/{artifact.id}",
    "method": "PUT",
    "headers": {"X-JAKH-Upload-Token": token, "Content-Type": mimetype},
    "response_status": 204,
    "requires_completion": True}
   ```
   If the SFU turns out not to forward headers, move the token into the path and turn off the access log for that location.

**Upload: `PUT /jakh/meeting/recording/upload/<int:artifact_id>`**
- `type=http, auth='public', csrf=False, methods=['PUT']`, `max_content_length` set by a callable from the `max_upload_mb` setting.
- Any wrong case returns 404: artifact pending, not yet received, token matches (`hmac.compare_digest`), not expired.
- Content-Type must equal the allocated mimetype (else 415). Over the size limit returns 413.
- Read the body in 1 MiB chunks into a temp file under the data directory, then create an `ir.attachment` with sudo:
  - `res_model='mail.call.artifact'`, `res_id`, `mimetype`, `public=False`;
  - name `call_history_<id>_recording_<artifact>.<ext>`;
  - `raw` = the file contents.
- Clear the token, set `jakh_upload_received` and the size, log `upload_received`, return 204.

**Completion: `POST /mail/rtc/recording/<int:call_history_id>/complete`**
- Same contract as the cloud_storage version (LGPL, keep Odoo S.A. attribution): `_check_jwt`, offset match, artifact lookup.
- Additionally requires `jakh_upload_received`.
- Then:
  - clear the pending flag;
  - set `jakh_expires_on` = today + retention days;
  - compute `jakh_viewer_partner_ids` = starter plus partners with an "agreed" consent for the call;
  - `_broadcast_recording_availability()`;
  - send the email;
  - post a bilingual channel notification "Recording available in Meeting Recordings";
  - log `completed`.
- A repeated call returns 204.

**`POST /jakh/meeting/recording/state`** (jsonrpc, `mail_route`, auth public, guest context)
- Caller must be a self member of the channel.
- Returns `{call_history_id, active, started_by_name, my_decision, notice:{version, html in caller's lang}, retention_days}`.

**`POST /jakh/meeting/recording/consent`** (jsonrpc, `mail_route`, auth public)
- Params: `channel_id`, `decision`, `notice_version`.
- Requires a self member with an active RTC session in the channel, an open call history, and the current notice version.
- Appends a consent row with sudo (deduplicated if the decision is unchanged).
- If artifacts for the call already exist, updates their viewers.

**`POST /jakh/meeting/recording/announce`** (jsonrpc, auth user)
- `action=start`: requires `_jakh_recording_allowed_for(env.user)`. Writes the starter's own "agreed" consent, logs `start_announced`, and posts a bilingual channel message "Recording started by X …".
- `action=start_failed`: logged.

**`POST /jakh/meeting/recording/observed`** (jsonrpc, `mail_route`)
- Params: `channel_id`, `state` (bool), `stop_code`.
- Only accepted from a member with an active RTC session. Idempotent per call and state.
- The first true without an announcement posts "Recording started (not announced in advance)" and flags it.
- The first false posts "Recording stopped", with the reason for timeout, disk space or failure.

**Gateway** (`gateway/nginx.conf`, tests in `tests/test_gateway_config.py`):
- Public hosts return 404 for `/jakh/meeting/recording/upload/`.
- New internal listener (for example 8082, same pattern as 8081) serves only that path:
  - `client_max_body_size` equal to the size limit;
  - `proxy_request_buffering off`;
  - `access_log off`;
  - reachable only from the SFU (firewall tag or Docker network).
- `/mail/rtc/recording/` on public hosts: `client_max_body_size 16k` plus a rate limit.
- Cloudflare: add a WAF/Bot skip rule for `/mail/rtc/recording/*` from the SFU IP. Proxied bodies are capped (100 MB on Free/Pro), which is why uploads must not go through the tunnel.

## 7. Client: consent and notices (assets in both `web.assets_backend` and `mail.assets_public`)

**Starter flow.** `patch(RecordingDialog.prototype, {onClickStartRecording})`:
1. Open `JakhRecordingStartDialog`, which shows the notice, the 60-minute limit, the retention period and who can view.
2. Call `/announce start`, then the original `setRecording`.
3. If it fails or times out, call `/announce start_failed`.

Stop calls the original `stopRecording()`. The stop message comes from `/observed`.

**Every participant.** `patch(Rtc.prototype)` in `mail/static/src/discuss/call/common/rtc_service.js` (class `Rtc`):
- **Effect on `isRecording()`** (including the first state received on connect, which covers late joiners): post to `/observed`. If `/state.my_decision !== 'agreed'`:
  1. Set `jakhBlocked`.
  2. `setMute(true)`, then turn off camera and screen share through the Rtc's own toggle paths.
  3. Open `JakhRecordingConsentDialog`, which closes only through a button and has an AR/EN text switch. Buttons:
     - "I agree to be recorded" (أوافق على تسجيلي) → consent agreed, unblock.
     - "Stay without microphone and camera" (البقاء دون ميكروفون أو كاميرا) → declined; a persistent banner remains.
     - "Leave the meeting" (مغادرة الاجتماع) → declined, then `leaveCall()`.
- **Guards** on `unmute`, `toggleMicrophone`, push-to-talk and `toggleVideo` (turning on) while `jakhBlocked`: reopen the dialog instead.
- **Late joiners.** Before `toggleCall`, call `/state`. If recording is active and the person has not agreed, join with `audio:false, camera:false`. Also wrap `sfuClient.updateUpload` so that while blocked it uploads null. This is needed because the upstream CONNECTED handler uploads tracks before it sets `recordingState`, which would leak audio.
- When recording stops, clear the block.

**Banners.** `JakhRecordingBanner` extends the call view (template inherit of the call and `discuss.CallRecordingIndicator`) with "Recording in progress, started by X" (التسجيل جارٍ). Members who are not in the call see the posted channel messages.

**Honest limits.** Blocking happens in each participant's own browser. A modified client only exposes its own user. The server-side checks are the group and policy in the JWT, the SFU-signed starter identity and the `jakh_unannounced` flag. The indicator does not prove that nobody is recording (screen recorders exist), and the notice and documentation must say so.

## 8. Access and record rules (`jakh_meeting/security/ir.access.csv`, Odoo 20 format)

```
access_notice_user,notice user,jakh.meeting.recording.notice,base.group_user,r,
access_notice_admin,notice admin,jakh.meeting.recording.notice,jakh_meeting.group_meeting_recording_admin,ru,
access_consent_own,own consent,jakh.meeting.recording.consent,base.group_user,r,"[('user_id', '=', user.id)]"
access_consent_admin,consent admin,jakh.meeting.recording.consent,jakh_meeting.group_meeting_recording_admin,r,
access_log_admin,log admin,jakh.meeting.recording.log,jakh_meeting.group_meeting_recording_admin,r,
access_artifact_rec_admin,artifact recording admin,mail.call.artifact,jakh_meeting.group_meeting_recording_admin,rud,
scope_artifact_company,recording company scope,mail.call.artifact,,crud,"['|', ('jakh_company_id', '=', False), ('jakh_company_id', 'in', company_ids)]"
scope_artifact_project,recording project scope,mail.call.artifact,,crud,"['|', ('jakh_project_id', '=', False), ('jakh_project_id', 'in', user.jakh_allowed_project_ids.ids)] if user.jakh_access_managed and user.jakh_project_scope == 'assigned' else []"
scope_artifact_audience,recording audience,mail.call.artifact,,crud,"[] if user.has_group('jakh_meeting.group_meeting_recording_admin') else ['|', ('recording_started_by_id', '=', user.id), ('jakh_viewer_partner_ids', 'in', [user.partner_id.id])]"
```

- Add the same company and project global rules on consent and log (through `project_id` / `company_id`).
- The rules are global (no group), so they AND with upstream's channel-read rule. The media attachment inherits them through `res_model`. Portal users stay excluded, because the upstream artifact ACL is `base.group_user` only.
- **Verify** that `safe_eval` permits `user.has_group` inside a rule domain. If it does not, split the audience rule using a stored computed flag.
- **Menus:**
  - Team Discussions > Meeting Recordings (تسجيلات الاجتماعات), for `base.group_user`; rows are filtered by the rules.
  - Team Discussions > Configuration > Recording Notice, Consent Log, Recording Events (recording admin only).
  - These stay visible in every workspace, because children of `mail.menu_root_discuss` in `ESSENTIAL_MENUS` are kept.
- **Call History form:** add project, expiry, legal hold (admin) and a consent summary (admin). Do not hide the native Call Debrief player.

## 9. Retention

Daily cron `model._cron_expire_recordings()` (sudo):
- deletes artifacts with `jakh_expires_on < today`, no legal hold and not pending (the attachment goes with them), logs `expired` and posts a channel note;
- deletes artifacts still pending after 48 h (logs `discarded`);
- removes stale upload temp files.

Changing the retention setting affects only new recordings.

## 10. Calendar invitation notice

When `event.jakh_recording_allowed` is set, insert one sentence into the four calendar invitation templates, using the same code-patch approach as `LOCAL_CALL_CONDITIONS` in jakh_branding, with a test that the anchor still exists. The sentence: "The organiser may record this meeting. You will be asked for consent before you are recorded." The Arabic version must be reviewed before release.

## 11. English and Arabic

- All new Python, XML and JS strings go in `jakh_meeting/i18n/ar.po`.
- Add `#. odoo-javascript` entries for the 84 empty call/recording msgids in mail's `ar.po` (for example "Start recording", "Recording has started", "Record video"). This works because the web client falls back to `translatedTermsGlobal` (`web/static/src/core/l10n/localization_plugin.js`).
- Python-side mail strings are covered by the email override.
- Channel notices are bilingual in a single message.
- New SCSS goes through the RTL pipeline.
- The consent and notice text is the owner's, reviewed by counsel and a translator.

## 12. Infrastructure (owner runs it in Cloud Shell; secrets entered privately)

1. Deploy odoo/sfu v1.4.0 or later with:
   - `RECORDING=true`
   - `AUTH_KEY` (= `ODOO_SFU_KEY`)
   - `LOCAL_KEY`
   - `DATA_PATH` on a single mount
   - `RECORDING_RESERVATION_MB`
   - FFmpeg 8
   - public IP and RTC port-range variables (exact names from that release's README)
   - TCP fallback enabled
2. Firewall: the RTC UDP/TCP range open from anywhere; signalling through a hostname on the tunnel.
3. Set `ODOO_SFU_URL` / `ODOO_SFU_KEY` in the private env file. `web.base.url` must be the public HTTPS host so that the SFU's `recordingAddress` callbacks resolve.
4. Make the internal upload listener reachable only from the SFU.
5. Size the SFU for AV1 encoding: at least 4 vCPU, then measure. Output is MP4/AV1 1280x720 at about 300 to 550 MB per hour (measure it). Limits: 60 minutes, 4 cameras, 1 screen, at least 2 participants.

## 13. Build order (small, verifiable slices)

| Slice | Content | How it is verified |
|---|---|---|
| S0 | Owner decisions and counsel review (parallel) | n/a |
| S1 | Skeleton, groups, jakh_core capability hook, settings and readiness, permission override, runtime-modules and log-checker updates | Native tests pass; nothing user-visible changes (no SFU) |
| S2 | Notice, consent and log models; state/consent/announce/observed routes; ACLs and rules; admin views and menus; ar.po | Native tests |
| S3 | Destination override, upload endpoint, `/complete`, viewers, email override, retention cron, legal hold | Simulated SFU in tests: JWT signed with `get_derived_sfu_key`, as in upstream `test_05` |
| S4 | Client dialogs, media guard, upload wrapper, banners, pre-join check | Hoot unit tests in `static/tests`, plus `tests/test_meeting_recording_frontend.mjs` static checks; RTL |
| S5 | Calendar and project linking, invitation sentence, scoping rules | Native tests |
| S6 | Gateway listener and blocks | `tests/test_gateway_config.py` |
| S7 | Synthetic end-to-end with a real SFU container on a new synthetic database | See checks below |
| S8 | Demo rollout per decision 9, then customer servers through the customer runbook | Live check with 2+ browsers, EN/AR, mobile; report only checks that ran |

S7 checks:
- protocol compatibility of the 12 Oct snapshot's `odoo_sfu.js` with v1.4.0;
- the JWT-permission blocker gate;
- a 2-minute video recorded, uploaded, completed and played back in Chrome, Firefox and Safari (AV1 may not play on older Apple devices);
- consent flows;
- a late-joiner leak check (listen to the recording for audio captured before consent);
- 60-minute timeout notice;
- Arabic RTL and mobile.

## 14. Tests

**`addons/jakh_meeting/tests/test_recording_policy.py`**
- Permission matrix: no group; group but disabled; not ready; not a meeting channel; event flag missing; not organiser or admin; company mismatch; assigned-project user outside the project; portal user; guest; transcription always False.
- The JWT from `_get_rtc_server_info` carries the narrowed permissions.
- The new groups can be given as additions and do not imply system groups.

**`test_recording_routes.py`**
- Routing: no JWT, a session JWT, bad mimetype and not-ready all give 404/400. A valid call gives the contract, a pending artifact with starter, company and project, and the unannounced flag.
- Upload: wrong or expired token gives 404; too large gives 413; wrong type gives 415; success gives 204, and replay gives 404.
- Complete: before upload gives 404; after upload gives 204 with the pending flag cleared, expiry set, viewers set, the email queued with an Arabic subject for an `ar_001` starter, and a message posted; a repeat call is idempotent.

**`test_recording_consent.py`**
- Non-member and member-not-in-call are rejected.
- A stale notice version is rejected.
- Guest rows are stored with `guest_id`.
- No duplicate row when the decision is unchanged.
- Rows cannot be written or deleted, even by an admin.
- `announce` and `observed` are idempotent and post messages.

**`test_recording_access.py`**
- Can view: the agreed participant (artifact and `/web/content` give 200), the starter, and an admin in scope.
- Cannot view: a member who was not present, a decliner, an admin of another company, an assigned-project user without the project, a portal user, a guest.

**`test_recording_retention.py`**
- Expired recordings are deleted with their attachments; legal hold blocks both the cron and manual deletion; pending recordings older than 48 h are discarded; log rows are written.
- Editing the notice clears the review, and recording cannot be enabled until it is approved again.
- Calendar to channel project and company propagation; the invitation sentence appears only when the flag is set, in EN and AR.

**Portable tests**
- `tests/test_meeting_recording_catalog.py`: every empty call/recording msgid in mail's `ar.po` is covered by jakh_meeting with matching placeholders; uses `JAKH_NATIVE_SOURCE`.
- Gateway config tests.
- `test_lean_runtime` and `test_data_load_order` updates.

**Upstream native mail tests** (`/mail:TestChannelRTC`) run separately on a synthetic target. With jakh_meeting installed, `test_02_recording_permissions_internal_only` is expected to fail by design (internal users without the group can no longer record). Document this deviation; every other upstream test must pass.

## 15. Documentation to add when building

- `docs/MEETING-RECORDING.md`: operations, readiness, SFU and network, secrets location, limits, what JAKH does not claim.
- Updates to `deploy/CUSTOMER-SERVER-RUNBOOK.md`, `handover/docs/HANDOVER.md`, and the addon count in `AGENTS.md`/`CLAUDE.md`.

Key files:
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/mail/models/discuss/discuss_channel_member.py` (`_get_recording_permissions`, `_get_rtc_server_info`)
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/mail/models/mail_call_artifact.py`
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/engine-source/odoo-20.0.post20261012/odoo/addons/cloud_storage/controllers/rtc.py` (contract to mirror)
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/mail/static/src/discuss/call/common/rtc_service.js`
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/framework/jakh_erp/addons/mail/static/src/discuss/call/common/recording_dialog.js`
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/addons/jakh_core/models/access_setup.py`
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/addons/jakh_core/models/workspace.py`
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/addons/jakh_branding/models/server_identity.py`
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/gateway/nginx.conf`
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/deploy/runtime-modules.json`
- `/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/scripts/check_native_test_log.py`

This was a read-only investigation: no files were edited, Odoo was not run, and no database or remote host was touched.