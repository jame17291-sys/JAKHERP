# PDF service zombie leak — 15 November 2026

**Applied live, 15 November 2026, 14:34 UTC: `jakh-pdf-r19` now runs with `--init` and passed
every check** (owner-run helper `a9fcf59`, unit `jakh-pdf-init-20261115T143404`: PID 1
`/sbin/docker-init`, zero zombies after three EN/AR check renders, token refusal, sign-in 200;
the previous container is kept stopped as `jakh-pdf-r19-before-init-742517b423f2`). See
[live-result-summary.json](live-result-summary.json). The shared PDF
service leaked Chromium's helper processes as zombies until no browser could start, and every
governed PDF failed. The source fix makes each render clean up after itself and makes the
container reap what is left. A guarded owner-run helper moves the live container to `--init`
now, without an ERP release. Not part of R38, and R38 is unchanged.

- Code commit: `478a8a66888bd1eefd2df9721fc2d5ef4e2e81d7` on `work/demo-readiness-2026-11-14`.
- **Owner helper commit (use this one): `a9fcf597e55e4aea500d97e4d56c0eaca4378aaf`.** The
  first owner plan from `478a8a6` (13:46 UTC, unit `jakh-pdf-init-20261115T134649`) refused
  with exit 2 and changed nothing: `jakh-pdf-r19 is not the reviewed PDF container (release.py
  start_pdf): HostConfig.LogConfig`. `publish_public_r19.py` had started it with
  `--log-opt max-size=10m --log-opt max-file=3` on top of `release.PDF_HARDENING`; the helper
  now keeps that json-file rotation (and only rotation options) on the new container, so it
  still differs by `--init` alone. `result.json` records `log_options`.
- Owner helper: `deploy/release/run_pdf_service_init.sh` → `deploy/release/pdf_service_init.py`.
- Machine-readable record: [verification.json](verification.json).

## What happened (owner-run read-only checks, 15 November 2026)

| Fact | Value |
|---|---|
| Container | `jakh-pdf-r19`, `python -B /opt/jakh-runtime/addons/jakh_operations/pdf_service.py` as **PID 1**, R19 image and code |
| Started by | `deploy/release/release.py` `start_pdf`: `--read-only`, tmpfs `/tmp` 256m, `--pids-limit 256`, `--memory 1g`, `--shm-size 256m`, no `--init` |
| After 40 hours | 161 zombies (105 `chromium`, 56 `chrome_crashpad`); 164 of 256 tasks |
| Then | every new Chromium start failed; the service answered HTTP 422 (`chromium-start-failed`, logged only as `POST 422`); the ERP logged `JAKH PDF could not be rendered: HTTPError: HTTP Error 422`; every governed PDF failed in English and Arabic |
| Rate | about 29 successful prints since 14 November before the failure: roughly 5–8 leaked tasks per print |
| Stopgap | the owner restarted the container at 11:37 UTC: tasks 1, English and Arabic prints work again (67 KB / 95 KB) |
| Outlook | the limit is reached again after roughly 20 more prints |

It also stopped the second R38 attempt: R38's release checks print governed PDFs through this
service.

## Why

1. `pdf_browser.render_parts` starts Chromium as the leader of a new session
   (`start_new_session=True`), but its cleanup terminated only that one process. The zygote,
   renderers and utility processes in its process group were left behind, then orphaned.
2. Chromium's crash handler (`chrome_crashpad_handler`) double-forks into its own session, so
   its parent is PID 1 from the start. It exits by itself once the browser is gone.
3. In the container, PID 1 was the service itself, which never waits for children. Every
   orphan that exited stayed a zombie for good, and each one keeps a task slot under
   `--pids-limit 256` (threads count too). Chromium needs many threads to start, so at about
   164 tasks no new browser could start.

## The fix (source)

