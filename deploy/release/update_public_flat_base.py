"""R41: the flattened base image. R40's runtime, file for file, in one image layer, on the exact live R40.

Why: every public release since R19 was built FROM the previous live image. Live R40 has 465 image
layers; compact_overlay.py refuses results above 470 and hosted builds fail near 485 (the overlay mount
option limit). No further ERP release can be built on R40. R41 changes no product file, addon version,
setting or record of its own; it replaces R40's image with a one-layer copy, so the next releases can
again be built FROM the live image.

How the image is made (flatten_image.py; nothing live is stopped while it runs):
- ``docker image save`` of the exact R40 image to a private folder; each of its layers is checked against
  R40's own layer digests; the layers are merged by the OCI layer rules, every kept entry copied as its
  exact tar bytes; the one-layer image is streamed into ``docker load`` with R40's image configuration
  (entrypoint, command, environment, user, working directory, ports, volumes, labels, health check, stop
  signal) unchanged.
- Proof before anything stops: the copy has one layer; Docker reports the same configuration for both
  images; a throwaway read-only container of each image lists every file with type, mode, owner, size,
  SHA-256, link target, device numbers and extended attributes, and the two lists are identical; and the
  running R40's own start guard (public_r19_launcher.py, check mode, read-only on the live database)
  passes on the one-layer image (it verifies every runtime file against the runtime manifest).

Then the R40 recipe (itself the R39..R31 controller) runs unchanged with all its gates: the rehearsal on a
cold private copy (module upgrade with the same versions, original data, menus, Studio and financial facts
preserved, the replays of every demo phase changing nothing, the fresh customer probe, R31..R40 acceptance
checks plus R41's own check that the runtime is R40's), a cloud-verified rollback checkpoint, the same steps
on live data, startup facts that follow the demo company names (unchanged), governed PDFs, the speed guard,
a nightly golden on R41 with its restore rehearsed and the daily backup verified. R40 stays stopped as the
rollback parent; R39 stays as it is (stopped). Refused between 21:00 and 22:40 UTC: R41 takes about 45
minutes and must not overlap the 22:00 UTC nightly reset.
"""
import datetime
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import signal
import uuid

import compact_overlay
import flatten_image
import update_public_brand_grants as R40

PARENT_APP = 'jakh-demo-r40-live'
# Owner-confirmed R40 receipt (handover/brand-grants-r40-2026-11-15/live-result-summary.json).
PARENT_IMAGE = 'sha256:0b0533b9f3a5e706f1ee1cdea59e2feef254702d7112d73b3b2d6f80a8f218fd'
PARENT_SOURCE = 'f777eca5cdcb3076399e9e612b22463ed102044c'
PARENT_DIRECTORY = 'public-r40-live-0fbf4490dff7'
PARENT_RELEASE = 'jakh-demo-20261115-r40'
PARENT_LAYERS = 465
# R40's own rollback parent stays stopped and untouched.
R39_APP = 'jakh-demo-r39-live'
R39_IMAGE = 'sha256:49d260382a4f26428264d8341dadd8009bf05b883a57d4ba5093bf4ab1710034'
DEMO_COMPANY_NAMES = {'sales_demo': 'Sandstone Contracting LLC', 'main_company': 'Sandstone Fit-Out LLC'}
APP, RELEASE = 'jakh-demo-r41-live', 'jakh-demo-20261116-r41'
FLAT_TAG = 'jakh-flat-base'
# The nightly demo reset runs at 22:00 UTC; R41 takes about 45 minutes.
RESET_WINDOW = (datetime.time(21, 0), datetime.time(22, 40))
GIB = 1024 ** 3
FREE_BEFORE_SAVE = 10 * GIB   # saved R40 image + merged layer + loaded copy + the inherited 3 GiB
FREE_FLOOR = 3 * GIB          # never let the merge eat the inherited recovery headroom
FREE_AFTER = 4 * GIB          # inherited 3 GiB headroom plus the runtime archive the recipe exports
FINAL_MARKER = R40.FINAL_MARKER
FLAT_CHECK = r'''
# R41: the one-layer image carries R40's runtime and tools unchanged. Read-only; files only.
r41_runtime=json.loads(Path('/opt/jakh-runtime/runtime-manifest.json').read_text())
r41_last=r41_runtime['sourceOverlays'][-1]
assert (r41_last['release'],r41_last['source_commit'])==(R40_RELEASE,R40_SOURCE), 'R41 must carry the R40 runtime unchanged: %r'%((r41_last['release'],r41_last['source_commit']),)
r41_tools=json.loads(Path('/opt/jakh/scripts/tool-overlay-manifest.json').read_text())
assert r41_tools['source_commit']==R40_SOURCE, 'R41 must carry the R40 tools unchanged'
flat_base={'runtime_release':r41_last['release'],'runtime_source':r41_last['source_commit'],'runtime_files':len(r41_runtime['files']),'tools':len(r41_tools['files'])}
print('ERP_REVIEW_JSON:'+json.dumps({'recording_settings':recording_settings,'apps_page':apps_page,'portal_views':portal_views,'portal_styles':portal_styles,'portal_members':portal_members,'ai_review':ai_review,'speed_review':speed_review,'brand':brand,'flat_base':flat_base,'module_changes_offered':False,'browser_acceptance_completed':False},sort_keys=True))
'''.replace('R40_RELEASE', repr(PARENT_RELEASE)).replace('R40_SOURCE', repr(PARENT_SOURCE))
# The proof the build produced, carried into the rehearsal and live results.
FLAT = {}
# R40's two-layer build (compact_overlay around the shared overlay build). R41 replaces it with the
# flatten; the next release built FROM R41 restores it: ``U.build_overlay = R41.COMPACT_BUILD``.
COMPACT_BUILD = None


