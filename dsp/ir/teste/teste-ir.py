"""Teste de equivalência do IR em C (dsp/ir/ir.c) com o firmware original, por 2 métodos:
 (1) bit a bit contra o código de fábrica (FUN_00833130) rodando no emulador ARM;
 (2) contra uma convolução independente em float64 (numpy), com tolerância.
Uso: python3 teste-ir.py   (compila ir.c com o gcc do host; precisa de unicorn e numpy)"""
import os, sys, struct, ctypes, subprocess, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from emulador import Pedal, LIVRE

AQUI = os.path.dirname(os.path.abspath(__file__)); IR_DIR = os.path.dirname(AQUI)
tmp = tempfile.mkdtemp(); lib = os.path.join(tmp, 'libir.so')
subprocess.run(['gcc', '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror', '-ffp-contract=off', '-shared', '-fPIC',
                os.path.join(IR_DIR, 'ir.c'), '-o', lib], check=True)
C = ctypes.CDLL(lib)
class IrT(ctypes.Structure):
    _fields_ = [('estado', ctypes.c_ubyte), ('ganho', ctypes.c_float), ('ir', ctypes.c_float * 512),
                ('hist', ctypes.c_float * 1024), ('pos', ctypes.c_uint)]
C.ir_processar.argtypes = [ctypes.POINTER(IrT), ctypes.POINTER(ctypes.c_float), ctypes.c_uint]

FUN_IR, PTR_HIST = 0x833130, 0x8174C0
ST, BUF = LIVRE + 0x1000, LIVRE + 0x4000       # bloco do IR (flag, ganho, 512 coef.) e buffer de áudio no emulador
falhas = 0
def ok(cond, msg):
    global falhas
    print(('OK     ' if cond else 'FALHOU ') + msg); falhas += 0 if cond else 1

def caso(cab, n, blocos, semente):
    p = Pedal(); up = p.up
    I = 0x100 + 0x69000 + (cab - 1) * 0x1000            # setor do IR no .up
    ganho = struct.unpack_from('<f', up, I + 4)[0]; coef = np.frombuffer(up, '<f4', 512, I + 8).copy()
    p.escrever(ST, b'\x01\x00\x00\x00' + struct.pack('<f', ganho) + coef.tobytes())   # estado 1 = ligar
    s = IrT(); s.estado = 1; s.ganho = ganho; s.ir[:] = coef.tolist()
    rng = np.random.default_rng(semente)
    entrada = (rng.standard_normal(n * blocos) * 0.3).astype('<f4'); entrada[n:n + 1] = 0.9   # ruído + impulso
    saida_c, saida_orig = np.empty_like(entrada), np.empty_like(entrada)
    for b in range(blocos):
        x = entrada[b * n:(b + 1) * n]
        p.escrever(BUF, x.tobytes()); p.chamar(FUN_IR, BUF, n, ST)
        saida_orig[b * n:(b + 1) * n] = np.frombuffer(p.ler(BUF, 4 * n), '<f4')
        bc = (ctypes.c_float * n)(*x.tolist()); C.ir_processar(ctypes.byref(s), bc, n)
        saida_c[b * n:(b + 1) * n] = np.frombuffer(bc, '<f4')
    dif = int(np.count_nonzero(saida_c.view('<u4') != saida_orig.view('<u4')))
    ok(dif == 0, f'cab {cab}, bloco {n}, {blocos} blocos: C = código original, bit a bit ({dif} amostras diferentes de {len(entrada)})')
    # método 2: convolução independente (float64) a partir do 2º bloco (o 1º passa direto ao ligar)
    x = entrada.astype(np.float64); x[:n] = 0.0
    ref = (1.0 - ganho) * np.convolve(x, coef.astype(np.float64))[:len(x)]
    erro = float(np.max(np.abs(ref[n:] - saida_c[n:].astype(np.float64))))
    ok(np.array_equal(saida_c[:n], entrada[:n]) and erro < 1e-5, f'cab {cab}, bloco {n}: 1º bloco passa direto e o resto = convolução em float64 (erro máx {erro:.2e})')

for cab, n, blocos, semente in ((1, 128, 12, 1), (4, 128, 12, 2), (8, 128, 12, 3), (2, 64, 20, 4), (6, 32, 40, 5)):
    caso(cab, n, blocos, semente)
print('TODOS OS TESTES OK' if not falhas else f'{falhas} FALHA(S)'); sys.exit(1 if falhas else 0)