| File | Change |
|---|---|
| `addons/jakh_operations/pdf_browser.py` | `stop_browser`: SIGTERM to the browser's whole process group, up to 5 s, then SIGKILL to the group, then reap the browser. The group is signalled before the browser is reaped (on Linux it checks for exit with `waitid(WNOWAIT)`), so its ID cannot have been reused. A small registry (`BROWSERS`) names the browsers a render still owns. |
| `addons/jakh_operations/pdf_service.py` | Started as PID 1 (no `--init`), it reaps orphans itself: `reap_orphans` every second, from `/proc`, leaving each browser to its render. A refused render logs its reason code only, with the container's counts: `render refused 422: chromium-start-failed (processes 7, zombies 0)`. The 422 reply carries the same code (`os-error-eagain` for an OSError, `render-failed` for any other text); never document content, paths or messages. `/health` is unchanged. |
| `deploy/release/release.py` | `PDF_INIT = ['--init']`; `start_pdf` now builds its command with `pdf_run_args`, which adds `--init` before the unchanged `PDF_HARDENING`. Name, network alias `pdf`, token mount, seccomp, AppArmor and restart policy are unchanged. The helper below uses the same function. |
| `.github/workflows/quality.yml` | The `pdf-service` job runs the production-like container with `--init`, prints three times, and requires zero zombies. A second container without `--init` (like the live one) must also have zero zombies after three prints: the service's own reaping. |
| `deploy/pdf/README.md` | `--init`, the cleanup, the log line and the helper. |

`--init` alone stops the leak: docker-init (tini) is PID 1 and reaps everything. The code fix is
the second layer, and it keeps the browser's own process group from outliving each print.

## Tests

- `tests/test_pdf_process_cleanup.py` (new). A stand-in for Chromium builds the same tree:
  zygote and renderer in the browser's group that ignore SIGTERM, and a crash handler
  double-forked into its own session that exits when the browser's pipe closes. This happens
  in two modes, a browser that hangs and one that dies at start (as at the limit). After
  `render_parts` refuses (`chromium-start-failed`), nothing of the tree may still run, and the
  browser must have been reaped by its owner.
  - **Against the old `pdf_browser.py` both cleanup tests fail** with
    `{'zygote': 'S', 'renderer': 'S'}` still running. With the fix, both pass.
  - The reaper test: five orphans and one owned browser, all exited. The orphans are collected
    and the owned browser is left to its owner.
  - A Linux-only end-to-end test runs the real code under a child subreaper (PID 1 behaviour)
    with the reaper on, and requires no process, running or zombie. It is skipped on macOS (no
    subreapers) and runs in CI.
- `tests/test_pdf_service.py`: the refused-render log has the code and never content (five cases).
- `tests/test_release_controller.py`: `--init` comes right after the name, followed by every
  `PDF_HARDENING` flag.
- `tests/test_pdf_service_init.py` (new, 10 tests): the helper against a fake Docker host that
  turns `docker run/create` arguments into inspect data. It covers the swap, the second run
  (checks only, nothing changed), the restore after a failed render and after zombies, plan
  mode, seven refusals with nothing changed, the probe refusing a setting the recipe would
  drop, settings normalisation, and the transport (pins, argument refusal, `--help` from the
  shipped files).
- The four R19 transport tests compare their pins with the accepted `release.py` bytes, frozen
  as `tests/fixtures/r29/deploy/release/release.py` (SHA-256 `4389feca…`, the bytes every
  R19–R38 transport pins). This follows the repository's convention for superseded transports.
  The R31–R38 tests already read their own release commits.

Results (this Mac):

- **Portable suite** (verified engine source, reviewed RTL compiler): **1008 tests OK, 3 skipped** (one skip is the Linux-only end-to-end test).
- **Real browser**: `render_parts` with the Mac's Google Chrome, 3 rounds of English
  (26,386 B) and Arabic (28,320 B), each about 1.6–2.7 s. No Chrome process of a render was
  left afterwards, and the registry was empty.
- **Native** (new synthetic cluster `wt-pdf-zombies/work/pz`, PostgreSQL port 18857, default
  module set, never seeded): `native_staging.py test --modules jakh_operations` ran **543 tests,
  0 failures, 2 errors**. Both errors were `Invalid language code: ar_001`, because Arabic was
  not loaded on the fresh database. After `--load-language ar_001`, `TestInterior`,
  `TestLabourCosting` and `TestJakhOfflinePdf` gave **15 tests, 0 failures, 0 errors**. The six
  `TestJakhOfflinePdf` tests passed both times with real Chrome: a native QWeb report printed
  as a real PDF, service mode, and a bilingual landscape PDF.
- Not run here: the Linux-only end-to-end test, the CI `pdf-service` job (Docker, real
  Debian Chromium, `--init` with `--read-only`), and the helper against a real Docker daemon.
  The helper's probe and checks guard the last two on the VM.

## Delivery to the live demo (owner-run, prepared, not run)

