"""Separate committed ERP inputs without changing licences or claiming ownership.

Internal security evaluation only. Source bytes come from an exact Git commit,
never an untracked file, dump, local configuration or mutable working tree.
"""
import ast
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tokenize

LANES = ('backend_candidate', 'upstream_adapted', 'browser_assets',
         'customer_configuration', 'acceptance_only', 'licence_notices')
NOTICE = re.compile(r'copyright.{0,80}odoo|odoo\s+s\.?a\.?|adapted\s+(?:from|to)', re.I)


def command(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def classify(path, content):
    name = PurePosixPath(path)
    if path in ('LICENSE', 'COPYRIGHT'):
        return 'licence_notices'
    if len(name.parts) < 3 or name.parts[0] != 'addons' or not name.parts[1].startswith('jakh_'):
        raise ValueError('distribution_scope_refused')
    if 'tests' in name.parts:
        return 'acceptance_only'
    if 'static' in name.parts:
        return 'browser_assets'
    if name.suffix == '.py' and name.name != '__manifest__.py':
        comments = [t.string for t in tokenize.generate_tokens(io.StringIO(content.decode()).readline)
                    if t.type == tokenize.COMMENT]
        return 'upstream_adapted' if NOTICE.search('\n'.join(comments)) else 'backend_candidate'
    return 'customer_configuration'


def inspect(root, commit='HEAD'):
    root = Path(root)
    revision = command(root, 'rev-parse', '--verify', commit+'^{commit}').decode().strip()
    listing = command(root, 'ls-tree', '-rz', revision, '--', 'addons', 'LICENSE', 'COPYRIGHT')
    entries = []
    for record in listing.split(b'\0'):
        if not record:
            continue
        meta, raw_path = record.split(b'\t', 1)
        mode, kind, object_id = meta.decode().split()
        path = raw_path.decode()
        if kind != 'blob' or mode not in ('100644', '100755'):
            raise ValueError('non_regular_source_refused')
        if path.startswith('addons/') and not path.split('/')[1].startswith('jakh_'):
            continue
        entries.append((path, object_id))
    raw = subprocess.run(['git', '-C', str(root), 'cat-file', '--batch'],
        input=''.join(oid+'\n' for _, oid in entries).encode(), capture_output=True, check=True).stdout
    files, contents, cursor, licences = [], {}, 0, {}
    for path, oid in entries:
        end = raw.index(b'\n', cursor)
        header = raw[cursor:end].decode().split()
        if len(header) != 3 or header[0] != oid or header[1] != 'blob':
            raise ValueError('source_object_mismatch')
        size = int(header[2]); content = raw[end+1:end+1+size]; cursor = end+2+size
        lane = classify(path, content)
        contents[path] = content
        files.append({'path':path, 'bytes':size, 'sha256':hashlib.sha256(content).hexdigest(),
                      'lane':lane, 'ownership_verified':False})
        if path.endswith('/__manifest__.py'):
            spec = ast.literal_eval(content.decode())
            licences[path.split('/')[1]] = {'declared':spec.get('license'), 'depends':spec.get('depends', [])}
    report = {'schema':1, 'purpose':'internal-real-erp-security-evaluation', 'source_commit':revision,
        'customer_distribution_approved':False, 'licences_changed':False,
        'backend_candidate_is_ownership_clearance':False,
        'lanes':{lane:sum(f['lane']==lane for f in files) for lane in LANES},
        'modules':licences, 'files':files,
        'requirements':['Preserve upstream/adapted notices and matching source obligations.',
            'Review original files before changing their current LGPL declarations.',
            'Review combined-work modification/relinking and installation requirements.',
            'Browser/configuration material is not protected backend source.',
            'No customer export until distribution rights and runtime acceptance are established.']}
    return report, contents


def module_name(path):
    parts = PurePosixPath(path).parts
    if parts[0] != 'addons' or not path.endswith('.py') or parts[-1] == '__manifest__.py':
        raise ValueError('not_a_backend_module')
    bits = list(parts[1:]); package = bits[-1] == '__init__.py'
    if package:
        bits.pop()
    else:
        bits[-1] = bits[-1][:-3]
    if not all(re.fullmatch(r'[a-zA-Z_]\w*', part) for part in bits):
        raise ValueError('invalid_module_name')
    return '.'.join(bits), package
