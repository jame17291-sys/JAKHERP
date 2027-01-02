"""The manual: one page for each screen, from its source and the captured screens to what the application shows.

    python -B scripts/build_manual.py --inventory <folder>  stores the menus and screen names (scripts/documentation_screens.py)
    python -B scripts/build_manual.py --shots <folder>      converts the pictures and clips of scripts/capture_tasks.mjs
    python -B scripts/build_manual.py                       writes the manual again after a text change
    python -B scripts/build_manual.py --check               says whether it is up to date
    python -B scripts/build_manual.py --count               how many screens of each module have their page

A page is written once in docs/walkthrough/manual/<area>.json, in both languages. Names are never typed: {button:x},
{field:x}, {column:x}, {tab:x} and {menu:module.id} become what the screen really shows, and a step takes its name
from the captured screen. Every field and button of a screen needs an explanation: from the page, from notes.json or
from the help text of the field itself. The build fails when one is missing.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / 'docs/walkthrough/manual'
NOTES, LABELS, SCREENS = SOURCES / 'notes.json', SOURCES / 'labels.json', SOURCES / 'screens.json'
MENUS, LEFT_OUT = SOURCES / 'menus.json', SOURCES / 'left-out.json'
PARTS = (NOTES, LABELS, SCREENS, MENUS, LEFT_OUT)
DATA = ROOT / 'addons/jakh_core/data/documentation/manual'
# The screens that still wait for their page. addons/jakh_core/tests/test_manual.py reads it too, so it ships with the module.
MISSING = DATA / 'missing.json'
MEDIA = ROOT / 'addons/jakh_core/static/documentation/manual'
LANGUAGES = ('en', 'ar')
WIDTH, QUALITY = 2200, 62
# What everything may weigh: it ships in the repository and in every ERP image. See docs/DOCUMENTATION.md.
PICTURE_LIMIT, PICTURE_AVERAGE, CLIP_LIMIT, TOTAL_LIMIT = 260 * 1024, 90 * 1024, 900 * 1024, 110 * 1024 * 1024
ARABIC = re.compile('[\u0600-\u06ff]')
# Shown by the form itself around the document, not something a person fills in.
QUIET_TYPES = {'json', 'properties', 'properties_definition'}
QUIET_FIELDS = {'message_ids', 'message_follower_ids', 'activity_ids', 'sequence', 'avatar_128', 'image_128', 'activity_exception_decoration', 'json_popover',
                'product_tooltip', 'component_count', 'subassembly_count'}


def load(path, empty=None):
    return json.loads(path.read_text()) if path.is_file() else empty


def dump(value, indent=1):
    return json.dumps(value, ensure_ascii=False, indent=indent) + '\n'


def sources():
    return [dict(page, area=path.stem) for path in sorted(SOURCES.glob('*.json')) if path not in PARTS for page in load(path)]


def tasks():
    return {row['key']: row for row in load(ROOT / 'addons/jakh_core/data/documentation/tasks.json')}


def articles():
    rows = load(ROOT / 'addons/jakh_core/data/documentation/handbook.json')['articles'] + [
        row for module in ('jakh_manufacturing', 'jakh_steel') for row in load(ROOT / 'addons' / module / 'guide.json')]
    return {row['key'] for row in rows}


class Names:
    """What controls are called on the screens, and what they mean."""

    def __init__(self, page, menus, screens, notes):
        self.page, self.menus = page, menus
        self.screen = screens.get(menus[page['menu']]['action'], {})
        self.notes, self.unknown = notes, []
        self.rows = {kind: self.screen.get(kind, {'fields': [], 'buttons': []}) for kind in ('form', 'list')}

    def label(self, kind, name, side):
        if kind == 'menu':
            if name not in self.menus:
                raise SystemExit('%s: the menu %s does not exist any more' % (self.page['key'], name))
            return ' › '.join(self.menus[name]['path'][LANGUAGES[side]])
        parent, _dot, field = name.rpartition('.')
        for view in (('list', 'form') if kind == 'column' else ('form', 'list')):
            rows = self.rows[view]
            if kind == 'button':
                found = [row['label'] for row in rows['buttons'] if row['name'] == name]
            elif kind == 'tab':
                found = [row['tab'] for row in rows['fields'] if row['tab'][0] == name]
            else:
                found = [row['label'] for row in rows['fields'] if row['name'] == field and row['parent'] == parent]
            if found:
                return found[0][side]
        raise SystemExit('%s: there is no %s %s on this screen' % (self.page['key'], kind, name))

    def text(self, value, side):
        """One language of a text, with the real names in it."""
        return re.sub(r'\{(\w+):([\w. &/-]+)\}', lambda found: '**%s**' % self.label(*found.groups(), side), value[side])

    def known(self, row, kind):
        """The explanation of a field or button: this page, then the shared notes, then the field's own help."""
        name = '%s.%s' % (row['parent'], row['name']) if row.get('parent') else row['name']
        for found in (self.page.get(kind, {}).get(name), self.notes.get('%s.%s' % (row['model'], row['name'])),
                      row.get('help'), None if row.get('parent') else self.notes.get('*.' + row['name'])):
            if found and all(found) and ARABIC.search(found[1]):
                return found
        return None

    def note(self, row, kind):
        found = self.known(row, kind)
        if found:
            return found
        self.unknown.append('%s: %s.%s (%s)' % (self.page['key'], row['model'], row['name'], row['label'][0]))
        return ['', '']

    def tables(self, side):
        """The fields of the form (or the columns of a screen without a form) and the buttons."""
        view = self.rows['form'] if self.rows['form']['fields'] else self.rows['list']
        # A chart without a list or form shows no fields, only what one may group by: name those that are explained.
        chart_only = set(self.screen.get('views', ())) <= {'graph', 'pivot'}
        sections, buttons, lists = {}, [], {}
        explained = {(row['model'], row['name']) for row in view['fields'] if not row['parent']}
        for row in view['fields']:
            if row['type'] in QUIET_TYPES or row['name'] in QUIET_FIELDS or not row['label'][0] or row['name'] in self.page.get('skip', ()):
                continue
            if chart_only and not self.known(row, 'fields'):
                continue
            title = row['tab'] if row['tab'][0] else row['section']
            if row['parent']:
                title = next((up['label'] for up in view['fields'] if up['name'] == row['parent']), title)
            if row['parent'] and (not self.known(row, 'fields') or (row['model'], row['name']) in explained):
                # The columns of a list inside the form: the list itself is explained, its columns are named with it.
                # A list of records like this one, such as sub-tasks, repeats fields that are explained above.
                if row['parent'] in lists:
                    lists[row['parent']].setdefault('columns', []).append(row['label'][side])
                continue
            line = {'label': row['label'][side], 'note': self.text(self.note(row, 'fields'), side)}
            if not row['parent']:
                lists[row['name']] = line
            if row['required']:
                line['required'] = True
            if row['choices'] and len(row['choices']) < 15:
                line['choices'] = [choice[side] for choice in row['choices']]
            # Both languages get the same parts: the English heading decides which rows belong together.
            sections.setdefault(title[0], (title[side], []))[1].append(line)
        for row in [] if chart_only else self.rows['form']['buttons'] + self.rows['list']['buttons']:
            if row['label'][side] and row['label'][side] not in [line['label'] for line in buttons] and row['name'] not in self.page.get('skip', ()):
                buttons.append({'label': row['label'][side], 'note': self.text(self.note(row, 'buttons'), side)})
        return [{'title': title, 'rows': rows} for title, rows in sections.values()], buttons


