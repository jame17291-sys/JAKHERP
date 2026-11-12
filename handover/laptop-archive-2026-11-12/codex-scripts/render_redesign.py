import json, subprocess, textwrap, shutil
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw, ImageFont

ROOT=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg')
REC=ROOT/'work/recording-redesign'
OUT=ROOT/'work/redesign-video-delivery'
WORK=ROOT/'work/video-render-redesign'
WORK.mkdir(exist_ok=True);OUT.mkdir(exist_ok=True)
FF='/Users/jameelkhabaze/Documents/Codex/2026-10-28/cr/work/video-tools/node_modules/ffmpeg-static/ffmpeg'
FONT='/System/Library/Fonts/Supplemental/Arial.ttf'
BOLD='/System/Library/Fonts/Supplemental/Arial Bold.ttf'
def font(n,bold=False):return ImageFont.truetype(BOLD if bold else FONT,n)
def stamp(t,ass=False):
 h=int(t//3600);m=int(t%3600//60);s=t%60
 return f'{h}:{m:02}:{s:05.2f}' if ass else f'{h:02}:{m:02}:{int(s):02},{round((s%1)*1000):03}'
def base(image):
 c=Image.new('RGB',(1920,1080),'#192d36')
 im=ImageOps.contain(image.convert('RGB'),(1920,900),Image.Resampling.LANCZOS)
 c.paste(im,((1920-im.width)//2,(900-im.height)//2))
 d=ImageDraw.Draw(c);d.rectangle((0,900,1919,905),fill='#72b7a8')
 d.text((60,1044),'JAKH ERP  ·  FICTIONAL DEMONSTRATION DATA',font=font(18),fill='#a8c8c4')
 return c
chapters=json.loads((REC/'chapters.json').read_text())
frames=json.loads((REC/'frames.json').read_text())
# Exclude abandoned capture takes; all retained frames are from the redesigned ERP.
frames=[x for x in frames if not (22 <= int(Path(x['file']).stem) <= 45 or 142 <= int(Path(x['file']).stem) <= 180 or 374 <= int(Path(x['file']).stem) <= 393)]
frames.sort(key=lambda x:x['time'])
for c in chapters:
 if c['title'].startswith('07 '): c['instruction']='Purchase order → Receipt. Review the planned receipt and match its quantities to the order.'
segments=[];timeline=0;entries=[]
normalized=WORK/'normalized';normalized.mkdir(exist_ok=True)
for i,f in enumerate(frames):
 chapter=max((c for c in chapters if c['time']<=f['time']),key=lambda c:c['time'],default=chapters[0])
 if segments and segments[-1]['title']!=chapter['title']:
  hold=max(0,7.5-(timeline-segments[-1]['start']))
  if hold:
   entries[-1]='duration '+str(float(entries[-1].split()[1])+hold)
   timeline+=hold
 duration=min(2.5,max(.04,frames[i+1]['time']-f['time'])) if i+1<len(frames) else 5
 source=REC/f['file']
 path=normalized/f'{i:06}.jpg';base(Image.open(source)).save(path,quality=94,subsampling=0)
 entries.extend([f"file '{path}'",f'duration {duration:.6f}'])
 if not segments or segments[-1]['title']!=chapter['title']:
  if segments:segments[-1]['end']=timeline
  segments.append({'start':timeline,'end':None,'title':chapter['title'],'instruction':chapter['instruction']})
 timeline+=duration
hold=max(0,7.5-(timeline-segments[-1]['start']))
if hold:
 entries[-1]='duration '+str(float(entries[-1].split()[1])+hold);timeline+=hold
segments[-1]['end']=timeline
entries.append(f"file '{path}'")
(WORK/'walkthrough.ffconcat').write_text('ffconcat version 1.0\n'+'\n'.join(entries)+'\n')
header='''[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Title,Arial,34,&H00FFFFFF,&H00FFFFFF,&H00192D36,&H00192D36,-1,0,0,0,100,100,0,0,1,0,0,7,60,60,0,1
Style: Step,Arial,27,&H00FFFFFF,&H00FFFFFF,&H00192D36,&H00192D36,0,0,0,0,100,100,0,0,1,0,0,7,60,60,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
'''
ass=[];srt=[]
for i,s in enumerate(segments):
 title=s['title'].replace('·','|')
 ass.append(f"Dialogue: 0,{stamp(s['start'],True)},{stamp(s['end'],True)},Title,,0,0,0,,{{\\pos(60,924)}}{title}")
 ass.append(f"Dialogue: 0,{stamp(s['start'],True)},{stamp(s['end'],True)},Step,,0,0,0,,{{\\pos(60,977)}}{s['instruction']}")
 srt.append(f"{i+1}\n{stamp(s['start'])} --> {stamp(s['end'])}\n{title}\n{s['instruction']}\n")
(OUT/'Walkthrough-captions.srt').write_text('\n'.join(srt))
(WORK/'walkthrough.ass').write_text(header+'\n'.join(ass)+'\n')
(OUT/'Walkthrough-chapters.json').write_text(json.dumps(segments,indent=2))
def encode(args,log):
 with (WORK/log).open('w') as f:subprocess.run([FF,'-hide_banner','-y',*args],stdout=f,stderr=subprocess.STDOUT,check=True)
encode(['-f','concat','-safe','0','-i',str(WORK/'walkthrough.ffconcat'),'-vf',f"ass={WORK/'walkthrough.ass'},fps=30",'-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p','-an','-movflags','+faststart','-t',str(timeline),str(OUT/'JAKH-ERP-captioned-walkthrough.mp4')],'walkthrough-render.log')
# A reusable clean screen master follows the same edited screen sequence.
encode(['-f','concat','-safe','0','-i',str(WORK/'walkthrough.ffconcat'),'-vf','fps=30','-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p','-an','-movflags','+faststart','-t',str(timeline),str(OUT/'JAKH-ERP-clean-screen-master.mp4')],'clean-render.log')
scenes=[
 ('01-home','One connected construction workspace','Start at Home. Open an area or search for a document.'),
 ('02-opportunity','From opportunity to delivery','CRM & Opportunities → review the project opportunity.'),
 ('03-estimate','Estimate with a traceable handover','Open the linked estimate, BOQ and approved study.'),
 ('05-budget','Control budgets by work package','Project → WBS / Budgets → review budget, commitments and actual cost.'),
 ('06-purchase-order','Connect procurement to project control','Follow a requisition into its confirmed purchase order.'),
 ('07-equipment-request','Coordinate the machines a site needs','Plant & Equipment → Equipment and tool requests.'),
 ('08-mobilisation','Plan site establishment','Projects & Budgets → Mobilisation plans.'),
 ('09-site-diary','Keep site evidence connected','Site, Quality & HSE → approved site diaries.'),
 ('10-certificate','Review measured work before billing','Commercial → Payment certificates → approval and recovery details.'),
 ('11-paid-invoice','Follow the source into accounting','Certificate → Client invoice → posted and paid status.'),
 ('12-cvr','See project cost and forecast together','Reports → Project cost & forecast (CVR).'),
 ('17-executive','Read construction performance clearly','Reports → Executive portfolio → project comparisons and KPIs.'),
 ('25-quality','Keep follow-up work visible','Quality & HSE → open actions, overdue work and source records.'),
 ('15-role-centre','Give each designation its own view','My Work → Project Manager role centre → project performance.'),
 ('19-arabic','Work in English and Arabic','Switch language to use the Arabic right-to-left interface.'),
]
promo=WORK/'promo';promo.mkdir(exist_ok=True)
plist=[];story=[];time=0
def card(file,title,subtitle):
 c=Image.new('RGB',(1920,1080),'#192d36');d=ImageDraw.Draw(c)
 d.rounded_rectangle((120,150,270,158),radius=4,fill='#72b7a8')
 d.text((120,240),'JAKH ERP',font=font(86,True),fill='white')
 d.text((120,400),title,font=font(56,True),fill='white')
 d.text((120,510),subtitle,font=font(32),fill='#c4dcd6')
 d.text((120,930),'FICTIONAL DEMONSTRATION DATA',font=font(21),fill='#a8c8c4')
 c.save(file,quality=96,subsampling=0)
intro=promo/'intro.jpg';card(intro,'Construction, connected.','From tender and project control to site delivery and finance.')
plist.extend([f"file '{intro}'",'duration 4']);time=4
for i,(name,title,instruction) in enumerate(scenes):
 c=base(Image.open(REC/'promo'/f'{name}.jpg'));d=ImageDraw.Draw(c)
 d.text((60,924),f'{i+1:02}  |  {title}',font=font(34,True),fill='white')
 d.text((60,979),instruction,font=font(27),fill='white')
 f=promo/f'{i:02}.jpg';c.save(f,quality=95,subsampling=0)
 plist.extend([f"file '{f}'",'duration 6']);story.append({'start':time,'end':time+6,'source':name+'.jpg','title':title,'instruction':instruction});time+=6
outro=promo/'outro.jpg';card(outro,'Explore JAKH ERP','jakh.net   |   A connected workspace for construction teams.')
plist.extend([f"file '{outro}'",'duration 5',f"file '{outro}'"]);time+=5
(WORK/'promo.ffconcat').write_text('ffconcat version 1.0\n'+'\n'.join(plist)+'\n')
(OUT/'Promotional-storyboard.json').write_text(json.dumps(story,indent=2))
encode(['-f','concat','-safe','0','-i',str(WORK/'promo.ffconcat'),'-vf','fps=30','-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-an','-movflags','+faststart','-t',str(time),str(OUT/'JAKH-ERP-promotional-screen-tour.mp4')],'promo-render.log')
shutil.copy(promo/'00.jpg',OUT/'Video-preview.jpg')
receipt={'revision':'2026-11-03 readability redesign','all_screens_recaptured':True,'walkthrough_seconds':round(timeline,3),'promo_seconds':time,'captured_frames_used':len(frames),'chapters':len(segments),'output_resolution':[1920,1080],'fps':30,'audio':'none','editing':'All screen footage and promotional stills were recaptured from the redesigned local ERP. Abandoned takes removed; idle time shortened and chapter holds added for reading. Captions describe the displayed workflow. Silent, fictional demonstration data; no live deployment.','production_changed':False}
(OUT/'Video-production-receipt.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
