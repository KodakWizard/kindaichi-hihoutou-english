"""Suppress only #key's down-triangle draw; preserve wait/input state writes."""
import hashlib,json,struct,subprocess
from pathlib import Path
from capstone import Cs,CS_ARCH_MIPS,CS_MODE_MIPS32,CS_MODE_LITTLE_ENDIAN
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'build/dec2-review1'
def sha(b):return hashlib.sha1(b).hexdigest().upper()
def main():
 base=ROOT/'build/combined3-renderer/SLPS_006.01';before=base.read_bytes();after=bytearray(before)
 assert sha(before)=='B5AF6B7C212B2A19C792283293855E473721EB69'
 pc=0x8003A438;off=pc-0x8000F800
 assert struct.unpack_from('<4I',before,off-8)==(0x340481A5,0x2405FFF8,0x0C00AC8F,0x34060066)
 # jal 8002B23C draws exactly one native triangle (81A5), at x=-8,y=102.
 assert (((pc+4)&0xF0000000)|((0x0C00AC8F&0x03FFFFFF)<<2))==0x8002B23C
 assert struct.unpack_from('<I',before,0x8007AA0C-0x8000F800)[0]==0x8003A428
 after[off:off+4]=bytes(4)
 target=OUT/'SLPS_006.01-noTriangle';assert not target.exists() or target.read_bytes()==after;target.write_bytes(after)
 # Independent armips output; no cave, jump or branch introduced.
 asm=OUT/'noTriangle.asm';armout=OUT/'SLPS_006.01-armips'
 asm.write_text('.psx\n.open "'+base.as_posix()+'","'+armout.as_posix()+'",0x8000F800\n.org 0x8003A438\nnop\n.close\n',encoding='utf-8')
 result=subprocess.run([str(ROOT/'tools/armips/armips.exe'),str(asm)],capture_output=True,text=True)
 assert result.returncode==0 and not result.stdout.strip() and not result.stderr.strip(),result
 assert armout.read_bytes()==after
 changed=[i for i,(a,b) in enumerate(zip(before,after)) if a!=b];assert changed==[off+i for i in range(4) if before[off+i]]
 # Every input handler, wait flag, cursor and renderer cave remains byte-exact.
 assert before[off+4:]==after[off+4:] and before[:off]==after[:off]
 md=Cs(CS_ARCH_MIPS,CS_MODE_MIPS32|CS_MODE_LITTLE_ENDIAN)
 dis='\n'.join(f'{i.address:08X} {i.mnemonic:8} {i.op_str}' for i in md.disasm(after[off-16:off+40],pc-16))
 (OUT/'noTriangle-disassembly.txt').write_text(dis+'\n')
 metrics=json.loads((ROOT/'build/w_metrics_release2.json').read_text(encoding='utf-8'))
 metrics['renderer_sha1']=sha(after)
 metrics['renderer_patch']={'base_sha1':sha(before),'edits':[dict(offset=i,before=before[i],after=after[i]) for i in changed]}
 metrics['dialogue_indicator_patch']='One glyph draw call at 8003A438 changed to nop; #key wait/input writes unchanged'
 (ROOT/'build/w_metrics_release3.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 report=dict(classification='STATIC; manual dialogue advancement regression pending',before_sha1=sha(before),after_sha1=sha(after),patch_pc=hex(pc),changed_byte_offsets=changed,armips_byte_exact=True,no_new_cave_or_control_flow=True,wait_and_input_code_byte_identical=True,renderer_metrics_unchanged=True,dispatch_pointer_preserved=True)
 (OUT/'noTriangle-verification.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
