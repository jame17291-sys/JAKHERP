# Meeting recording (video mode)

Addon `jakh_meeting` ("JAKH Meetings and Recording", Arabic: اجتماعات وتسجيلات JAKH). It lets
people record Discuss video calls, including the meeting view that calendar meeting links open,
with the native "Record video" option.

Recording happens on an Odoo SFU media server, not in the browser. **No SFU is deployed yet.**
Until the owner deploys one, switches recording on and every readiness check passes, users see
no recording feature: the Record button stays hidden, and the SFU, upload, consent, announcement
and report routes answer 404. Only the state check that every call join makes answers (one small
request, which says that recording is off). This page lists what the software does and what the
owner must still do.

## How a recording flows

1. A person allowed to record opens the native Recording dialog and presses Start recording.
   JAKH first shows the notice, the retention period and who can watch.
2. The browser calls `/jakh/meeting/recording/announce`. The server checks the policy again,
   records the starter's own consent, logs `start_announced`, posts a bilingual message in the
   conversation and tells every participant's browser. Browsers of people who have not agreed
   stop sending media and show the consent dialog. About 1.5 seconds later the starter's browser
   asks the SFU to record. A Start repeated within 5 seconds (a double click) is logged and posted
   once, but every Start tells the browsers again, so a quick stop and restart is announced too.
3. Each participant answers: **I agree to be recorded** (أوافق على تسجيلي), **Stay without
   microphone and camera** (البقاء دون ميكروفون أو كاميرا) or **Leave the meeting** (مغادرة الاجتماع).
   The answer is stored with the exact notice version shown.
4. When the recording stops, the SFU calls `POST /mail/rtc/recording/<call>/routing` on the
   internal listener with a JWT signed with the channel key. JAKH checks the policy again for the
   starter the SFU signed, creates a pending recording (company, project, viewers, "not
   announced" flag: no announcement by that starter in the 60 seconds before the recording
   started) and returns a one-time upload slot: `PUT
   <internal base>/jakh/meeting/recording/upload/<id>` with an `X-JAKH-Upload-Token` header,
   valid for 2 hours. Only the token's SHA-256 is stored. JAKH posts "Recording stopped" in the
   conversation.
5. The SFU uploads the file. JAKH locks the row (`FOR UPDATE NOWAIT`), checks the token, type
   and size, and streams the body into the filestore's own `upload/` folder on the data volume,
   hashing it on the way (never the system temporary directory, never the whole file in memory).
6. The SFU calls `/complete`. JAKH publishes the recording: Delete-after date, viewers, the
   native "has recording" update and an email (English or Arabic) to the starter. It then appears
   in Discuss, Call History, Call Debrief.

The destination and completion follow the contract of Odoo S.A.'s `cloud_storage` addon
(LGPL-3); `cloud_storage` itself is not used or excluded.

## Who may record

Recording is **off by default** (Settings, Discuss, Meeting recording). When on and ready, a
person may start a recording in any call when all of these hold:

- they are in the group **Record meetings** (تسجيل الاجتماعات);
- they are the meeting organiser, an owner or admin of the conversation, or a **Meeting
  recording administrator** (مسؤول تسجيلات الاجتماعات);
- the meeting's company is one of theirs, and for people limited to selected projects, the
  meeting's project is one of them;
- they are not a read-only managed user (auditors), not a View-as demonstration user and not
  in a View-as session.

The organiser, project, company and flag come from the calendar meeting as it was when its
conversation was created, and from later changes by the organiser or an owner or admin of the
conversation. Attendees can edit a meeting natively (even its organiser) and link other meetings
to its conversation; such changes do not change who may record or the recording's scope.

Optionally, Settings can also require the meeting flag **Recording may be requested** (قد يُطلب
تسجيل الاجتماع). With the flag, the four calendar invitation emails carry one sentence: "The
organiser may record this meeting. You will be asked for consent before you are recorded."

Both groups are offered as **Additional capabilities** in Users & Access (the reviewed group
hook `jakh.access.preset._jakh_extra_business_groups`, which `jakh_resources` now uses too). No
designation preset includes them and neither implies system rights. Portal users and guests
never record. Transcription is always off.

The policy goes into the SFU call token (`_get_recording_permissions`) and is checked again when
the SFU asks for an upload slot, because a call token lives for 8 hours: removing the group,
switching recording off or editing the notice stops recordings that have not been uploaded yet.

## Who may watch

- the person who started the recording;
- participants whose latest answer at the recording's end was to agree (agreeing later never
  opens an earlier recording);
- meeting recording administrators;

always within the recording's company and project. Decliners, members who were absent, other
companies, people without the project, portal users and guests cannot watch, list or download
it. Recording administrators see in Call History only the calls with recordings in their
companies and projects. They can read and delete recordings, not change them: viewers, scope,
expiry and starter change only through the server. Nobody, administrators included, can delete,
replace, publish or share a recording's file through the attachment itself. Legal hold is set
and released with logged actions on the Call History form.