def U():
    return R40.U()


def chain():
    return R40.R39.R38.R37.R36.R35.R34.T.S.C.D.B.I.M


def require_outside_reset_window(now=None):
    moment = (now or datetime.datetime.now(datetime.timezone.utc)).time()
    if RESET_WINDOW[0] <= moment <= RESET_WINDOW[1]:
        raise RuntimeError('The nightly demo reset runs at 22:00 UTC and R41 takes about 45 minutes; '
                           'start it outside 21:00-22:40 UTC. Nothing was changed.')


def require_free(path, needed, stage):
    free = shutil.disk_usage(path).free
    if free < needed:
        raise RuntimeError('Not enough free disk %s: %.1f GiB free, %.1f GiB needed. Nothing live was changed.'
                           % (stage, free / GIB, needed / GIB))
    return free


def require_r39_stopped():
    """R40's rollback parent may stay or be retired, but never runs beside R40."""
    Up = U()
    if not Up.P.exists(R39_APP):
        return {'present': False}
    info = Up.R.inspect(R39_APP)
    if info['State']['Running'] or info['Image'] != R39_IMAGE:
        raise RuntimeError('R39 must stay stopped with its own image while R40 is live; inspect it. Nothing was changed.')
    return {'present': True, 'running': False}


def require_parent_company_names():
    """Before anything stops: R40 can start again with its own facts, and both demo companies carry
    their permanent names (R41 renames nothing)."""
    Up = U()
    info = Up.R.inspect(PARENT_APP)
    mounts = {m['Destination']: Path(m['Source']) for m in info.get('Mounts', []) if m.get('Type') == 'bind'}
    facts = json.loads(mounts['/run/control/facts.json'].read_text())
    user = R40.R39.db_user()
    actual = R40.R39.company_name(user, facts['company_id'])
    if actual != facts['company_name']:
        raise RuntimeError(
            'Company %d is named %r, but the running R40 can only start while it is named %r. In Settings > Companies '
            'rename it back to exactly %r, then run R41 again. Nothing was changed.'
            % (facts['company_id'], actual, facts['company_name'], facts['company_name']))
    names = R40.R39.demo_company_names(user)
    if names != DEMO_COMPANY_NAMES:
        raise RuntimeError('The demo companies are named %r; R41 expects %r. Nothing was changed.' % (names, DEMO_COMPANY_NAMES))
    return names


def select_parent(home):
    """The exact accepted R40 (app, image, receipt folder, source and release, as recorded live), R39
    stopped, the demo company names; all only read. Refused near the nightly reset."""
    require_outside_reset_window()
    Up = U()
    if not Up.P.exists(PARENT_APP):
        raise RuntimeError('Exact accepted R40 parent required')
    r39 = require_r39_stopped()
    parent = chain().select_parent(home)
    names = require_parent_company_names()
    Up.R.phase('R41 parent: exact live R40; R39 %s; demo company names %s'
               % ('stopped' if r39['present'] else 'not present', json.dumps(names, sort_keys=True)))
    return parent


