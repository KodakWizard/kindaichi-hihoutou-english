"""Match Yes to No's48px sprite/highlight; retain aligned text and no triangle."""
import hashlib,json,struct,subprocess
from pathlib import Path
from capstone import Cs,CS_ARCH_MIPS,CS_MODE_MIPS32,CS_MODE_LITTLE_ENDIAN
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'build/dec3-consistency1'
def sha(b):return hashlib.sha1(b).hexdigest().upper()
def main():
 OUT.mkdir(exist_ok=False)
 base=ROOT/'build/combined3-renderer/SLPS_006.01';before=base.read_bytes();after=bytearray(before)
 assert sha(before)=='B5AF6B7C212B2A19C792283293855E473721EB69'
 off=lambda pc:pc-0x8000F800
 assert struct.unpack_from('<I',before,off(0x80030D88))[0]==0x34050020
 assert struct.unpack_from('<I',before,off(0x80030DDC))[0]==0x34050030
 assert struct.unpack_from('<I',before,off(0x8003A438))[0]==0x0C00AC8F
 struct.pack_into('<I',after,off(0x80030D88),0x34050030)
 struct.pack_into('<I',after,off(0x8003A438),0)
 target=OUT/'SLPS_006.01';target.write_bytes(after)
 armout=OUT/'SLPS_006.01-armips';asm=OUT/'equalHighlights.asm'
 asm.write_text('.psx\n.open "'+base.as_posix()+'","'+armout.as_posix()+'",0x8000F800\n.org 0x80030D88\nori a1,zero,0x30\n.org 0x8003A438\nnop\n.close\n')
 r=subprocess.run([str(ROOT/'tools/armips/armips.exe'),str(asm)],capture_output=True,text=True)
 assert r.returncode==0 and not r.stdout.strip() and not r.stderr.strip(),r
 assert armout.read_bytes()==after
 prior=(ROOT/'build/dec2-review1/SLPS_006.01-noTriangle').read_bytes()
 changed=[i for i,(a,b) in enumerate(zip(prior,after)) if a!=b]
 assert changed==[off(0x80030D88)] and prior[changed[0]]==0x20 and after[changed[0]]==0x30
 md=Cs(CS_ARCH_MIPS,CS_MODE_MIPS32|CS_MODE_LITTLE_ENDIAN)
 dis=[]
 for lo,hi in [(0x80030D74,0x80030DC8),(0x8003A428,0x8003A460)]:
  dis.extend(f'{i.address:08X} {i.mnemonic:8} {i.op_str}' for i in md.disasm(after[off(lo):off(hi)],lo))
 (OUT/'disassembly.txt').write_text('\n'.join(dis)+'\n')
 # No code cave, branch, jump target or delay slot introduced/changed.
 assert struct.unpack_from('<II',after,off(0x80030D8C))==(0x0C009986,0x34060010)
 metrics=json.loads((ROOT/'build/w_metrics_release3.json').read_text(encoding='utf-8'))
 metrics['renderer_sha1']=sha(after)
 metrics['renderer_patch']={'base_sha1':sha(before),'edits':[dict(offset=i,before=a,after=b) for i,(a,b) in enumerate(zip(before,after)) if a!=b]}
 metrics['card_highlight_patch']='Yes sprite width48 like No; UV0,48 covers blank atlas padding through47; text unchanged'
 (ROOT/'build/w_metrics_release4.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
 report=dict(classification='STATIC; manual menu regression pending',sha1=sha(after),equal_width=48,height=16,common_screen_x=-133,common_ink_inset=8,armips_byte_exact=True,changed_bytes_vs_noTriangle=changed,all_other_instructions_and_caves_unchanged=True,input_and_wait_handlers_unchanged=True)
 (OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
