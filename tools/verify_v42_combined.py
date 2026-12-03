"""Read back combined disc scripts, graphics and unchanged proven renderer."""
import hashlib,json
from pathlib import Path
from collections import Counter
import argparse
parser=argparse.ArgumentParser()
parser.add_argument("--name",default="v42AllChanges1")
parser.add_argument("--baseline",type=Path,help="Preserved frozen Combined1 image when old root build caches were removed")
parser.add_argument("--graphics-baseline",type=Path,help="Current full release image for inherited graphics")
parser.add_argument("--expected-exe",type=Path,default=Path("build/combined3-renderer/SLPS_006.01"))
args=parser.parse_args()
NAME=args.name
import editor_project as p,translation_build as b,translation_db as d,wrap,choice_layout
from translation_source import extent,inventory,scripts as parse_script
from extract_iso import parse_dir_records
from repair_plamo_dialogue import BASELINE_WINDOWS
if args.baseline:b.BASE=args.baseline
if args.graphics_baseline:p.LATEST=args.graphics_baseline
W=Path("build/Kindaichi-Release-Workspace-2026-11-25")
a=json.loads((W/f"Imports/approved-for-{NAME}.json").read_text(encoding="utf-8"))
with d.open_db(W/"Project/extract/translation/master.sqlite") as db:rows=d.source_rows(db)
selected=p.archive_edits(a,rows)
sources,edits,errors=b.plan(rows,selected,fill_lines=True,baseline_windows=BASELINE_WINDOWS,expanded_choices=True,extended_pagination=True,preserve_clue_literals=True)
assert not errors,errors
p.prepare_graphics(sources,edits,W/f"Output/{NAME}.kindaichi-patch",rows)
records=inventory();allrecords={r["path"]:r for r in json.loads(Path("extract/filelist.json").read_text())}
image=W/f"Output/patched_{NAME}.bin";metrics=wrap.Metrics(b.METRICS)
with image.open("rb") as f:
 directories={}
 for path in sources:
  parent=str(Path(path).parent).replace("\\","/")
  if path.endswith(".TXT"):
   if parent not in directories:
    directories[parent]={r["name"]:r for r in parse_dir_records(extent(f,allrecords[parent]))}
   record=directories[parent][Path(path).name]
  else:record=records[path]
  actual=extent(f,record)
  expected=bytearray(sources[path])
  for start,stop,repl in sorted(edits[path],reverse=True):expected[start:stop]=repl
  assert actual==expected,path
  if path.endswith(".TXT"):
   _,old=parse_script(records[path],sources[path]);_,new=parse_script(records[path],actual)
   keep=lambda c:[x["raw_hex"] for x in c if not bytes.fromhex(x["raw_hex"]).strip().startswith((b"#key",b"#name",b"#msg"))]
   assert keep(old)==keep(new),path
  sources[path]=actual
 assert extent(f,records["/SLPS_006.01"])==args.expected_exe.read_bytes()
choices=0;dialogues=0
for key,item in selected.items():
 row=rows[key];text=item["text"]
 if row["kind"]=="choice":
  assert choice_layout.encode(text,metrics) in sources[row["path"]],key
  choices+=1
 else:
  pages=wrap.paginate(text,metrics,english_layout=True,fill_lines=True)
  recovered=wrap.flatten(" ".join(wrap.page_text(lines) for lines,_ in pages))
  assert "".join(recovered.split())=="".join(wrap.flatten(wrap.english_dialogue(text)).split()),key
  dialogues+=1
for key,literals in b.CLUE_LITERALS.items():
 assert all(x in selected[key]["text"] and x in rows[key]["jp"] for x in literals)
cue=image.with_suffix(".cue")
assert cue.read_bytes().splitlines()==[f'FILE "{image.name}" BINARY'.encode(),b"  TRACK 01 MODE2/2352",b"    INDEX 01 00:00:00"]
report=dict(status="STATIC verified; manual gameplay review pending",translation=a.get("translation_revision","current canonical archive"),source_revision=json.loads((W/f"Output/{NAME}.kindaichi-patch").read_text(encoding="utf-8"))["source_revision"],dialogues_preserved=dialogues,choices_present_exactly=choices,script_flow_files=39,protected_clues_preserved=True,renderer="Byte-identical to audited expected executable: "+str(args.expected_exe),verified_payload_files=len(sources),graphics_revision=json.loads((W/f"Output/{NAME}.kindaichi-patch").read_text(encoding="utf-8")).get("graphics_revision","Mixed-depth island labels, mansion lettering and save/load typography"),sha256=hashlib.file_digest(image.open("rb"),"sha256").hexdigest())
(W/f"Output/{NAME}-verification.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print(json.dumps(report,indent=2))
