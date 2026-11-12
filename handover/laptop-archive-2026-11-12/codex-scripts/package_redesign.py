from pathlib import Path
import json,shutil,hashlib,zipfile,html
from PIL import Image,ImageOps
R=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg');O=R/'outputs/JAKH-walkthrough';D=R/'work/redesign-video-delivery';ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');H=ERP/'handover/readability-2026-11-03';H.mkdir(parents=True,exist_ok=True)
archive=R/'work/walkthrough-before-redesign'
if not archive.exists():shutil.copytree(O,archive)
for p in D.iterdir():
 if p.is_file():shutil.copy2(p,O/p.name)
proof=O/'Design-evidence';proof.mkdir(exist_ok=True)
shots=['02-dashboards-before','03-request-before','04-list-before','05-report-hub-before','06-dashboard-after','13-arabic-after','14-home-after','15-request-after','16-reports-after','17-mobile-arabic-after','18-mobile-english-after','19-list-after']
for name in shots:
 src=R/'work/design-review'/f'{name}.jpg'
 if src.exists():ImageOps.contain(Image.open(src),(1920,1080)).save(proof/(name+'.jpg'),quality=92)
Image.open(proof/'06-dashboard-after.jpg').save(O/'Redesigned-dashboard.jpg',quality=94)
# Small, fictional-data evidence accompanies the source handoff.
for n in ['02-dashboards-before','06-dashboard-after','13-arabic-after']:
 ImageOps.contain(Image.open(proof/(n+'.jpg')),(1440,810)).save(H/(n+'.jpg'),quality=90)
summary={'date':'2026-11-03','scope':'Local synthetic ERP readability redesign; no production deployment',
 'native':{'tests':849,'failures':0,'errors':0,'skips':0,'maintained_addons':13},
 'portable':{'tests':522,'failures':0,'errors':0,'actual_rtl_compiler':True,'new_styles_compiled_and_rtl_checked':True},
 'frontend':{'suites':14,'all_passed':True,'native_source_checks_enabled':True},
 'browser_checks':['All six construction dashboards','Project filter and no-match search','Native source-record drilldown','Advanced spreadsheet fallback','Report topic filter','English and Arabic RTL','Desktop and 390 CSS-pixel mobile layout','Project Manager role centre','Plant Manager: only permitted plant dashboard in construction navigation','Representative connected forms and lists'],
 'resolved':['Construction dashboard double navigation and crowded spreadsheet presentation','Form title hierarchy and excessive aside width','Report discovery by topic','Arabic dashboard typography','New assurance summary overdue filter: six overdue within sixteen open actions'],
 'preserved':['Current-user record rules and model/field access','Selected-company scope and currency','Existing costing/report datasets and native business actions','Existing ledger and accounting rows'],
 'limitations':['Representative visual review, not business UAT of every unique ERP form','Engineering regression is not customer acceptance or a guarantee of zero defects','Existing plant-utilisation demo has no equipment-linked approved machine hours; empty state is intentional','No production deployment, public media publishing, hosting acceptance or second-machine state restore'],
 'versions':{'jakh_core':'20.0.2.21.0','jakh_operations':'20.0.6.17.0','jakh_branding':'20.0.1.14.0'},
 'media':json.loads((D/'Video-production-receipt.json').read_text()),'videos':json.loads((D/'Video-validation.json').read_text())}
