"""Word-safe choices within the existing proven cave and sprite/string budgets."""
import hashlib,json,struct,subprocess
from pathlib import Path
import numpy as np
from capstone import Cs,CS_ARCH_MIPS,CS_MODE_MIPS32,CS_MODE_LITTLE_ENDIAN
import mips_microasm as m
from xref_scan import find_refs
import build_choice_proportional_test as original
import choice_layout,wrap,translation_db as db
ROOT=Path(__file__).resolve().parent.parent
W=ROOT/'build/Kindaichi-Release-Workspace-2026-11-25'
OUT=ROOT/'build/choice-word-wrap1'
CAVE=0x8004DE20
LIMIT=0x8004DFAC
HOOK=0x8002B608
NATIVE=0x8002B610
ADVANCE=0x8002B6F4
RETURN=0x8002B6FC
F=lambda pc:pc-0x8000F800
def sha(data):return hashlib.sha1(data).hexdigest().upper()
def program():
 return [
  ('lhu','t1','s7',0),('nop',),('ori','t2','zero',0x4081),
  ('bne','t1','t2','native'),('addu','v0','zero','zero'),
  ('beq','s5','zero','finish'),('addu','t0','s7','s5'),
  ('jal','lookup'),('nop',),('beq','v1','zero','native'),('srl','t6','v1',4),
  ('addiu','t0','t0',2),('jal','lookup'),('nop',),
  ('beq','v1','zero','native'),('andi','v1','v1',15),('addu','v0','t6','v1'),
  ('label','finish'),('addu','s4','s4','v0'),('j',RETURN),('addiu','v0','s4',16),
  ('label','native'),('addiu','v0','s4',16),('j',RETURN),('addu','s4','v0','zero'),
  ('label','lookup'),('lhu','t1','t0',0),('nop',),('andi','t2','t1',255),
  ('beq','t2','zero','end'),('srl','t1','t1',8),
  ('addiu','t2','t2',-0x81),('beq','t2','zero','row81'),('addiu','t1','t1',-0x4f),
  ('addiu','t2','t2',-1),('bne','t2','zero','bad'),('sltiu','t2','t1',0x4c),
  ('beq','t2','zero','bad'),('lui','t2',0x8004),('ori','t2','t2','table_low'),
  ('addu','t2','t2','t1'),('lbu','v1','t2',0),('nop',),('jr','ra'),('nop',),
  ('label','row81'),('addiu','t1','t1',0x4f),('lui','t2',0x8004),('ori','t2','t2','sparse_low'),
  ('label','search'),('lhu','v1','t2',0),('nop',),('andi','t3','v1',255),
  ('beq','t3','zero','bad'),('addiu','t2','t2',2),
  ('bne','t3','t1','search'),('srl','v1','v1',8),('jr','ra'),('nop',),
  ('label','end'),('ori','v1','zero',0x33),('jr','ra'),('nop',),
  ('label','bad'),('addu','v1','zero','zero'),('jr','ra'),('nop',)]
def assemble(packed):
 ops=program();labels={};pc=CAVE
 for op,*args in ops:
  if op=='label':labels[args[0]]=pc
  else:pc+=4
 table=pc;sparse=table+76;words=[];listing=[]
 for op,*args in ops:
  if op=='label':listing.append(args[0]+':');continue
  pc=CAVE+len(words)*4
  resolved=[table&65535 if a=='table_low' else sparse&65535 if a=='sparse_low' else a for a in args]
  if op=='nop':word=m.NOP;text='nop'
  elif op in ('lhu','lbu'):
   word=getattr(m,'enc_'+op)(*args);text=f'{op} {args[0]},{args[2]}({args[1]})'
  elif op in ('beq','bne'):
   word=getattr(m,'enc_'+op)(args[0],args[1],pc,labels[args[2]]);text=f'{op} {args[0]},{args[1]},{args[2]}'
  elif op in ('j','jal'):
   target=labels[args[0]] if isinstance(args[0],str) else args[0]
   assert ((pc+4)&0xf0000000)==(target&0xf0000000)
   word=getattr(m,'enc_'+op)(target);text=f'{op} '+(args[0] if isinstance(args[0],str) else hex(target))
  elif op=='srl':word=m.enc_srl(args[1],args[0],args[2]);text=f'srl {args[0]},{args[1]},{args[2]}'
  else:word=getattr(m,'enc_'+op)(*resolved);text=op+' '+','.join(map(str,resolved))
  words.append((pc,word));listing.append(text)
 return words,listing,table,labels