The R35+ releases overlay the ERP image and never recreate the PDF container, so it still runs
R19's image and code. `run_pdf_service_init.sh` (same style as `run_public_*.sh`) ships three
SHA-256-pinned files from the reviewed commit: the helper, `release.py` and the reviewed seccomp
profile. It runs `pdf_service_init.py` on the VM in a `systemd-run` unit,
`jakh-pdf-init-<UTC time>`, and streams the journal; the job survives a Cloud Shell disconnect.

What the helper does:

1. **Refuses (exit 2, nothing changed)** in these cases:
   - another `jakh-*` service unit is active (a release, rehearsal, backup or reset);
   - it is between 21:50 and 22:40 UTC (the nightly reset at 02:00 UAE);
   - there is not exactly one running `jakh-demo-r<N>-live` answering as `app` and connected
     to `jakh-pdf-net`;
   - `jakh-pdf-r19` is not running, or is not the reviewed container (every `release.py`
     recipe setting is named if missing);
   - its token and the app's token differ, or are not private UID 101 files;
   - the demo sign-in page does not answer.
2. **Probe**: it creates (never starts) `jakh-pdf-init-probe` with the new arguments, requires
   identical settings except `--init`, and removes it. Normalised settings: every HostConfig key
   but `Init`/`ConsoleSize`/`MaskedPaths`/`ReadonlyPaths`, the command, the user, the environment
   and labels added to the image's, and the network endpoints.
3. **Swap** (PDF printing is down for about 15–40 s): it sets restart `no` on `jakh-pdf-r19`,
   stops it and renames it `jakh-pdf-r19-before-init-<id>` (kept, stopped). It then starts
   `jakh-pdf-r19` again from **the running app's image**, with `release.pdf_run_args`, the same
   settings plus `--init`.
4. **Checks**:
   - healthy, with identical settings except `--init`;
   - PID 1 is `docker-init`;
   - `pdf` resolves to the new container inside the app;
   - health through `pdf`, and a request without the token is refused (403);
   - **English and Arabic synthetic pages printed three times each from inside the app**, with
     the app's own service address and token;
   - zero zombies afterwards;
   - the demo sign-in page answers 200 through the gateway.
5. **Any failure (exit 1)**: the new container is removed, and the previous one is renamed back,
   given its restart policy and started. The result says `"restored": true`. Only if that
   itself fails does it print the exact manual commands (`by_hand`).
6. **Idempotent**: a container already on `--init` and on the app's image is only checked
   (`"already_in_place": true`, nothing changed). After a later release, a new run moves the
   PDF container to the new app image the same way.

It prints `PDF_INIT_JSON:{...}` and keeps it as `result.json` in a new private
`~/.jakh-releases/pdf-init-<UTC time>/`. It never prints the token or document content. It
changes no app, database, gateway, network, token file, image or timer.

### Owner command (Google Cloud Shell only)