def launcher_check(image):
    """The running R40's own start guard in 'check' mode on the one-layer image: the same binds, data
    volume (read-only), hosts pin and hardening as release.restart_check, only the image differs. It
    reads the live database read-only, verifies every runtime file against the runtime manifest and the
    evented entry point, and serves nothing."""
    L = U().R.legacy
    container = L.inspect(PARENT_APP)
    config, host = container.get('Config') or {}, container.get('HostConfig') or {}
    args = list(config.get('Cmd') or [])
    if container.get('Image') != PARENT_IMAGE or 'serve' not in args or config.get('Entrypoint') != ['python']:
        raise RuntimeError('R40 is not the launcher-started app R41 expects; nothing live was changed')
    args[args.index('serve')] = 'check'
    mounts = []
    for mount in container.get('Mounts') or []:
        source = mount.get('Source') if mount.get('Type') == 'bind' else mount.get('Name')
        mounts += ['-v', '%s:%s:ro' % (source, mount['Destination'])]
    hosts = [part for entry in host.get('ExtraHosts') or [] for part in ('--add-host', entry)]
    result = L.run('docker', 'run', '--rm', '--network', L.DB_NET, *L.APP_HARDENING, *hosts, *mounts,
                   '--entrypoint', config['Entrypoint'][0], image, *args, check=False, timeout=300)
    text = ((result.stdout or b'') + (result.stderr or b'')).decode(errors='replace')
    if result.returncode == 0 and 'JAKH_PROMOTION_START_GUARD' in text:
        return {'passed': True, 'launcher': 'R40 promoted launcher', 'mode': 'check', 'database_read_only': True}
    refused = re.search(r'PROMOTION_START_REFUSED (.+)', text)
    raise RuntimeError("The one-layer image does not pass R40's own start guard (%s); nothing live was changed"
                       % (refused.group(1).strip() if refused else 'exit %s' % result.returncode))


def save_report(root, name, value):
    path = root / ('flat-base-%s.private.json.gz' % name)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as raw:
        with gzip.GzipFile(fileobj=raw, mode='wb', mtime=0) as stream:
            stream.write(json.dumps(value, sort_keys=True).encode())


