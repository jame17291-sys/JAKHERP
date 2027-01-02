"""The step-by-step guides: from their sources and the captured screens to what the application and the pages show.

    scripts/capture_tasks.mjs carries out every guide on a private copy in both languages. It writes numbered PNG
    pictures and the names of the controls exactly as the screens show them. Then
    python -B scripts/build_walkthrough.py --guides <folder>    converts the pictures and writes the guides
    python -B scripts/build_walkthrough.py --check              says whether the guides are up to date

A guide is written once in docs/walkthrough/tasks/<area>.json. In a step, {} stands for the control that the step
points at and {field:name} for another one: a guide can never show a name that the screen does not have.
"""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / 'docs/walkthrough/tasks'
LABELS = ROOT / 'docs/walkthrough/task-labels.json'
PICTURES = ROOT / 'addons/jakh_core/static/documentation/guides'
DATA = ROOT / 'addons/jakh_core/data/documentation/tasks.json'
WIDTH = 1800
LANGUAGES = ('en', 'ar')
AREAS = (
    ('everyone', 'For everyone', 'للجميع'), ('sales', 'Sales and tenders', 'المبيعات والمناقصات'),
    ('projects', 'Projects and contracts', 'المشاريع والعقود'), ('purchasing', 'Purchasing and subcontractors', 'المشتريات ومقاولو الباطن'),
    ('stores', 'Stores', 'المخازن'), ('site', 'Site, quality and safety', 'الموقع والجودة والسلامة'),
    ('workshop', 'Workshop', 'الورشة'), ('plant', 'Machines and equipment', 'المعدات والآليات'),
    ('finance', 'Finance', 'المالية'), ('hr', 'People and payroll', 'الموظفون والرواتب'),
    ('setup', 'Set-up and administration', 'الإعداد والإدارة'),
)
WORDS = {
    'en': {'when': 'When', 'who': 'For', 'menu': 'Menu', 'after': 'What happens next', 'help': 'If something is different', 'and': ', ',
           'everyone': 'everyone', 'back': 'All chapters', 'index': 'Step-by-step guides'},
    'ar': {'when': 'متى', 'who': 'لمن', 'menu': 'القائمة', 'after': 'ماذا يحدث بعد ذلك', 'help': 'إذا اختلف شيء', 'and': '، ',
           'everyone': 'الجميع', 'back': 'كل الفصول', 'index': 'أدلة خطوة بخطوة'},
}


def sources():
    return [task for area, _en, _ar in AREAS for task in json.loads((SOURCES / (area + '.json')).read_text())]


def read_labels(folder):
    """The names of controls and the menu paths, as the capture found them on the screens."""
    found = {lang: {'menus': {}, 'labels': {}} for lang in LANGUAGES}
    for path in sorted(Path(folder).glob('labels-*.json')):
        _labels, lang, key = path.stem.split('-', 2)
        data = json.loads(path.read_text())
        found[lang]['menus'][key] = data['menu']
        found[lang]['labels'].update({'%s-%s' % (key, shot): names for shot, names in data['labels'].items()})
    return found


def step_text(text, mark, labels, place):
    def name(found):
        label = labels.get(found.group(1) or mark, '')
        if not label or label == '-':
            raise SystemExit('%s: the control %s has no name on the screen' % (place, found.group(1) or mark))
        return '**%s**' % label
    return re.sub(r'\{([^}]*)\}', name, text)


def compiled(labels):
    """What the application reads: every text in both languages, with the real names of menus and controls."""
    out = []
    for task in sources():
        row = {key: task[key] for key in ('key', 'area', 'topic', 'roles', 'menu')}
        for side, lang in enumerate(LANGUAGES):
            number, shots = 0, []
            for at, shot in enumerate(task['shots'], 1):
                name = '%s-%d' % (task['key'], at)
                known, steps = labels[lang]['labels'].get(name), []
                if known is None:
                    raise SystemExit('No %s picture of %s: capture this guide again' % (lang, name))
                for step in shot['steps']:
                    number += 1
                    steps.append({'number': number, 'text': step_text(step[side + 1], step[0], known, '%s %s' % (name, lang))})
                shots.append({'picture': '%s-%s.webp' % (name, lang), 'steps': steps})
            row[lang] = {'title': task['title'][side], 'when': task['when'][side], 'path': labels[lang]['menus'][task['key']], 'shots': shots,
                         'result': task['result'][side], 'help': [{'title': line[2 * side], 'text': line[2 * side + 1]} for line in task['help']]}
        out.append(row)
    return out