## Retention and legal hold

- New recordings are kept for the configured number of days (default 90, 1 to 3650), then a
  daily job deletes them with their media. Changing the setting affects new recordings only.
- Uploads still pending after 48 hours are discarded; interrupted upload parts are removed.
- Legal hold blocks the job, manual deletion, and deleting the call or its conversation
  (including a conversation whose thread holds the recording).
- Consents are kept while any recording of the call remains, while the call is still running,
  and for at least the retention period after the answer; the daily job then deletes them.
- While a call has consent records, the call and its conversation cannot be deleted (Discuss
  says why). Deleting the calendar meeting still works: its conversation is then kept and
  unpinned, as Discuss does for a meeting conversation with messages, until the records expire.
- Every step (announcement, refusal, upload, completion, hold, deletion, expiry, notice edit
  and approval, switching on or off, and browsers' reports) is a `jakh.audit.event` (Discuss,
  Configuration, Meeting recording, Recording events). Those events are immutable, like all JAKH
  business events, and only recording administrators can read them (not Business Audit readers,
  because hold reasons and who attended which call are recorded there). Repeated refusals and
  failures are logged once, and each participant's reports and answers per call are capped (50
  reports, 20 answers; a refusal is always kept).

Recording administrators find the notice, consents and events under Discuss, Configuration,
Meeting recording; they do not need system rights. Settings links to the same screens.

## The notice

Discuss, Configuration, Meeting recording, Recording notice. It has an English and an Arabic text.
The installed text states only how the system works. **It must be reviewed by your counsel and
a translator before use.** Editing either text starts a new version and switches recording off
until **another** meeting recording administrator approves it; the editor cannot approve their
own edit, and an approval covers only the version the approver had on screen (an edit made
meanwhile must be reviewed again). Each approved version is kept unchanged with both texts and
a SHA-256 hash, and each consent points at the version the person saw.

## Readiness checklist

Settings, Discuss, Meeting recording shows each line as Ready or Missing, never the values:

| Check | Passes when |
|---|---|
| Recording server (SFU) address | `ODOO_SFU_URL` in the server environment, or the native Custom SFU Server URL |
| Recording server key from the environment | `ODOO_SFU_KEY` is set in the serving process's environment |
| No key in the database | the native setting `mail.sfu_server_key` is empty (a database key would override the environment key and end up in backups) |
| Notice approved | the current notice version is approved |
| Internal upload address | an `http(s)://host[:port]` address without query is set |
| File store | attachments are stored in the filestore (`ir_attachment.location` is `file`) |
| Not a demonstration database | the jakh_branding demonstration flag is off, so demo.jakh.net stays off |

Recording can be switched on only when every line is Ready, and it stops working as soon as one
is not.

## What the owner must do before recording works

Run commands in Google Cloud Shell; enter passphrases and keys privately, never in chat or Git.

1. **Decide and review.** Who may record (the defaults above), whether to require the meeting
   flag, retention days. Have counsel review the notice in both languages, then have two
   recording administrators edit and approve it.
2. **Pin the SFU server.** The bundled client is odoo/sfu **1.3.3** (commit `120df21`, built
   2026-09-09; `mail/static/lib/odoo_sfu/odoo_sfu.js`). Run the odoo/sfu server release that
   matches it, with recording enabled, FFmpeg and a single data mount. If recording needs a newer
   server than the matching release, rebuild the bundled client with Odoo through
   `scripts/build_framework_fork.py`; do not use the Custom SFU Bundle setting. Take the exact
   variables (recording switch, keys, data path, public IP, RTC port range, TCP fallback) from
   that release's README.
3. **Verify the pinned SFU on a new synthetic target first**: it must derive recording
   availability and SET_RECORDING acceptance from the call token's `permissions`, call `/routing`
   with the channel JWT, upload with the returned method and headers (including
   `X-JAKH-Upload-Token`), call `/complete`, and delete its local copies afterwards. Check the
   limits (upstream documents 60 minutes, 4 cameras, 1 screen, a minimum number of participants;
   upstream test `test_07_force_sfu_for_solo_recording` forces the SFU for one person). Do not
   switch recording on if any of this fails.
