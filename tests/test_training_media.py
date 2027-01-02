"""The tool that puts the Training page's lessons on the demo's media disk."""
import hashlib
import io
import json
import re
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
import training_media as media  # noqa: E402


def package(path, files, kind=tarfile.REGTYPE):
    with tarfile.open(path, 'w') as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.type = kind
            info.size = len(data) if kind == tarfile.REGTYPE else 0
            info.linkname = 'elsewhere' if kind != tarfile.REGTYPE else ''
            tar.addfile(info, io.BytesIO(data))
    return path


def listed(files):
    return {name: [len(data), hashlib.sha256(data).hexdigest()] for name, data in files.items()}


class TestTrainingMedia(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / 'disk'
        self.root.mkdir()
        self.tar = Path(folder.name) / 'p.tar'
        self.files = {'lesson-01/video.mp4': b'v' * 50, 'lesson-01/poster.jpg': b'p', 'lesson-01/en.vtt': b'WEBVTT'}
        old = self.root / 'jakh-training/course/en'
        old.mkdir(parents=True)
        (old / 'video.mp4').write_bytes(b'old')
        copy = self.root / '.checked-training-media/library-visibility'
        copy.mkdir(parents=True)
        (copy / 'a.mp4').write_bytes(b'older')

    def put(self, files=None):
        return media.install(self.root, listed(self.files), package(self.tar, files or self.files))

    def leftovers(self):
        return [p.name for p in self.root.iterdir() if p.name.startswith('.jakh-lessons')]

    def test_install_then_again_then_only_subtitles(self):
        self.assertIn('3 files', self.put())
        self.assertEqual(media.problems(self.root / media.NEW, listed(self.files)), [])
        self.assertIn('Already there', self.put())
        video = (self.root / media.NEW / 'lesson-01/video.mp4').stat().st_ino
        self.files |= {'lesson-01/en.vtt': b'WEBVTT 2', 'lesson-01/hi.vtt': b'WEBVTT hi'}
        self.put({k: v for k, v in self.files.items() if k.endswith('.vtt')})
        self.assertEqual(media.problems(self.root / media.NEW, listed(self.files)), [])
        self.assertEqual((self.root / media.NEW / 'lesson-01/video.mp4').stat().st_ino, video)
        self.assertEqual(self.leftovers(), [])
        self.assertTrue((self.root / 'jakh-training/course/en/video.mp4').is_file(), 'the old library is not touched')

    def test_a_bad_package_changes_nothing(self):
        self.put()
        was = listed(self.files)
        self.files['lesson-01/en.vtt'] = b'WEBVTT 2'
        bad = [({'lesson-01/en.vtt': b'WEBVTT 3'}, tarfile.REGTYPE), ({'../x': b'x'}, tarfile.REGTYPE),
               ({'lesson-01/en.vtt': b''}, tarfile.SYMTYPE), ({'lesson-02/en.vtt': b'x'}, tarfile.REGTYPE)]
        for files, kind in bad:
            with self.subTest(files=files), self.assertRaises(media.Stop):
                media.install(self.root, listed(self.files), package(self.tar, files, kind))
            self.assertEqual(media.problems(self.root / media.NEW, was), [])
            self.assertEqual(self.leftovers(), [])

    def test_old_library_goes_only_by_its_code_and_after_the_page_is_live(self):
        files = listed(self.files)
        rows, code = media.old_list(self.root)
        self.assertEqual(rows, [('jakh-training', 1, 3), ('.checked-training-media', 1, 5)])
        for reason, setup, live in (('not complete', lambda: None, True), ('release it first', self.put, False)):
            setup()
            with self.assertRaisesRegex(media.Stop, reason):
                media.remove_old(self.root, files, code, live=lambda live=live: live)
        with self.assertRaisesRegex(media.Stop, 'changed'):
            media.remove_old(self.root, files, '0' * 12, live=lambda: True)
        self.assertTrue((self.root / 'jakh-training/course/en/video.mp4').is_file())
        media.remove_old(self.root, files, code, live=lambda: True)
        self.assertEqual([p.name for p in self.root.iterdir()], [media.NEW])

    def test_the_list_matches_the_page(self):
        data = json.loads((ROOT / 'deploy/release/training-media.json').read_text())
        files = media.load_list(ROOT / 'deploy/release/training-media.json')
        source = (ROOT / 'addons/jakh_branding/controllers/training_lessons.py').read_text()
        on_page = re.findall(r"^    \((\d+), '", source.split('\nLESSONS = (')[1].split('\n)')[0], re.M)
        self.assertEqual({name[:9] for name in files}, {f'lesson-{int(n):02d}' for n in on_page})
        self.assertEqual(len(on_page), 68)
        for n in on_page:
            for name in ('video.mp4', 'poster.jpg', 'en.vtt', 'ar.vtt'):
                self.assertIn(f'lesson-{int(n):02d}/{name}', files)
        self.assertTrue(all(re.fullmatch('[0-9a-f]{64}', digest) for digest in data['packages']))


if __name__ == '__main__':
    unittest.main()