def size(name):
    """Width and height of a stored picture, so that the page does not jump while it loads."""
    data = (MEDIA / name).read_bytes() if (MEDIA / name).is_file() else b''
    if data[12:16] == b'VP8 ':
        return [int.from_bytes(data[at:at + 2], 'little') & 0x3fff for at in (26, 28)]
    if data[12:16] == b'VP8L':
        bits = int.from_bytes(data[21:25], 'little')
        return [(bits & 0x3fff) + 1, (bits >> 14 & 0x3fff) + 1]
    if data[12:16] == b'VP8X':
        return [int.from_bytes(data[at:at + 3], 'little') + 1 for at in (24, 27)]
    return [0, 0]


def step_text(names, step, side, known, place):
    def name(found):
        mark = found.group(1) or step[0]
        label = known.get(mark, '')
        if label in ('', '-') and mark.startswith(('field:', 'column:')):
            label = names.label(*mark.split(':', 1), side)
        if not label or label == '-':
            raise SystemExit('%s: the control %s has no name on the screen' % (place, mark))
        return '**%s**' % label
    text = re.sub(r'\{(menu):([\w.]+)\}', lambda found: '**%s**' % names.label('menu', found.group(2), side), step[side + 1])
    return re.sub(r'\{([^}]*)\}', name, text)


