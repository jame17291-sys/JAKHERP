"""Real-Docker check of flatten_image (CI; needs a Docker engine, not a unit test).

Builds a synthetic image with about 60 layers that exercises every layer rule R41 relies on
(deleted files and directories, replaced directories, a directory replaced by a file and back,
hard links whose target a later layer rewrites, setuid, owners, fifo, device, symlinks,
extended attributes, a file capability, long and Arabic names, a volume, one file rewritten in
many layers) and the image configuration fields (environment, working directory, user, port,
volume, label, health check, stop signal, entrypoint, command). Then it makes the one-layer copy
exactly as R41 does (save, merge, load) and proves it with the same proof R41 uses on the VM.

Docker's layer tars carry only the security.capability attribute, so the user.jakh attribute
never reaches flatten_image (observed on Docker 28.0.4 and 29.9.3, 1 December 2026). On the
containerd store (the live VM's) it is already gone from the many-layer parent, the two images
agree and the proof must pass. The classic store keeps building on the parent's own overlay
directories, which still hold the attribute, and writes the tar only when the image is saved: the
proof must then refuse the copy, and every difference it reports must be such an unsaved attribute.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
import flatten_image as F  # noqa: E402

BASE = 'python:3.12.14-slim-bookworm'
LONG = 'd' * 120
STEPS = [
    'mkdir -p /opt/x/keep /opt/x/gone /opt/x/replace /opt/x/dir2file /var/lib/jakh-ci && echo a > /opt/x/keep/a && '
    'echo b > /opt/x/gone/b && echo c > /opt/x/replace/c && echo e > /opt/x/dir2file/e && echo v > /var/lib/jakh-ci/seed',
    'rm -rf /opt/x/gone /etc/issue.net',
    'rm -rf /opt/x/replace && mkdir /opt/x/replace && echo d > /opt/x/replace/d',
    'rm -rf /opt/x/dir2file && echo f > /opt/x/dir2file && echo g > /opt/x/file2dir',
    'rm /opt/x/file2dir && mkdir /opt/x/file2dir && echo h > /opt/x/file2dir/h',
    'echo one > /opt/x/link-src && ln /opt/x/link-src /opt/x/link-a && ln /opt/x/link-src /opt/x/link-b && '
    'echo same > /opt/x/kept && ln /opt/x/kept /opt/x/kept-link',
    'echo two > /opt/x/link-src',
    'cp /bin/true /opt/x/suid && chmod 4755 /opt/x/suid && mkfifo /opt/x/fifo && (mknod /opt/x/null c 1 3 || true) && '
    'ln -s /opt/x/keep /opt/x/sym && ln -s /nowhere /opt/x/dangling',
    'install -d -o 101 -g 101 -m 0750 /opt/x/private && echo i > /opt/x/private/i && chown 101:101 /opt/x/private/i && '
    'chmod 0640 /opt/x/private/i',
    "python -c \"import os,struct,shutil; open('/opt/x/attr','w').write('x'); os.setxattr('/opt/x/attr','user.jakh',b'flat'); "
    "shutil.copy('/bin/true','/opt/x/capbin'); os.setxattr('/opt/x/capbin','security.capability',"
    "struct.pack('<IIIII',0x02000001,1<<10,0,0,0))\"",
    'mkdir -p /opt/x/%s && echo long > /opt/x/%s/%s && echo ar > /opt/x/عربي.txt' % (LONG, LONG, 'f' * 120),
    'head -c 5000000 /dev/urandom > /opt/x/big',
] + ['echo %d > /opt/x/many-%d && echo %d >> /opt/x/rewritten' % (i, i % 7, i) for i in range(40)]
CONFIG = '''ENV JAKH_CI=flat LANG=C.UTF-8
WORKDIR /opt/x
USER 101:101
EXPOSE 8069
VOLUME ["/var/lib/jakh-ci"]
LABEL jakh.ci=flatten
HEALTHCHECK --interval=30s CMD ["python", "-c", "print(1)"]
STOPSIGNAL SIGINT
ENTRYPOINT ["python", "-c"]
CMD ["import os; print('flat ok', os.getuid(), os.getcwd(), os.environ['JAKH_CI'])"]
'''


def run(args, input=None, timeout=900):
    result = subprocess.run([str(a) for a in args], input=input, capture_output=True, timeout=timeout)
    if result.returncode:
        raise SystemExit('Command failed: %s\n%s' % (' '.join(map(str, args[:4])), result.stderr.decode(errors='replace')[-3000:]))
    return result.stdout


def classic_export(row):
    """A file-list row as the classic store saves it: only the security.capability attribute survives."""
    return row[:6] + (tuple(x for x in row[6] if x[0] == 'security.capability'),)


def only_unexported_attributes(refusal):
    """The proof refused for differences that are all, and only, attributes the classic save drops."""
    differences = refusal['differences']
    return (bool(differences) and refusal['refused'] == '%d paths differ between the parent and the copy' % len(differences)
            and '/opt/x/attr' in [path for path, _, _ in differences]
            and all(parent is not None and copy is not None and parent != copy and classic_export(parent) == copy
                    for _, parent, copy in differences))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', required=True, choices=('classic', 'containerd'))
    args = parser.parse_args()
    driver = json.loads(run(['docker', 'info', '--format', '{{json .DriverStatus}}']) or b'null')
    if (args.store == 'containerd') != ('io.containerd.snapshotter.v1' in json.dumps(driver)):
        raise SystemExit('Docker is not using the %s image store: %s' % (args.store, driver))
    with tempfile.TemporaryDirectory(dir=ROOT) as directory:
        work = Path(directory)
        context = work / 'context'
        context.mkdir()
        (context / 'Dockerfile').write_text('FROM %s\n' % BASE + ''.join('RUN %s\n' % json.dumps(['sh', '-ec', step]) for step in STEPS) + CONFIG)
        run(['docker', 'build', '-t', 'jakh-flatten-ci:layers', context], timeout=1800)
        parent = run(['docker', 'image', 'inspect', '--format', '{{.Id}}', 'jakh-flatten-ci:layers']).decode().strip()
        parent_layers = int(run(['docker', 'image', 'inspect', '--format', '{{len .RootFS.Layers}}', parent]))
        run(['docker', 'image', 'save', '-o', work / 'parent.tar', parent], timeout=1800)
        merged = F.merge(work / 'parent.tar', work / 'layer.tar', work)
        config = F.flat_config(merged['parent_config'], merged['diff_id'], parent)
        F.load(work / 'layer.tar', config, merged['diff_id'], 'jakh-flatten-ci:flat', work / 'load.log')
        image = run(['docker', 'image', 'inspect', '--format', '{{.Id}}', 'jakh-flatten-ci:flat']).decode().strip()
        reported = {}
        try:
            evidence = F.prove(run, parent, image, merged['diff_id'], report=reported.__setitem__)
        except F.Refused as error:
            if args.store != 'classic':
                raise
            evidence = {'refused': str(error), 'differences': reported.get('differences', [])}
        rows, _, _ = F.parse_manifest(run(F.walker_args(image), input=F.WALKER.encode(), timeout=1800))

    def sha(text):
        return hashlib.sha256(text.encode()).hexdigest()
    checks = {
        'many layers': parent_layers >= 50,
        'one layer': evidence.get('layers', 1) == 1 and int(run(['docker', 'image', 'inspect', '--format', '{{len .RootFS.Layers}}', image])) == 1,
        'identical, or refused only for attributes the classic save drops': 'refused' not in evidence or only_unexported_attributes(evidence),
        'deleted directory and file': '/opt/x/gone' not in rows and '/etc/issue.net' not in rows,
        'replaced directory': '/opt/x/replace/c' not in rows and rows['/opt/x/replace/d'][5] == sha('d\n'),
        'directory to file and back': rows['/opt/x/dir2file'][0] == 'f' and '/opt/x/dir2file/e' not in rows
                                      and rows['/opt/x/file2dir/h'][5] == sha('h\n'),
        'hard links keep their content': rows['/opt/x/link-src'][5] == sha('two\n') and rows['/opt/x/link-a'][5] == sha('one\n')
                                         and rows['/opt/x/link-b'][5] == sha('one\n') and rows['/opt/x/kept-link'][5] == sha('same\n'),
        'setuid and owners': rows['/opt/x/suid'][1] == 0o4755 and rows['/opt/x/private'][1:4] == (0o750, 101, 101)
                             and rows['/opt/x/private/i'][1:4] == (0o640, 101, 101),
        'fifo and links': rows['/opt/x/fifo'][0] == 'p' and rows['/opt/x/sym'][0::5] == ('l', '/opt/x/keep')
                          and rows['/opt/x/dangling'][0::5] == ('l', '/nowhere'),
        'long and Arabic names': ('/opt/x/%s/%s' % (LONG, 'f' * 120)) in rows and '/opt/x/عربي.txt' in rows,
        'rewritten file': rows['/opt/x/rewritten'][5] == sha(''.join('%d\n' % i for i in range(40))),
        'volume content': rows['/var/lib/jakh-ci/seed'][5] == sha('v\n'),
        'starts as the parent does': run(['docker', 'run', '--rm', '--network', 'none', image]) == run(['docker', 'run', '--rm', '--network', 'none', parent])
                                     == b'flat ok 101 /opt/x flat\n',
    }
    observed = {'device': rows.get('/opt/x/null', ('',))[0::5], 'attr': rows['/opt/x/attr'][6], 'capbin': rows['/opt/x/capbin'][6]}
    print(json.dumps({'store': args.store, 'parent_layers': parent_layers, 'checks': checks, 'observed': observed,
                      'merge': {k: v for k, v in merged.items() if k != 'parent_config'}, 'proof': evidence}, indent=1, sort_keys=True,
                     ensure_ascii=False, default=str))
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise SystemExit('Flatten check failed: ' + ', '.join(failed))


if __name__ == '__main__':
    main()
