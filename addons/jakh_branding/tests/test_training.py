"""The Training page: a learning path for each designation, filters, and the lesson files."""
import tempfile
from pathlib import Path
from unittest.mock import patch

from lxml import html

from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..controllers import training_library
from ..controllers.training_lessons import AREAS, LESSONS, NOTES, OTHER_PATHS, PATHS, START


def install(root, number, *languages):
    folder = Path(root) / 'jakh-lessons' / f'lesson-{number:02d}'
    folder.mkdir(parents=True)
    for name in ('video.mp4', 'poster.jpg', 'en.vtt', *(f'{code}.vtt' for code in languages)):
        (folder / name).write_bytes(b'synthetic ' + name.encode())
    return folder


@tagged('post_install', '-at_install', 'jakh')
class TestTrainingLessons(TransactionCase):
    def test_every_lesson_is_on_a_path_and_every_path_is_whole(self):
        numbers = [row[0] for row in LESSONS]
        self.assertEqual(numbers, list(range(1, 69)))
        self.assertEqual({row[1] for row in LESSONS}, {row[0] for row in AREAS})
        paths = [*PATHS.values(), *(row[3] for row in OTHER_PATHS), START]
        for path in paths:
            self.assertEqual(len(path), len(set(path)))
        self.assertEqual({number for path in paths for number in path}, set(numbers))
        self.assertLessEqual(set(NOTES), set(numbers))

    def test_every_built_in_designation_has_a_learning_path(self):
        presets = self.env['jakh.access.preset'].search([]).filtered('is_builtin')
        self.assertTrue(presets)
        self.assertFalse(set(presets.mapped('code')) - set(PATHS))


@tagged('post_install', '-at_install', 'jakh')
class TestTrainingPage(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('ar_001')
        cls.user = new_test_user(cls.env, login='training.reader', groups='base.group_user')
        # Only Users & Access may apply a designation; the page needs the recorded one, not its rights.
        preset = cls.env['jakh.access.preset'].search([('code', '=', 'storekeeper')])
        cls.env.cr.execute('UPDATE res_users SET jakh_access_preset_id = %s WHERE id = %s', [preset.id, cls.user.id])
        cls.user.invalidate_recordset(['jakh_access_preset_id'])

    def setUp(self):
        super().setUp()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name
        self.startPatcher(patch.object(training_library, 'MEDIA_ROOT', Path(self.root)))

    def page(self, url, status=200, **headers):
        response = self.url_open(url, headers=headers)
        self.assertEqual(response.status_code, status)
        return html.fromstring(response.content) if status == 200 else response

    def cards(self, page, heading=None):
        scope = page if heading is None else page.xpath(f"//section[@aria-labelledby='{heading}']")[0]
        return [link.xpath('.//h3')[0].text_content() for link in scope.xpath(".//a[contains(@class, 'jakh-learning-course-card')]")]

    def test_the_page_opens_on_the_readers_own_learning_path(self):
        for number in (42, 1, 14, 7, 11):
            install(self.root, number)
        self.authenticate('training.reader', 'training.reader')
        page = self.page('/jakh/help/training')
        self.assertEqual(self.cards(page, 'training-start'), ['Your first day in the system', 'Site request to supplier payment'])
        self.assertEqual(self.cards(page, 'training-own'), ['Materials from the store to site', 'Quality checks and rejected goods'])
        self.assertIn('Storekeeper', page.get_element_by_id('training-own').text_content())
        # Nobody is locked out of a lesson: all five installed ones are listed.
        self.assertEqual(len(self.cards(page, 'training-lessons')), 5)

    def test_filters_work_together_and_unknown_values_are_ignored(self):
        for number in (14, 7, 11, 22):
            install(self.root, number)
        self.authenticate('training.reader', 'training.reader')
        self.assertEqual(self.cards(self.page('/jakh/help/training?path=hr_manager')), ['Hiring someone new'])
        self.assertEqual(self.cards(self.page('/jakh/help/training?area=supply')),
                         ['Quality checks and rejected goods', 'Materials from the store to site'])
        self.assertEqual(self.cards(self.page('/jakh/help/training?path=storekeeper&area=supply&q=broken')),
                         ['Quality checks and rejected goods'])
        self.assertEqual(self.cards(self.page('/jakh/help/training?q=المخزن')), ['Materials from the store to site'])
        self.assertEqual(self.cards(self.page('/jakh/help/training?q=nothing-like-this')), [])
        self.assertEqual(len(self.cards(self.page('/jakh/help/training?path=x&area=y'), 'training-lessons')), 4)

    def test_a_lesson_plays_with_the_subtitles_it_has(self):
        install(self.root, 14, 'ar', 'hi')
        install(self.root, 7)
        self.authenticate('training.reader', 'training.reader')
        page = self.page('/jakh/help/training/lesson/lesson-14?path=storekeeper', **{'Accept-Language': 'hi-IN,en;q=0.5'})
        self.assertEqual([track.get('srclang') for track in page.xpath('//track')], ['en', 'ar', 'hi'])
        self.assertEqual([track.get('srclang') for track in page.xpath('//track[@default]')], ['hi'])
        self.assertEqual([link.get('href') for link in page.xpath("//nav[contains(@class, 'jakh-learning-playlist')]//a")],
                         ['/jakh/help/training/lesson/lesson-14?path=storekeeper', '/jakh/help/training/lesson/lesson-07?path=storekeeper'])
        video = self.url_open(page.xpath('//source')[0].get('src'), headers={'Range': 'bytes=0-8'})
        self.assertEqual((video.status_code, video.content), (206, b'synthetic'))
        self.assertEqual(self.url_open('/jakh/help/training/media/lesson-14/ur.vtt').status_code, 404)
        for lesson, asset in (('lesson-14', '../lesson-07/video.mp4'), ('../lesson-07', 'video.mp4'), ('lesson-07', 'ar.vtt')):
            self.assertIsNone(training_library.media_path(lesson, asset))
        self.page('/jakh/help/training/lesson/lesson-22', status=404)

    def test_arabic_readers_get_arabic_titles_and_subtitles(self):
        install(self.root, 14, 'ar')
        self.user.sudo().lang = 'ar_001'
        self.authenticate('training.reader', 'training.reader')
        page = self.page('/jakh/help/training')
        self.assertEqual(page.xpath("//main[contains(@class, 'jakh-learning')]")[0].get('dir'), 'rtl')
        self.assertEqual(self.cards(page, 'training-own'), ['المواد من المخزن إلى الموقع'])
        page = self.page('/jakh/help/training/lesson/lesson-14')
        self.assertEqual([track.get('srclang') for track in page.xpath('//track[@default]')], ['ar'])

    def test_without_videos_the_page_says_so_and_saved_course_links_open_it(self):
        self.authenticate('training.reader', 'training.reader')
        page = self.page('/jakh/help/training/course/tender-course')
        self.assertIn('have not been added', page.text_content())

    def test_portal_people_have_no_training_page(self):
        new_test_user(self.env, login='training.portal', groups='base.group_portal')
        install(self.root, 14)
        self.authenticate('training.portal', 'training.portal')
        self.page('/jakh/help/training', status=404)
        self.assertEqual(self.url_open('/jakh/help/training/media/lesson-14/video.mp4').status_code, 404)