def one_page(page, menus, screens, notes, labels, unknown):
    names, out = Names(page, menus, screens, notes), {}
    menu = menus[page['menu']]
    for side, lang in enumerate(LANGUAGES):
        def text(value):
            return names.text(value, side)
        number, shots = 0, []
        for at, shot in enumerate(page['shots'], 1):
            name, steps = '%s-%d' % (page['key'], at), []
            known = labels[lang].get(name)
            if known is None:
                raise SystemExit('No %s picture of %s: capture this page again' % (lang, name))
            for step in shot['steps']:
                number += 1
                steps.append({'number': number, 'text': step_text(names, step, side, known, '%s %s' % (name, lang))})
            picture = '%s-%s.webp' % (name, lang)
            shots.append({'title': text(shot['title']) if shot.get('title') else '', 'picture': picture, 'size': size(picture),
                          'alt': text(shot['title']).replace('**', '') if shot.get('title') else menu['path'][lang][-1], 'steps': steps,
                          **({'tip': text(shot['tip'])} if shot.get('tip') else {})})
        sections, buttons = names.tables(side)
        row = {'title': menu['path'][lang][-1], 'path': menu['path'][lang], 'purpose': text(page['purpose']), 'when': text(page['when']),
               'setup': [text(line) for line in page.get('setup', ())], 'shots': shots, 'fields': sections, 'buttons': buttons,
               'example': text(page['example']) if page.get('example') else '', 'after': text(page['after']) if page.get('after') else '',
               'mistakes': [{'title': text(line[0]), 'text': text(line[1])} for line in page['mistakes']],
               'terms': [{'term': text(line[0]), 'text': text(line[1])} for line in page.get('terms', ())]}
        if page.get('clip'):
            name = 'clip-%s-%s' % (page['key'], lang)
            captions = [step_text(names, [None, *line], side, labels[lang].get(name, {}), name) for line in page['clip']['captions']]
            row['clip'] = {'title': text(page['clip']['title']), 'video': name + '.webm', 'poster': name + '.webp', 'size': size(name + '.webp'), 'captions': captions}
        out[lang] = row
    unknown += names.unknown
    return dict(out, key=page['key'], menu=page['menu'], menus=[page['menu'], *page.get('also', ())], article=page['article'],
                tasks=page.get('tasks', []), related=page.get('related', []), who=menu['who'])


def compiled():
    menus = {row['menu']: row for row in load(MENUS, [])}
    screens, notes, labels = load(SCREENS, {}), load(NOTES, {}), load(LABELS, {lang: {} for lang in LANGUAGES})
    unknown, files, index, guides, topics, pages = [], {}, [], tasks(), articles(), sources()
    keys = {page['key'] for page in pages}
    if len(keys) != len(pages):
        raise SystemExit('Two pages have the same key: %s' % [key for key, count in Counter(page['key'] for page in pages).items() if count > 1])
    for page in pages:
        for menu in (page['menu'], *page.get('also', ())):
            if menu not in menus:
                raise SystemExit('%s: the menu %s does not exist any more' % (page['key'], menu))
        wrong = (set(page.get('tasks', ())) - set(guides)) | (set(page.get('related', ())) - keys) | ({page['article']} - topics)
        if wrong:
            raise SystemExit('%s: unknown guides, pages or articles: %s' % (page['key'], sorted(wrong)))
        row = one_page(page, menus, screens, notes, labels, unknown)
        files.setdefault(page['area'], {})[page['key']] = row
        index.append({'key': row['key'], 'file': page['area'], 'menus': row['menus'], 'article': row['article'], 'who': row['who'],
                      **{lang: {part: row[lang][part] for part in ('title', 'path', 'purpose')} for lang in LANGUAGES}})
    if unknown:
        raise SystemExit('%d fields or buttons without an explanation:\n%s' % (len(set(unknown)), '\n'.join(sorted(set(unknown)))))
    place = {menu: at for at, menu in enumerate(menus)}
    index.sort(key=lambda row: place[row['menus'][0]])
    out = {DATA / (area + '.json'): dump(rows, None) for area, rows in files.items()}
    out[DATA / 'index.json'] = dump(index)
    return out


def covered():
    return {menu for page in sources() for menu in (page['menu'], *page.get('also', ()))}


def missing():
    """The screens without a page, module by module. Each one is written, or left out with a written reason."""
    done, out = covered() | set(load(LEFT_OUT, {})), {}
    for row in load(MENUS, []):
        if row['menu'] not in done:
            out.setdefault(row['path']['en'][0], []).append(row['menu'])
    return out


def count():
    done, left, gaps = Counter(), Counter(), missing()
    reasons, have = load(LEFT_OUT, {}), covered()
    for row in load(MENUS, []):
        done[row['path']['en'][0]] += row['menu'] in have
        left[row['path']['en'][0]] += row['menu'] in reasons and row['menu'] not in have
    lines = ['%-32s %7s %7s %9s %8s' % ('Module', 'Screens', 'Done', 'Left out', 'To write')]
    for area in done:
        lines.append('%-32s %7d %7d %9d %8d' % (area, done[area] + left[area] + len(gaps.get(area, ())), done[area], left[area], len(gaps.get(area, ()))))
    lines.append('%-32s %7d %7d %9d %8d' % ('Total', len(load(MENUS, [])), sum(done.values()), sum(left.values()), sum(map(len, gaps.values()))))
    return '\n'.join(lines)


