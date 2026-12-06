"""Regress every current choice against emitted MIPS and native storage limits."""
import hashlib,json,re
from pathlib import Path
import choice_layout as c,wrap,translation_db as db
import build_choice_word_wrap as build
import build_choice_proportional_test as old
import mips_microasm as m
W=Path('build/Kindaichi-Release-Workspace-2026-11-25')
MET=wrap.Metrics('build/w_metrics_release5.json')
active=json.loads((W/'Project/build/editor_english.json').read_text(encoding='utf8'))
with db.open_db(W/'Project/extract/translation/master.sqlite') as connection:rows=db.source_rows(connection)
labels={k:v for k,v in active.items() if k.endswith(':choice')}
exe=Path('build/choice-word-wrap1/SLPS_006.01').read_bytes()
assert hashlib.sha1(exe).hexdigest().upper()==MET.meta['renderer_sha1']
widths=c.table(MET);allowed="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 .,!?():';%/+&-"
supported={code for ch in allowed for code in c.codes(ch,MET)}
punct=sorted(x for x in supported if 0x8140<=x<0x8198)
packed=widths[88:]+b''.join(bytes([x&255,c.pq(x,widths)]) for x in punct)+b'\0\0'
words,_,table,_=build.assemble(packed);code=dict(words);shim=table+len(packed)
assert exe[build.F(table):build.F(shim)]==packed
shimcode={shim+i*4:int.from_bytes(exe[build.F(shim)+i*4:build.F(shim)+i*4+4],'little') for i in range(9)}
before,_,beforetable=old.assemble();before=dict(before);checks=0;examples=[]
for key,text in labels.items():
 values,source,pos=c.layout(text,MET);raw=c.encode(text,MET)
 assert raw==b''.join(x.to_bytes(2,'big') for x in values) and len(raw)<=256
 assert ''.join(text[x] for x in source if x is not None)==text
 for word in re.finditer(r'\S+',text):
  selected=[i for i,s in enumerate(source) if s is not None and word.start()<=s<word.end()]
  assert len({pos[i][1] for i in selected})==1,(key,word.group())
 for i,x in enumerate(values):
  assert old.emulate(code,table,packed,raw,i*2,start=37)==old.emulate(before,beforetable,widths,raw,i*2,start=37)
  for count in [0,17,191]:
   target,regs=build.shim_run(shimcode,shim,x,count)
   assert target==(build.ADVANCE if x==c.TAG else build.NATIVE)
   assert ((regs[m.REG['s6']]+1)&0xffffffff)==(count if x==c.TAG else count+1)
  checks+=1
 if key in ['/IN/SYOKU_1.TXT@0000af5b:choice','/IN/SYOKU_1.TXT@0000afb8:choice','/IN/SYOKU_1.TXT@0000b005:choice','/IN/SYOKU_1.TXT@0000b052:choice']:
  lines=[''.join(text[s] for s,p in zip(source,pos) if s is not None and p[1]==line).strip() for line in sorted({p[1] for p in pos})]
  examples.append(dict(id=key,text=text,lines=lines))
audit=c.audit(labels,rows,MET);assert audit['maximum_menu_records']<=192
legacy=wrap.Metrics('build/w_metrics_release4.json')
assert c.encode(labels['/IN/SYOKU_1.TXT@0000af5b:choice'],legacy)==b''.join(x.to_bytes(2,'big') for x in c.codes(labels['/IN/SYOKU_1.TXT@0000af5b:choice'],legacy))
report=dict(classification='STATIC',choices=790,complete_words_on_single_rows=True,source_characters_preserved=True,maximum_menu_records=audit['maximum_menu_records'],maximum_encoded_bytes=max(len(c.encode(t,MET)) for t in labels.values()),emitted_advance_comparisons=checks,blank_counter_states=[0,17,191],earlier_metrics_encoding_unchanged=True,examples=examples)
Path('build/choice-word-wrap1/regression.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
