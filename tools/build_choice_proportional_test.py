"""Build an isolated proportional-English-choice experiment with verified MIPS."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import struct
import subprocess

import numpy as np
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_LITTLE_ENDIAN, CS_MODE_MIPS32

import addr_flow
import choice_layout
import editor_project as project
import mips_microasm as m
from repair_plamo_dialogue import BASELINE_WINDOWS
import translation_build as build
import translation_db as store
from translation_source import ISO, inventory
import wrap
import xref_scan as refs

CAVE = 0x8004DE20
LIMIT = 0x8004DFAC
RETURN = 0x8002B6FC
HOOK = 0x8002B6F4
MAPPING = 0x8000F800


def program():
    return [
        ('lhu', 't1', 's7', 0), ('nop',), ('ori', 't2', 'zero', 0x4081),
        ('bne', 't1', 't2', 'native'), ('nop',),
        ('beq', 's5', 'zero', 'finish'), ('addu', 'v0', 'zero', 'zero'),
        ('addu', 't0', 's7', 's5'), ('jal', 'lookup'), ('nop',),
        ('beq', 'v1', 'zero', 'native'), ('nop',), ('srl', 't6', 'v1', 4),
        ('addiu', 't0', 't0', 2), ('jal', 'lookup'), ('nop',),
        ('beq', 'v1', 'zero', 'native'), ('andi', 'v1', 'v1', 15),
        ('addu', 'v0', 't6', 'v1'), ('label', 'finish'),
        ('addu', 's4', 's4', 'v0'), ('j', RETURN), ('addiu', 'v0', 's4', 16),
        ('label', 'native'), ('addiu', 'v0', 's4', 16), ('j', RETURN), ('addu', 's4', 'v0', 'zero'),
        ('label', 'lookup'), ('lhu', 't1', 't0', 0), ('nop',),
        ('andi', 't2', 't1', 255), ('beq', 't2', 'zero', 'end'), ('srl', 't1', 't1', 8),
        ('addiu', 't2', 't2', -0x81), ('beq', 't2', 'zero', 'row81'), ('addiu', 't1', 't1', -0x40),
        ('addiu', 't2', 't2', -1), ('bne', 't2', 'zero', 'bad'), ('addiu', 't1', 't1', -15),
        ('sltiu', 't2', 't1', 0x4C), ('beq', 't2', 'zero', 'bad'), ('addiu', 't1', 't1', 0x58),
        ('beq', 'zero', 'zero', 'load'), ('nop',),
        ('label', 'row81'), ('sltiu', 't2', 't1', 0x58), ('beq', 't2', 'zero', 'bad'), ('nop',),
        ('label', 'load'), ('lui', 't2', 0x8004), ('ori', 't2', 't2', 'table_low'),
        ('addu', 't2', 't2', 't1'), ('lbu', 'v1', 't2', 0), ('nop',), ('jr', 'ra'), ('nop',),
        ('label', 'end'), ('ori', 'v1', 'zero', 0x33), ('jr', 'ra'), ('nop',),
        ('label', 'bad'), ('addu', 'v1', 'zero', 'zero'), ('jr', 'ra'), ('nop',),
    ]


def assemble():
    instructions = program()
    labels, pc = {}, CAVE
    for op, *args in instructions:
        if op == 'label':
            labels[args[0]] = pc
        else:
            pc += 4
    table = pc
    words, listing = [], []
    pc = CAVE
    for op, *args in instructions:
        if op == 'label':
            listing.append(args[0] + ':')
            continue
        if op == 'nop':
            word, text = m.NOP, 'nop'
        elif op in ('lhu', 'lbu'):
            word = getattr(m, 'enc_' + op)(*args)
            text = f'{op} {args[0]},{args[2]}({args[1]})'
        elif op in ('beq', 'bne'):
            word = getattr(m, 'enc_' + op)(args[0], args[1], pc, labels[args[2]])
            text = f'{op} {args[0]},{args[1]},{args[2]}'
        elif op in ('j', 'jal'):
            target = labels[args[0]] if isinstance(args[0], str) else args[0]
            assert ((pc + 4) & 0xF0000000) == (target & 0xF0000000)
            word = getattr(m, 'enc_' + op)(target)
            text = f'{op} ' + (args[0] if isinstance(args[0], str) else hex(target))
        elif op == 'srl':
            word = m.enc_srl(args[1], args[0], args[2])
            text = f'srl {args[0]},{args[1]},{args[2]}'
        else:
            args = [table & 0xFFFF if a == 'table_low' else a for a in args]
            word = getattr(m, 'enc_' + op)(*args)
            text = op + ' ' + ','.join(str(a) for a in args)
        words.append((pc, word))
        listing.append(text)
        pc += 4
    return words, listing, table


def emulate(code, table, packed, text, offset, start=0):
    """Execute the emitted words, including branch delay slots, until the engine return."""
    registers = [0] * 32
    registers[m.REG['s7']] = 0x80117D80
    registers[m.REG['s5']] = offset
    registers[m.REG['s4']] = start
    memory = {0x80117D80 + i: byte for i, byte in enumerate(text + b'\0\0')}
    memory.update({table + i: byte for i, byte in enumerate(packed)})
    pc, pending = CAVE, None
    for _ in range(200):
        if pc == RETURN:
            return registers[m.REG['s4']], registers[m.REG['v0']]
        word = code[pc]
        op, rs, rt, rd = word >> 26, (word >> 21) & 31, (word >> 16) & 31, (word >> 11) & 31
        imm = word & 0xFFFF
        signed = imm - 0x10000 if imm & 0x8000 else imm
        after_delay, pending = pending, None
        if word == 0:
            pass
        elif op == 0 and word & 63 == 0x21:
            registers[rd] = registers[rs] + registers[rt]
        elif op == 0 and word & 63 == 2:
            registers[rd] = registers[rt] >> ((word >> 6) & 31)
        elif op == 0 and word & 63 == 8:
            pending = registers[rs]
        elif op in (2, 3):
            pending = ((pc + 4) & 0xF0000000) | ((word & 0x3FFFFFF) << 2)
            if op == 3:
                registers[31] = pc + 8
        elif op in (4, 5):
            condition = registers[rs] == registers[rt]
            if condition == (op == 4):
                pending = pc + 4 + signed * 4
        elif op == 9:
            registers[rt] = registers[rs] + signed
        elif op == 11:
            registers[rt] = int(registers[rs] < (signed & 0xFFFFFFFF))
        elif op == 12:
            registers[rt] = registers[rs] & imm
        elif op == 13:
            registers[rt] = registers[rs] | imm
        elif op == 15:
            registers[rt] = imm << 16
        elif op in (0x24, 0x25):
            address = (registers[rs] + signed) & 0xFFFFFFFF
            registers[rt] = memory[address]
            if op == 0x25:
                registers[rt] |= memory[address + 1] << 8
        else:
            raise ValueError(f'Unsupported emitted instruction {word:08x}')
        registers = [value & 0xFFFFFFFF for value in registers]
        registers[0] = 0
        pc = after_delay if after_delay is not None else pc + 4
    raise ValueError('Emitted choice hook did not return')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--name', default='choiceProportional1')
    args = parser.parse_args()
    stage = Path('build') / (args.name + '-artifacts')
    stage.mkdir()
    assert m.self_test(verbose=False)
    with closing(store.open_db(args.workspace / 'Project/extract/translation/master.sqlite')) as db:
        rows = store.source_rows(db)
    patch = args.workspace / 'Output/v27AllChanges2.kindaichi-patch'
    selected = project.read_patch(patch, rows)[0]
    metrics = wrap.Metrics(build.METRICS)
    packed = choice_layout.table(metrics)
    words, listing, table = assemble()
    end = table + len(packed)
    assert end <= LIMIT, (hex(end), hex(LIMIT))
    assert all(words[i + 1][1] == 0 for i, (_, word) in enumerate(words[:-1]) if word >> 26 in (0x24, 0x25))
    _, problems = addr_flow.assert_addresses(words, {table}, 'choice proportional')
    assert not problems, problems
    stock = (ISO / 'SLPS_006.01').read_bytes()
    original = Path('build/release1-renderer/SLPS_006.01').read_bytes()
    lo, hi = CAVE - MAPPING, end - MAPPING
    assert original[CAVE - MAPPING + 60:hi] == stock[CAVE - MAPPING + 60:hi]
    assert not refs.find_refs(stock, [(CAVE, end)])
    assert original[HOOK - MAPPING:HOOK - MAPPING + 8] == struct.pack('<II', m.enc_j(CAVE), m.NOP)
    pointer_hits = []
    for path in ISO.rglob('*'):
        if not path.is_file():
            continue
        data = path.read_bytes()
        values = np.frombuffer(data[:len(data) & ~3], dtype='<u4')
        hits = np.flatnonzero((values >= CAVE) & (values < end))
        if len(hits):
            assert path.suffix.upper() == '.STR', path
            assert all(int(b) - int(a) > 16 for a, b in zip(hits, hits[1:]))
            pointer_hits.extend(dict(file=str(path), offset=int(index) * 4) for index in hits)
    result = bytearray(original)
    result[lo:table - MAPPING] = b''.join(struct.pack('<I', word) for _, word in words)
    result[table - MAPPING:hi] = packed
    assert result[:lo] == original[:lo] and result[hi:] == original[hi:]
    external = [hit for hit in refs.find_refs(result, [(CAVE, end)])
                if 0x80011818 <= hit[0] < 0x8006BCC4 and not CAVE <= hit[0] < end]
    assert [(pc, kind) for pc, kind, _ in external] == [(HOOK, 'j/jal')], external
    exe = stage / 'SLPS_006.01'
    exe.write_bytes(result)
    independent = stage / 'armips.exe'
    independent.write_bytes(original)
    asm = '.psx\n.open "' + independent.as_posix() + '",0x8000F800\n.org ' + hex(CAVE) + '\n'
    asm += '\n'.join(listing) + '\n.byte ' + ','.join(str(b) for b in packed) + '\n.close\n'
    (stage / 'choice.asm').write_text(asm, encoding='ascii')
    subprocess.run(['tools/armips/armips.exe', str(stage / 'choice.asm')], check=True)
    assert independent.read_bytes() == result
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    disassembly = list(md.disasm(bytes(result[lo:table - MAPPING]), CAVE))
    assert len(disassembly) == len(words)
    (stage / 'disassembly.txt').write_text('\n'.join(f'{i.address:08X} {i.mnemonic} {i.op_str}' for i in disassembly))
    labels = {key: value['text'] for key, value in selected.items() if rows[key]['kind'] == 'choice'}
    audit = choice_layout.audit(labels, rows, metrics)
    checks = 0
    for text in labels.values():
        codes = choice_layout.codes(text, metrics)
        data = choice_layout.encode(text, metrics)
        for index, code in enumerate(codes):
            following = choice_layout.pq(codes[index + 1], packed) if index + 1 < len(codes) else 0x33
            advance = 0 if index == 0 else (choice_layout.pq(code, packed) >> 4) + (following & 15)
            for start in (0, 37, 0xFFFFFF80):
                assert emulate(dict(words), table, packed, data, index * 2, start) == (
                    (start + advance) & 0xFFFFFFFF, (start + advance + 16) & 0xFFFFFFFF)
                checks += 1
    assert emulate(dict(words), table, packed, '日本語'.encode('cp932'), 0) == (16, 16)
    audit.update(emitted_instruction_checks=checks, cave_end=hex(end), pointer_hits=pointer_hits)
    (stage / 'verification.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
    sources, edits, errors = build.plan(rows, selected, fill_lines=True, baseline_windows=BASELINE_WINDOWS,
        expanded_choices=True, extended_pagination=True, preserve_clue_literals=True, proportional_choices=True)
    if errors:
        raise ValueError(str(errors))
    project.prepare_graphics(sources, edits, patch, rows)
    edits['/SLPS_006.01'] = [(0, len(sources['/SLPS_006.01']), bytes(result))]
    import os
    os.environ['KINDAICHI_EDITOR_OUTPUT'] = str((args.workspace / 'Output').resolve())
    print(build.build_image(sources, edits, args.name), flush=True)


if __name__ == '__main__':
    main()
