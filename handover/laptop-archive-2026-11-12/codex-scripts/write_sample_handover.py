from pathlib import Path
import json,html
W=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp')
OUT=W.parent/'outputs/JAKH-sample-update'
H=ERP/'handover/sample-coverage-2026-11-04';H.mkdir(exist_ok=True)
before=json.loads((W/'demo-coverage-presence-before.json').read_text());after=json.loads((W/'demo-coverage-before.json').read_text())
old={r['menu_id']:r for r in before}
gained=[r for r in after if old[r['menu_id']]['empty'] and r.get('records',0)>0]
remaining=[r for r in after if r.get('records')==0]
inv=json.loads((W/'sample-final-inventory.json').read_text())
front=json.loads((W/'sample-frontend-accepted.json').read_text());assert len(front)==14 and all(r['exit_code']==0 for r in front)
assert len(gained)==65 and len(remaining)==29
receipt={'date':'2026-11-04','scope':'retained local fictional sales walkthrough; no production deployment',
 'baseline_source':'b6067256415206e2806f59c9ffef09ebbadc3687','native_engine':'20.0-20261012','installed_module_changes':0,
 'menu_actions_audited':len(after),'initial_empty_menu_actions':94,'remaining_empty_menu_actions':len(remaining),
 'newly_populated_menu_actions':len(gained),'new_sample_record_groups':inv['groups'],'cleaned_presentation_fields':inv['cleaned_fields'],
 'original_financial_integrity':inv['financial_integrity'],'saved_record_ids_valid':inv['saved_record_ids_valid'],
 'training_assignments':inv['model_counts']['jakh.training.assignment'],'role_owned_report_snapshots':inv['model_counts']['jakh.report.inbox'],
 'original_attachment_files':818,'original_attachment_hashes_preserved':True,
 'backup':{'private_preapply_and_postupdate_database_and_filestore':True,'restore_into_separate_empty_databases_verified':True,'published_in_git':False},
 'tests':{'portable':533,'portable_passed':True,'frontend_entrypoints':14,'frontend_passed':True,'frontend_native_sections_exercised':True,
  'native_workflow_rehearsal':True,'saved_copy_verified':True,'repeat_call_created_no_duplicate_examples':True,
  'existing_862_native_test_baseline':'previous clean-runtime acceptance; not rerun over retained data'},
 'browser_verified':['subcontract amendment','returnable custody','actual preview user training','actual preview user expenses',
 'plant utilisation in English and Arabic','CFO report inbox','current portfolio snapshot dated 2026-11-04'],
 'personal_preview_account_and_original_language_restored':True,
 'newly_populated_screens':[{'model':r['model'],'menu':r['path'],'records':r['records']} for r in gained],
 'remaining_empty_screens':[{'model':r['model'],'menu':r['path']} for r in remaining]}
