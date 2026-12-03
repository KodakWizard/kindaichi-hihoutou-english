"""Correct mixed-depth map lettering and unify native-resolution UI typography."""
import json
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageFont, ImageDraw
import editor_project as project
import graphics

WORK = Path("build/Kindaichi-Release-Workspace-2026-11-25")
OUT = Path("build/v42-artwork-review")

def lettering(text, size=10, face="tahoma.ttf"):
    font=ImageFont.truetype("C:/Windows/Fonts/"+face,size)
    pieces=[]
    for char in text:
        if char==" ":
            pieces.append((None,3));continue
        tile=Image.new("1",(24,24));ImageDraw.Draw(tile).text((0,0),char,font=font,fill=1)
        bounds=tile.getbbox()
        if not bounds:raise ValueError(char)
        pieces.append((tile.crop((bounds[0],0,bounds[2],20)),bounds[2]-bounds[0]))
    mask=Image.new("1",(sum(w for _,w in pieces)+len(pieces)-1,20));x=0
    for tile,w in pieces:
        if tile:mask.paste(tile,(x,0))
        x+=w+1
    return mask.crop(mask.getbbox())

def label(image,box,text,ink,bg,size=10,face="tahoma.ttf",align="center"):
    mask=lettering(text,size,face)
    x,y,r,b=box;w,h=r-x,b-y
    if mask.width>w or mask.height>h:raise ValueError((text,mask.size,box))
    image.paste(bg,box)
    image.paste(ink,(x+8 if text in ("Yes","No") else x+(w-mask.width)//2 if align=="center" else x,y+(h-mask.height)//2),mask)

def main():
    project.QUEUE=WORK/"Project/extract/translation/editor_graphics.json"
    queue=project.queued();records=project.disc.inventory();report=[]
    def sheet(path,page,depth,palette=0,original=False):
        return Image.open(BytesIO(project.png(path,page,depth,path,palette,original=original)))
    def save(path,page,depth,image,before,regions,palette=0):
        data,pages,_=project.texture(path,records);offset=pages[page][0]
        encoded=graphics.encode(image,depth)
        assert graphics.decode(encoded,depth).tobytes()==image.tobytes()
        allowed=Image.new("1",image.size)
        for box in regions:allowed.paste(1,box)
        assert all(a==b for a,b,c in zip(before.tobytes(),image.tobytes(),allowed.convert("L").tobytes()) if not c)
        queue.setdefault(path,{})[str(page)]=project.page_changes(data[offset:offset+32768],encoded)
        name=Path(path).stem+f"-{page}"
        comparison=Image.new("RGB",(image.width*2,image.height),"#282828")
        comparison.paste(before.convert("RGB"),(0,0));comparison.paste(image.convert("RGB"),(image.width,0))
        comparison.resize((comparison.width*3,comparison.height*3),Image.Resampling.NEAREST).save(OUT/(name+"-comparison.png"))
        image.save(OUT/(name+"-revised.png"))
        report.append(dict(path=path,page=page,depth=depth,palette=palette,regions=regions,round_trip=True,outside_regions_unchanged=True))
    # SIMA is mixed depth: scenery 8bpp, label strips 4bpp, CLUT 1.
    path="/ETC/SIMA.TXP";before=sheet(path,2,4,1);image=before.copy();stock=sheet(path,2,4,1,True)
    regions=[]
    for row,text in enumerate(("Manor","Shed","Boathouse","Tomyo Hut","Cove","Shrine","Cliff","White Torii","Archives","Pier","Green Torii","Cave","Demon Mouth")):
        box=(134,33+16*row,204,47+16*row)
        image.paste(stock.crop(box),box)
        # Keep the original 4bpp panel colour; select dark ink from its CLUT.
        bg=stock.getpixel((135,34+16*row))
        # Do not select transparent0000 merely because its RGB is darkest.
        palette=image.getpalette();ink=min((n for n in range(16) if any(palette[3*n:3*n+3])),key=lambda n:sum(palette[3*n:3*n+3]))
        label(image,box,text,ink,bg,size=10)
        regions.append(box)
    save(path,2,4,image,before,regions,1)
    for variant in (1,2):
        path=f"/ETC/YASIKI{variant}.TXP"
        assembled=Image.open(BytesIO(project.png(f"sheet:Manor floor plan {variant}",0,4,path,0)))
        before=assembled.copy()
        labels=[((0,40,63,57),"Kogure"),((0,58,62,76),"Endo"),((0,79,65,98),"Mayura"),((0,139,54,156),"Yone"),((0,158,50,177),"Itsuki"),((0,180,47,199),"Kenmochi"),((118,190,210,209),"Hazuki Manor 1F"),((248,40,296,57),"Sayuri"),((248,58,296,76),"Chris"),((350,49,441,72),"3F Clock Tower"),((251,138,297,157),"Manami"),((263,158,298,177),"Miyuki"),((264,179,308,198),"Hajime"),((333,129,373,148),"Hazuki")]
        if variant==2:labels.append(((249,78,294,97),"Mayuki"))
        for box,text in labels:label(assembled,box,text,0,15,size=10)
        for page in (0,1):
            box=(page*256,0,(page+1)*256,256)
            local=[(max(0,x-page*256),y,min(256,r-page*256),b) for (x,y,r,b),_ in labels if r>page*256 and x<(page+1)*256]
            save(path,page,4,assembled.crop(box),before.crop(box),local)
    path="/ETC/MEMO1.TXP";before=sheet(path,10,4);image=before.copy();regions=[]
    rows={16:((0,128,"Loaded."),(128,256,"Saved.")),32:((0,128,"Save game?"),(128,176,"Save"),(176,224,"Load")),48:((0,48,"Yes"),(48,96,"No"),(176,192,"?"),(192,208,"M"),(208,224,":"),(224,240,"m")),64:((0,64,"Card 1"),(64,128,"Card 2"),(144,176,"No."),(176,192,"M"),(192,208,"/"),(208,224,"D"),(224,256,"Time")),80:((144,176,"Count"),),96:((0,128,"Loading"),),112:((0,128,"Saving"),),128:((112,240,"Checking card"),)}
    for y,cells in rows.items():
        for x,r,text in cells:
            box=(x,y,r,y+16);label(image,box,text,14,1,size=10,face="tahomabd.ttf");regions.append(box)
    # Eight separately animated status tiles are initialized at 800317E8..8003187C.
    # Neutral activity wording applies to both save/load; no story/clue data here.
    for slot,char in enumerate("Working."):
        box=(slot*16,80,(slot+1)*16,96)
        label(image,box,char,14,1,size=10,face="tahomabd.ttf");regions.append(box)
    save(path,10,4,image,before,regions)
    (OUT/"graphics.json").write_text(json.dumps(queue,separators=(",",":")),encoding="utf-8")
    (OUT/"verification.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("Verified",len(report),"pages; palettes, geometry and all other pixels preserved")
if __name__=="__main__":main()