(O/'Test-results.json').write_text(json.dumps(summary,indent=2));(H/'verification.json').write_text(json.dumps(summary,indent=2))
integrity=json.loads((R/'work/design-integrity-after.json').read_text());integrity.update({'scope':'Exact pre/post offline update comparison of every project-control entry, accounting move and accounting line in the retained fictional preview. Preferences and derived asset caches can change.','private_database_backup_taken_before_update':True,'customer_data_reset':False,'production_changed':False})
(O/'Demo-integrity-check.json').write_text(json.dumps(integrity,indent=2))
(O/'Runtime-RTL-verification.json').write_text(json.dumps({'date':'2026-11-03','observed_body_direction':'rtl','sidebar_side':'right','arabic_font':'JAKH Arabic (bundled Tajawal)','external_font_service':False,'desktop_and_mobile_observed':True,'native_rtl_compilation_in_portable_suite':True,'screenshot':'Design-evidence/13-arabic-after.jpg','video_chapter':19},indent=2))
css='body{font:16px/1.6 system-ui,sans-serif;background:#f3f7f7;color:#25434b;margin:0}main{max-width:1280px;margin:auto;padding:40px 24px}h1{font-size:36px;line-height:1.2}h2{margin-top:42px}.lead{font-size:20px;color:#526d75}article{background:white;padding:24px;border:1px solid #dce6e5;border-radius:16px;margin:20px 0}.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px}figure{margin:0}img{display:block;width:100%;height:auto;border:1px solid #e0e8ea;border-radius:10px}figcaption{font-weight:600;margin:8px 0}a{color:#176c58}td,th{text-align:left;padding:12px;border-bottom:1px solid #dde8e5}table{width:100%;border-collapse:collapse}.pill{display:inline-block;background:#e6f2eb;padding:5px 12px;border-radius:20px;color:#286650;font-weight:600}@media(max-width:700px){.pair{grid-template-columns:1fr}h1{font-size:28px}}'
body='''<span class="pill">Updated local demo · 3 November 2026</span><h1>A clearer, friendlier JAKH workspace</h1><p class="lead">Six construction dashboards rebuilt around readable figures, useful comparisons and direct links to the records. Shared home, report, form, list and navigation layouts refreshed.</p><p><a href="http://127.0.0.1:10330/jakh/dashboards?dashboard_id=7">Open the local ERP</a> · <a href="JAKH-ERP-captioned-walkthrough.mp4">Captioned walkthrough</a> · <a href="JAKH-ERP-promotional-screen-tour.mp4">Promotional cut</a></p><article><h2>What changed</h2><p>The construction overview replaces the second navigation column and cramped pivot with one tab bar, company context, project filtering, readable KPI cards, comparisons and a searchable detail table. Figures come from existing permission-filtered report models. Every card and row opens its contributing native records.</p><p>Forms have prominent titles, clearer labels and a compact history panel. Home has a clear starting point. Reports can be narrowed by topic. English and Arabic use the same layout system, with a bundled Arabic font and full right-to-left flow.</p></article>'''
for title,before,after in [('Construction overview','02-dashboards-before','06-dashboard-after'),('Equipment request','03-request-before','15-request-after'),('Report catalogue','05-report-hub-before','16-reports-after'),('Equipment request list','04-list-before','19-list-after')]:
 body+=f'<h2>{title}</h2><div class="pair"><figure><figcaption>Before</figcaption><img src="Design-evidence/{before}.jpg" alt="{title} before"></figure><figure><figcaption>After</figcaption><img src="Design-evidence/{after}.jpg" alt="{title} after"></figure></div>'
body+='''<h2>Arabic and mobile</h2><img src="Design-evidence/13-arabic-after.jpg" alt="Arabic construction dashboard with right sidebar"><p>Phone layouts were checked at 390 CSS pixels in English and Arabic. Dashboard tabs and detail tables scroll where needed; figures remain readable.</p><article><h2>Verification</h2><table><tr><th>Check</th><th>Result</th></tr><tr><td>Native ERP regression</td><td>849 tests · 13 maintained addons · zero failures, errors or skips</td></tr><tr><td>Portable regression</td><td>522 tests passed, including actual RTL compilation of the new styles</td></tr><tr><td>Frontend</td><td>14 suites passed with native source checks enabled</td></tr><tr><td>Demo integrity</td><td>Every project-control and accounting row matched the pre-update hashes</td></tr><tr><td>Video delivery</td><td>Three 1080p/30 fps silent videos fully decoded; rendered chapter frames visually reviewed</td></tr></table></article><h2>Video replacements</h2><p>All screen footage was recaptured. The captioned walkthrough and clean master are 3:08, with 25 chapters. The promotional cut is 1:39 and uses fresh ERP screen stills. Captions explain the navigation. The fictional demonstration label remains visible.</p><h2>Review limits</h2><p>This is a representative visual and engineering review, not business acceptance of every unique form. Historical demo diaries do not link equipment, so plant utilisation correctly shows an explanatory empty state. No customer data was reset and no live deployment or public media publication took place. GitHub stores the implementation and verification handoff; local databases, credentials and media binaries require a separate private transfer.</p>'''
doc='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JAKH readability review</title><style>'+css+'</style><main>'+body+'</main></html>'
(O/'Design-review.html').write_text(doc);(O/'Test-report.html').write_text(doc)
with zipfile.ZipFile(O/'Promotional-source-screens.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted((R/'work/recording-redesign/promo').glob('*.jpg')):
  z.write(p,'screens/'+p.name)
 for name in ['Promotional-storyboard.json','Walkthrough-chapters.json','Video-production-receipt.json','Video-validation.json']:z.write(O/name,name)
# Replace the old Arabic evidence image as well.
shutil.copy2(proof/'13-arabic-after.jpg',O/'Arabic-RTL-verified.jpg')
# Record exact current source hashes without local secrets or runtime paths.
paths=[*ERP.glob('addons/jakh_operations/static/src/construction_overview.*'),ERP/'addons/jakh_operations/models/construction_overview.py',ERP/'addons/jakh_branding/static/src/readability.scss',ERP/'addons/jakh_core/static/src/home.js',ERP/'addons/jakh_core/static/src/home.xml',ERP/'addons/jakh_core/static/src/home.scss']
(H/'source-sha256.json').write_text(json.dumps({str(p.relative_to(ERP)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},indent=2))
(O/'SHA256SUMS.txt').write_text('\n'.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(O)) for p in sorted(O.rglob('*')) if p.is_file() and p.name!='SHA256SUMS.txt')+'\n')
with zipfile.ZipFile(R/'outputs/JAKH-ERP-demo-review-pack.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(O.rglob('*')):
  if p.is_file():z.write(p,'JAKH-walkthrough/'+str(p.relative_to(O)))
print('Updated media, visual evidence, review report, checksums and review pack saved.')
