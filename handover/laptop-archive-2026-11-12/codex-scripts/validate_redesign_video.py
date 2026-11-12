from pathlib import Path
import subprocess,json,hashlib,concurrent.futures
from PIL import Image,ImageOps,ImageDraw
ROOT=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg');OUT=ROOT/'work/redesign-video-delivery';W=ROOT/'work/video-render-redesign'
TOOLS=Path('/Users/jameelkhabaze/Documents/Codex/2026-10-28/cr/work/video-tools/node_modules');FF=TOOLS/'ffmpeg-static/ffmpeg';FP=TOOLS/'ffprobe-static/bin/darwin/arm64/ffprobe'
def check(p):
 d=json.loads(subprocess.check_output([str(FP),'-v','quiet','-show_format','-show_streams','-of','json',str(p)]));v=next(s for s in d['streams'] if s['codec_type']=='video')
 subprocess.run([str(FF),'-v','error','-i',str(p),'-f','null','-'],check=True,capture_output=True)
 assert (v['width'],v['height'],v['r_frame_rate'])==(1920,1080,'30/1')
 return {'file':p.name,'seconds':float(d['format']['duration']),'bytes':p.stat().st_size,'width':v['width'],'height':v['height'],'fps':v['r_frame_rate'],'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'full_decode_passed':True}
with concurrent.futures.ThreadPoolExecutor(3) as ex:results=list(ex.map(check,sorted(OUT.glob('*.mp4'))))
(OUT/'Video-validation.json').write_text(json.dumps(results,indent=2))
chapters=json.loads((OUT/'Walkthrough-chapters.json').read_text());picks=[0,2,4,5,7,9,11,12,14,15,16,17,18,19,20,21,22,23,24]
contact=Image.new('RGB',(1280,((len(picks)+2)//3)*265),'#eaf0f2');draw=ImageDraw.Draw(contact)
for i,n in enumerate(picks):
 ch=chapters[n];time=ch['end']-1;dest=W/f'check-{n:02}.jpg'
 subprocess.run([str(FF),'-v','error','-y','-ss',str(time),'-i',str(OUT/'JAKH-ERP-captioned-walkthrough.mp4'),'-frames:v','1',str(dest)],check=True)
 im=ImageOps.contain(Image.open(dest),(420,237));x=(i%3)*426;y=(i//3)*265;contact.paste(im,(x,y+23));draw.text((x+4,y+4),ch['title'],fill='#23444b')
contact.save(OUT/'Video-contact-sheet.jpg')
print(json.dumps(results))