First the read-only plan (every check and the stopped probe; the PDF service is not touched):

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=a9fcf597e55e4aea500d97e4d56c0eaca4378aaf
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_pdf_service_init.sh" | bash -s -- "$JAKH_FIX_REF" --plan
)
```

A good plan ends with exit 0 and a line like:
`PDF_INIT_JSON:{"app":"jakh-demo-r37-live",…,"passed":true,"plan":true,"previous":{"init":false,"pid1":"/usr/local/bin/python","zombies":<n>,…},"probe":"identical settings except --init",…,"would_keep":"jakh-pdf-r19-before-init-<id>"}`.

Then the change, the same block without `--plan` (last line):

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=a9fcf597e55e4aea500d97e4d56c0eaca4378aaf
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_FIX_REF" FETCH_HEAD
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_pdf_service_init.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `PDF service init unit: jakh-pdf-init-<UTC time>`, then the `phase:` lines. A
**good result** ends with exit 0 and
`PDF_INIT_JSON:{…,"changed":true,"checks":{"after_renders":{"zombies":0,…},"pid1":"/sbin/docker-init","refuses_without_token":true,"renders":{"ar":[~40000,…],"en":[~21000,…],…},"settings_identical_except_init":true,"sign_in_200":true,…},"current":{"image":"<the app's image>","init":true,…},"kept":"jakh-pdf-r19-before-init-<id>",…,"passed":true,…}`.
The renders are one-page synthetic check pages, not business documents (the 14:34 run gave
EN 21,504 and AR 40,661 bytes; an earlier version of this note wrongly expected the sizes of
governed document prints). Paste the last lines. If
Cloud Shell stops updating, check read-only over `gcloud compute ssh`:
`systemctl list-units --all "jakh-pdf-init-*"` and `sudo journalctl -u "jakh-pdf-init-*" -n 40 -o cat`.

- **Exit 2, `"refused"`**: nothing was changed. The reason names what to fix (for example,
  wait for a running job).
- **Exit 1, `"restored": true`**: the previous container is back and printing as before
  (still without `--init`). Paste the line.
- **Exit 1 with `"by_hand"`**: run those commands on the VM and paste the line. This is not
  expected.

Later, any day (read-only, on the VM): `sudo docker inspect -f '{{.HostConfig.Init}}' jakh-pdf-r19`
→ `true`; `sudo docker top jakh-pdf-r19 -eo stat,comm | awk '$1 ~ /^Z/' | wc -l` → `0`.
After a week without trouble, the kept copy can be removed (owner decision):
`sudo docker rm jakh-pdf-r19-before-init-<id>`.

### How it fits the release queue

- **Independent of ERP releases.** It changes no ERP image, module, database or app
  container. R38 (`37d2e7b`, AI review checks-only, branch `work/r38-ai-checks-2026-11-15`) is
  still the next pending ERP release and is **unchanged**: its transport pins its own
  `release.py` from `37d2e7b`.
- **Recommended order:** this helper (`--plan`, then the change), then the R38 retry. R38's
  gates print governed PDFs through this service, so the leak can stop R38 again: the
  restarted container has roughly 20 prints of headroom.
- **Never at the same time.** The helper refuses while any `jakh-*` unit runs, but R38 does not
  know about the helper. Do not start R38 (or a cleanup, or the nightly reset window) during its
  2–3 minutes.
- **Later releases keep it.** Releases do not recreate the PDF container. A rollback starts
  `jakh-pdf-r19` by name, which is this one. `--init` alone keeps it clean on any image.
- **The code fix reaches the container in two steps.** First, a later ERP release (R39 or
  after) adds `addons/jakh_operations/pdf_browser.py` and `pdf_service.py` to its overlay.
  Second, this helper runs again: the image differs, so it recreates the container from the
  new app image. The result then shows `"reaps_as_pid1": true` under
  `service_files_in_app_image`. R39's preparer should include the two files. They change no
  model, view or data. The ERP imports `pdf_browser` constants, and production uses service
  mode.

## Stopgap option for the owner (described, not implemented)

**Restart the PDF container in the nightly 02:00 UAE demo reset** (`jakh-demo-reset.service`,
22:00 UTC). This would mean `docker restart --time 10 jakh-pdf-r19` and a health wait after
`start_app` in `deploy/release/demo_reset.py` `reset()`, then reinstalling the reset tool on the
VM (`demo_reset.py install`). That is a **standing configuration change**, so it needs the
owner's approval.

- For: it bounds the leak to one day's prints, and needs no container recreation.
- Against:
  - It does not help on a day with more than about 20–40 prints, or during a release's PDF
    gates.
  - It ties the reset to the PDF container's name.
  - A failed restart at 02:00 leaves printing down until someone looks, unless the reset fails
    loudly.
  - It is redundant once `--init` is in place.
- **Recommendation:** not needed if the helper is run. Keep it only as a fallback if the owner
  prefers not to recreate the container now.

## Found, not fixed here (follow-ups)

- **OPS has the same leak.** `jakh-pdf-crm`, the CRM's own renderer for ops.jakh.net, is
  started by `deploy/release/crm_release.py` `ensure_pdf` with `release.PDF_HARDENING` and no
  `--init`, from the same image and code, so it leaks the same way (more slowly: fewer prints).
  A read-only check on the VM:
  `sudo docker top jakh-pdf-crm -eo stat,comm | awk '$1 ~ /^Z/' | wc -l`. The fix is `--init` in
  `ensure_pdf` plus an equivalent guarded recreate. It should be coordinated with the pending
  OPS update (`d870054`), which is another session's.
- The ERP's client log still shows only `HTTPError: HTTP Error 422`. The service now logs the
  reason on its side (`sudo docker logs jakh-pdf-r19`). The client could add the reply's code
  too (`models/pdf_renderer.py`, a later `jakh_operations` change).
