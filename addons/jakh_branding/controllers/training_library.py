"""The JAKH ERP Training page: learning paths, search and filters, and the lesson files."""
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlencode

from .training_lessons import AREAS, LESSONS, NOTES, OTHER_PATHS, PATHS, START, SUBTITLES


BASE = '/jakh/help/training'
# Files live in the deployment's private data directory, outside the web asset tree.
MEDIA_ROOT = Path('/opt/jakh-training-media')
MEDIA_TYPES = {
    'video.mp4': 'video/mp4',
    'poster.jpg': 'image/jpeg',
    **{f'{code}.vtt': 'text/vtt; charset=utf-8' for code, _name in SUBTITLES},
}
REQUIRED = ('video.mp4', 'poster.jpg', 'en.vtt')
NUMBERS = {f'lesson-{row[0]:02d}': row[0] for row in LESSONS}
ROWS = {row[0]: row for row in LESSONS}
ARABIC_LETTERS = str.maketrans('أإآٱى', 'ااااي')


def _plain(text):
    normalized = unicodedata.normalize('NFKD', text.casefold()).translate(ARABIC_LETTERS)
    return ''.join(char for char in normalized if char != 'ـ' and not unicodedata.combining(char))


def media_path(lesson, asset):
    if lesson not in NUMBERS or asset not in MEDIA_TYPES:
        return None
    base = MEDIA_ROOT.resolve() / 'jakh-lessons'
    try:
        path = (base / lesson / asset).resolve(strict=True)
        if path.is_relative_to(base) and path.is_file() and path.stat().st_size:
            return path
    except (OSError, RuntimeError):
        pass
    return None


def _available():
    """The lessons whose files are installed, by number."""
    return {number for slug, number in NUMBERS.items() if all(media_path(slug, asset) for asset in REQUIRED)}


def learning_paths(designations, arabic):
    """{key: (name, lesson numbers)}: one path for each designation this system offers, then the others.

    ``designations`` are the (code, name) pairs of the access designations, so the names are the
    company's own and in the reader's language."""
    paths = {code: (name, PATHS[code]) for code, name in designations if code in PATHS}
    for key, en, ar, lessons in OTHER_PATHS:
        paths[key] = (ar if arabic else en, lessons)
    return paths


def _url(page='', **fields):
    query = urlencode([(key, value) for key, value in fields.items() if value])
    return BASE + page + ('?' + query if query else '')


def _card(number, arabic, path=''):
    _number, area, en, ar, duration, line_en, line_ar = ROWS[number]
    slug = f'lesson-{number:02d}'
    return {
        'id': slug, 'number': number, 'title': ar if arabic else en, 'duration': duration,
        'line': line_ar if arabic else line_en, 'area': area,
        'url': _url(f'/lesson/{slug}', path=path), 'poster': f'{BASE}/media/{slug}/poster.jpg',
    }


def _matches(number, terms):
    """Every word is in the lesson's titles, lines or area, in either language, or is its number."""
    _number, area, en, ar, _duration, line_en, line_ar = ROWS[number]
    area_names = next(row[1:] for row in AREAS if row[0] == area)
    text = _plain(' '.join((en, ar, line_en, line_ar, *area_names)))
    return all(term == str(number) or term in text for term in terms)


def minutes(numbers):
    seconds = 0
    for number in numbers:
        whole, rest = ROWS[number][4].split(':')
        seconds += int(whole) * 60 + int(rest)
    return max(1, round(seconds / 60)) if seconds else 0


def library(paths, own_path, arabic, path='', area='', query=''):
    """The Training page. Without a filter: the reader's own path, the starting lessons and every lesson."""
    installed = _available()
    path, area = path if path in paths else '', area if area in {row[0] for row in AREAS} else ''
    terms = re.findall(r'\w+', _plain(query))
    filtered = bool(path or area or terms)
    numbers = [number for number in (paths[path][1] if path else sorted(ROWS)) if number in installed]
    numbers = [number for number in numbers if (not area or ROWS[number][1] == area) and _matches(number, terms)]
    start = [number for number in START if number in installed]
    own = [number for number in paths[own_path][1] if number in installed] if own_path in paths else []
    return {
        'training_ar': arabic, 'filtered': filtered, 'path': path, 'area': area, 'query': query,
        'path_title': paths[path][0] if path else '',
        'paths': [{'key': key, 'name': name} for key, (name, _lessons) in paths.items()],
        'areas': [{'key': key, 'name': ar if arabic else en} for key, en, ar in AREAS],
        'start': [_card(number, arabic, 'start') for number in start], 'start_minutes': minutes(start),
        'own_path': own_path if own else '', 'own_title': paths[own_path][0] if own else '',
        'own': [_card(number, arabic, own_path) for number in own], 'own_minutes': minutes(own),
        'lessons': [_card(number, arabic, path) for number in numbers], 'lessons_minutes': minutes(numbers),
    }


def subtitles(lesson, arabic, accepted=()):
    """The subtitles this lesson has; the reader's own language is on when the lesson has it."""
    tracks = [{'code': code, 'name': name, 'src': f'{BASE}/media/{lesson}/{code}.vtt'}
              for code, name in SUBTITLES if media_path(lesson, f'{code}.vtt')]
    codes = {track['code'] for track in tracks}
    wanted = ['ar'] if arabic else []
    # Browsers name Tagalog "fil" or "tl".
    wanted += ['tl' if tag.lower().startswith('fil') else tag.lower().split('-')[0] for tag in accepted]
    chosen = next((code for code in wanted if code in codes), 'en')
    for track in tracks:
        track['default'] = track['code'] == chosen
    return tracks


def lesson_page(paths, arabic, slug, path='', accepted=()):
    """One lesson with the list it belongs to: the path the reader came from, else its area."""
    number, installed = NUMBERS.get(slug), _available()
    if number not in installed:
        return None
    area = next(row for row in AREAS if row[0] == ROWS[number][1])
    if path == 'start' and number in START:
        title, numbers, back = ('ابدأ هنا' if arabic else 'Start here'), START, _url()
    elif path in paths and number in paths[path][1]:
        title, numbers, back = *paths[path], _url(path=path)
    else:
        path, title, back = '', area[2 if arabic else 1], _url(area=area[0])
        numbers = [row[0] for row in LESSONS if row[1] == area[0]]
    numbers = [item for item in numbers if item in installed]
    position = numbers.index(number)
    cards = [_card(item, arabic, path) for item in numbers]
    note = NOTES.get(number)
    return {
        'training_ar': arabic, 'lesson': cards[position], 'lessons': cards, 'list_title': title, 'list_url': back,
        'position': position + 1, 'media': f'{BASE}/media/{slug}',
        'note': note[1 if arabic else 0] if note else '',
        'previous_lesson': cards[position - 1] if position else None,
        'next_lesson': cards[position + 1] if position + 1 < len(cards) else None,
        'subtitles': subtitles(slug, arabic, accepted),
        'good_for': [{'name': name, 'url': _url(path=key)} for key, (name, lessons) in paths.items() if number in lessons],
    }
