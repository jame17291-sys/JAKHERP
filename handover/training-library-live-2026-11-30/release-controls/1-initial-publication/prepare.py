"""Stage the exact Chrome-checked JAKH training assets for the hosted release."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent
REVIEW = ROOT.parent / 'full-library-review'
WORKTREE = Path.home() / 'Documents/Codex/JAKH-ERP/wt-local-demo'
ADDON = Path('addons/jakh_branding')
TRACKS = {'video.mp4': 'video', 'ar.vtt': 'arabic', 'en.vtt': 'english'}


def digest(path):
    checksum = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(2**20), b''):
            checksum.update(block)
    return checksum.hexdigest()


def main():
    library = json.loads((REVIEW / 'inventory.json').read_text())
    published = {entry['id']: entry['sha256'] for entry in json.loads((REVIEW / 'published.json').read_text())}
    index = json.loads((REVIEW / 'delivered-index.json').read_text())
    assert (index['lessons'], index['durationSeconds'], len(library)) == (871, 43330, 1050)
    dashboard = library[-1]['id']
    assert dashboard == 'dashboards-course-lessons-01-22'
    manifest = []
    total_bytes = 0
    for row in library:
        slug = row['id']
        assert re.fullmatch(r'[a-z0-9][a-z0-9.-]*', slug)
        assets = Path(row['served'])
        assert assets.name == slug
        for file in ('video.mp4', 'ar.vtt', 'en.vtt', 'poster.jpg'):
            path = assets / file
            recorded = published.get(slug, {}).get(TRACKS.get(file))
            checksum = digest(path)
            assert not recorded or recorded == checksum, (slug, file)
            size = path.stat().st_size
            assert size > 0 and not path.is_symlink()
            manifest.append({'path': f'{slug}/{file}', 'bytes': size, 'sha256': checksum})
            total_bytes += size
    release = {'runtimeSeconds': index['durationSeconds'], 'uniqueLessons': index['lessons'],
               'videos': len(library), 'dashboard': dashboard, 'mediaBytes': total_bytes, 'files': manifest}
    (ROOT / 'media-manifest.json').write_text(json.dumps(release, separators=(',', ':')) + '\n')
    module = WORKTREE / ADDON / 'controllers/training.py'
    source = module.read_text()
    compile(source, module.name, 'exec')
    (ROOT / module.name).write_text(source)
    authored = ['controllers/branding.py', 'views/branding_templates.xml', 'static/src/branding.scss']
    patch = subprocess.check_output(['git', '-C', str(WORKTREE), 'diff', '--', *(str(ADDON / f) for f in authored)])
    assert patch.count(b'diff --git ') == 3 and b'/jakh/help/training' in patch
    (ROOT / 'erp-training.patch').write_bytes(patch)
    print(f"{release['uniqueLessons']} lessons, {release['videos']} videos, {len(manifest)} files, {total_bytes/2**30:.2f} GiB")


if __name__ == '__main__':
    main()
