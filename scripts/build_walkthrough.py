"""Turns the captured screens into the pictures of the documentation library and into the walkthrough pages.

    scripts/capture_walkthrough.mjs writes PNG files to a private folder, then
    python -B scripts/build_walkthrough.py --shots <folder>     converts the pictures and writes the pages
    python -B scripts/build_walkthrough.py --guides <folder>    the same for the step-by-step guides (scripts/build_tasks.py)
    python -B scripts/build_walkthrough.py                      writes the pages again after a text change
    python -B scripts/build_walkthrough.py --check              says whether the pages are up to date

One source for each fact: the steps come from the handbook and the workshop guide that the application shows, the
pictures and their captions from docs/walkthrough/screens.json. The role habits come from
addons/jakh_core/data/documentation/roles.json. In docs/walkthrough/en and /ar only the demonstration guide is written by hand.
"""
import argparse
import json
from pathlib import Path

import build_tasks

ROOT = Path(__file__).resolve().parents[1]
WALK = ROOT / 'docs/walkthrough'
PICTURES = ROOT / 'addons/jakh_core/static/documentation'
INDEX = ROOT / 'addons/jakh_core/static/documentation/pictures.json'
WIDTH = 1600
CHAPTERS = (
    ('start', 'Getting started and daily work', 'البداية والعمل اليومي', ('workspace', 'reference', 'approvals', 'communication')),
    ('sales', 'Sales, tenders and estimates', 'المبيعات والمناقصات والتقديرات', ('crm', 'estimate', 'pdf-estimate-evidence', 'sales', 'products')),
    ('projects', 'Projects, budgets and schedules', 'المشاريع والميزانيات والجداول الزمنية', (
        'projects', 'project-overview', 'schedule', 'forecast', 'mobilisation', 'wip-adjustments')),
    ('contracts', 'Contracts, changes and letters', 'العقود والتغييرات والمراسلات', ('contract', 'changes', 'portal', 'correspondence')),
    ('purchasing', 'Purchasing, stores and receiving quality', 'المشتريات والمخازن وجودة الاستلام', (
        'procurement', 'stores', 'receiving-quality', 'project-stock', 'landed', 'subcontracts', 'material-traceability')),
    ('workshop', 'Fabrication and the workshop', 'التصنيع والورشة', (
        'manufacturing', 'workshop-methods', 'fabrication', 'planning-board', 'material-plan', 'fabrication-capacity', 'workshop-screen',
        'workshop-cutting', 'workshop-tools', 'workshop-curing', 'workshop-quality', 'fabrication-lots', 'fabrication-losses', 'fabrication-cost')),
    ('site', 'Site, quality, plant and equipment', 'الموقع والجودة والمعدات', (
        'quality', 'plant', 'plant-charges', 'custody', 'hire', 'maintenance')),
    ('people', 'People, payroll and time', 'الأفراد والرواتب والوقت', ('people', 'people-care', 'payroll', 'labour', 'expenses', 'training')),
    ('finance', 'Finance and reports', 'المالية والتقارير', ('accounting', 'assets', 'cash', 'reports')),
    ('setup', 'Set-up, access and connections', 'الإعداد والصلاحيات والربط', (
        'implementation', 'access', 'settings', 'health-check', 'studio', 'integrations', 'ai')),
)
WORDS = {
    'en': {'purpose': 'What it is for', 'steps': 'Steps', 'screens': 'Screens', 'checks': 'Check this', 'terms': 'Words used', 'back': 'All chapters',
           'index': 'JAKH ERP walkthrough', 'signed': 'Shown for', 'menu': 'Menu', 'screen': 'What you see', 'roles': 'Short guide for each role',
           'roles_intro': 'The few habits that matter for each role, and the screens where the work happens.',
           'intro': 'Every app, with the steps and the screens. The company, people and numbers in the pictures are invented examples.',
           'more': 'The same articles are inside the application: open **Documentation** in the side menu.',
           'extra': 'Start here'},
    'ar': {'purpose': 'الغرض', 'steps': 'الخطوات', 'screens': 'الشاشات', 'checks': 'تحقق من هذا', 'terms': 'المصطلحات', 'back': 'كل الفصول',
           'index': 'شرح نظام JAKH ERP', 'signed': 'كما تظهر لوظيفة', 'menu': 'القائمة', 'screen': 'ما تراه', 'roles': 'دليل قصير لكل وظيفة',
           'roles_intro': 'العادات القليلة المهمة لكل وظيفة، والشاشات التي يجري فيها العمل.',
           'intro': 'كل تطبيق مع خطواته وشاشاته. الشركة والأشخاص والأرقام في الصور أمثلة مختلقة.',
           'more': 'المقالات نفسها داخل التطبيق: افتح **الوثائق** من القائمة الجانبية.', 'extra': 'ابدأ من هنا'},
}
def load(path):
    return json.loads((ROOT / path).read_text())


