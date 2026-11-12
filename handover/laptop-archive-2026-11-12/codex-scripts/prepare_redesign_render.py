from pathlib import Path
p=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/render_walkthrough.py');s=p.read_text()
s=s.replace("REC=ROOT/'work/recording'", "REC=ROOT/'work/recording-redesign'").replace("OUT=ROOT/'outputs/JAKH-walkthrough'", "OUT=ROOT/'work/redesign-video-delivery'").replace("WORK=ROOT/'work/video-render'", "WORK=ROOT/'work/video-render-redesign'")
a=s.index('frames=[x for x in json.loads');b=s.index('segments=[]',a)
s=s[:a]+'''frames=json.loads((REC/'frames.json').read_text())
# Exclude abandoned capture takes; all retained frames are from the redesigned ERP.
frames=[x for x in frames if not (22 <= int(Path(x['file']).stem) <= 45 or 142 <= int(Path(x['file']).stem) <= 180 or 374 <= int(Path(x['file']).stem) <= 393)]
frames.sort(key=lambda x:x['time'])
for c in chapters:
 if c['title'].startswith('07 '): c['instruction']='Purchase order → Receipt. Review the planned receipt and match its quantities to the order.'
'''+s[b:]
s=s.replace('6.5-(timeline','7.5-(timeline')
s=s.replace("source=REC/'promo/16-arabic-role-centre.jpg' if chapter['title'].startswith('16 ') else REC/f['file']", "source=REC/f['file']")
s=s.replace("'My Work → Project Manager role centre → yearly performance.'", "'My Work → Project Manager role centre → project performance.'")
s=s.replace("('16-arabic-role-centre','Work in English and Arabic'", "('19-arabic','Work in English and Arabic'")
s=s.replace(" ('15-role-centre','Give each designation its own view'", " ('17-executive','Read construction performance clearly','Reports → Executive portfolio → project comparisons and KPIs.'),\n ('25-quality','Keep follow-up work visible','Quality & HSE → open actions, overdue work and source records.'),\n ('15-role-centre','Give each designation its own view'")
s=s.replace("'Idle pauses shortened; capture setup detours removed. The Arabic chapter uses a refreshed screen captured after fixing the local RTL compiler and stale CSS cache. Other actual ERP frames retain source order. Promotional cut uses real source-screen stills.'", "'All screen footage and promotional stills were recaptured from the redesigned local ERP. Abandoned takes removed; idle time shortened and chapter holds added for reading. Captions describe the displayed workflow. Silent, fictional demonstration data; no live deployment.'")
s=s.replace("receipt={'walkthrough_seconds'", "receipt={'revision':'2026-11-03 readability redesign','all_screens_recaptured':True,'walkthrough_seconds'")
# Guarantee the final chapter gets the same reading time as the preceding ones.
s=s.replace("segments[-1]['end']=timeline", "hold=max(0,7.5-(timeline-segments[-1]['start']))\nif hold:\n entries[-1]='duration '+str(float(entries[-1].split()[1])+hold);timeline+=hold\nsegments[-1]['end']=timeline")
Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/render_redesign.py').write_text(s)