def shim_run(words,start,code,s6):
 regs=[0]*32;regs[m.REG['v0']]=0x80117d80;regs[m.REG['s6']]=s6
 memory={0x80117d80:code>>8,0x80117d81:code&255};pc=start;pending=None
 for _ in range(30):
  if pc in (NATIVE,ADVANCE):return pc,regs
  w=words[pc];op=w>>26;rs=(w>>21)&31;rt=(w>>16)&31;im=w&65535;im=im-65536 if im&32768 else im
  nextpc=pending;pending=None
  if not w:pass
  elif op==0x25:
   a=regs[rs]+im;regs[rt]=memory[a]|(memory[a+1]<<8)
  elif op==0x24:regs[rt]=memory[regs[rs]+im]
  elif op==0x0d:regs[rt]=regs[rs]|(w&65535)
  elif op==9:regs[rt]=(regs[rs]+im)&0xffffffff
  elif op==5:
   if regs[rs]!=regs[rt]:pending=pc+4+im*4
  elif op==2:pending=((pc+4)&0xf0000000)|((w&0x3ffffff)<<2)
  else:raise AssertionError(hex(w))
  regs[0]=0;pc=nextpc if nextpc is not None else pc+4
 raise AssertionError('shim failed to return')
def main():
 OUT.mkdir(exist_ok=False);assert m.self_test(verbose=False)
 base=(ROOT/'build/dec3-consistency1/SLPS_006.01').read_bytes()
 assert sha(base)=='9740FB553775270DD582012FE370C8F18B8EB48D'
 stock=(ROOT/'extract/iso/SLPS_006.01').read_bytes()
 oldwords,_,oldtable=original.assemble()
 assert base[F(CAVE):F(oldtable)]==b''.join(struct.pack('<I',w) for _,w in oldwords)
 assert struct.unpack_from('<II',base,F(HOOK))==(0x90440000,0)
 metrics=json.loads((ROOT/'build/w_metrics_release4.json').read_text(encoding='utf8'))
 measured=wrap.Metrics(ROOT/'build/w_metrics_release4.json');assert not measured.pair(0x8140)['ink']
 measured.meta['word_aware_choices']=True
 widths=choice_layout.table(measured);assert base[F(oldtable):F(oldtable)+len(widths)]==widths
 allowed_text="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 .,!?():';%/+&-"
 supported={code for ch in allowed_text for code in choice_layout.codes(ch,measured)}
 sparse_codes=sorted(c for c in supported if 0x8140<=c<0x8198)
 sparse=b''.join(bytes([c&255,choice_layout.pq(c,widths)]) for c in sparse_codes)+b'\0\0'
 packed=widths[88:]+sparse;assert len(widths[88:])==76
 words,listing,table,labels=assemble(packed)
 shim=table+len(packed);assert shim%4==0
 shimwords=[m.enc_lhu('t1','v0',0),m.NOP,m.enc_ori('t2','zero',0x4081),
  m.enc_bne('t1','t2',shim+12,shim+28),m.enc_lbu('a0','v0',0),
  m.enc_j(ADVANCE),m.enc_addiu('s6','s6',-1),m.enc_j(NATIVE),m.NOP]
 end=shim+36;assert end<=LIMIT,(hex(end),hex(LIMIT),len(words),len(packed))
 assert not find_refs(stock,[(CAVE,LIMIT)])
 after=bytearray(base);after[F(CAVE):F(table)]=b''.join(struct.pack('<I',w) for _,w in words)
 after[F(table):F(shim)]=packed;after[F(shim):F(end)]=struct.pack('<9I',*shimwords)
 after[F(HOOK):F(HOOK)+8]=struct.pack('<II',m.enc_j(shim),m.NOP)
 exe=OUT/'SLPS_006.01';exe.write_bytes(after)
 arm=OUT/'SLPS_006.01-armips';asm=OUT/'choiceWrap.asm'
 assembly='.psx\n.open "'+(ROOT/'build/dec3-consistency1/SLPS_006.01').as_posix()+'","'+arm.as_posix()+'",0x8000F800\n.org '+hex(CAVE)+'\n'
 assembly+='\n'.join(listing)+'\n.byte '+','.join(map(str,packed))+'\n.org '+hex(shim)+'\n'
 assembly+='lhu t1,0(v0)\nnop\nori t2,zero,0x4081\nbne t1,t2,visible\nlbu a0,0(v0)\nj 0x8002B6F4\naddiu s6,s6,-1\nvisible:\nj 0x8002B610\nnop\n.org 0x8002B608\nj '+hex(shim)+'\nnop\n.close\n'
 asm.write_text(assembly,encoding='ascii')
 r=subprocess.run([str(ROOT/'tools/armips/armips.exe'),str(asm)],capture_output=True,text=True)
 assert r.returncode==0 and not r.stdout.strip() and not r.stderr.strip(),r
 assert arm.read_bytes()==after
 allowed=set(range(F(CAVE),F(end)))|set(range(F(HOOK),F(HOOK)+8))
 assert all(a==b for i,(a,b) in enumerate(zip(base,after)) if i not in allowed)
 external=[(p,k) for p,k,_ in find_refs(bytes(after),[(CAVE,LIMIT)]) if not CAVE<=p<LIMIT]
 assert external==[(HOOK,'j/jal'),(ADVANCE,'j/jal')],external
 pointers=[]
 for path in (ROOT/'extract/iso').rglob('*'):
  if not path.is_file():continue
  data=path.read_bytes();values=np.frombuffer(data[:len(data)&~3],dtype='<u4')
  where=np.flatnonzero((values>=CAVE)&(values<LIMIT))
  if len(where):
   assert path.suffix.upper()=='.STR',path
   assert all(int(b)-int(a)>16 for a,b in zip(where,where[1:])),path
   pointers.extend(dict(path=str(path.relative_to(ROOT/'extract/iso')),offset=int(x)*4) for x in where)
 # Both the old choice advance and the new lookup execute emitted machine words.
 with db.open_db(W/'Project/extract/translation/master.sqlite') as connection:rows=db.source_rows(connection)
 active=json.loads((W/'Project/build/editor_english.json').read_text(encoding='utf8'));choices={k:v for k,v in active.items() if k.endswith(':choice')}
 for key,row in rows.items():
  if row['kind']=='choice':assert not bytes.fromhex(row['raw_hex']).split(b'%',1)[1].startswith(b'\x81\x40'),key
 audit=choice_layout.audit(choices,rows,measured);assert not audit['menus_over_192']
 checks=0;code=dict(words);oldcode=dict(oldwords);shimcode={shim+i*4:w for i,w in enumerate(shimwords)}
 for text in choices.values():
  values,source,placed=choice_layout.layout(text,measured);raw=b''.join(c.to_bytes(2,'big') for c in values)
  for index,c in enumerate(values):
   result=original.emulate(code,table,packed,raw,index*2,start=37)
   assert result==original.emulate(oldcode,oldtable,widths,raw,index*2,start=37),(text,index)
   for start in (0,17,191):
    target,regs=shim_run(shimcode,shim,c,start)
    assert target==(ADVANCE if c==0x8140 else NATIVE)
    assert regs[m.REG['s6']]==((start-1)&0xffffffff if c==0x8140 else start)
    assert (regs[m.REG['s6']]+1)&0xffffffff==(start if c==0x8140 else start+1)
    assert regs[m.REG['a0']]==c>>8
   checks+=1
 # Every native Japanese choice lacks the English tag and retains16px advances.
 for c in [0x8140,0x8175,0x8176,0x82a0,0x82a2,0x8ba0]:
  raw=b'\x81\x77'+c.to_bytes(2,'big')
  assert original.emulate(code,table,packed,raw,2,start=37)==original.emulate(oldcode,oldtable,widths,raw,2,start=37)
 md=Cs(CS_ARCH_MIPS,CS_MODE_MIPS32|CS_MODE_LITTLE_ENDIAN)
 listing=[]
 for lo,hi in [(CAVE,table),(shim,end)]:
  for ins in md.disasm(after[F(lo):F(hi)],lo):listing.append(f'{ins.address:08X} {ins.mnemonic:8} {ins.op_str}')
 (OUT/'disassembly.txt').write_text('\n'.join(listing)+'\n')
 dialogue=(ROOT/'build/combined3-renderer/SLPS_006.01').read_bytes();metrics['renderer_sha1']=sha(after)
 metrics['word_aware_choices']=True
 metrics['renderer_patch']={'base_sha1':sha(dialogue),'edits':[dict(offset=i,before=a,after=b) for i,(a,b) in enumerate(zip(dialogue,after)) if a!=b]}
 metrics['choice_word_wrap']='Word-aware build-time layout; skip invisible blank records; compact ASCII punctuation lookup; original Japanese choices retain native path'
 (ROOT/'build/w_metrics_release5.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 report=dict(classification='STATIC; manual gameplay regression pending',exe_sha1=sha(after),choice_code_words=len(words),table_bytes=len(packed),shim_address=hex(shim),end=hex(end),choices_audited=790,wrapped_choices=sum(e['lines']>1 for e in audit['entries']),maximum_menu_records=audit['maximum_menu_records'],maximum_string_codes=max(e['glyph_records'] for e in audit['entries']),machine_word_checks=checks,armips_byte_exact=True,original_native_choices_untagged=True,disc_pointer_coincidences=pointers,all_other_exe_bytes_unchanged=True,choice_audit=audit)
 (OUT/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 print(json.dumps({k:v for k,v in report.items() if k!='choice_audit'},indent=2),flush=True)
if __name__=='__main__':main()