def articles():
    rows = load('addons/jakh_core/data/documentation/handbook.json')['articles'] + load('addons/jakh_manufacturing/guide.json')
    return {row['key']: row for row in rows}


def index(screens):
    """What the application reads: the pictures of each article, in order."""
    found = {}
    for row in screens:
        found.setdefault(row['article'], []).append({'name': row['name'], 'caption': row['caption'], 'phone': bool(row.get('phone'))})
    return found


def role_of(row):
    return 'administrator' if row['person'] == 'admin' else row['person'].partition('.')[2]


def caption(row, lang, roles):
    word = WORDS[lang]
    return '*%s*<br>%s: **%s**. %s: %s.' % (row['caption'][lang], word['menu'], row['menu'][lang], word['signed'], roles[role_of(row)]['name'][lang])


def role_guide(screens, roles, lang):
    """One short section for each designation: the habits that matter, then its screens with a link to the steps."""
    word, titles = WORDS[lang], articles()
    chapter = {key: '%02d-%s.md' % (number, name) for number, (name, _en, _ar, keys) in enumerate(CHAPTERS, 1) for key in keys}
    body = ['# %s' % word['roles'], '', word['roles_intro'], '', '[%s](README.md)' % word['back'], '']
    body += ['- [%s](#%s)' % (role['name'][lang], code) for code, role in roles.items()] + ['']
    for code, role in roles.items():
        body += ['<a id="%s"></a>' % code, '## %s' % role['name'][lang], ''] + ['%d. %s' % row for row in enumerate(role[lang], 1)] + [
            '', '| %s | %s | %s |' % (word['screen'], word['menu'], word['steps']), '|---|---|---|']
        seen = set()
        for row in screens:
            if role_of(row) == code and row['menu'][lang] not in seen:
                seen.add(row['menu'][lang])
                body += ['| %s | %s | [%s](%s#%s) |' % (row['caption'][lang], row['menu'][lang], titles[row['article']]['title'][lang],
                                                        chapter[row['article']], row['article'])]
        body += ['']
    return '\n'.join(body)


