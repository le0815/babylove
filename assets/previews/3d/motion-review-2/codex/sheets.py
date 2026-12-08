from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import json,sys,math
d=Path(__file__).parent
def make(p):
 rows=json.loads((p/'log.json').read_text())
 imgs=[Image.open(p/f'{i}.jpg').convert('RGB') for i in range(len(rows))]
 pts=[(q['x'],q['y']-75.34) for r in rows for q in r['points'].values() if q]
 xs,ys=zip(*pts)
 box=(max(0,int(min(xs)-50)),max(0,int(min(ys)-28)),min(390,int(max(xs)+50)),min(693,int(max(ys)+32)))
 if p.name.startswith('detail-'):box=(0,150,390,555)
 if p.name.startswith('oblique-'):box=(0,0,390,630)
 if p.name.startswith('side'):box=(0,0,390,540)
 if p.name in ('sponge','shower','diaper','rattle','milk_bottle','pacifier'):box=(0,65,390,675)
 w=box[2]-box[0];h=box[3]-box[1];out=Image.new('RGB',(w*len(rows),h+22),'#232428');dr=ImageDraw.Draw(out)
 for i,(r,im) in enumerate(zip(rows,imgs)):
  out.paste(im.resize((390,693)).crop(box),(i*w,22))
  label=('%.2fs'%r['phase']) if '_idle' in p.name else ('pre' if r['offset']==-1 else '%.0fms'%r['offset'])
  dr.text((i*w+4,4),label+' '+(r['reaction'] or ''),fill='white')
 out.save(d/(p.name+'.jpg'),quality=93)
def index(names,file):
 paths=[d/(s+'.jpg') for s in names if (d/(s+'.jpg')).exists()]
 if not paths:return
 out=Image.new('RGB',(1080,len(paths)*146),'#222');dr=ImageDraw.Draw(out)
 for i,p in enumerate(paths):
  im=Image.open(p); im.thumbnail((1080,126));out.paste(im,(0,i*146+18));dr.text((4,i*146+1),p.stem,fill='white')
 out.save(d/(file+'.jpg'),quality=90)
for p in (d/'frames').iterdir():
 if (p/'log.json').exists() and (not (d/(p.name+'.jpg')).exists() or (p/'log.json').stat().st_mtime>(d/(p.name+'.jpg')).stat().st_mtime):make(p)
for room in ['home','kitchen','tub','changing','light','dark','side']:
 names=sorted(p.stem for p in d.glob(room+'-*.jpg') if '_idle' in p.stem or room=='side');index(names,'index-'+room)
for room in ['home','changing']:
 for i,ls in enumerate([['head','cheek','chest','belly','foot'],['hand','hold','stroke','spam','look']]):index([room+'-'+s for s in ls],'index-'+room+str(i))
index(['milk_bottle','pacifier','rattle','diaper','sponge','shower','lamp-off','lamp-on'],'index-care')

for room in ['home','changing']:
 for i,ls in enumerate([['head','cheek','chest','belly','foot'],['hand','hold','stroke','spam','look']]):index(['sample-'+room+'-'+s for s in ls],'index-sample-'+room+str(i))
index(['blend-'+room for room in ['home','kitchen','tub','changing','light','dark']],'index-blend')

index(['oblique-'+r for r in ['home','kitchen','tub','changing','light','dark']],'index-oblique')
