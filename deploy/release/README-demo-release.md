# Demo release from `main` — owner steps

`deploy/release/demo_release.py` (on the server) and `deploy/release/run_demo_release.sh` (in Cloud
Shell) release one commit of `main` to the demo ERP. They repeat the steps that took `c7d6f177`
live on 18 December 2026 (eleventh attempt; the earlier ten rolled back by themselves). That
release's controller was generated in Cloud Shell for that one commit and is not in Git; this
tool reads the release's values from the candidate image and a rehearsal record instead.

It took `213bae50` live on 1 January 2027 (`deploy/CURRENT-RELEASE.md`). Check and rehearse change
nothing live, so run them first and read what they say.

## Once, in Cloud Shell

Create `~/.jakh-demo-release/server.env` (it stays in Cloud Shell; never commit it):

```bash
mkdir -p ~/.jakh-demo-release && chmod 700 ~/.jakh-demo-release
cat > ~/.jakh-demo-release/server.env <<'EOF'
JAKH_DEMO_VM=<your account>@<instance name>
JAKH_DEMO_ZONE=<zone>
JAKH_DEMO_PROJECT=<project id>
EOF
```

## Each release

1. **Restore check (server, a few minutes).** The tool refuses to start unless a backup restore
   check has run since the live release: `sudo systemctl start jakh-backup-verify.service`, then
   `systemctl show jakh-backup-verify.service -p Result` must say `success`.
2. **Build (Cloud Shell, no server change).** In a clean checkout of the commit:
   `python3 deploy/release/customer_image.py build`. It prints the image ID.
3. **Ship (no change to the demo).** `bash deploy/release/run_demo_release.sh ship <image ID>`:
   the source to `/opt/jakh-demo-release/<commit>/` and the image into Docker on the server. The
   image (about 2 GB) goes through the backup bucket's `release-images/` folder, checked by
   SHA-256 and removed afterwards; straight over SSH it ran at about 160 KB/s. If the server's
   Docker gives the image another ID, ship checks that its layers and configuration are the
   build's and the next steps use the server's ID. Ship can be run again: an identical source
   folder or an image already loaded is kept.
4. **Check (read-only).** `bash deploy/release/run_demo_release.sh check 1` prints `READY` with
   the module plan (upgrades and new installs), or `HOLD` and the reason.
5. **Rehearse (no change to the demo).** `bash deploy/release/run_demo_release.sh rehearse 1`
   upgrades the current golden copy on a copy with no network and keeps the result as the next
   golden copy. It prints the run name, e.g. `261222-0123abc-r1`.
6. **Switch over (a 55-minute window, never 00:00–03:00 Dubai).**
   `bash deploy/release/run_demo_release.sh start <run>`; follow with `status <run>`. When it
   prints `PRIVATE READY`, run `preview <run>` in a second Cloud Shell tab and keep it open; open
   the address it prints, sign in, check English, switch to Arabic, look at DevTools. Then
   `accept <run>` answers four questions; any `no` records nothing. `reject <run>` puts
   everything back at once. No answer within 20 minutes also puts everything back.

During the switch-over the demo shows a maintenance page. If any check fails before the route
opens, the tool restores the old ERP, database, filestore and nightly-reset pointer by itself and
prints `ROLLED BACK`. On success it prints `COMMITTED`; the old container, database
(`jakh_before_<run>`) and filestore stay on the server until a clean-up you approve.

## The Training page's lessons

The 68 lessons (video, picture, subtitles) are not in Git and not in the image: they sit on the
server's media disk, in `jakh-lessons`, beside the library they replace. `training-media.json` lists
every file with its size and SHA-256. None of these steps needs a maintenance page.

1. **Before the release that brings the new page:** `bash deploy/release/run_training_media.sh fetch`
   gets the encrypted package from the branch `work/training-media-package` and opens it with the key
   you were given; it prints the `send` command for the next step. Then `check`, which must say `READY`. The live page doesn't read that folder yet.
2. **Release**, and look at the Training page: a lesson plays and its subtitles can be chosen.
3. **Then the earlier library:** the new page no longer reads it. `old` lists what it still occupies;
   `remove-old <code>` removes exactly that list for good, after you type REMOVE. It refuses while a
   lesson is missing or the running ERP has the old page.

New subtitles later go the same way: a package with only the changed files is enough.

## Free the space again

The release tool deletes nothing. On the day after a release, once the demo has been used and the
daily backup has run (after 7 AM Dubai):

1. On the server, check that the new backup restores: `sudo systemctl start jakh-backup-verify.service`,
   then `systemctl show jakh-backup-verify.service -p Result` must say `success`.
2. `bash deploy/release/run_demo_release.sh leftovers` lists every container, database, filestore,
   folder and image of the demo releases, `GO` or `KEEP` with the reason, and an approval code. It
   changes nothing.
3. Read the `GO` lines. `bash deploy/release/run_demo_release.sh clean <code>` removes exactly those,
   and nothing when the list has changed since. It ends with `CLEANED` and the free space.

It always keeps the live release and the complete copy of the release before it (stopped app,
database, filestore, image), anything shipped or rehearsed for the next release, and everything it
does not recognise. If Cloud Shell drops halfway, run `leftovers` again: it lists what is left. The
older folders, golden copies and the build cache belong to the weekly rule
(`deploy/cleanup/jakh_retention.py`). The tool is `deploy/cleanup/demo_leftovers.py`.

## What it checks before changing anything

The running ERP is the one the nightly-reset pointer records and the gateway routes to; no other
JAKH job is running; the nightly reset is not; today's scheduled backup is intact here and
offsite; a restore check has run since the live release; 12 GiB disk and 5 GiB memory are free;
the image is the clean amd64 build of the commit, with exactly this checkout's JAKH addons; the
new launcher facts pass `customer_launcher.py`; the rehearsal still matches the live demo.

After the upgrade (on the copy, and again on the fresh live copy): every module installed, none
half-done; every earlier module still there; JAKH addons at the new versions; accounts, company
access, invoices and record counts unchanged; group memberships changed only by the new apps' own
groups; every stored attachment unchanged. The live result must equal the rehearsal's.

## Sample records of the new screens

After the upgrade checks, the tool adds the sample records of screens that are new since the last
release to the upgraded copy: `scripts/demo_workshop.py` for quality and the workshop,
`scripts/demo_people_and_contracts.py` for people, payroll, letters and control, `scripts/demo_order_closing.py`,
`scripts/demo_planning.py` for the planning board and the material plan, and `scripts/demo_corrections.py`, which puts
wrong sample data right. The last one, `scripts/demo_test_fixes_20261218.py`, tidies the demonstration as the owner decided on
18 December 2026: it archives the accounts and records left over from tests and training, opens the administrator in the
demonstration company, marks the sample tax number and sets approval rules by amount. It is the only step that may change
accounts, and only in these two ways (`ACCOUNT_CHANGES` in `demo_release.py`). Each runs in a container
without a network, as the platform owner, and a second container then reads its examples back.

Samples never hold up a release. When a script fails, when an earlier invoice, account, sign-in, company
or group membership would change, when a new account could sign in, or when a screen has too few examples,
the copy is put back as it was before that script. The release goes on without those records and says
`LEFT OUT the people sample records` with the reason. The next release tries again. The switch-over adds
only the records that the rehearsal could add. Running a release again finds the records there and adds nothing.

To see which menus have no example at all, run `scripts/check_demo_coverage.py` on a private copy;
it only reads.

## Not covered

The website, CRM and the customer servers. Statements about compliance, payroll or WPS are unaffected by a demo release.
