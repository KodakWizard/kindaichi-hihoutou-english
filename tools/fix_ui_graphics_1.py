"""Fix reviewed1.0status UV clipping and transparent island lettering, no EXE edit."""
import hashlib,json,shutil,sys
from collections import Counter
from pathlib import Path
from struct import unpack_from
from PIL import Image,ImageDraw,ImageFont
import graphics
from patch_bin import patch,edc_compute
from translation_source import inventory,extent

ROOT=Path(__file__).resolve().parent.parent
W=ROOT/'build/Kindaichi-Release-Workspace-2026-11-25'
NAME='v42UiFix1'
STAGE=ROOT/'build/ui-fix1'
BASE=W/'Output/patched_v42ReviewedMoviesFinal1.bin'
BASE_SHA='0b763ca624413a43c5c399a2f06ab60015a5d6a9f05b13f4f5c263a763600fdf'

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def composite(im):
    bg=Image.new('RGBA',im.size,'#eee9dc');bg.alpha_composite(im.convert('RGBA'));return bg.convert('RGB')

def main():
    assert sha(BASE)==BASE_SHA
    assert not STAGE.exists();STAGE.mkdir()
    out=W/f'Output/patched_{NAME}.bin';assert not out.exists() and not out.with_suffix('.cue').exists()
    records=inventory();before={}
    with BASE.open('rb') as f:
        for path in ['/ETC/MEMO1.TXP','/ETC/SIMA.TXP']:
            before[path]=extent(f,records[path])
        exe=extent(f,records['/SLPS_006.01'])
    assert hashlib.sha1(exe).hexdigest()=='b5af6b7c212b2a19c792283293855e473721eb69'
    # Verify read-only opcode evidence. No executable word is modified.
    def word(ram):return unpack_from('<I',exe,ram-0x8000F800)[0]
    assert word(0x80030E30)==0x34050080 # shared status width128
    assert word(0x80030E38)==0x34060010 # height16
    assert word(0x8003445C)==0x34030070 # checking U112
    assert word(0x80034490)==0x34030080 # checking V128
    assert word(0x80034620)==0x34030060 # loading V96
    assert word(0x800344F4)==0x34030070 # saving V112
    updated={};page_edits=[]
    path='/ETC/MEMO1.TXP';data=before[path];pages,pals=graphics.parse(data,'.TXP');off=pages[10][0]
    colors=unpack_from('<16H',data,pals[2][0]);old=graphics.decode(data[off:off+32768],4,colors);new=old.copy()
    font=ImageFont.truetype('C:/Windows/Fonts/tahomabd.ttf',10)
    labels=[]
    for u,v,text in [(0,96,'Loading'),(0,112,'Saving'),(112,128,'Checking card')]:
        # Clear whole affected atlas row, including the old word outside its crop.
        new.paste(1,(0,v,256,v+16))
        full=Image.new('1',(512,64));ImageDraw.Draw(full).text((8,8),text,font=font,fill=1)
        b=full.getbbox();mask=full.crop(b);x=u+(128-mask.width)//2;y=v+1+b[1]-8
        assert mask.width<=126 and v<=y and y+mask.height<=v+16
        new.paste(14,(x,y),mask)
        crop=new.crop((u,v,u+128,v+16))
        assert Counter(crop.tobytes())[14]==Counter(new.crop((0,v,256,v+16)).tobytes())[14]
        labels.append(dict(text=text,uv=[u,v],size=[128,16],ink_bounds=[x,y,x+mask.width,y+mask.height],all_ink_inside_runtime_crop=True))
    allowed=Image.new('1',old.size);allowed.paste(1,(0,96,256,144))
    assert all(a==b for a,b,c in zip(old.tobytes(),new.tobytes(),allowed.tobytes()) if not c)
    assert colors[1]==0 and colors[14]!=0 and not colors[14]&0x8000
    raw=graphics.encode(new,4);assert graphics.decode(raw,4).tobytes()==new.tobytes()
    updated[path]=data[:off]+raw+data[off+32768:];page_edits.append((path,10,data[off:off+32768],raw))
    new.save(STAGE/'Memory-card-page10-fixed.png')
    proof=Image.new('RGB',(280,4*24),'#242424');d=ImageDraw.Draw(proof);d.text((4,1),'Current crop                 Corrected crop',fill='white')
    for i,l in enumerate(labels):
        u,v=l['uv'];proof.paste(composite(old.crop((u,v,u+128,v+16))),(4,24*(i+1)))
        proof.paste(composite(new.crop((u,v,u+128,v+16))),(144,24*(i+1)))
    proof.resize((1120,384),Image.Resampling.NEAREST).save(STAGE/'Memory-card-runtime-crops.png')
    # All completion/status variants share the same128x16status object.
    completion=[]
    for u,v,text in [(0,16,'Loaded.'),(128,16,'Saved.')]:
        assert old.crop((u,v,u+128,v+16)).tobytes()==new.crop((u,v,u+128,v+16)).tobytes()
        completion.append(dict(text=text,uv=[u,v],size=[128,16],unchanged=True))
    path='/ETC/SIMA.TXP';data=before[path];pages,pals=graphics.parse(data,'.TXP');off=pages[2][0]
    colors=unpack_from('<16H',data,pals[1][0]);assert colors[8]==0
    opaque=[i for i,c in enumerate(colors) if c and not c&0x8000]
    ink=min(opaque,key=lambda i:sum((colors[i]>>s)&31 for s in [0,5,10]));assert ink==10 and colors[ink]==0x0842
    old=graphics.decode(data[off:off+32768],4,colors);new=old.copy();allowed=Image.new('1',old.size);island=[]
    names=['Manor','Shed','Boathouse','Tomyo Hut','Cove','Shrine','Cliff','White Torii','Archives','Pier','Green Torii','Cave','Demon Mouth']
    for row,name in enumerate(names):
        box=(134,33+16*row,204,47+16*row);crop=old.crop(box);counts=Counter(crop.tobytes())
        assert set(counts)=={2,8},(name,counts)
        fixed=crop.tobytes().translate(bytes(ink if n==8 else n for n in range(256)))
        block=Image.frombytes('P',crop.size,fixed);block.putpalette(old.getpalette());new.paste(block,box);allowed.paste(1,box)
        assert Counter(new.crop(box).tobytes())[ink]==counts[8]
        island.append(dict(text=name,box=list(box),ink_pixels=counts[8],old_index=8,new_index=ink,new_psx_color='0842',opaque=True))
    assert all(a==b for a,b,c in zip(old.tobytes(),new.tobytes(),allowed.tobytes()) if not c)
    raw=graphics.encode(new,4);assert graphics.decode(raw,4).tobytes()==new.tobytes()
    updated[path]=data[:off]+raw+data[off+32768:];page_edits.append((path,2,data[off:off+32768],raw))
    new.save(STAGE/'Island-page2-fixed.png')
    proof=Image.new('RGB',(156,13*20+20),'#242424');d=ImageDraw.Draw(proof);d.text((3,2),'Before       Opaque ink',fill='white')
    for i,l in enumerate(island):
        for x,im in [(4,old),(82,new)]:
            block=im.crop(tuple(l['box'])).convert('RGBA');bg=Image.new('RGBA',block.size,'#315a7b');bg.alpha_composite(block);proof.paste(bg.convert('RGB'),(x,20+i*20))
    proof.resize((624,1120),Image.Resampling.NEAREST).save(STAGE/'Island-opaque-ink-proof.png')
    # Keep canonical queue and build input reproducible, with a fresh backup.
    backup=W/'Imports/uiFix1';backup.mkdir(exist_ok=False)
    queuepath=W/'Project/extract/translation/editor_graphics.json';shutil.copyfile(queuepath,backup/'graphics-before.json')
    queue=json.loads(queuepath.read_text(encoding='utf-8'))
    for path,page,oldraw,newraw in page_edits:
        changes=dict(queue.setdefault(path,{}).get(str(page),[]))
        changes.update({i:b for i,(a,b) in enumerate(zip(oldraw,newraw)) if a!=b})
        queue[path][str(page)]=sorted(changes.items())
    queuepath.write_text(json.dumps(queue,separators=(',',':')),encoding='utf-8')
    plan=json.loads((W/'Output/v42ReviewedMoviesFinal1.kindaichi-patch').read_text(encoding='utf-8'))
    plan['graphics']=queue;plan['graphics_revision']='Opaque island label ink and runtime-crop-aligned card statuses; all1.0artwork retained'
    (W/f'Output/{NAME}.kindaichi-patch').write_text(json.dumps(plan,ensure_ascii=False),encoding='utf-8')
    shutil.copyfile(W/'Imports/approved-for-v42ReviewedMoviesFinal1.json',W/f'Imports/approved-for-{NAME}.json')
    manifest=[];expected={}
    with BASE.open('rb') as f:
        for path,data in updated.items():
            local=STAGE/Path(path).name;local.write_bytes(data);manifest.append(dict(iso_path=path,local_file=str(local)))
            record=records[path]
            for j in range((len(data)+2047)//2048):
                lba=record['lba']+j;f.seek(lba*2352);sector=f.read(2352);payload=data[j*2048:(j+1)*2048].ljust(2048,b'\0')
                if payload!=sector[24:2072]:
                    replacement=bytearray(sector);replacement[24:2072]=payload
                    replacement[2072:2076]=edc_compute(replacement[16:2072]).to_bytes(4,'little');expected[lba]=bytes(replacement)
    candidate=STAGE/'candidate.bin';shutil.copyfile(BASE,candidate);patch(str(candidate),manifest,recompute_edc=True)
    # Exact whole-image proof, including every movie and the executable.
    pos=0
    with BASE.open('rb') as source,candidate.open('rb') as target:
        for lba,sector in sorted(expected.items()):
            stop=lba*2352
            while pos<stop:
                n=min(1048576,stop-pos);assert source.read(n)==target.read(n);pos+=n
            assert target.read(2352)==sector;source.seek(2352,1);pos+=2352
        while True:
            a=source.read(1048576);b=target.read(1048576);assert a==b
            if not a:break
    assert candidate.stat().st_size==BASE.stat().st_size
    candidate.rename(out)
    out.with_suffix('.cue').write_text(f'FILE "{out.name}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n',encoding='ascii')
    with out.open('rb') as f:
        for path,data in updated.items():assert extent(f,records[path])==data
        assert extent(f,records['/SLPS_006.01'])==exe
    report=dict(classification='STATIC; awaiting user gameplay verification',build=out.name,sha256=sha(out),
        baseline=BASE.name,baseline_sha256=BASE_SHA,changed_files=sorted(updated),changed_sectors=sorted(expected),
        all_other_disc_bytes_identical=True,all237reviewed_subtitles_and_audio_unchanged=True,executable_unchanged=True,
        card_statuses=labels,completion_statuses=completion,island_labels=island,
        runtime_evidence=dict(size_setup='80030E30/80030E38',checking_uv='8003445C/80034490',
                              loading_v='80034620',saving_v='800344F4',shared_status_record='800BF3F8'))
    (W/f'Output/{NAME}-ui-verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    (STAGE/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ['island_labels','card_statuses','completion_statuses']},indent=2))

if __name__=='__main__':main()
