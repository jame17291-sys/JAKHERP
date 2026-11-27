"""Build a reviewed overlay image in two layers instead of one per file.

Every release since R19 is built FROM the previous live image, and the shared
``update_public_form_navigation.build_overlay`` writes one Dockerfile COPY per file.
Live R34 has 453 layers. On 15 November 2026 R35's per-file build failed at step 35:
the kernel mount data listing 486 lower layers was 4,096 bytes, one more than a mount
accepts, so the last layer path was cut and BuildKit reported "no such file or
directory". Nothing live had been stopped.

This module keeps everything ``build_overlay`` reviews and prepares (exact source
files, their hashes, the generated overlay and tool programs, image tag and image
inspection) and replaces only the Dockerfile it hands to ``docker build``:

    FROM <parent tag>
    USER root
    COPY . /opt/jakh-overlay-stage/          (layer 1: the private build context)
    RUN python -B /opt/jakh-overlay-stage/compact_overlay_steps.py   (layer 2)
    USER 101:101

The RUN step performs the original COPY/RUN instructions in their original order,
with the same destinations, owners (101:101 or root) and file modes, then removes the
staged copy. A parent that would leave too little mount headroom is refused with a
clear message instead of a mount failure.
"""
import json
import re
from pathlib import Path, PurePosixPath

STAGE = '/opt/jakh-overlay-stage'
STEPS_PROGRAM = 'compact_overlay_steps.py'
ADDED_LAYERS = 2
# A build step mounts every lower layer; with four-digit snapshot ids the mount data
# fits about 485. Stop well before that so later overlays and snapshot-id growth fit.
MAX_RESULT_LAYERS = 470

_FROM = re.compile(r'FROM jakh-form-navigation-base:[a-f0-9]{12}')
_COPY = re.compile(r'COPY (?:--chown=(101):101 )?(\S+) (/opt/jakh(?:-runtime)?/\S+)')
_RUN = re.compile(r'RUN python -B (/opt/jakh/scripts/(?:form_navigation_overlay|tools_overlay)\.py)(?: (check|apply))?')

STEPS_TEMPLATE = r'''
import json,os,shutil,subprocess
from pathlib import Path
STAGE=Path(STAGE_PATH)
for step in json.loads(STEPS_JSON):
    if step[0]=='run':
        subprocess.run(step[1],check=True);continue
    _,name,destination,owner=step
    source=STAGE/name;target=Path(destination)
    if source.is_symlink() or not source.is_file():raise SystemExit('Reviewed staged file missing: '+name)
    if target.is_symlink() or (target.exists() and not target.is_file()):raise SystemExit('Overlay target is not an ordinary file: '+destination)
    missing=[];parent=target.parent
    while not parent.exists():missing.append(parent);parent=parent.parent
    for directory in reversed(missing):
        directory.mkdir(mode=0o755);os.chown(directory,owner,owner)
    temporary=target.with_name('.'+target.name+'.jakh-overlay')
    shutil.copy2(source,temporary);os.chown(temporary,owner,owner);os.replace(temporary,target)
shutil.rmtree(STAGE)
'''


def parse(dockerfile):
    """Return the parent FROM line and the ordered copy/run steps of a reviewed Dockerfile."""
    lines = dockerfile.rstrip('\n').split('\n')
    if len(lines) < 5 or not _FROM.fullmatch(lines[0]) or lines[1] != 'USER root' or lines[-1] != 'USER 101:101':
        raise RuntimeError('Unexpected reviewed overlay Dockerfile')
    steps = []
    for line in lines[2:-1]:
        copy = _COPY.fullmatch(line)
        if copy:
            name, destination = copy.group(2), copy.group(3)
            for path in (PurePosixPath(name), PurePosixPath(destination)):
                if '..' in path.parts or path.as_posix() != str(path):
                    raise RuntimeError('Overlay copy is not an exact path')
            if PurePosixPath(name).is_absolute():
                raise RuntimeError('Overlay copy source must be in the build context')
            steps.append(['copy', name, destination, 101 if copy.group(1) else 0])
            continue
        run = _RUN.fullmatch(line)
        if run:
            steps.append(['run', ['python', '-B', run.group(1)] + ([run.group(2)] if run.group(2) else [])])
            continue
        raise RuntimeError('Unexpected reviewed overlay instruction: ' + line.split(' ', 1)[0])
    if not any(step[0] == 'run' and step[1][-1] == 'apply' for step in steps):
        raise RuntimeError('Reviewed runtime overlay step missing')
    return lines[0], steps


def compact(context):
    """Rewrite the reviewed per-file Dockerfile in ``context`` into two layers."""
    context = Path(context)
    dockerfile = context / 'Dockerfile'
    original = dockerfile.read_text()
    parent, steps = parse(original)
    for step in steps:
        if step[0] == 'copy':
            source = context / step[1]
            if source.is_symlink() or not source.is_file():
                raise RuntimeError('Reviewed build context file missing')
    program = (STEPS_TEMPLATE.replace('STAGE_PATH', repr(STAGE))
               .replace('STEPS_JSON', repr(json.dumps(steps))))
    (context / STEPS_PROGRAM).write_text(program)
    (context / 'Dockerfile.per-file').write_text(original)
    dockerfile.write_text('\n'.join([parent, 'USER root', 'COPY . ' + STAGE + '/',
                                     'RUN python -B ' + STAGE + '/' + STEPS_PROGRAM, 'USER 101:101']) + '\n')
    return steps


def layer_count(R, image):
    value = R.run('docker', 'image', 'inspect', '--format', '{{len .RootFS.Layers}}', image).decode().strip()
    if not value.isdigit():
        raise RuntimeError('Image layer count unavailable')
    return int(value)


def install(U):
    """Make ``U.build_overlay`` (the shared controller) build compact images."""
    original = U.build_overlay
    if getattr(original, 'compact_overlay', False):
        return

    def build_overlay(source, root, ref):
        R = U.R
        parent_layers = layer_count(R, U.BASE)
        if parent_layers + ADDED_LAYERS > MAX_RESULT_LAYERS:
            raise RuntimeError('Parent image has %d layers; a flattened base image is required before another overlay'
                               % parent_layers)
        run = R.run

        def compact_run(*args, **kwargs):
            if args[:2] == ('docker', 'build'):
                compact(args[-1])
            return run(*args, **kwargs)

        R.run = compact_run
        try:
            image, hashes = original(source, root, ref)
        finally:
            R.run = run
        if layer_count(R, image) != parent_layers + ADDED_LAYERS:
            raise RuntimeError('Compact overlay produced an unexpected layer count')
        return image, hashes

    build_overlay.compact_overlay = True
    U.build_overlay = build_overlay
