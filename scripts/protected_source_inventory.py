"""File-level provenance review input from COMMITTED maintained source only.

Git authorship/first appearance, JAKH labels and lack of a copyright notice do
not prove ownership. This inventory does not authorize relicensing. Never reads
untracked files, recovery directories, databases or original-laptop archives.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess


def git(root, *arguments):
    return subprocess.check_output(['git', '-C', str(root), *arguments])


def inventory(root):
    commit = git(root, 'rev-parse', 'HEAD').decode().strip()
    paths = [p for p in git(root, 'ls-tree', '-r', '--name-only', '-z', commit,
                            '--', 'addons', 'scripts', 'deploy', 'LICENSE', 'COPYRIGHT').decode().split('\0') if p]
    history = git(root, 'log', '--reverse', '--format=COMMIT:%H', '--name-only', '--diff-filter=A',
                  commit, '--', 'addons', 'scripts', 'deploy', 'LICENSE', 'COPYRIGHT').decode().splitlines()
    earliest, current = {}, None
    for line in history:
        if line.startswith('COMMIT:'): current = line[7:]
        elif line: earliest.setdefault(line, current)
    addon_licenses = {}
    for path in paths:
        if path.startswith('addons/') and path.endswith('/__manifest__.py'):
            addon_licenses[path.split('/')[1]] = ast.literal_eval(git(root, 'show', f'{commit}:{path}').decode()).get('license')
    rows = []
    # Batch object reads; no source contents are included in the report.
    result = subprocess.run(['git', '-C', str(root), 'cat-file', '--batch'],
        input=''.join(f'{commit}:{p}\n' for p in paths).encode(), capture_output=True, check=True).stdout
    cursor = 0
    for path in paths:
        end = result.index(b'\n', cursor)
        header = result[cursor:end].decode().split(); size = int(header[2])
        blob = result[end + 1:end + 1 + size]; cursor = end + 2 + size
        addon = path.split('/')[1] if path.startswith('addons/') else None
        notice = bool(re.search(rb'(?:copyright.{0,80}odoo|odoo\s+s\.?a\.?|adapted\s+from)',
                                blob[:8192], re.IGNORECASE))
        rows.append({'path': path, 'bytes': size, 'sha256': hashlib.sha256(blob).hexdigest(),
            'first_seen_reachable_commit': earliest.get(path),
            'declared_addon_license': addon_licenses.get(addon),
            'upstream_notice_requires_review': notice,
            'ownership_and_provenance_clearance': 'not_verified',
            'note': 'Review original authors/contributions/copies; Git first appearance is not proof of ownership.'})
    return {'schema': 1, 'source_commit': commit, 'scope': 'Committed maintained addons/build/deploy source only',
        'file_count': len(rows), 'addon_declared_licenses': addon_licenses,
        'ownership_accepted': False, 'relicensing_authorized_by_this_report': False,
        'files': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = inventory(args.root)
    with args.output.open('x') as stream:
        json.dump(report, stream, indent=2); stream.write('\n')
    print(json.dumps({'source_commit': report['source_commit'], 'file_count': report['file_count'],
                      'ownership_accepted': False, 'output_written': True}))


if __name__ == '__main__':
    main()