def convert(folder):
    from PIL import Image
    PICTURES.mkdir(parents=True, exist_ok=True)
    pictures = set()
    for task in sources():
        for at in range(1, len(task['shots']) + 1):
            for lang in LANGUAGES:
                name = '%s-%d-%s' % (task['key'], at, lang)
                pictures.add(name + '.webp')
                shot = Path(folder) / (name + '.png')
                if not shot.is_file() and (PICTURES / (name + '.webp')).is_file():
                    continue
                image = Image.open(shot).convert('RGB')
                if image.width > WIDTH:
                    image = image.resize((WIDTH, image.height * WIDTH // image.width), Image.LANCZOS)
                image.save(PICTURES / (name + '.webp'), quality=70, method=6)
    for old in PICTURES.glob('*.webp'):
        if old.name not in pictures:
            old.unlink()
    # A folder with only some guides brings those up to date; the others keep the names they have.
    known, fresh = json.loads(LABELS.read_text()) if LABELS.is_file() else {}, read_labels(folder)
    tasks = {task['key']: len(task['shots']) for task in sources()}
    shots = {'%s-%d' % (key, at) for key, count in tasks.items() for at in range(1, count + 1)}
    for lang in LANGUAGES:
        old = known.get(lang, {'menus': {}, 'labels': {}})
        for part, wanted in (('menus', tasks), ('labels', shots)):
            fresh[lang][part] = {key: value for key, value in {**old[part], **fresh[lang][part]}.items() if key in wanted}
    LABELS.write_text(json.dumps(fresh, ensure_ascii=False, indent=1, sort_keys=True) + '\n')


def page_name(area):
    return 'tasks-%s.md' % area


def pages(roles, walk):
    """The data of the application, one page for each area and language, and the pictures they need."""
    tasks, out = compiled(json.loads(LABELS.read_text())), {}
    out[DATA] = json.dumps(tasks, ensure_ascii=False, indent=1) + '\n'
    for side, lang in enumerate(LANGUAGES):
        word = WORDS[lang]
        for area, *title in AREAS:
            rows = [task for task in tasks if task['area'] == area]
            body = ['# %s' % title[side], '', '[%s](README.md)' % word['back'], ''] + ['- [%s](#%s)' % (task[lang]['title'], task['key']) for task in rows] + ['']
            for task in rows:
                text = task[lang]
                who = word['and'].join(word['everyone'] if code == 'everyone' else roles[code]['name'][lang] for code in task['roles'])
                body += ['<a id="%s"></a>' % task['key'], '## %s' % text['title'], '', '%s: %s  ' % (word['when'], text['when']),
                         '%s: %s  ' % (word['who'], who), '%s: **%s**' % (word['menu'], ' > '.join(text['path'])), '']
                for shot in text['shots']:
                    body += ['%d. %s' % (step['number'], step['text']) for step in shot['steps']] + ['']
                    body += ['<img src="../../../addons/jakh_core/static/documentation/guides/%s" alt="%s" width="900">' % (
                        shot['picture'], text['title'].replace('"', "'")), '']
                body += ['**%s.** %s' % (word['after'], text['result']), '']
                if text['help']:
                    body += ['### %s' % word['help'], ''] + ['- **%s.** %s' % (line['title'], line['text']) for line in text['help']] + ['']
            text = '\n'.join(body)
            out[walk / lang / page_name(area)] = '<div dir="rtl">\n\n' + text + '\n</div>\n' if lang == 'ar' else text
    return out


def missing():
    return ['%s-%d-%s' % (task['key'], at, lang) for task in sources() for at in range(1, len(task['shots']) + 1) for lang in LANGUAGES
            if not (PICTURES / ('%s-%d-%s.webp' % (task['key'], at, lang))).is_file()]
