"""Uniform save/load navigation lettering; preserve sprite cells and original icons."""
from pathlib import Path
from struct import unpack_from
import json,hashlib
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import graphics,translation_build as disc

W=Path('build/Kindaichi-Release-Workspace-2026-11-25')
OUT=W/'Graphics-staged-clues/Navigation';OUT.mkdir(exist_ok=True)
path='/ETC/MEMO1.TXP';page=10
data,pages,palettes=graphics.load(path,disc.inventory());off=pages[page][0]
colors=unpack_from('<16H',data,palettes[2][0])
source=graphics.decode(data[off:off+32768],4,colors)
image=source.copy();image.paste(1,(0,0,256,144))
font=ImageFont.truetype('C:/Windows/Fonts/tahomabd.ttf',10)
labels=[]
def label(box,value,jp,role):
 x,y,r,b=box
 full=Image.new('1',(512,64));ImageDraw.Draw(full).text((8,8),value,font=font,fill=1)
 bounds=full.getbbox();assert bounds
 ink=full.crop(bounds)
 assert np.count_nonzero(np.array(ink))==np.count_nonzero(np.array(full))
 assert ink.width<=r-x-2 and ink.height<=b-y-2,(value,ink.size,box)
 dx=x+8 if value in ("Yes","No") else x+(r-x-ink.width)//2
 # One shared font baseline for letters, numbers, punctuation and statuses.
 dy=y+1+bounds[1]-8
 assert x<=dx and dx+ink.width<=r and y<=dy and dy+ink.height<=b
 image.paste(14,(dx,dy),ink)
 labels.append(dict(text=value,jp=jp,role=role,cell=list(box),ink_bounds=[dx,dy,dx+ink.width,dy+ink.height],font_size=10,all_ink_preserved=True))

for digit in range(10):label((digit*16,0,(digit+1)*16,16),str(digit),str(digit),'digit')
for x,r,value in [(160,176,'#'),(176,208,'AM'),(208,240,'PM')]:label((x,0,r,16),value,value,'symbol/time marker')
rows={
 16:[(0,128,'Loaded.','ロードしました。'),(128,256,'Saved.','セーブしました。')],
 32:[(0,128,'Save game?','セーブしますか？'),(128,176,'Save','セーブ'),(176,224,'Load','ロード')],
 48:[(0,48,'Yes','はい'),(48,96,'No','いいえ'),(160,176,'?','？'),(176,192,'M','月'),(192,208,'D','日'),(208,224,':','：'),(224,240,'m','分')],
 64:[(0,64,'Card 1','カード１'),(64,128,'Card 2','カード２'),(144,176,'No.','No'),(176,192,'M','月'),(192,208,'/','／'),(208,224,'D','日'),(224,256,'Time','時間')],
 80:[(144,176,'Count','回数')],
 96:[(0,128,'Loading','ロード中')],
 112:[(0,128,'Saving','セーブ中')],
 128:[(112,240,'Checking card','メモリーカードチェック中')]
}
for y,items in rows.items():
 for x,r,value,jp in items:label((x,y,r,y+16),value,jp,'navigation/status')
for x in (96,112,128):label((x,48,x+16,64),'.','…','ellipsis sprite')
# Preserve the previously verified eight animated cells and neutral wording.
# These are separate sprites, not a newly inferred Japanese sentence.
for slot,value in enumerate('Working.'):
 label((slot*16,80,(slot+1)*16,96),value,None,'existing neutral animated status, eight slots')

assert image.crop((0,144,256,256)).tobytes()==source.crop((0,144,256,256)).tobytes()
assert set(image.crop((0,0,256,144)).tobytes())=={1,14},'Old text indices remain'
packed=graphics.encode(image,4);assert graphics.decode(packed,4).tobytes()==image.tobytes()
image.save(OUT/'page-10-indices.png')
# Actual CLUT, composited over notebook paper for visual review only.
preview=Image.new('RGBA',(256,176),'#eee9dc')
preview.alpha_composite(image.crop((0,0,256,176)).convert('RGBA'))
preview.convert('RGB').save(OUT/'Navigation-native.png')
preview.convert('RGB').resize((1024,704),Image.Resampling.NEAREST).save(OUT/'Navigation-detail.png')
black=Image.new('RGB',(256,176),'#101010')
active=Image.frombytes('L',(256,144),image.crop((0,0,256,144)).tobytes().translate(bytes(255 if n==14 else 0 for n in range(256))))
black.paste('#eee9dc',(0,0),active)
icon_source=source.crop((0,144,256,176)).convert('RGBA')
icon_proof=Image.new('RGBA',icon_source.size,'#eee9dc');icon_proof.alpha_composite(icon_source)
black.paste(icon_proof.convert('RGB'),(0,144))
black.resize((1024,704),Image.Resampling.NEAREST).save(OUT/'Navigation-black-detail.png')
manifest=dict(status='Full navigation artwork for review; staged only, not injected or tested in game',
 source_path=path,source_page=page,source_offset=off,source_id=f'{path}@{off:08x}:artwork',
 source_sha256=hashlib.sha256(data).hexdigest(),font='Tahoma Bold 10px throughout, unscaled',
 active_region=[0,0,256,144],native_page_size=[256,256],labels=labels,
 original_icons_and_lower_rows_pixel_exact=True,indexed_round_trip=True,
 original_text_removed='Entire active lettering region rebuilt from blank transparent index 1; only new ink index 14 used',
 layout_notes=['Original fixed sprite slots retained; digits and AM/PM also redrawn at 10px',
 'Month/day placeholder cells follow original source at x160 question, x176 month, x192 day',
 'Status sprite is 128x16: Loading UV(0,96), Saving UV(0,112), Checking card UV(112,128); verified from executable',
 'Working. retained from prior static eight-sprite audit; not claimed as exact transcription of ambiguous original activity tiles'],
 palette='Original memory-card CLUT 2, untouched',
 pixel_sha256=hashlib.sha256(image.tobytes()).hexdigest())
(OUT/'navigation-review.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print('All navigation lettering redrawn at 10px; original icons unchanged; native bounds and indexed round trip pass; no build.')
