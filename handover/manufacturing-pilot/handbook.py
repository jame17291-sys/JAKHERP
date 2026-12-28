"""Build the offline training guide from the bilingual workshop instructions."""
from html import escape
from pathlib import Path
import re
import sys


def markup(text):
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', escape(text))
    return re.sub(r'\b[A-Z]+-?\d+\b', r'<bdi>\g<0></bdi>', text)


def topics(source):
    """Keep paired headings, paragraphs and table rows together across languages."""
    sections = []
    for line in source.splitlines():
        if not line or line.startswith(('|---', '| Step |', '| English |')):
            continue
        if line.startswith('#'):
            title = line.lstrip('# ')
            if ' | ' in title:
                sections.append([title.split(' | '), [], []])
            elif re.match('[ء-ي]', title):
                if len(sections[-1][0]) != 1:
                    raise ValueError(title)
                sections[-1][0].append(title)
            else:
                sections.append([[title], [], []])
            continue
        titles, en, ar = sections[-1]
        if line.startswith('|'):
            cells = [cell.strip() for cell in line.strip('|').split('|')]
            if len(cells) == 3 and ' / ' in cells[0]:
                for i, body in enumerate((en, ar)):
                    body.append('<div class="sum">' + ''.join(
                        '<bdi>' + markup(cell.split(' / ')[i] if ' / ' in cell else cell) + '</bdi>'
                        for cell in cells) + '</div>')
            else:
                for cell, body in zip(cells[-2:], (en, ar), strict=True):
                    body.append('<p>' + markup(cell) + '</p>')
        else:
            body = ar if re.match(r'^(?:\d+\. )?[ء-ي]', line) else en
            body.append('<p>' + markup(re.sub(r'^\d+\. ', '', line)) + '</p>')
    for i, (titles, en, ar) in enumerate(sections):
        if len(titles) != 2 or len(en) != len(ar) or not en:
            raise ValueError(titles)
        yield '<details' + (' open' if i == 0 else '') + '>' + ''.join(
            ['<summary>'] + [f'<span lang="{lang}">{markup(title)}</span>'
                              for lang, title in zip(('en', 'ar'), titles)] + ['</summary>'] +
            [f'<div lang="{lang}">{"".join(body)}</div>' for lang, body in [('en', en), ('ar', ar)]]
        ) + '</details>'


PAGE = """<!doctype html>
<html lang="en" dir="ltr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>JAKH · Workshop | دليل الورشة</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:820px;padding:24px 16px;background:#f2f7f6;color:#143e40;font:17px/1.65 system-ui,sans-serif}
html[lang=en] [lang=ar],html[lang=ar] [lang=en],[hidden]{display:none}
header,.sum{display:flex;justify-content:space-between;align-items:center;gap:10px}
header{font-weight:750;letter-spacing:.06em;color:#00675e}h1{font-size:clamp(1.5rem,5vw,2.15rem);line-height:1.3;margin:22px 0 8px}
button,input,summary{font:inherit;border-radius:10px;padding:12px;cursor:pointer}
button{background:#06695f;color:white;border:0;padding:8px 18px;letter-spacing:normal}
input{background:white;border:1px solid #61938e;width:100%;cursor:text;margin:16px 0 4px}
:focus-visible{outline:3px solid #b45b13;outline-offset:3px}
details{background:white;border:1px solid #c8dedb;border-radius:12px;margin:10px 0;counter-reset:step}
summary{padding:17px;font-weight:650;color:#006158}details[open] summary{background:#dff2ef}
p,.sum{margin:0;padding:16px;border-top:1px solid #e5efed}p{display:block;padding-inline-start:55px;position:relative}
p:before{counter-increment:step;content:counter(step);position:absolute;inset-inline-start:14px;border-radius:50%;width:28px;line-height:28px;text-align:center;background:#e8f5f3;color:#03685e;font-size:14px;font-weight:bold}
.sum{display:grid;grid-template-columns:1fr 1.2fr .55fr;font-size:.9em;font-variant-numeric:tabular-nums}
.sum bdi:last-child{text-align:end}small{color:#365f60}html[lang=ar] body{line-height:1.85}
</style>
<header>JAKH <button id="switcher">العربية</button></header>
<main><h1><span lang="en">Workshop guide</span><span lang="ar">دليل الورشة</span></h1>
<div lang="en">Local training with sample data only</div><div lang="ar">للتدريب المحلي ببيانات تجريبية فقط</div>
<input type="search" id="query" dir="auto">
<small id="count" aria-live="polite"></small>
<section>TOPICS</section></main>
<script>
const root=document.documentElement, query=document.querySelector('#query'), toggle=document.querySelector('#switcher');
const cards=Array.from(document.querySelectorAll('details'));
const normalize=s=>s.normalize('NFKD').replace(/[\\p{M}ـ]/gu,'').replace(/[٠-٩]/g,x=>x.charCodeAt(0)-1632).toLowerCase();
function filter(){
 const words=normalize(query.value).trim().split(/\\s+/).filter(Boolean);
 let n=0;
 for(const card of cards){
  const text=normalize(card.textContent);
  card.hidden=!words.every(word=>text.includes(word));
  if(!card.hidden)n++;
  card.open=words.length ? !card.hidden : card===cards[0];
 }
 document.querySelector('#count').textContent=(root.lang==='ar'?'الموضوعات المعروضة ':'Topics shown ')+n+' / '+cards.length;
}
function language(ar){
 root.lang=ar?'ar':'en';root.dir=ar?'rtl':'ltr';toggle.textContent=ar?'English':'العربية';
 query.placeholder=ar?'ابحث عن دفعة أو تكلفة أو رقم صنف':'Search by lot, cost or part number';
 query.setAttribute('aria-label',query.placeholder);filter();
}
toggle.onclick=()=>language(root.lang==='en');query.oninput=filter;language(navigator.language.startsWith('ar'));
</script></html>"""


if __name__ == '__main__':
    source = Path(__file__).with_name('WORKSHOP.md').read_text(encoding='utf-8')
    Path(sys.argv[1]).write_text(PAGE.replace('TOPICS', ''.join(topics(source))), encoding='utf-8')