def build_flat(source, root, ref):
    """Replaces the overlay build: the one-layer copy of R40, proved identical before anything stops."""
    Up = U()
    R = Up.R
    if Up.BASE != PARENT_IMAGE:
        raise RuntimeError('Only the exact live R40 image is flattened')
    parent_layers = compact_overlay.layer_count(R, Up.BASE)
    if parent_layers != PARENT_LAYERS:
        raise RuntimeError('R40 has %d image layers, not the recorded %d; inspect before flattening' % (parent_layers, PARENT_LAYERS))
    require_free(root, FREE_BEFORE_SAVE, 'before saving the R40 image')
    work = root / 'flatten'
    work.mkdir(mode=0o700)
    tag = FLAT_TAG + ':' + ref[:12]
    saved, layer = work / 'r40-image.tar', work / 'layer.tar'
    try:
        R.phase('save the R40 image (%d layers) to a private file; nothing live changes' % parent_layers)
        R.run('docker', 'image', 'save', '-o', saved, Up.BASE, timeout=1800)
        saved_bytes = saved.stat().st_size
        R.phase('merge the %d layers into one, each checked against R40\'s own layer digests' % parent_layers)
        merged = flatten_image.merge(saved, layer, work, progress=R.phase,
                                     free_check=lambda stage: require_free(root, FREE_FLOOR, 'while merging the layers'))
        saved.unlink()
        require_free(root, 2 * merged['layer_bytes'] + FREE_FLOOR, 'before loading the one-layer image')
        config = flatten_image.flat_config(merged['parent_config'], merged['diff_id'], Up.BASE)
        if not flatten_image.same_configuration(merged['parent_config'], config):
            raise RuntimeError('One-layer image configuration differs from R40')
        R.phase('load the one-layer image %s (%d MB)' % (tag, merged['layer_bytes'] // 1024 ** 2))
        flatten_image.load(layer, config, merged['diff_id'], tag, root / ('flatten-load-%s.private.log' % uuid.uuid4().hex[:12]),
                           progress=R.phase)
    finally:
        try:
            shutil.rmtree(work)
        except OSError:
            R.phase('could not remove the private flatten folder %s; remove it after review' % work)
    image = R.run('docker', 'image', 'inspect', '--format', '{{.Id}}', tag).decode().strip()
    if not re.fullmatch('sha256:[a-f0-9]{64}', image) or image == Up.BASE:
        raise RuntimeError('Immutable one-layer image required')
    if compact_overlay.layer_count(R, image) != 1:
        raise RuntimeError('The flattened image does not have exactly one layer')
    R.phase('prove the one-layer image identical to R40: configuration and every file, as Docker shows them')
    evidence = flatten_image.prove(lambda args, input=None, timeout=900: R.run(*args, input=input, timeout=timeout),
                                   Up.BASE, image, merged['diff_id'], report=lambda name, value: save_report(root, name, value))
    R.phase("R40's own start guard, in check mode and read-only, on the one-layer image")
    evidence['r40_start_guard_on_copy'] = launcher_check(image)
    evidence.update(tag=tag, saved_image_bytes=saved_bytes, layer_bytes=merged['layer_bytes'],
                    merge={key: merged[key] for key in merged if key not in ('parent_config', 'diff_id', 'layer_bytes')})
    Up.P.save(root / 'flat-base.private.json', evidence)
    FLAT.clear()
    FLAT.update(evidence)
    R.phase('one-layer image %s proved identical to R40 (%d paths, %d layers -> 1)'
            % (image, evidence['paths_compared'], parent_layers))
    require_free(root, FREE_AFTER, 'after building the one-layer image')
    return image, {name: R.digest(Path(__file__).resolve().parents[2] / name) for name in TOOLS}


TOOLS = ('deploy/release/flatten_image.py', 'deploy/release/update_public_flat_base.py')


def enrich_demo(db, user, config, data, *, socket_dir, **kwargs):
    """R40's demo phase unchanged (its replays must change nothing), then the R41 runtime check and the
    build's proof."""
    result = R40.enrich_demo(db, user, config, data, socket_dir=socket_dir, **kwargs)
    flat = (result.get('acceptance') or {}).get('flat_base') or {}
    if (flat.get('runtime_release'), flat.get('runtime_source')) != (PARENT_RELEASE, PARENT_SOURCE):
        raise RuntimeError('The one-layer image does not carry the R40 runtime unchanged')
    if FLAT.get('files_identical') is not True or FLAT.get('configuration_identical') is not True or FLAT.get('layers') != 1:
        raise RuntimeError('The one-layer image was not proved identical to R40')
    return {**result, 'flat_base_image': dict(FLAT)}


def configure():
    global COMPACT_BUILD
    R40.configure()
    M = chain()
    Up = M.U
    C, D = R40.R39.R38.R37.R36.R35.R34.T.S.C, R40.R39.R38.R37.R36.R35.R34.T.S.C.D
    if not getattr(Up.build_overlay, 'compact_overlay', False):
        raise RuntimeError('Exact inherited R40 recipe required')
    r40_tools = Up.TOOL_FILES
    if r40_tools != C.TOOL_FILES + (R40.R39.NAMES_TOOL, R40.GRANTS_TOOL) or D.TOOL_FILES != r40_tools:
        raise RuntimeError('Exact inherited R40 tools required')
    parent_versions = dict(Up.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, PARENT_IMAGE
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = dict(parent_versions)  # no addon changes: the module upgrade re-applies the same versions
    M.FILES = ()
    if M.ACCEPTANCE.count(FINAL_MARKER) != 1:
        raise RuntimeError('Exact inherited R40 acceptance required')
    M.ACCEPTANCE = M.ACCEPTANCE.replace(FINAL_MARKER, "print('R40_ACCEPTANCE_JSON:'") + FLAT_CHECK
    R40.R39.require_current_pins(M.ACCEPTANCE, M.VERSIONS)
    M.configure()
    Up.select_parent = select_parent
    Up.ADDED_FILES = ()
    Up.APP, Up.RELEASE = APP, RELEASE
    Up.RELEASE_DIR_PREFIX, Up.CONTROL_ARCHIVE = 'public-r41-live-', 'r41-control.tar.gz'
    Up.__doc__ = __doc__
    # The image carries R40's reviewed tools unchanged; nothing is overlaid, so the in-image tool
    # manifest still lists exactly R40's tools.
    Up.TOOL_FILES = D.TOOL_FILES = r40_tools
    Up.ENRICH_DEMO, Up.ENRICHMENT_HOOK = True, enrich_demo
    COMPACT_BUILD = Up.build_overlay
    Up.build_overlay = build_flat
    if Up.P.app_args is not R40.R39.app_args:
        raise RuntimeError('R39 startup facts follower required')


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        U().main()
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps(U().R.failure_report(error), indent=2), flush=True)
        U().R.phase('FLAT BASE UPDATE STOPPED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__))
        raise SystemExit(1)
