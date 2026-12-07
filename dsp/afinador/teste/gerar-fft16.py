"""Gera dsp/afinador/fft16.c a partir do código ORIGINAL da ROM (0x5F000, FFT complexa de 16 pontos, caminho direto r1 = 0):
roda a rotina no emulador ARM, registra cada instrução executada (é código em linha reta) e traduz uma a uma para C,
com as mesmas operações e a mesma ordem (produto e soma fundidos onde o original usa vfma/vfms/vfnms).
Uso: python3 gerar-fft16.py   (precisa de unicorn e capstone). Saída: ../fft16.c"""
import os, sys, struct, re
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import *
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, '..', '..', 'ir', 'teste'))
from emulador import Pedal, LIVRE

pd = Pedal(); u = pd.u
BUF = LIVRE + 0x8000
pd.escrever(BUF, struct.pack('<32f', *[float(i + 1) for i in range(32)]))
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); md.detail = True
REG = {f's{i}': getattr(__import__('unicorn.arm_const', fromlist=['x']), f'UC_ARM_REG_S{i}') for i in range(32)}
trace = []
def hook(uc, addr, size, _):
    if 0x5F000 <= addr < 0x5F5C4:
        ins = next(md.disasm(bytes(uc.mem_read(addr, size)), addr))
        ea = None
        m = re.match(r'(s\d+), \[(r\d+|sp|pc)(?:, #(-?0x[0-9a-f]+|-?\d+))?\]', ins.op_str)
        if ins.mnemonic in ('vldr', 'vstr') and m and m.group(2) == 'pc':
            ea = ((addr + 4) & ~3) + (int(m.group(3), 0) if m.group(3) else 0)
        elif ins.mnemonic in ('vldr', 'vstr') and m and m.group(2) == 'sp':
            ea = ('sp', int(m.group(3), 0) if m.group(3) else 0)   # posição na pilha, relativa ao sp do momento
        elif ins.mnemonic in ('vldr', 'vstr') and m:
            base = uc.reg_read(getattr(__import__('unicorn.arm_const', fromlist=['x']), 'UC_ARM_REG_' + m.group(2).upper()))
            ea = base + (int(m.group(3), 0) if m.group(3) else 0)
        trace.append((addr, ins.mnemonic, ins.op_str, ea))
u.hook_add(UC_HOOK_CODE, hook)
pd.chamar(0x5F000, BUF, 0)          # r1 = 0: caminho direto (o que a FFT do afinador usa)
# o sp só muda no começo (vpush + sub) e no fim (add + vpop); todo acesso à pilha é relativo ao mesmo sp

def onde(ea):
    if isinstance(ea, tuple): return f't[{ea[1] // 4}]'
    if BUF <= ea < BUF + 128: return f'b[{(ea - BUF) // 4}]'
    v = struct.unpack('<f', pd.ler(ea, 4))[0]
    return f'{float.hex(v)}f /* ROM {ea:#x} */'

linhas = []
for addr, mn, ops, ea in trace:
    a = [x.strip() for x in ops.split(',')]
    if mn in ('vpush', 'vpop', 'sub', 'add', 'bx', 'cbz', 'cbnz', 'cmp', 'b', 'nop', 'ldr', 'bne.w', 'b.w', 'movs') or mn.startswith('b'):
        continue
    if mn == 'vldr': linhas.append(f'{a[0]} = {onde(ea)};')
    elif mn == 'vstr': linhas.append(f'{onde(ea)} = {a[0]};')
    elif mn == 'vmov.f32':
        if a[1].startswith('#'): linhas.append(f'{a[0]} = {float.hex(float(a[1][1:]))}f;')
        else: linhas.append(f'{a[0]} = {a[1]};')
    elif mn == 'vadd.f32': linhas.append(f'{a[0]} = {a[1]} + {a[2]};')
    elif mn == 'vsub.f32': linhas.append(f'{a[0]} = {a[1]} - {a[2]};')
    elif mn == 'vmul.f32': linhas.append(f'{a[0]} = {a[1]} * {a[2]};')
    elif mn == 'vnmul.f32': linhas.append(f'{a[0]} = -({a[1]} * {a[2]});')
    elif mn == 'vneg.f32': linhas.append(f'{a[0]} = -{a[1]};')
    elif mn == 'vfma.f32': linhas.append(f'{a[0]} = fmaf({a[1]}, {a[2]}, {a[0]});')
    elif mn == 'vfms.f32': linhas.append(f'{a[0]} = fmaf(-{a[1]}, {a[2]}, {a[0]});')
    elif mn == 'vfnms.f32': linhas.append(f'{a[0]} = fmaf({a[1]}, {a[2]}, -{a[0]});')
    else: raise SystemExit(f'instrução não traduzida: {addr:#x} {mn} {ops}')
usados = sorted({int(x[1:]) for l in linhas for x in re.findall(r'\bs\d+\b', l)})
cab = f'''/* GERADO por teste/gerar-fft16.py a partir da ROM do Cube Baby (0x5F000, caminho direto): FFT complexa de 16 pontos,
 * no lugar, entrada já em ordem de bits invertidos. {len(linhas)} operações, na mesma ordem do original. Não editar à mão. */
#include <math.h>
#include "afinador.h"

void fft16(float *b)
{{
    float {", ".join(f"s{i}" for i in usados)};
    float t[{1 + max(e[1] // 4 for *_, e in trace if isinstance(e, tuple))}];
'''
open(os.path.join(AQUI, '..', 'fft16.c'), 'w').write(cab + ''.join('    ' + l + '\n' for l in linhas) + '}\n')
print('instruções executadas:', len(trace), '| linhas de C:', len(linhas))