4. **Placement and network.** Preferably a separate small VM in the same VPC (or a container on
   the ERP host's private Docker network), one SFU per customer unless you approve sharing. Give
   it a static external IP and open its RTC UDP/TCP port range in the Google Cloud firewall; the
   Cloudflare Tunnel can carry the signalling hostname but not media. Size it for AV1 encoding
   (start at 4 vCPU and measure; expect roughly 300-550 MB per recorded hour, to be measured).
   Consider a TURN relay for participants behind strict firewalls.
5. **Key as a mounted file.** Create an `sfu-key` file on the host (like `pdf-token`), mount it
   read-only into the ERP container and have the launcher export it as `ODOO_SFU_KEY` for the
   serving process; set `ODOO_SFU_URL` the same way. Leave the Settings key field empty.
6. **Internal upload listener.** Add an nginx server (for example port 8082) reachable only from
   the SFU (private Docker network or firewall), proxying `/mail/rtc/recording/` and
   `/jakh/meeting/recording/upload/` to Odoo, with `client_max_body_size` equal to Largest
   recording (at most 2047 MB: attachment sizes are 32-bit numbers), `proxy_request_buffering
   off`, `access_log off`, and no trust of `CF-Connecting-IP` there (the upload token is the
   real control). Public hosts return 404 for
   both paths. Enter its address as Internal upload address. The SFU then calls back and uploads
   there; nothing passes through Cloudflare (whose request-size cap would also break uploads).
7. **Backups keep deleted recordings.** Daily offsite filestore archives are append-only and
   expire only by bucket lifecycle, so deleted or expired recordings stay in backups until then.
   The installed notice says so; size the backup bucket for recording growth, or decide to keep
   recordings outside the backed-up filestore.
8. **Demo stays off.** The demonstration database fails readiness on purpose: View-as means
   prospects share demonstration users.
9. **Release tooling** (not changed here; release preparation):
   - `deploy/release/release.py`: add `jakh_meeting` to `NEW_MODULES` (installed with `-i`) and
     to `MODULE_VERSIONS` (20.0.1.0.0); mount the `sfu-key` file in `run_app`; add a version bump
     of `jakh_core` and `jakh_resources` if the release wants one (their change is Python only,
     see below).
   - `deploy/release/promoted_launcher.py`: `EXPECTED_MODULE_VERSIONS`, `ADDED_REQUIRED_MODULES`
     and exporting `ODOO_SFU_KEY` from the mounted file for the serving process.
   - `deploy/release/host.py`: a published port for the internal listener on the VPC interface
     only if the SFU runs on a separate VM (new exposure; prefer the private network).
   - `deploy/release/gateway_config.py`: 404 for `/mail/rtc/recording/` and
     `/jakh/meeting/recording/upload/` in the generated SERVER template, and an internal listener
     per system modelled on `enquiry_listener`; regenerate with `--write`/`--check`.
   - Tests: `tests/test_release_launcher.py`, `tests/test_release_controller.py`,
     `tests/test_host_tool.py`, `tests/test_tenant_tool.py`, `tests/test_gateway_config.py`.
10. **Check it live** on a synthetic target, then demo-free customer systems: two or more
    browsers (Chrome, Firefox, Safari), English and Arabic, mobile; a 2-minute video recorded,
    uploaded, completed and played back; agree, stay and leave; a late joiner (listen to the
    recording for audio from before consent); the 60-minute stop notice. Report only checks that
    ran. Upstream mail's `test_02_recording_permissions_internal_only` is expected to fail with
    jakh_meeting installed (internal users without the group can no longer record); JAKH CI does
    not run upstream mail tests.

## What JAKH does not claim

- No legal or compliance claim. Consent wording and retention are the owner's decisions with
  counsel. The ERP runs in us-central1: no UAE data residency.
- Blocking happens in the browser tab that hosts the call; another tab of the same browser
  that shows the call points the person to it. A modified browser exposes only its own
  user. The server-side controls are the policy in the SFU call token, the SFU-signed starter,
  the announcement record and the "not announced" flag.
- The SFU starts recording at once. Participants who have not agreed stop sending when the
  announcement reaches their browser, before the start; someone whose browser misses it may be
  captured for a fraction of a second until their browser sees the recording state.
- The recording indicator does not prove that nobody records: participants can use screen
  recorders. The notice says so.
- When a recording is published, the native broadcast tells every member of the conversation,
  guests included, that a recording exists; only the people above can open it.
- Recording data stays out of AI connections: recordings, call history, consents, notices and
  audit events are not among `jakh_mcp`'s models (a portable test checks this).

## Tests

- Native (`addons/jakh_meeting/tests`, tag `jakh`): policy matrix, call-token permissions,
  readiness, Users & Access additions, attendees who edit the meeting; routes with a simulated
  SFU (JWT signed with `get_derived_sfu_key`, as upstream mail's test_05): refusals and their log,
  the upload contract, wrong token, type, size and replay, completion, viewers and the Arabic
  email, announcements by someone else or long before; consent, announce and observe, routes
  closed while off, limits, the reviewed notice version; access through the ORM and
  `/web/content`, project scope for viewers and administrators, the media attachment, recording
  events; retention, legal hold and deletion cascades (threads, the calendar meeting, running
  calls); calendar series and the invitation sentence in English and Arabic.
- Portable: `tests/test_meeting_recording_catalog.py` (Arabic coverage of the empty native call
  strings, generated from the pinned catalog; invitation anchor; AI connection boundary).
- Frontend: `node tests/test_meeting_recording_frontend.mjs` (upload gate, guards, pre-join
  check and the double-join guard, leaving during a recording, consent and start flows, the
  notice version answered, late state answers, calls hosted in another tab, against stubs). A
  two-browser manual check is still required.