def pages(screens):
    known, shown, out = articles(), index(screens), {}
    placed = [key for _file, _en, _ar, keys in CHAPTERS for key in keys]
    if sorted(placed) != sorted(known):
        raise SystemExit('Every article belongs to exactly one chapter: %s' % sorted(set(placed) ^ set(known)))
    if set(shown) - set(known):
        raise SystemExit('Pictures of unknown articles: %s' % sorted(set(shown) - set(known)))
    people, roles = {row['name']: row for row in screens}, {row['code']: row for row in load('addons/jakh_core/data/documentation/roles.json')}
    for side, lang in enumerate(('en', 'ar')):
        word, open_tag, close_tag = WORDS[lang], ('<div dir="rtl">\n\n' if lang == 'ar' else ''), ('\n</div>\n' if lang == 'ar' else '')
        out[WALK / lang / 'guide-roles.md'] = open_tag + role_guide(screens, roles, lang) + close_tag
        guides = {path.name: path.read_text() for path in (WALK / lang).glob('guide-*.md')}
        guides['guide-roles.md'] = out[WALK / lang / 'guide-roles.md']
        listing = ['# %s' % word['index'], '', word['intro'], '', word['more'], '']
        if guides:
            listing += ['## %s' % word['extra'], ''] + [
                '- [%s](%s)' % (next(line[2:] for line in text.splitlines() if line.startswith('# ')), name) for name, text in sorted(guides.items())] + ['']
        listing += ['## %s' % build_tasks.WORDS[lang]['index'], ''] + [
            '- [%s](%s)' % (title[side], build_tasks.page_name(area)) for area, *title in build_tasks.AREAS] + ['']
        for number, (name, en, ar, keys) in enumerate(CHAPTERS, 1):
            title, filename = (en, ar)[side], '%02d-%s.md' % (number, name)
            listing += ['## %s. [%s](%s)' % (number, title, filename), '']
            listing += ['- [%s](%s#%s)' % (known[key]['title'][lang], filename, key) for key in keys] + ['']
            body = ['# %s' % title, '', '[%s](README.md)' % word['back'], '']
            for key in keys:
                row = known[key]
                body += ['<a id="%s"></a>' % key, '## %s' % row['title'][lang], '', '**%s.** %s' % (word['purpose'], row['purpose'][lang]), '',
                         '### %s' % word['steps'], '']
                body += ['%d. %s' % (at, step) for at, step in enumerate(row['steps'][lang], 1)] + ['']
                if shown.get(key):
                    body += ['### %s' % word['screens'], '']
                    for picture in shown[key]:
                        body += ['<img src="../../../addons/jakh_core/static/documentation/%s-%s.webp" alt="%s" width="%s">' % (
                            picture['name'], lang, picture['caption'][lang].replace('"', "'"), 280 if picture['phone'] else 900), '',
                            caption(people[picture['name']], lang, roles), '']
                body += ['### %s' % word['checks'], ''] + ['- %s' % text for text in row['checks'][lang]] + ['']
                body += ['### %s' % word['terms'], ''] + ['- %s' % text for text in row['terms'][lang]] + ['']
            out[WALK / lang / filename] = open_tag + '\n'.join(body) + close_tag
        out[WALK / lang / 'README.md'] = open_tag + '\n'.join(listing) + close_tag
    out.update(build_tasks.pages(roles, WALK))
    out[INDEX] = json.dumps(shown, ensure_ascii=False, indent=1, sort_keys=True) + '\n'
    return out


def convert(screens, shots):
    from PIL import Image
    PICTURES.mkdir(parents=True, exist_ok=True)
    wanted = set()
    for row in screens:
        for lang in ('en', 'ar'):
            source, name = Path(shots) / ('%s-%s.png' % (row['name'], lang)), '%s-%s.webp' % (row['name'], lang)
            wanted.add(name)
            if not source.is_file() and (PICTURES / name).is_file():
                continue  # taken with --only: the other pictures stay as they are
            image = Image.open(source).convert('RGB')
            if image.width > WIDTH:
                image = image.resize((WIDTH, image.height * WIDTH // image.width), Image.LANCZOS)
            image.save(PICTURES / name, quality=72, method=6)
    for old in PICTURES.glob('*.webp'):
        if old.name not in wanted:
            old.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--shots')
    parser.add_argument('--guides')
    parser.add_argument('--check', action='store_true')
    options = parser.parse_args()
    screens = load('docs/walkthrough/screens.json')
    if options.shots:
        convert(screens, options.shots)
    if options.guides:
        build_tasks.convert(options.guides)
    made = pages(screens)
    if options.check:
        late = [str(path.relative_to(ROOT)) for path, text in made.items() if not path.is_file() or path.read_text() != text]
        missing = [row['name'] for row in screens for lang in ('en', 'ar') if not (PICTURES / ('%s-%s.webp' % (row['name'], lang))).is_file()]
        missing += build_tasks.missing()
        if late or missing:
            raise SystemExit('Run scripts/build_walkthrough.py. Out of date: %s. Pictures missing: %s' % (late, sorted(set(missing))))
        return
    for path, text in made.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    print('%d files, %d pictures of screens' % (len(made), 2 * len(screens)))


if __name__ == '__main__':
    main()