(H/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
(H/'README.md').write_text('''# Retained walkthrough coverage — 4 November 2026

Added connected examples to 65 previously empty menu screens and cleaned 67
presentation fields. There are 106 saved example groups, including personal
training/expense examples for the actual preview administrator and a current
portfolio delivery. See [verification.json](verification.json) and the
[safe application guide](../../docs/SAMPLE-COVERAGE.md).

The update was rehearsed on separate database/filestore restores before the
retained local preview was changed. Its completed manifest and all saved record
IDs were checked; a repeat invocation did not duplicate examples. No company or
practice-data reset, new credentials or live vendor transport was used.

The 1,019 original project-control entries and 931 original journal lines are
unchanged. Of 393 original journal entries, 207 only received the expected cleaned
supplier display name and write metadata; no original financial facts changed.
All 818 original attachment files retain their hashes. New plant, stock and bank
examples are additional native records, with normal accounting and approval links.

The final portable suite passed 533 tests. All 14 frontend regression entry points
passed, including their pinned-native sections. Native role-controlled sample
workflows, saved-copy persistence and English/Arabic browser views were exercised.
The earlier 862-test native acceptance remains prior evidence; it was not run over
the retained database. No installed addon/runtime code changed in this task.

The browser check found that the active QA preview account differs from the
maintenance administrator. Both now have personal samples. For a later preview
administrator use `expand_sales_demo.refresh_personal_examples`, not a data reset.
CFO, Director and Project Manager reports remain recipient-scoped: use the eye
control to view that designation, then My Work → My scheduled reports.

A previous portfolio delivery retained the prior summary. Its immutable history
was preserved and a fresh native delivery generated from the 4 November summary.
The maintained seed now refreshes the native summary before generating reports.

Twenty-nine menu actions remain empty: service/access/consent/readiness histories,
optional unassigned configuration, feedback not fabricated as customer responses,
and the administrator's recipient-only report inbox. Their names are recorded in
the receipt. They are not missing operational source records.

Git stores source and this handover. Matching database and filestore checkpoints
are private local state outside Git; they must travel separately to another laptop.
Never publish the raw database, filestore, private configuration or login material.
The previous clean-code archive predates this source task; use the latest GitHub
checkpoint for scripts and keep the verified clean runtime policy.
''')
(OUT/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
models=['jakh.schedule.import','jakh.contract.boq.revision','jakh.subcontract.amendment','jakh.material.request.batch','jakh.material.return',
'jakh.plant.utilisation','jakh.plant.recovery','jakh.plant.custody','jakh.demobilisation.return','jakh.returnable.writedown',
'jakh.cost.snapshot','jakh.project.cash.forecast','jakh.fixed.asset','jakh.claim','jakh.boq.import.batch']
rows=[]
for model in models:
 r=next(x for x in after if x['model']==model)
 label=r['path'].split(' / ')[-1]
 rows.append(f'<tr><td><a href="http://127.0.0.1:10330/jakh/action-{r["action_id"]}">{html.escape(label)}</a></td><td>{r["records"]}</td></tr>')
page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>JAKH — ready to explore</title>
<style>body{margin:0;background:#f4f8f7;color:#193c3a;font:17px/1.6 system-ui}main{max-width:920px;margin:auto;padding:48px 24px}h1{font-size:clamp(30px,5vw,48px);line-height:1.15}h2{font-size:23px;margin-top:40px}a{color:#006e63}p{max-width:760px}.stats{display:flex;gap:18px;flex-wrap:wrap}.stats div{background:white;border:1px solid #d6e7e2;border-radius:14px;padding:18px 24px;flex:1;min-width:150px}.stats b{font-size:32px;display:block}table{border-collapse:collapse;width:100%;background:white}td,th{padding:14px 18px;text-align:left;border-bottom:1px solid #d9e8e3}.button{display:inline-block;padding:10px 20px;background:#006e63;color:white;border-radius:10px;text-decoration:none}.muted{color:#54716e}.note{background:#e5f1ed;padding:20px;border-radius:12px}img{max-width:100%;height:auto;border:1px solid #d9e8e3;border-radius:12px}</style><main>
<p class="muted">JAKH ERP · Local walkthrough · 4 November 2026</p><h1>Ready to explore.</h1>
<p>Connected samples now span scheduling, commercial review, stores, plant, finance and people. Record titles use natural names throughout the walkthrough.</p>
<div class="stats"><div><b>65</b>screens gained data</div><div><b>67</b>fields cleaned</div><div><b>533 + 14</b>test/check entry points passed</div></div>
<p><a class="button" href="http://127.0.0.1:10330/jakh/home">Open JAKH ERP</a></p>
<h2>A simple route through the samples</h2><ol><li>Open Palm Crest to review its contract, schedule and proposed commercial changes.</li><li>Follow material requests into procurement, receipts and returnable custody.</li><li>Open the generator's diary hours, utilisation and internal hire recovery.</li><li>Review month-end snapshots, cash forecasts and the fixed asset schedule.</li><li>Open <a href="http://127.0.0.1:10330/jakh/action-1020">My training</a> or <a href="http://127.0.0.1:10330/jakh/action-1004">My expenses</a> as the preview administrator.</li><li>Use the eye icon → Chief Financial Officer → My Work → My scheduled reports. Open the newest portfolio snapshot.</li></ol>
<h2>Open a populated screen</h2><table><thead><tr><th>Screen</th><th>Records visible to the maintenance administrator</th></tr></thead><tbody>'''+''.join(rows)+'''</tbody></table>
<h2>Verified and recoverable</h2><p>The update was rehearsed on restored copies before application. Original financial facts and all 818 original attachment files were preserved. The final database and matching filestore are backed up privately; source and continuation notes are recorded in Git.</p>
<p class="note">Personal pages follow the signed-in role. Some service logs, consent/access histories, feedback and optional setup screens remain empty. Live connections and production acceptance were not fabricated.</p>
<h2>A personal sample you can open now</h2><img src="my-expenses.png" alt="The preview administrator's draft site travel expense with a clean record title">
<p class="muted">Some examples are intentionally waiting for review so you can practise the next native workflow step. Generated reports are snapshots; open the newest dated entry.</p></main></html>'''
(OUT/'walkthrough-update.html').write_text(page)
print(json.dumps({'newly_populated_screens':len(gained),'example_groups':inv['groups'],'cleaned_fields':inv['cleaned_fields'],'remaining_empty':len(remaining)}))