def wanted_media():
    return {'%s-%d-%s.webp' % (page['key'], at, lang) for page in sources() for at in range(1, len(page['shots']) + 1) for lang in LANGUAGES} | {
        'clip-%s-%s%s' % (page['key'], lang, end) for page in sources() if page.get('clip') for lang in LANGUAGES for end in ('.webm', '.webp')}


def media_problems():
    """Pictures that are missing, belong to no page, or weigh more than agreed."""
    have = {path.name: path.stat().st_size for path in MEDIA.glob('*')} if MEDIA.is_dir() else {}
    wanted = wanted_media()
    out = ['missing: ' + name for name in sorted(wanted - set(have))] + ['belongs to no page: ' + name for name in sorted(set(have) - wanted)]
    pictures = [weight for name, weight in have.items() if name.endswith('.webp')]
    out += ['too heavy: %s (%d kB)' % (name, weight // 1024) for name, weight in have.items() if weight > (CLIP_LIMIT if name.endswith('.webm') else PICTURE_LIMIT)]
    if pictures and sum(pictures) / len(pictures) > PICTURE_AVERAGE:
        out.append('the pictures weigh %d kB on average, more than %d' % (sum(pictures) / len(pictures) / 1024, PICTURE_AVERAGE // 1024))
    if sum(have.values()) > TOTAL_LIMIT:
        out.append('all pictures and clips together weigh %d MB' % (sum(have.values()) // 1024 ** 2))
    return out


def convert(folder):
    """Keeps what is stored for pages that were not captured this time."""
    import shutil
    from PIL import Image
    folder, labels = Path(folder), load(LABELS, {lang: {} for lang in LANGUAGES})
    MEDIA.mkdir(parents=True, exist_ok=True)
    keys = {page['key'] for page in sources()}
    for path in sorted(folder.glob('labels-*.json')):
        _labels, lang, key = path.stem.split('-', 2)
        if key not in keys:
            continue
        found = load(path)['labels']
        for name in [name for name in labels[lang] if re.fullmatch(re.escape(key) + r'-\d+|clip-' + re.escape(key), name)]:
            del labels[lang][name]
        labels[lang].update({'clip-' + key if shot == 'clip' else '%s-%s' % (key, shot): row for shot, row in found.items()})
    # A name of a page that is gone, or of a picture that it no longer has.
    wanted = {re.sub(r'-(en|ar)\.\w+$', '', name) for name in wanted_media()}
    labels = {lang: {name: rows[name] for name in sorted(rows) if name in wanted} for lang, rows in labels.items()}
    for name in sorted(wanted_media()):
        source = folder / (name[:-5] + ('.png' if name.endswith('.webp') else '.webm'))
        if not source.is_file() or ((MEDIA / name).is_file() and (MEDIA / name).stat().st_mtime > source.stat().st_mtime):
            continue
        if name.endswith('.webm'):
            shutil.copyfile(source, MEDIA / name)
            continue
        image = Image.open(source).convert('RGB')
        if image.width > WIDTH:
            image = image.resize((WIDTH, round(image.height * WIDTH / image.width)), Image.LANCZOS)
        image.save(MEDIA / name, quality=QUALITY, method=6)
    for path in MEDIA.glob('*'):
        if path.name not in wanted_media():
            path.unlink()
    LABELS.write_text(dump(labels))


def inventory(folder):
    """Stores the menus, and of the screens only what the pages use, so that the repository does not carry every view."""
    menus, screens = load(Path(folder) / 'menus.json'), load(Path(folder) / 'screens.json')
    MENUS.write_text(dump([{key: row[key] for key in ('menu', 'path', 'who', 'action', 'kind', 'model')} for row in menus]))
    actions = {row['action'] for row in menus if row['menu'] in covered()}
    SCREENS.write_text('{\n' + ',\n'.join('%s: %s' % (json.dumps(action), json.dumps(screens[action], ensure_ascii=False))
                                          for action in sorted(actions & set(screens))) + '\n}\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--inventory')
    parser.add_argument('--shots')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--count', action='store_true')
    options = parser.parse_args()
    if options.inventory:
        inventory(options.inventory)
    if options.shots:
        convert(options.shots)
    if options.count:
        print(count())
        return
    made = {**compiled(), MISSING: dump(missing())}
    old = [path for path in DATA.glob('*.json') if path not in made]
    if options.check:
        late = [str(path.relative_to(ROOT)) for path, text in made.items() if not path.is_file() or path.read_text() != text] + [str(path) for path in old]
        problems = media_problems()
        if late or problems:
            raise SystemExit('Run scripts/build_manual.py. Out of date: %s. Pictures: %s' % (late, problems))
        return
    DATA.mkdir(parents=True, exist_ok=True)
    for path in old:
        path.unlink()
    for path, text in made.items():
        path.write_text(text)
    for problem in media_problems():
        print(problem)
    print(count())


if __name__ == '__main__':
    main()
