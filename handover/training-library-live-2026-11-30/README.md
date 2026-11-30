# Arabic Training Library: live record — 30 November 2026

**Status:** LIVE on demo.jakh.net since 30 November 2026 (Codex's release; see the handover). Recorded in Git by
Claude on 30 November 2026 at about 12:45 UTC. Nothing in this folder was redeployed or re-run.

Codex's full handover is [codex-handover-2026-11-30.md](codex-handover-2026-11-30.md). Read it first. This
page says what the folder holds, what was checked when it was recorded, and what is still open.

## What is live

| Item | Value (from Codex's release records) |
| --- | --- |
| ERP release | `jakh-demo-20261130-learning-library`, container `jakh-demo-r47-learning-library-live`, `jakh_branding` 20.0.1.22.2 |
| Parent chain | R47 `jakh-demo-20261127-document-control` (image `e91d4725ef6a`) → `jakh-demo-20261130-arabic-training` (image `2ee26286e389`) → learning library |
| Training Library | ERP → Help & Product Information → Training Library (`/jakh/help/training`): 10 learning paths, 102 courses, 1,050 catalogue entries, 871 unique lessons, 12:02:10 unique. Dashboards is last. |
| OPS | "ERP Training Library" link; `jakh-crm-live`, image `sha256:e6779999afed…`; previous image `67e23293d0d1…` kept stopped |
| Media | 20 GiB disk `jakh-arabic-training-media`, host `/srv/jakh-training-media`, read-only in the app at `/opt/jakh-training-media` |
| Scheduled rule fix | Rule 2 "Plan the handover before a project ends": delegated server action 1034 given `base.group_system`; live run 30 Nov 11:55:52 UTC; captured in the nightly golden |
| Backups (restore-tested) | `daily/2026-11-30T090925Z`, `T112346Z`, `T114419Z` (ERP); `crm/daily/2026-11-30T100051Z` (OPS) |

## What this folder holds

The exact files Codex built and deployed with. Live ERP is the R47 runtime with these patches applied inside the
image; it was not built from a Git commit.

| Folder | What it is |
| --- | --- |
| `release-controls/1-initial-publication/` | First publication on the document-control release: ERP patch, `training.py` (catalogue and routes), overlay and rollout scripts, media transfer, OPS link and OPS rollout |
| `release-controls/2-learning-library/` | Learning-portal redesign on top of the first publication: ERP patch, `training_library.py`, overlay and rollout scripts |
| `release-controls/3-handover-rule-fix/` | The configuration-only rule fix: `handover.py` |
| `media-manifest.json` | The 1,050-entry media manifest (identical in both publications) |
| `evidence/` | Final review statistics, the local Chrome audit, the catalogue structure and the Dashboards Chrome playback proof |

The release archives are not in Git (the publish check refuses archives). Their contents were unpacked and
compared byte for byte with the files above; every file matched. Archive SHA-256 values:

| Archive (laptop, beside the files above) | SHA-256 | Holds |
| --- | --- | --- |
| `jakh-learning-control-v2.tgz` | `61935b131e1978c46dd2cb59ea0101cb24ea99bb1ecfe0caeb2fe91b89b09923` (matches the handover) | the six `2-learning-library` files plus `media-manifest.json` |
| `jakh-handover-rule-fix-v2.tgz` | `af5c6fbee8c9d9a32d91960b0f32984f3cb18a1c6c018483eed32e7e4673b3d2` (matches the handover) | `handover.py` |
| `jakh-training-ops-served.tgz` | `a9db11d05e990949334f5ee21ac92fafa87aacae4fc59c4fce78d8c0dc5978d1` | `ops-rollout.py` |

Not in Git: the media (on the attached disk; transfer shards under `gs://jakh-erp-backups-312916931539/training-stage-20261130/`,
subject to the bucket lifecycle), the Downloads library, and the larger review logs. They stay under
`/Users/jameelkhabaze/Documents/Codex/2026-11-24/in/work/jakh-training/` on the laptop.

## Checked when this was recorded (30 Nov, about 12:30 UTC)

- `https://demo.jakh.net/web/login` 200; `/jakh/help/training` 303 to sign-in (the access guard); `https://ops.jakh.net/` 200.
- The two archive SHA-256 values the handover gives match the laptop archives. The two media manifests are byte-identical.
- The evidence files contain no email addresses or passwords.

Not checked here: signed-in playback, the VM, the golden pointer, or the nightly reset.

## Still open

1. **Post-reset check.** The nightly reset runs 1 December 02:00 Dubai (30 Nov 22:00 UTC). Then confirm, as in
   the handover's "Next check" section, that rule 2 ran on its own with no permission error, and that the library
   and OPS link still work signed in.
2. **Live ERP source is not in Git.** Since 23 November the R47 demo releases (onboarding, Sandstone baseline,
   document control, then these two) were applied as overlays inside the image, from folders on the laptop
   (`Documents/Codex/2026-11-27/rel/work/…`, `2026-11-24/in/work/jakh-training/…`). No branch holds the live
   source. The laptop worktrees `wt-local-demo` (R44 base, uncommitted training files plus unrelated
   `jakh_operations` view edits) and `wt-training-library` (branch `work/training-library-2026-11-28`, one
   uncommitted file) are earlier drafts, not the live code. Rebuilding the live source in Git is its own task.
3. **Designer scheduled rules.** The root cause of the rule 2 failure is in the product: a delegated server action
   with no groups made the engine require write access on the read-only `jakh.designer.automation` model. Only
   action 1034 was fixed, in live data. Other scheduled Designer rules, and any rule a future demo reseed creates,
   can hit the same error until the product sets the groups itself.
4. **Media recovery.** No complete restore of the media disk has been rehearsed, and the transfer shards expire
   with the bucket lifecycle. A durable media copy is still to be set up.

## Morning check after the 1 December reset (owner chose: Claude, in the morning)

The nightly reset runs at 02:00 Dubai (22:00 UTC). In the morning:

1. **Server side, read-only.** In Google Cloud Shell (prompt `jame17291@cloudshell`, not the VM and not this
   app's terminal), paste the block below. Enter the SSH passphrase if asked. Copy every line that starts with
   `CHECK` back into the chat. It reads the reset receipts and golden pointer, the running ERP and OPS, rule 2's
   schedule, run time, error state and access group, its receipts, the other scheduled rules, and the ERP log. It
   changes nothing and does not run the rule. The script is [post-reset-check.py](post-reset-check.py).
2. **Signed in, in the browser (Claude):** Help → Training Library shows 10 learning paths, 102 courses and
   12:02:10; search works; the featured Tender course plays with Arabic then English captions; OPS → ERP Training
   Library opens the same library; Dashboards is last and plays with both captions.
3. **Read the result:** the reset receipt is newer than 30 Nov 22:00 UTC and not refused or failed; the golden
   matches the running ERP; rule 2 is enabled with no error and action 1034 still has `base.group_system`. Rule 2
   counts as having run on its own only if its `last_run` is after the reset. If its `nextcall` is still ahead,
   record that time and look again after it.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh instance-20261015-185136 --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command 'sudo python3 -' <<'JAKH_CHECK'
"""Read-only check after the nightly demo reset (training library release, 30 Nov 2026).

Runs on the JAKH VM as root (sent from Cloud Shell; see README). It only reads: reset receipts and the
golden pointer, the running ERP and OPS containers, four SELECT queries and the ERP log. It changes nothing
and does not trigger the scheduler. Every result is one "CHECK <name> <json>" line to paste back.
"""
import datetime
import json
import re
import runpy
import socket
import subprocess

assert socket.gethostname() == 'instance-20261015-185136', 'Run this on the JAKH VM only'
TOOL = '/opt/jakh-demo-reset/demo_reset.py'
R = runpy.run_path(TOOL)  # the installed reset tool; only its read functions are used below
STATE = R['STATE']


def show(label, value):
    print('CHECK %s %s' % (label, json.dumps(value, default=str, ensure_ascii=False)[:2500]), flush=True)


def utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def sh(*args):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 'ERROR: %s' % error
    return (result.stdout + result.stderr).strip()


def safe(fn, *args):
    try:
        return fn(*args)
    except BaseException as error:  # the tool's require() raises SystemExit-style errors too
        return 'ERROR: %s' % str(error)[:500]


show('now_utc', utc(datetime.datetime.now().timestamp()))

# 1. The nightly reset (02:00 Dubai = 22:00 UTC) and the golden copy it restores
show('reset_service', sh('systemctl', 'show', 'jakh-demo-reset.service', '-p',
                         'ActiveState,Result,ExecMainStartTimestamp,ExecMainExitTimestamp'))
show('reset_timer', sh('systemctl', 'list-timers', 'jakh-demo-reset.timer', '--all', '--no-pager'))
for name in ('reset', 'reset-refused', 'reset-failed'):
    path = STATE / ('%s.receipt.json' % name)
    show('receipt_' + name, {'written': utc(path.stat().st_mtime), 'body': json.loads(path.read_text())}
         if path.is_file() else None)
pointer = safe(R['golden_pointer'])
show('golden_pointer', pointer)

# 2. What is running now
cfg = R['config']()
app = safe(R['demo_app'], cfg)
erp = safe(R['erp_identity'], app)
show('erp', erp)
show('golden_matches_erp', safe(lambda: R['golden_mismatch'](pointer, erp) or 'yes'))
show('ops', sh('docker', 'inspect', 'jakh-crm-live', '--format', '{{.Image}} {{.State.Status}} since {{.State.StartedAt}}'))
show('database', {'container': cfg['db_container'], 'database': cfg['database']})
show('disk', sh('df', '-h', '/'))


# 3. Scheduled rule 2 "Plan the handover before a project ends" (cron 98, server action 1034): SELECT only
def q(sql):
    return safe(R['psql'], cfg, sql)


show('cron_98', q("select json_build_object('name',cron_name,'active',active,'lastcall',lastcall,'nextcall',nextcall,"
                  "'every',interval_number||' '||interval_type,'failure_count',failure_count,"
                  "'first_failure',first_failure_date,'user_id',user_id,'action_id',ir_actions_server_id) "
                  "from ir_cron where id = 98"))
show('rule_2', q("select json_build_object('enabled',j->'enabled','last_run',j->'last_run','last_error',j->'last_error',"
                 "'failure_code',j->'failure_code','owner_id',j->'owner_id','company_id',j->'company_id','cron_id',j->'cron_id') "
                 "from (select to_jsonb(a) j from jakh_designer_automation a where id = 2) s"))
show('action_1034_groups', q("select coalesce(string_agg(coalesce(d.module||'.'||d.name, g.id::text), ','), 'none') "
                             "from ir_act_server_group_rel r join res_groups g on g.id = r.gid "
                             "left join ir_model_data d on d.model = 'res.groups' and d.res_id = g.id where r.act_id = 1034"))
show('rule_2_receipts_24h', q("select coalesce(json_agg(json_build_object('status',status,'count',n)),'[]') from "
                              "(select status, count(*) n from jakh_designer_automation_receipt "
                              "where rule_id = 2 and create_date > now() - interval '24 hours' group by status) s"))
show('other_scheduled_rules', q("select coalesce(json_agg(json_build_object('rule',a.id,'cron',c.id,'cron_active',c.active,"
                                "'failures',c.failure_count,'action_groups',(select count(*) from ir_act_server_group_rel r "
                                "where r.act_id = c.ir_actions_server_id)) order by a.id),'[]') "
                                "from jakh_designer_automation a join ir_cron c on c.id = a.cron_id where a.id <> 2"))

# 4. The ERP log for the last 12 hours (covers the 22:00 UTC reset): permission errors and this job's lines
if isinstance(app, str) and not app.startswith('ERROR'):
    log = sh('docker', 'logs', '--since', '12h', app).splitlines()
    access = [line for line in log if 'AccessError' in line or 'access error' in line.lower()]
    job = [line for line in log if re.search(r'Job #98\b|#1034\b|Plan the handover', line)]
    show('log_access_errors_12h', {'count': len(access), 'last': [line[:300] for line in access[-3:]]})
    show('log_rule_2_job_12h', {'count': len(job), 'last': [line[:300] for line in job[-5:]]})
print('CHECK done', flush=True)
JAKH_CHECK
```
